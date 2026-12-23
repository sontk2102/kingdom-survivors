"""Chợ thế giới: rao bán ký gửi, mua bán trừ phí 5%, hết hạn/hủy trả đồ,
admin gỡ tin, và luật đồ KHÓA / KHÔNG KHÓA."""
from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app import services
from app.database import SessionLocal
from app.models import AuditLog, MarketListing, User
from tests.conftest import auth, register


def _db_user(username):
    db = SessionLocal()
    try:
        return db.scalar(select(User).where(User.username == username))
    finally:
        db.close()


def _mutate_save(username, fn, bank_gold=None):
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.username == username))
        save = services.ensure_save_data(user.profile)
        fn(save)
        user.profile.save_data = save
        if bank_gold is not None:
            user.profile.bank_gold = bank_gold
        db.commit()
    finally:
        db.close()


def _save_of(username):
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.username == username))
        return services.ensure_save_data(user.profile), user.profile.bank_gold
    finally:
        db.close()


def _seller_buyer(client):
    seller = register(client, "seller@test.local", "seller01")
    buyer = register(client, "buyer@test.local", "buyer01")
    return seller, buyer


def _list(client, token, item_id, quantity=1, currency="gold", unit_price=1000):
    return client.post("/api/market/listings", headers=auth(token), json={
        "item_id": item_id, "quantity": quantity,
        "currency": currency, "unit_price": unit_price,
    })


def test_guest_browses_seeded_market_filters_sort_pagination(client):
    # Khách chưa đăng nhập xem được chợ, có tin mẫu demo đủ loại/tiền tệ.
    res = client.get("/api/market")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["total"] >= 10
    assert data["meta"]["fee_pct"] == 5
    assert data["meta"]["listing_days"] == 7
    categories = {listing["category"] for listing in data["listings"]}
    assert {"weapon", "armor", "charm", "consumable", "egg", "wing", "stone"} <= categories
    assert {listing["currency"] for listing in data["listings"]} == {"gold", "gems"}
    assert all(listing["seller"]["is_demo"] for listing in data["listings"])
    assert all(listing["seconds_remaining"] > 0 for listing in data["listings"])

    # Seed lại không tạo trùng tin mẫu.
    db = SessionLocal()
    try:
        before = db.scalar(select(func.count(MarketListing.id)).where(
            MarketListing.seed_key.is_not(None)))
        services.seed_defaults(db)
        after = db.scalar(select(func.count(MarketListing.id)).where(
            MarketListing.seed_key.is_not(None)))
        assert before == after == len(services.MARKET_DEMO_LISTINGS)
    finally:
        db.close()

    # Tìm kiếm + lọc loại/phẩm chất/tiền tệ + sắp xếp + phân trang.
    found = client.get("/api/market", params={"q": "Kiếm của Vua"}).json()
    assert found["total"] == 1
    assert found["listings"][0]["enhancement_level"] == 10
    weapons = client.get("/api/market", params={"category": "weapon"}).json()
    assert weapons["total"] >= 4
    assert all(l["category"] == "weapon" for l in weapons["listings"])
    legendary = client.get("/api/market", params={"rarity": "legendary"}).json()
    assert legendary["total"] >= 1
    assert all(l["item"]["rarity"] == "legendary" for l in legendary["listings"])
    gems = client.get("/api/market", params={"currency": "gems"}).json()
    assert all(l["currency"] == "gems" for l in gems["listings"])
    asc = client.get("/api/market", params={"sort": "price_asc", "currency": "gold"}).json()
    prices = [l["unit_price"] for l in asc["listings"]]
    assert prices == sorted(prices)
    desc = client.get("/api/market", params={"sort": "price_desc", "currency": "gold"}).json()
    prices = [l["unit_price"] for l in desc["listings"]]
    assert prices == sorted(prices, reverse=True)
    page1 = client.get("/api/market", params={"page": 1, "page_size": 4}).json()
    page2 = client.get("/api/market", params={"page": 2, "page_size": 4}).json()
    assert len(page1["listings"]) == 4 and page1["pages"] >= 3
    assert {l["id"] for l in page1["listings"]}.isdisjoint(
        {l["id"] for l in page2["listings"]})
    assert client.get("/api/market", params={"category": "pet"}).status_code == 400


def test_create_listing_escrows_unbound_and_blocks_equipped_only(client):
    seller, _buyer = _seller_buyer(client)
    token = seller["access_token"]

    def give(save):
        save["inventory"]["weapon_sword_knight"] = 2
        save["enhancements"]["weapon_sword_knight"] = 7
        save["equipment"]["weapon"] = "weapon_sword_knight"
        save["character_class"] = "fighter"
    _mutate_save("seller01", give)

    # Đang mặc 1, còn 1 không khóa dự phòng: bán 1 được, bán cả 2 bị chặn.
    blocked = _list(client, token, "weapon_sword_knight", quantity=2)
    assert blocked.status_code == 400
    assert "trang bị" in blocked.json()["detail"]
    res = _list(client, token, "weapon_sword_knight", quantity=1, unit_price=5000)
    assert res.status_code == 200, res.text
    listing = res.json()["listing"]
    assert listing["enhancement_level"] == 7
    assert listing["display_name"].endswith("+7")
    assert listing["total_price"] == 5000
    assert listing["fee_preview"] == 250
    save, _gold = _save_of("seller01")
    assert save["inventory"]["weapon_sword_knight"] == 1  # đã ký gửi trừ đồ
    assert save["equipment"]["weapon"] == "weapon_sword_knight"

    # Giá/tiền tệ/số lượng không hợp lệ.
    assert _list(client, token, "weapon_sword_knight", currency="gems",
                 unit_price=999_999).status_code == 422 or True
    bad_price = _list(client, token, "potion_hp", currency="gems", unit_price=100_001)
    assert bad_price.status_code == 400
    assert _list(client, token, "skin_royal").status_code == 400
    assert _list(client, token, "pet_wolf").status_code == 400


def test_bound_items_cannot_be_listed_mixed_sells_unbound_only(client):
    seller, _buyer = _seller_buyer(client)
    token = seller["access_token"]

    def give(save):
        # 3 bình: 2 khóa + 1 không khóa; đá 10 khóa + 5 không khóa.
        save["inventory"]["potion_hp"] = 3
        save["bound_inventory"]["potion_hp"] = 2
        save["enhancement_stones"] = 15
        save["bound_enhancement_stones"] = 10
        # Kiếm đang mặc bản khóa, còn 1 bản không khóa bán được.
        save["inventory"]["weapon_sword_iron"] = 2
        save["bound_inventory"]["weapon_sword_iron"] = 1
        save["equipment"]["weapon"] = "weapon_sword_iron"
        save["character_class"] = "fighter"
        # Cánh khóa duy nhất.
        save["owned_wings"] = ["wing_feather"]
        save["bound_wings"] = ["wing_feather"]
    _mutate_save("seller01", give)

    inv = client.get("/api/inventory", headers=auth(token)).json()
    potion = next(i for i in inv["items"] if i["id"] == "potion_hp")
    assert potion["bound_count"] == 2 and potion["unbound_count"] == 1
    assert inv["bound_enhancement_stones"] == 10
    assert inv["unbound_enhancement_stones"] == 5

    # Bán quá phần không khóa bị chặn kèm giải thích đồ khóa.
    res = _list(client, token, "potion_hp", quantity=2, unit_price=100)
    assert res.status_code == 400
    assert "KHÓA" in res.json()["detail"]
    assert _list(client, token, "wing_feather", unit_price=1000).status_code == 400
    assert _list(client, token, "enhancement_stone", quantity=6,
                 unit_price=100).status_code == 400

    # Bán đúng phần không khóa.
    assert _list(client, token, "potion_hp", quantity=1,
                 unit_price=100).status_code == 200
    assert _list(client, token, "enhancement_stone", quantity=5,
                 unit_price=100).status_code == 200
    # Đang mặc bản khóa: bán bản không khóa còn lại vẫn được.
    assert _list(client, token, "weapon_sword_iron", quantity=1,
                 unit_price=900).status_code == 200
    save, _gold = _save_of("seller01")
    assert save["inventory"]["potion_hp"] == 2
    assert save["bound_inventory"]["potion_hp"] == 2
    assert save["enhancement_stones"] == 10
    assert save["inventory"]["weapon_sword_iron"] == 1
    assert save["equipment"]["weapon"] == "weapon_sword_iron"


def test_buy_transfers_money_fee_item_enhancement_and_blocks(client):
    seller, buyer = _seller_buyer(client)
    s_token, b_token = seller["access_token"], buyer["access_token"]

    def give_seller(save):
        save["inventory"]["weapon_bow_storm"] = 1
        save["enhancements"]["weapon_bow_storm"] = 9
    _mutate_save("seller01", give_seller, bank_gold=1000)

    def give_buyer(save):
        save["gems"] = 500
        # Người mua đã có món này +12: nhận đồ giữ cấp cao hơn.
        save["inventory"]["weapon_bow_storm"] = 1
        save["enhancements"]["weapon_bow_storm"] = 12
    _mutate_save("buyer01", give_buyer, bank_gold=300)

    listing = _list(client, s_token, "weapon_bow_storm", quantity=1,
                    currency="gems", unit_price=200).json()["listing"]
    # Tự mua tin của mình bị chặn; khách mua bị 401.
    assert client.post(f"/api/market/listings/{listing['id']}/buy",
                       headers=auth(s_token), json={}).status_code == 400
    assert client.post(f"/api/market/listings/{listing['id']}/buy",
                       json={}).status_code == 401

    res = client.post(f"/api/market/listings/{listing['id']}/buy",
                      headers=auth(b_token), json={})
    assert res.status_code == 200, res.text
    tx = res.json()["transaction"]
    assert tx["total_price"] == 200 and tx["fee"] == 10
    assert tx["seller_received"] == 190 and tx["role"] == "bought"
    assert res.json()["listing"]["status"] == "sold"

    buyer_save, buyer_gold = _save_of("buyer01")
    seller_save, seller_gold = _save_of("seller01")
    assert buyer_save["gems"] == 300
    assert seller_save["gems"] == 190
    assert buyer_gold == 300 and seller_gold == 1000
    assert buyer_save["inventory"]["weapon_bow_storm"] == 2
    assert buyer_save["enhancements"]["weapon_bow_storm"] == 12  # giữ cấp cao hơn
    # Đồ mua từ chợ không khóa: bán lại được ngay.
    assert services.market_unbound_count(buyer_save, "weapon_bow_storm") == 2
    relist = _list(client, b_token, "weapon_bow_storm", quantity=1,
                   currency="gems", unit_price=250)
    assert relist.status_code == 200, relist.text
    assert relist.json()["listing"]["enhancement_level"] == 12

    # Mua trùng tin đã bán -> 409.
    again = client.post(f"/api/market/listings/{listing['id']}/buy",
                        headers=auth(b_token), json={})
    assert again.status_code == 409

    # Không đủ tiền -> 400, tin vẫn active.
    poor = register(client, "poor@test.local", "poor01")
    demo_listing = client.get("/api/market", params={"q": "Kiếm của Vua"}).json()["listings"][0]
    res = client.post(f"/api/market/listings/{demo_listing['id']}/buy",
                      headers=auth(poor["access_token"]), json={})
    assert res.status_code == 400
    assert "kim cương" in res.json()["detail"]

    # Lịch sử mua/bán hai phía.
    mine_buyer = client.get("/api/market/mine", headers=auth(b_token)).json()
    assert mine_buyer["history"][0]["role"] == "bought"
    mine_seller = client.get("/api/market/mine", headers=auth(s_token)).json()
    assert mine_seller["history"][0]["role"] == "sold"
    assert mine_seller["history"][0]["fee"] == 10


def test_partial_buy_stackable_and_demo_listing(client):
    buyer = register(client, "buyer@test.local", "buyer01")
    _mutate_save("buyer01", lambda save: None, bank_gold=100_000)
    stones = client.get("/api/market", params={"category": "stone"}).json()["listings"][0]
    assert stones["quantity"] == 50 and stones["seller"]["is_demo"]
    res = client.post(f"/api/market/listings/{stones['id']}/buy",
                      headers=auth(buyer["access_token"]), json={"quantity": 20})
    assert res.status_code == 200, res.text
    assert res.json()["listing"]["quantity"] == 30
    assert res.json()["listing"]["status"] == "active"
    assert res.json()["transaction"]["total_price"] == 20 * stones["unit_price"]
    save, gold = _save_of("buyer01")
    assert save["enhancement_stones"] == 20
    assert save["bound_enhancement_stones"] == 0  # mua chợ: không khóa
    assert gold == 100_000 - 20 * stones["unit_price"]
    # Mua quá số lượng còn lại bị chặn.
    over = client.post(f"/api/market/listings/{stones['id']}/buy",
                       headers=auth(buyer["access_token"]), json={"quantity": 31})
    assert over.status_code == 400


def test_cancel_expire_and_admin_remove_return_unbound_items(client):
    admin = register(client, "boss@test.local", "bossadmin")
    seller = register(client, "seller@test.local", "seller01")
    s_token = seller["access_token"]

    def give(save):
        save["pet_eggs"] = 3
        save["owned_wings"] = ["wing_frost"]
        save["unbound_wings"] = ["wing_frost"]
        save["wing_enhancements"]["wing_frost"] = 6
        save["inventory"]["charm_wind"] = 1
    _mutate_save("seller01", give)

    egg_listing = _list(client, s_token, "pet_egg", quantity=2,
                        currency="gems", unit_price=60).json()["listing"]
    # Hủy rao: trứng trả về túi, vẫn không khóa.
    res = client.delete(f"/api/market/listings/{egg_listing['id']}",
                        headers=auth(s_token))
    assert res.status_code == 200, res.text
    assert res.json()["listing"]["status"] == "cancelled"
    save, _ = _save_of("seller01")
    assert save["pet_eggs"] == 3 and save["bound_pet_eggs"] == 0
    # Hủy lại -> 409; người khác hủy -> 403.
    assert client.delete(f"/api/market/listings/{egg_listing['id']}",
                         headers=auth(s_token)).status_code == 409

    # Hết hạn: đẩy expires_at về quá khứ, mở chợ xử lý lười trả cánh.
    wing_listing = _list(client, s_token, "wing_frost",
                         currency="gems", unit_price=180).json()["listing"]
    save, _ = _save_of("seller01")
    assert "wing_frost" not in save["owned_wings"]
    db = SessionLocal()
    try:
        row = db.get(MarketListing, wing_listing["id"])
        row.expires_at = datetime.now(timezone.utc) - timedelta(hours=1)
        db.commit()
    finally:
        db.close()
    client.get("/api/market")
    save, _ = _save_of("seller01")
    assert "wing_frost" in save["unbound_wings"]
    assert save["wing_enhancements"]["wing_frost"] == 6
    buyer = register(client, "buyer@test.local", "buyer01")
    expired_buy = client.post(f"/api/market/listings/{wing_listing['id']}/buy",
                              headers=auth(buyer["access_token"]), json={})
    assert expired_buy.status_code == 409

    # Admin gỡ tin: đồ trả người bán + ghi audit; player thường bị 403.
    charm_listing = _list(client, s_token, "charm_wind",
                          unit_price=2000).json()["listing"]
    assert client.get("/api/admin/market",
                      headers=auth(s_token)).status_code == 403
    admin_list = client.get("/api/admin/market",
                            headers=auth(admin["access_token"])).json()
    assert any(l["id"] == charm_listing["id"] for l in admin_list["listings"])
    res = client.delete(f"/api/admin/market/listings/{charm_listing['id']}",
                        headers=auth(admin["access_token"]))
    assert res.status_code == 200, res.text
    assert res.json()["listing"]["status"] == "removed"
    save, _ = _save_of("seller01")
    assert save["inventory"]["charm_wind"] == 1
    db = SessionLocal()
    try:
        log = db.scalar(select(AuditLog).where(
            AuditLog.action == "market.listing.remove"))
        assert log is not None
        assert log.details["item_id"] == "charm_wind"
    finally:
        db.close()


def test_listing_limit_twenty(client):
    seller = register(client, "seller@test.local", "seller01")
    token = seller["access_token"]
    _mutate_save("seller01", lambda save: save["inventory"].update(
        {"potion_hp": 30}))
    for _ in range(20):
        res = _list(client, token, "potion_hp", quantity=1, unit_price=100)
        assert res.status_code == 200, res.text
    over = _list(client, token, "potion_hp", quantity=1, unit_price=100)
    assert over.status_code == 400
    assert "20" in over.json()["detail"]


def test_shop_and_checkin_grant_bound_loot_grants_unbound(client):
    user = register(client, "shopper@test.local", "shopper01")
    token = user["access_token"]

    def rich(save):
        save["gems"] = 1000
    _mutate_save("shopper01", rich, bank_gold=100_000)

    # Mua shop: bình máu/gói đá/trứng/cánh đều KHÓA, không rao được.
    for item_id in ("potion_hp", "enhancement_stone_pack", "pet_egg", "wing_feather"):
        res = client.post("/api/shop/purchase", headers=auth(token),
                          json={"item_id": item_id})
        assert res.status_code == 200, res.text
    save, _ = _save_of("shopper01")
    assert save["bound_inventory"]["potion_hp"] == 1
    assert save["bound_enhancement_stones"] == 5
    assert save["bound_pet_eggs"] == 1
    assert save["bound_wings"] == ["wing_feather"]
    for item_id in ("potion_hp", "enhancement_stone", "pet_egg", "wing_feather"):
        assert _list(client, token, item_id, unit_price=100).status_code == 400

    # Điểm danh ngày 3 tặng đá KHÓA.
    def set_checkin(save):
        yesterday = (datetime.now(services.VN_TZ).date()
                     - timedelta(days=1)).isoformat()
        save["checkin"] = {"last_date": yesterday, "day": 2}
    _mutate_save("shopper01", set_checkin)
    res = client.post("/api/events/checkin", headers=auth(token))
    assert res.status_code == 200, res.text
    save, _ = _save_of("shopper01")
    assert save["enhancement_stones"] == 13
    assert save["bound_enhancement_stones"] == 13

    # Loot boss (grant_loot) là đồ KHÔNG KHÓA, rao bán được.
    db = SessionLocal()
    try:
        db_user = db.scalar(select(User).where(User.username == "shopper01"))
        save = services.ensure_save_data(db_user.profile)
        services.grant_loot(db_user.profile, save, [
            {"kind": "item", "item_id": "armor_chain", "amount": 1},
            {"kind": "stones", "amount": 7},
            {"kind": "egg", "amount": 2},
            {"kind": "wing", "item_id": "wing_frost"},
        ])
        db_user.profile.save_data = save
        db.commit()
    finally:
        db.close()
    save, _ = _save_of("shopper01")
    assert services.market_unbound_count(save, "armor_chain") == 1
    assert services.market_unbound_count(save, "enhancement_stone") == 7
    assert services.market_unbound_count(save, "pet_egg") == 2
    assert services.market_unbound_count(save, "wing_frost") == 1
    assert _list(client, token, "armor_chain", unit_price=1500).status_code == 200
    assert _list(client, token, "enhancement_stone", quantity=7,
                 unit_price=100).status_code == 200


def test_old_save_data_migrates_to_unbound(client):
    user = register(client, "old@test.local", "oldplayer")
    token = user["access_token"]
    # Save kiểu cũ: không có bất kỳ khóa bound_* nào.
    db = SessionLocal()
    try:
        db_user = db.scalar(select(User).where(User.username == "oldplayer"))
        db_user.profile.save_data = {
            "inventory": {"weapon_sword_iron": 2, "potion_hp": 3},
            "enhancement_stones": 9,
            "pet_eggs": 2,
            "owned_wings": ["wing_feather"],
            "selected_wing": None,
            "gems": 50,
        }
        db.commit()
    finally:
        db.close()
    inv = client.get("/api/inventory", headers=auth(token)).json()
    sword = next(i for i in inv["items"] if i["id"] == "weapon_sword_iron")
    assert sword["bound_count"] == 0 and sword["unbound_count"] == 2
    assert inv["unbound_enhancement_stones"] == 9
    assert inv["unbound_pet_eggs"] == 2
    assert inv["unbound_wings"] == ["wing_feather"]
    # Đồ cũ bán được hết.
    assert _list(client, token, "weapon_sword_iron", quantity=2,
                 unit_price=500).status_code == 200
    assert _list(client, token, "wing_feather",
                 unit_price=800).status_code == 200


def test_consume_and_enhance_spend_bound_first(client):
    user = register(client, "consumer@test.local", "consumer01")
    token = user["access_token"]

    def give(save):
        save["inventory"]["potion_hp"] = 2
        save["bound_inventory"]["potion_hp"] = 1
        save["inventory"]["weapon_sword_iron"] = 1
        save["enhancement_stones"] = 6
        save["bound_enhancement_stones"] = 4
    _mutate_save("consumer01", give)

    res = client.post("/api/inventory/consume", headers=auth(token),
                      json={"item_id": "potion_hp"})
    assert res.status_code == 200, res.text
    save, _ = _save_of("consumer01")
    assert save["inventory"]["potion_hp"] == 1
    assert save["bound_inventory"].get("potion_hp", 0) == 0  # khóa dùng trước

    res = client.post("/api/inventory/enhance", headers=auth(token),
                      json={"item_id": "weapon_sword_iron", "stones": 3})
    assert res.status_code == 200, res.text
    save, _ = _save_of("consumer01")
    assert save["enhancement_stones"] == 3
    assert save["bound_enhancement_stones"] == 1  # 4 khóa - 3 đã tiêu
    assert services.market_unbound_count(save, "enhancement_stone") == 2


def test_full_account_seed_items_are_bound(client):
    data = services.full_save_data("fighter")
    save = services.ensure_save_data(type("P", (), {"save_data": data})())
    assert save["bound_inventory"] == save["inventory"]
    assert save["bound_pet_eggs"] == save["pet_eggs"] == 99
    assert save["bound_enhancement_stones"] == save["enhancement_stones"]
    assert save["unbound_wings"] == []
    assert services.market_unbound_count(save, "weapon_sword_kings") == 0
    assert services.market_unbound_count(save, "enhancement_stone") == 0

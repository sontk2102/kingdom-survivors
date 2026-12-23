"""Test mở rộng: kim cương/nạp giả lập, skin/hiệu ứng, trang bị 3 loại
vũ khí, bản đồ/độ khó, săn boss + loot, tương thích client cũ."""
from conftest import VALID_RUN, auth, register

from app import services


def _user_with_gold(client, email, username, gold=0):
    data = register(client, email, username)
    headers = auth(data["access_token"])
    if gold:
        # User đầu tiên là admin, tự cấp vàng qua API admin.
        client.patch(f"/api/admin/users/{data['user']['id']}", headers=headers,
                     json={"bank_gold": gold})
    return data, headers


def test_wallet_topup_simulated_and_idempotent(client):
    data, headers = _user_with_gold(client, "wallet@test.local", "wallet_user")

    wallet = client.get("/api/wallet", headers=headers)
    assert wallet.status_code == 200
    payload = wallet.json()
    assert payload["gems"] == 0
    assert payload["simulated"] is True
    assert "không thu tiền thật" in payload["note"]
    packages = {p["id"]: p for p in payload["packages"]}
    assert packages["gems_10k"]["price_vnd"] == 10000
    assert packages["gems_200k"]["gems"] + packages["gems_200k"]["bonus_gems"] == 2100

    body = {"package_id": "gems_50k", "idempotency_key": "topup-1"}
    first = client.post("/api/wallet/topup", headers=headers, json=body)
    assert first.status_code == 200, first.text
    assert first.json()["duplicate"] is False
    assert first.json()["wallet"]["gems"] == 400  # 350 + 50 thưởng
    assert first.json()["transaction"]["simulated"] is True

    # Gửi trùng idempotency_key: không cộng lần hai.
    again = client.post("/api/wallet/topup", headers=headers, json=body)
    assert again.status_code == 200
    assert again.json()["duplicate"] is True
    assert again.json()["wallet"]["gems"] == 400
    assert len(again.json()["wallet"]["transactions"]) == 1

    bad = client.post("/api/wallet/topup", headers=headers,
                      json={"package_id": "nope", "idempotency_key": "x"})
    assert bad.status_code == 400
    assert client.get("/api/wallet").status_code == 401


def test_gem_purchase_skin_and_effect(client):
    data, headers = _user_with_gold(client, "gems@test.local", "gems_user")
    client.post("/api/wallet/topup", headers=headers,
                json={"package_id": "gems_20k", "idempotency_key": "t1"})  # 140 gems

    shop = client.get("/api/shop", headers=headers).json()
    assert shop["gems"] == 140
    catalog = {i["id"]: i for i in shop["catalog"]}
    assert catalog["skin_ember"]["currency"] == "gems"
    assert catalog["skin_royal"]["currency"] == "gold"  # giá cũ giữ nguyên
    assert len([i for i in shop["catalog"] if i["kind"] == "skin"]) == 8
    assert len([i for i in shop["catalog"] if i["kind"] == "effect"]) == 6

    skin = client.post("/api/shop/purchase", headers=headers,
                       json={"item_id": "skin_ember"})
    assert skin.status_code == 200, skin.text
    assert skin.json()["shop"]["gems"] == 80
    assert skin.json()["shop"]["selected_skin"] == "skin_ember"

    effect = client.post("/api/shop/purchase", headers=headers,
                         json={"item_id": "effect_fire"})
    assert effect.status_code == 200
    assert effect.json()["shop"]["gems"] == 30
    assert effect.json()["shop"]["selected_effect"] == "effect_fire"

    # Chọn lại hiệu ứng đã sở hữu = tắt, không trừ kim cương.
    toggle = client.post("/api/shop/purchase", headers=headers,
                         json={"item_id": "effect_fire"})
    assert toggle.json()["shop"]["selected_effect"] is None
    assert toggle.json()["shop"]["gems"] == 30

    # Không đủ kim cương -> 400, số dư giữ nguyên.
    poor = client.post("/api/shop/purchase", headers=headers,
                       json={"item_id": "skin_dragon"})
    assert poor.status_code == 400
    assert client.get("/api/wallet", headers=headers).json()["gems"] == 30


def test_equipment_purchase_equip_each_weapon_type(client):
    data, headers = _user_with_gold(client, "gear@test.local", "gear_user", gold=10000)
    # Nạp kim cương để đổi lớp khi thử từng loại vũ khí (đổi lớp tốn 50◆).
    client.post("/api/wallet/topup", headers=headers,
                json={"package_id": "gems_100k", "idempotency_key": "gear-topup"})

    for item_id, weapon_type, class_id in (
        ("weapon_sword_iron", "sword", "fighter"),
        ("weapon_bow_wood", "bow", "archer"),
        ("weapon_staff_oak", "staff", "mage"),
    ):
        chosen = client.post("/api/character/class", headers=headers,
                             json={"character_class": class_id})
        assert chosen.status_code == 200, chosen.text
        bought = client.post("/api/shop/purchase", headers=headers,
                             json={"item_id": item_id})
        assert bought.status_code == 200, bought.text
        assert bought.json()["shop"]["inventory"][item_id] == 1
        equipped = client.post("/api/inventory/equip", headers=headers,
                               json={"item_id": item_id})
        assert equipped.status_code == 200, equipped.text
        assert equipped.json()["inventory"]["weapon_type"] == weapon_type
        assert equipped.json()["inventory"]["equipment"]["weapon"] == item_id

    # Catalog: mỗi loại vũ khí có nhiều món theo độ hiếm, weapon_type hợp lệ.
    weapons = [i for i in services.SHOP_CATALOG
               if i["kind"] == "equipment" and i.get("slot") == "weapon"]
    for weapon_type in services.WEAPON_TYPES:
        items = [w for w in weapons if w["weapon_type"] == weapon_type]
        assert len(items) >= 3
        assert {w["rarity"] for w in items} >= {"common", "rare", "epic", "legendary"}

    # Giáp + bùa + bình máu; consume trừ túi đồ.
    client.post("/api/shop/purchase", headers=headers, json={"item_id": "armor_leather"})
    client.post("/api/shop/purchase", headers=headers, json={"item_id": "potion_hp"})
    inv = client.get("/api/inventory", headers=headers).json()
    assert inv["equipment"]["armor"] == "armor_leather"  # tự mặc lần đầu
    assert inv["equipment_stats"]["max_hp"] >= 25
    consumed = client.post("/api/inventory/consume", headers=headers,
                           json={"item_id": "potion_hp"})
    assert consumed.status_code == 200
    assert consumed.json()["heal_pct"] == 40
    assert "potion_hp" not in consumed.json()["inventory"]["inventory"]
    assert client.post("/api/inventory/consume", headers=headers,
                       json={"item_id": "potion_hp"}).status_code == 400

    # Trang bị món chưa sở hữu / tháo đồ.
    assert client.post("/api/inventory/equip", headers=headers,
                       json={"item_id": "weapon_sword_kings"}).status_code == 400
    unequipped = client.post("/api/inventory/unequip", headers=headers,
                             json={"slot": "weapon"})
    assert unequipped.json()["inventory"]["equipment"]["weapon"] is None
    # Đang là Pháp sư nên vũ khí mặc định theo lớp là gậy phép.
    assert unequipped.json()["inventory"]["weapon_type"] == "staff"


def test_maps_catalog_and_locked_map_rejected(client):
    # Khách xem được catalog, chỉ map đầu mở.
    guest = client.get("/api/maps")
    assert guest.status_code == 200
    maps = guest.json()["maps"]
    assert len(maps) == 5
    assert maps[0]["id"] == "royal_meadow" and maps[0]["unlocked"] is True
    assert all(m["unlocked"] is False for m in maps[1:])
    assert all(len(m["zones"]) == 3 for m in maps)
    difficulties = guest.json()["difficulties"]
    assert [d["id"] for d in difficulties] == ["easy", "normal", "hard", "nightmare", "hell"]
    assert difficulties[-1]["reward_multiplier"] > difficulties[0]["reward_multiplier"]

    data, headers = _user_with_gold(client, "maps@test.local", "maps_user")
    locked_run = dict(VALID_RUN, idempotency_key="locked-1", map_id="hell_volcano")
    rejected = client.post("/api/runs", headers=headers, json=locked_run)
    assert rejected.status_code == 403

    unknown = client.post("/api/runs", headers=headers,
                          json=dict(VALID_RUN, idempotency_key="bad-map", map_id="nope"))
    assert unknown.status_code == 400


HUNT_RUN = {
    "idempotency_key": "hunt-1",
    "score": 9000, "wave": 3, "kills": 120, "duration_seconds": 420,
    "gold_earned": 600, "towers_built": 0, "boss_kills": 3, "won": True,
    "mode": "hunt", "map_id": "royal_meadow", "difficulty": "normal",
    "zones_cleared": 3,
}


def test_hunt_run_loot_granted_and_idempotent(client):
    data, headers = _user_with_gold(client, "hunter@test.local", "hunter_user")

    result = client.post("/api/runs", headers=headers, json=HUNT_RUN)
    assert result.status_code == 200, result.text
    payload = result.json()
    assert payload["duplicate"] is False
    assert payload["mode"] == "hunt"
    loot = payload["rewards"]["loot"]
    assert loot, "săn boss thắng phải rơi đồ"
    # Thắng săn boss chắc chắn có ít nhất 1 trang bị + kim cương.
    assert any(e["kind"] == "item" and e["item_kind"] == "equipment" for e in loot)
    assert payload["rewards"]["gems"] > 0
    profile = payload["profile"]
    assert profile["gems"] == payload["rewards"]["gems"]
    inventory_after = dict(profile["save_data"]["inventory"])
    assert inventory_after
    progress = profile["save_data"]["map_progress"]["royal_meadow"]
    assert progress["cleared"] is True and progress["hunt_best_zone"] == 3
    assert progress["boss_kills"] == 3
    gold_after = profile["bank_gold"]

    # Gửi trùng: không nhân đôi loot/vàng/kim cương.
    again = client.post("/api/runs", headers=headers, json=HUNT_RUN)
    assert again.status_code == 200
    assert again.json()["duplicate"] is True
    assert again.json()["rewards"]["loot"] == []
    assert again.json()["profile"]["bank_gold"] == gold_after
    assert again.json()["profile"]["save_data"]["inventory"] == inventory_after

    # Săn boss gian lận: boss nhiều hơn khu vực -> 400.
    cheat = dict(HUNT_RUN, idempotency_key="hunt-cheat", boss_kills=3, zones_cleared=1)
    assert client.post("/api/runs", headers=headers, json=cheat).status_code == 400


def test_loot_can_drop_all_weapon_types():
    """Loot săn boss trên nhiều seed phải rơi được kiếm/cung/gậy."""
    seen = set()
    game_map = services.MAP_BY_ID["hell_volcano"]
    for i in range(300):
        loot = services.roll_loot(f"seed-{i}", "hunt", game_map, "hell", 3, 3, True)
        for entry in loot:
            if entry.get("weapon_type"):
                seen.add(entry["weapon_type"])
    assert seen == {"sword", "bow", "staff"}


def test_difficulty_reward_scaling(client):
    data, headers = _user_with_gold(client, "diff@test.local", "diff_user")
    easy = client.post("/api/runs", headers=headers, json=dict(
        VALID_RUN, idempotency_key="diff-easy", difficulty="easy"))
    hell = client.post("/api/runs", headers=headers, json=dict(
        VALID_RUN, idempotency_key="diff-hell", difficulty="hell"))
    assert easy.status_code == hell.status_code == 200
    assert hell.json()["rewards"]["bank_gold"] > easy.json()["rewards"]["bank_gold"] * 2
    assert hell.json()["rewards"]["xp"] > easy.json()["rewards"]["xp"] * 2


def test_old_style_run_submit_still_works(client):
    """Client cũ không gửi mode/map/difficulty vẫn lưu được như trước."""
    data, headers = _user_with_gold(client, "legacy@test.local", "legacy_user")
    result = client.post("/api/runs", headers=headers, json=VALID_RUN)
    assert result.status_code == 200, result.text
    assert result.json()["mode"] == "defense"
    assert result.json()["map_id"] == "royal_meadow"
    assert result.json()["rewards"]["bank_gold"] >= 245  # thưởng cũ + loot vàng nếu có


def test_legacy_save_data_normalized(client):
    """Profile cũ (save_data thiếu khóa mới) vẫn đọc/mua được."""
    from app.database import SessionLocal
    from app.models import User
    from sqlalchemy import select

    data, headers = _user_with_gold(client, "old@test.local", "old_user", gold=500)
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == "old@test.local"))
        user.profile.save_data = {  # đúng dạng dữ liệu trước bản mở rộng
            "upgrades": {"vitality": 2},
            "owned_skins": ["skin_default", "skin_royal"],
            "selected_skin": "skin_royal",
            "achievements": ["first_run"],
            "daily": {"date": None, "last_claim_date": None, "streak": 0, "quests": {}},
        }
        db.commit()
    finally:
        db.close()

    me = client.get("/api/auth/me", headers=headers).json()
    save = me["profile"]["save_data"]
    assert me["profile"]["gems"] == 0
    assert save["selected_skin"] == "skin_royal"
    assert save["upgrades"]["vitality"] == 2
    assert save["inventory"] == {} and save["weapon_type"] == "bow"

    bought = client.post("/api/shop/purchase", headers=headers,
                         json={"item_id": "potion_hp"})
    assert bought.status_code == 200, bought.text
    assert bought.json()["shop"]["inventory"] == {"potion_hp": 1}

"""Test RPG: lớp nhân vật, điểm chỉ số, skill 12 mốc, đập đồ, đá, cấp 60."""
import random

from conftest import auth, register

from app import services
from test_expansion import HUNT_RUN, _user_with_gold


def _choose(client, headers, class_id):
    res = client.post("/api/character/class", headers=headers,
                      json={"character_class": class_id})
    assert res.status_code == 200, res.text
    return res.json()


def _set_level(client, headers, user_id, level):
    res = client.patch(f"/api/admin/users/{user_id}", headers=headers,
                       json={"level": level})
    assert res.status_code == 200, res.text
    return res.json()


def test_class_choose_free_change_costs_gems_and_unequips_weapon(client):
    data, headers = _user_with_gold(client, "cls@test.local", "cls_user", gold=5000)
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["profile"]["character"]["class"] is None
    assert len(me["profile"]["character"]["classes"]) == 3

    chosen = _choose(client, headers, "fighter")
    assert chosen["cost_gems"] == 0
    assert chosen["character"]["class"] == "fighter"
    assert chosen["character"]["final_stats"]["hp"] > 200
    assert chosen["character"]["final_stats"]["range"] < 150

    client.post("/api/shop/purchase", headers=headers,
                json={"item_id": "weapon_sword_iron"})
    inv = client.get("/api/inventory", headers=headers).json()
    assert inv["equipment"]["weapon"] == "weapon_sword_iron"  # tự mặc hợp lớp

    # Đổi lớp khi chưa có kim cương -> 400.
    denied = client.post("/api/character/class", headers=headers,
                         json={"character_class": "mage"})
    assert denied.status_code == 400

    client.post("/api/wallet/topup", headers=headers,
                json={"package_id": "gems_20k", "idempotency_key": "cls-topup"})
    changed = _choose(client, headers, "mage")
    assert changed["cost_gems"] == 50
    assert changed["profile"]["gems"] == 90  # 140 - 50
    inv = client.get("/api/inventory", headers=headers).json()
    assert inv["equipment"]["weapon"] is None  # kiếm không hợp Pháp sư -> tháo
    assert inv["weapon_type"] == "staff"

    # Chọn lại cùng lớp không tốn kim cương.
    again = _choose(client, headers, "mage")
    assert again["cost_gems"] == 0
    assert client.post("/api/character/class", headers=headers,
                       json={"character_class": "paladin"}).status_code == 400


def test_weapon_equip_restricted_by_class(client):
    data, headers = _user_with_gold(client, "wpn@test.local", "wpn_user", gold=5000)
    # Chưa chọn lớp: mua được nhưng không trang bị vũ khí được.
    client.post("/api/shop/purchase", headers=headers,
                json={"item_id": "weapon_bow_wood"})
    assert client.post("/api/inventory/equip", headers=headers,
                       json={"item_id": "weapon_bow_wood"}).status_code == 400

    _choose(client, headers, "fighter")
    denied = client.post("/api/inventory/equip", headers=headers,
                         json={"item_id": "weapon_bow_wood"})
    assert denied.status_code == 400
    assert "Đấu sĩ" in denied.json()["detail"]

    # Mua vũ khí khác lớp vẫn được (để dành/đổi lớp sau) nhưng không tự mặc.
    bought = client.post("/api/shop/purchase", headers=headers,
                         json={"item_id": "weapon_staff_oak"})
    assert bought.status_code == 200
    assert bought.json()["shop"]["equipment"]["weapon"] is None

    client.post("/api/shop/purchase", headers=headers,
                json={"item_id": "weapon_sword_iron"})
    ok = client.post("/api/inventory/equip", headers=headers,
                     json={"item_id": "weapon_sword_iron"})
    assert ok.status_code == 200
    assert ok.json()["inventory"]["weapon_type"] == "sword"


def test_stat_points_retroactive_allocate_and_reset(client):
    data, headers = _user_with_gold(client, "stat@test.local", "stat_user", gold=5000)
    _choose(client, headers, "archer")
    # Cấp 11 -> (11-1)*5 = 50 điểm, cấp bù cho người chơi cũ.
    _set_level(client, headers, data["user"]["id"], 11)
    char = client.get("/api/character", headers=headers).json()["character"]
    assert char["stat_points_total"] == 50
    assert char["stat_points_available"] == 50
    range_before = char["final_stats"]["range"]

    allocated = client.post("/api/character/allocate", headers=headers,
                            json={"stat": "range", "points": 10})
    assert allocated.status_code == 200, allocated.text
    char = allocated.json()["character"]
    assert char["allocation"]["range"] == 10
    assert char["stat_points_available"] == 40
    assert char["final_stats"]["range"] == range_before + 54  # +5/điểm, +8% bị động Mắt Ưng

    # Cộng quá điểm / chỉ số sai -> 400.
    assert client.post("/api/character/allocate", headers=headers,
                       json={"stat": "damage", "points": 41}).status_code == 400
    assert client.post("/api/character/allocate", headers=headers,
                       json={"stat": "luck", "points": 1}).status_code == 400

    gold_before = allocated.json()["profile"]["bank_gold"]
    reset = client.post("/api/character/reset-stats", headers=headers)
    assert reset.status_code == 200, reset.text
    assert reset.json()["character"]["stat_points_available"] == 50
    assert reset.json()["profile"]["bank_gold"] == gold_before - 500
    assert client.post("/api/character/reset-stats", headers=headers).status_code == 400


def test_final_stats_include_equipment_and_enhancement(client):
    data, headers = _user_with_gold(client, "fin@test.local", "fin_user", gold=10000)
    _choose(client, headers, "mage")
    base = client.get("/api/character", headers=headers).json()["character"]
    client.post("/api/shop/purchase", headers=headers,
                json={"item_id": "weapon_staff_oak"})
    client.post("/api/shop/purchase", headers=headers,
                json={"item_id": "armor_leather"})
    char = client.get("/api/character", headers=headers).json()["character"]
    assert char["final_stats"]["magic"] > base["final_stats"]["magic"]
    assert char["final_stats"]["armor"] == base["final_stats"]["armor"] + 5
    assert char["final_stats"]["hp"] > base["final_stats"]["hp"]

    # Đập +1 (monkeypatch RNG trong services qua seed cố định ở test riêng),
    # ở đây kiểm tra công thức chỉ số +8%/cấp trực tiếp.
    save = {"enhancements": {"weapon_staff_oak": 5}}
    item = services.CATALOG_BY_ID["weapon_staff_oak"]
    stats = services.enhanced_item_stats(save, item)
    assert stats["magic"] == round(5 * 1.4, 2)
    assert services.item_display_name(save, item).endswith("+5")


def test_skills_twelve_milestones_and_loadout(client):
    for class_id, skills in services.CLASS_SKILLS.items():
        assert len(skills) == 12, class_id
        assert [sk["unlock_level"] for sk in skills] == list(range(5, 61, 5))
        assert skills[-1]["type"] == "ultimate"
        assert any(sk["type"] == "passive" for sk in skills)
        assert sum(1 for sk in skills if sk["type"] in ("active", "ultimate")) >= 5

    data, headers = _user_with_gold(client, "skill@test.local", "skill_user")
    _choose(client, headers, "fighter")
    _set_level(client, headers, data["user"]["id"], 26)
    char = client.get("/api/character", headers=headers).json()["character"]
    unlocked = [sk for sk in char["skills"] if sk["unlocked"]]
    assert [sk["unlock_level"] for sk in unlocked] == [5, 10, 15, 20, 25]
    # Mặc định gắn các skill chủ động đầu tiên đã mở.
    assert char["skill_loadout"] == ["fighter_spin", "fighter_dash", "fighter_quake"]

    # Gắn loadout tùy chọn hợp lệ.
    ok = client.post("/api/character/skill-loadout", headers=headers,
                     json={"skill_ids": ["fighter_quake", "fighter_spin"]})
    assert ok.status_code == 200, ok.text
    assert ok.json()["character"]["skill_loadout"] == ["fighter_quake", "fighter_spin"]

    # Skill chưa mở / bị động / skill lớp khác -> 400.
    for bad in (["fighter_skyblade"], ["fighter_iron"], ["mage_meteor"]):
        assert client.post("/api/character/skill-loadout", headers=headers,
                           json={"skill_ids": bad}).status_code == 400
    # Quá 4 ô -> 422.
    assert client.post("/api/character/skill-loadout", headers=headers,
                       json={"skill_ids": ["fighter_spin"] * 5}).status_code == 422

    # Cấp 60 mở chiêu cuối.
    _set_level(client, headers, data["user"]["id"], 60)
    char = client.get("/api/character", headers=headers).json()["character"]
    assert all(sk["unlocked"] for sk in char["skills"])
    ok = client.post("/api/character/skill-loadout", headers=headers,
                     json={"skill_ids": ["fighter_godform", "fighter_spin",
                                         "fighter_dash", "fighter_quake"]})
    assert ok.status_code == 200


def test_level_cap_60_and_xp_curve(client):
    assert services.MAX_LEVEL == 60
    assert services.level_for_xp(0) == 1
    assert services.level_for_xp(services.xp_for_level(60)) == 60
    assert services.level_for_xp(10**9) == 60
    assert services.stat_points_total(60) == 295
    # Đường cong tăng dần, cấp sau cần nhiều XP hơn cấp trước.
    gaps = [services.xp_for_level(l + 1) - services.xp_for_level(l)
            for l in range(1, 60)]
    assert gaps == sorted(gaps) and gaps[0] < gaps[-1]

    data, headers = _user_with_gold(client, "cap@test.local", "cap_user")
    _choose(client, headers, "archer")
    _set_level(client, headers, data["user"]["id"], 60)
    char = client.get("/api/character", headers=headers).json()["character"]
    assert char["level"] == 60 and char["is_max_level"] is True
    assert char["xp_next_level"] is None
    assert char["stat_points_total"] == 295

    # Chơi thêm ván ở cấp 60: cấp không vượt 60, không thêm điểm.
    result = client.post("/api/runs", headers=headers,
                         json=dict(HUNT_RUN, idempotency_key="cap-hunt"))
    assert result.status_code == 200, result.text
    rewards = result.json()["rewards"]
    assert rewards["level"] == 60 and rewards["levels_gained"] == 0
    assert rewards["stat_points_gained"] == 0


def test_enhance_chance_formula_and_rolls():
    # Mỗi đá 1-10%: khoảng dự kiến.
    rng_range = services.enhance_chance_range(0, 5)
    assert rng_range["min_chance"] == 5 and rng_range["max_chance"] == 50
    assert rng_range["penalty"] == 0
    hard = services.enhance_chance_range(10, 10)
    assert hard["penalty"] == 24
    assert hard["max_chance"] == 76
    assert services.enhance_chance_range(14, 10)["max_chance"] == 60

    class FakeRng:
        def __init__(self, rolls, success_roll):
            self.rolls = list(rolls)
            self.success_roll = success_roll
        def randint(self, a, b):
            if (a, b) == (1, 10):
                return self.rolls.pop(0)
            return self.success_roll

    # 3 đá quay 10+10+10 = 30% ở +0, quay thành công 30 -> lên +1.
    win = services.roll_enhancement(0, 3, rng=FakeRng([10, 10, 10], 30))
    assert win["success"] is True and win["new_level"] == 1 and win["chance"] == 30
    # Thất bại dưới +5 giữ nguyên cấp.
    fail = services.roll_enhancement(3, 1, rng=FakeRng([1], 50))
    assert fail["success"] is False and fail["new_level"] == 3
    # Thất bại từ +5 tụt 1 cấp; tỉ lệ bị trừ 4% ở +5.
    drop = services.roll_enhancement(5, 2, rng=FakeRng([5, 5], 50))
    assert drop["chance"] == 6 and drop["new_level"] == 4
    # Tỉ lệ kẹp tối đa 95% kể cả 10 đá quay 10.
    capped = services.roll_enhancement(0, 10, rng=FakeRng([10] * 10, 96))
    assert capped["chance"] == 95 and capped["success"] is False


def test_enhance_endpoint_consumes_stones(client, monkeypatch):
    data, headers = _user_with_gold(client, "enh@test.local", "enh_user", gold=5000)
    _choose(client, headers, "fighter")
    client.post("/api/shop/purchase", headers=headers,
                json={"item_id": "weapon_sword_iron"})

    # Chưa có đá -> 400, gợi ý săn boss.
    denied = client.post("/api/inventory/enhance", headers=headers,
                         json={"item_id": "weapon_sword_iron", "stones": 3})
    assert denied.status_code == 400
    assert "Săn Boss" in denied.json()["detail"]

    # Mua gói đá bằng kim cương.
    client.post("/api/wallet/topup", headers=headers,
                json={"package_id": "gems_20k", "idempotency_key": "enh-topup"})
    bought = client.post("/api/shop/purchase", headers=headers,
                         json={"item_id": "enhancement_stone_pack"})
    assert bought.status_code == 200, bought.text
    assert bought.json()["shop"]["enhancement_stones"] == 5

    # Ép RNG thành công: random.randint trong services trả 10 cho đá, 1 cho quay.
    calls = []
    def fake_randint(a, b):
        calls.append((a, b))
        return 10 if (a, b) == (1, 10) else 1
    monkeypatch.setattr(services.random, "randint", fake_randint)
    enhanced = client.post("/api/inventory/enhance", headers=headers,
                           json={"item_id": "weapon_sword_iron", "stones": 3})
    assert enhanced.status_code == 200, enhanced.text
    payload = enhanced.json()["enhancement"]
    assert payload["success"] is True and payload["new_level"] == 1
    assert payload["rolls"] == [10, 10, 10]
    assert payload["stones_remaining"] == 2
    assert payload["display_name"].endswith("+1")
    inv = enhanced.json()["inventory"]
    item = next(i for i in inv["items"] if i["id"] == "weapon_sword_iron")
    assert item["enhancement_level"] == 1
    assert item["stats"]["damage_pct"] == round(8 * 1.08, 2)

    # Đập món chưa sở hữu / số đá sai -> lỗi.
    assert client.post("/api/inventory/enhance", headers=headers,
                       json={"item_id": "armor_leather", "stones": 1}).status_code == 400
    assert client.post("/api/inventory/enhance", headers=headers,
                       json={"item_id": "weapon_sword_iron", "stones": 11}).status_code == 422


def test_stones_from_hunt_loot_and_idempotent(client):
    data, headers = _user_with_gold(client, "stone@test.local", "stone_user")
    result = client.post("/api/runs", headers=headers, json=HUNT_RUN)
    assert result.status_code == 200, result.text
    rewards = result.json()["rewards"]
    assert rewards["stones"] > 0
    assert any(e["kind"] == "stones" for e in rewards["loot"])
    profile = result.json()["profile"]
    assert profile["enhancement_stones"] == rewards["stones"]
    assert profile["save_data"]["enhancement_stones"] == rewards["stones"]

    again = client.post("/api/runs", headers=headers, json=HUNT_RUN)
    assert again.json()["duplicate"] is True
    assert again.json()["rewards"]["stones"] == 0
    assert again.json()["profile"]["enhancement_stones"] == rewards["stones"]

    # Thủ thành rơi ít đá hơn săn boss phá đảo.
    defense = services.roll_loot("s1", "defense", services.MAP_BY_ID["royal_meadow"],
                                 "normal", 2, 0, True)
    hunt = services.roll_loot("s1", "hunt", services.MAP_BY_ID["royal_meadow"],
                              "normal", 3, 3, True)
    stone_amount = lambda loot: sum(e["amount"] for e in loot if e["kind"] == "stones")
    assert stone_amount(hunt) > stone_amount(defense) >= 1


def test_rarity_colors_in_catalog(client):
    data, headers = _user_with_gold(client, "rare@test.local", "rare_user")
    shop = client.get("/api/shop", headers=headers).json()
    assert shop["rarities"]["common"] == {"label": "Xanh lá", "color": "#4ade80"}
    assert shop["rarities"]["rare"]["label"] == "Xanh lam"
    assert shop["rarities"]["epic"]["label"] == "Tím"
    assert shop["rarities"]["legendary"]["label"] == "Vàng"
    catalog = {i["id"]: i for i in shop["catalog"]}
    assert catalog["weapon_sword_iron"]["rarity_label"] == "Xanh lá"
    assert catalog["weapon_sword_knight"]["rarity_label"] == "Xanh lam"
    assert catalog["weapon_sword_dragon"]["rarity_label"] == "Tím"
    assert catalog["weapon_sword_kings"]["rarity_label"] == "Vàng"
    assert catalog["weapon_sword_kings"]["rarity_color"] == "#fbbf24"


def test_legacy_profile_gets_character_defaults(client):
    from app.database import SessionLocal
    from app.models import User
    from sqlalchemy import select

    data, headers = _user_with_gold(client, "old2@test.local", "old2_user", gold=500)
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == "old2@test.local"))
        user.profile.level = 7
        user.profile.save_data = {"upgrades": {}, "owned_skins": ["skin_default"],
                                  "selected_skin": "skin_default", "achievements": [],
                                  "daily": {"quests": {}}}
        db.commit()
    finally:
        db.close()
    me = client.get("/api/auth/me", headers=headers).json()
    char = me["profile"]["character"]
    assert char["class"] is None
    assert char["stat_points_total"] == 30  # cấp 7 -> 6*5 điểm cấp bù
    assert me["profile"]["enhancement_stones"] == 0
    # Chọn lớp lần đầu miễn phí kể cả tài khoản cũ.
    chosen = _choose(client, headers, "archer")
    assert chosen["cost_gems"] == 0
    assert chosen["character"]["final_stats"]["range"] > 300

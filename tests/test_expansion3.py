"""Tests gói 1 (pet/cưỡi/cánh), gói 2 (PvP/bang hội), gói 3 (boss thế
giới/sự kiện/điểm danh/tháp vô tận)."""
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app import services
from app.database import SessionLocal
from app.models import User
from tests.conftest import auth, register


def grant(email, gold=0, gems=0, stones=0, eggs=0, level=None, save_patch=None):
    """Cấp tài nguyên trực tiếp trong DB để test nhanh."""
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == email))
        profile = user.profile
        save = services.ensure_save_data(profile)
        profile.bank_gold += gold
        save["gems"] += gems
        save["enhancement_stones"] += stones
        save["pet_eggs"] += eggs
        if level is not None:
            profile.level = level
            profile.xp = services.xp_for_level(level)
        if save_patch:
            save.update(save_patch)
        profile.save_data = save
        db.commit()
    finally:
        db.close()


def make_player(client, email="player@test.local", username="player1", **kw):
    data = register(client, email, username)
    token = data["access_token"]
    client.post("/api/character/class", headers=auth(token),
                json={"character_class": kw.pop("cls", "fighter")})
    if kw:
        grant(email, **kw)
    return data, token


# ------------------------------------------------------------------ gói 1
def test_pet_catalog_rarities_and_evolution():
    assert len(services.PETS) >= 6
    assert {p["rarity"] for p in services.PETS} == set(services.RARITIES)
    assert services.pet_evolution_stage(1) == 0
    assert services.pet_evolution_stage(10) == 1
    assert services.pet_evolution_stage(20) == 2
    assert services.pet_evolution_stage(30) == 3
    low = services.pet_effective_stats("pet_dragon", 1)["damage_pct"]
    high = services.pet_effective_stats("pet_dragon", 30)["damage_pct"]
    assert high > low * 3


def test_hatch_egg_and_duplicate_shards(client):
    _data, token = make_player(client, eggs=3)
    res = client.post("/api/companions/egg/hatch", headers=auth(token),
                      json={"count": 3})
    assert res.status_code == 200, res.text
    body = res.json()
    assert len(body["hatched"]) == 3
    companions = body["companions"]
    assert companions["pet_eggs"] == 0
    owned = [p for p in companions["pets"] if p["owned"]]
    assert owned and companions["selected_pet"] is not None
    # Hết trứng thì báo lỗi rõ ràng.
    res = client.post("/api/companions/egg/hatch", headers=auth(token),
                      json={"count": 1})
    assert res.status_code == 400
    # Ấp trùng (seed rng cố định ở tầng service) -> mảnh + XP.
    save = services.default_save_data()
    save["pet_eggs"] = 2
    first = services.hatch_pet_egg(save, rng=random.Random(7))
    second = services.hatch_pet_egg(save, rng=random.Random(7))
    assert first["pet"]["id"] == second["pet"]["id"]
    assert second["duplicate"] is True
    assert second["shards_gained"] > 0


def test_buy_egg_mount_wing_and_stats(client):
    _data, token = make_player(client, gold=100_000, gems=1_000)
    before = client.get("/api/character", headers=auth(token)).json()
    speed_before = before["character"]["final_stats"]["speed"]
    # Mua trứng bằng kim cương qua shop.
    res = client.post("/api/shop/purchase", headers=auth(token),
                      json={"item_id": "pet_egg"})
    assert res.status_code == 200, res.text
    assert res.json()["shop"]["companions"]["pet_eggs"] == 1
    # Mua thú cưỡi + cánh: tự chọn, chỉ số cộng thật.
    for item_id in ("mount_dragon", "wing_dragon"):
        res = client.post("/api/shop/purchase", headers=auth(token),
                          json={"item_id": item_id})
        assert res.status_code == 200, res.text
    after = client.get("/api/character", headers=auth(token)).json()
    stats = after["character"]["final_stats"]
    assert stats["speed"] > speed_before
    companions = after["character"]["companions"]
    assert companions["selected_mount"] == "mount_dragon"
    assert companions["selected_wing"] == "wing_dragon"
    assert companions["companion_stats"]["damage_pct"] >= 36  # 14 cưỡi + 22 cánh
    # Tháo cánh / xuống ngựa.
    res = client.post("/api/companions/wing/select", headers=auth(token),
                      json={"item_id": None})
    assert res.json()["companions"]["selected_wing"] is None
    res = client.post("/api/companions/mount/select", headers=auth(token),
                      json={"item_id": "mount_horse"})
    assert res.status_code == 400  # chưa sở hữu


def test_wing_enhancement_uses_stones(client):
    _data, token = make_player(client, gold=100_000, stones=50)
    client.post("/api/shop/purchase", headers=auth(token),
                json={"item_id": "wing_feather"})
    res = client.post("/api/inventory/enhance", headers=auth(token),
                      json={"item_id": "wing_feather", "stones": 10})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["enhancement"]["stones_used"] == 10
    assert body["enhancement"]["stones_remaining"] == 40
    assert body["companions"]["enhancement_stones"] == 40
    # Đập cánh chưa sở hữu bị chặn.
    res = client.post("/api/inventory/enhance", headers=auth(token),
                      json={"item_id": "wing_dragon", "stones": 1})
    assert res.status_code == 400


def test_pet_xp_from_run_and_level_up(client):
    _data, token = make_player(client, eggs=1)
    client.post("/api/companions/egg/hatch", headers=auth(token), json={"count": 1})
    res = client.post("/api/runs", headers=auth(token), json={
        "idempotency_key": "pet-xp-run", "score": 3000, "wave": 8,
        "kills": 200, "duration_seconds": 400, "gold_earned": 500,
        "towers_built": 2, "boss_kills": 1, "won": False,
        "mode": "defense", "map_id": "royal_meadow", "difficulty": "normal",
        "zones_cleared": 0,
    })
    assert res.status_code == 200, res.text
    pet = res.json()["rewards"]["pet"]
    assert pet is not None and pet["xp_gained"] > 0
    companions = client.get("/api/companions", headers=auth(token)).json()["companions"]
    assert companions["selected_pet"]["xp"] + (
        companions["selected_pet"]["level"] - 1) * 100 >= 0
    # Grant XP lớn ở tầng service: lên cấp + tiến hóa.
    save = services.default_save_data()
    save["pets"] = {"pet_wolf": {"level": 9, "xp": 0, "shards": 0}}
    save["selected_pet"] = "pet_wolf"
    progress = services.grant_pet_xp(save, 100_000)
    assert progress["level"] == services.PET_MAX_LEVEL
    assert progress["evolved"] is True


def test_hunt_loot_can_drop_egg_and_wing_and_event_doubles():
    eggs = wings = 0
    for i in range(60):
        loot = services.roll_loot(f"seed-{i}", "hunt", services.MAPS[4],
                                  "hell", 3, 3, True)
        eggs += sum(e["amount"] for e in loot if e["kind"] == "egg")
        wings += sum(1 for e in loot if e["kind"] == "wing")
    assert eggs > 0 and wings > 0
    # grant loot trứng/cánh vào save.
    save = services.default_save_data()

    class FakeProfile:
        bank_gold = 0

    services.grant_loot(FakeProfile(), save, [
        {"kind": "egg", "amount": 2},
        {"kind": "wing", "item_id": "wing_frost", "amount": 1},
        {"kind": "wing", "item_id": "wing_frost", "amount": 1},
    ])
    assert save["pet_eggs"] == 2
    assert save["owned_wings"] == ["wing_frost"]
    assert save["selected_wing"] == "wing_frost"
    assert save["enhancement_stones"] == 10  # cánh trùng đổi đá


# ------------------------------------------------------------------ gói 2
def test_arena_opponents_and_submit_elo(client):
    _data, token = make_player(client)
    arena = client.get("/api/arena", headers=auth(token)).json()
    assert arena["opponents"], "demo players phải là đối thủ PvP"
    opponent = arena["opponents"][0]
    assert opponent["final_stats"] and opponent["class"]
    rating_before = arena["arena"]["rating"]
    res = client.post("/api/arena/submit", headers=auth(token), json={
        "idempotency_key": "arena-1", "opponent_id": opponent["user_id"],
        "won": True, "duration_seconds": 60, "hp_remaining_pct": 55,
        "damage_dealt": 5000,
    })
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["rating_after"] > rating_before
    assert body["rewards"]["gold"] > 0 and body["rewards"]["gems"] > 0
    # Gửi trùng idempotency không cộng điểm/thưởng lần 2.
    dup = client.post("/api/arena/submit", headers=auth(token), json={
        "idempotency_key": "arena-1", "opponent_id": opponent["user_id"],
        "won": True, "duration_seconds": 60, "hp_remaining_pct": 55,
        "damage_dealt": 5000,
    }).json()
    assert dup["duplicate"] is True
    assert dup["rating_after"] == body["rating_after"]
    # Sát thương ảo bị chặn.
    res = client.post("/api/arena/submit", headers=auth(token), json={
        "idempotency_key": "arena-cheat", "opponent_id": opponent["user_id"],
        "won": True, "duration_seconds": 10, "hp_remaining_pct": 100,
        "damage_dealt": 99_000_000,
    })
    assert res.status_code == 400
    lb = client.get("/api/arena", headers=auth(token)).json()["leaderboard"]
    assert lb and lb[0]["rank"] == 1


def test_arena_daily_limit(client):
    _data, token = make_player(client)
    opponent = client.get("/api/arena", headers=auth(token)).json()["opponents"][0]
    for i in range(services.ARENA_DAILY_LIMIT):
        res = client.post("/api/arena/submit", headers=auth(token), json={
            "idempotency_key": f"arena-limit-{i}",
            "opponent_id": opponent["user_id"], "won": False,
            "duration_seconds": 30, "hp_remaining_pct": 0, "damage_dealt": 100,
        })
        assert res.status_code == 200, res.text
    res = client.post("/api/arena/submit", headers=auth(token), json={
        "idempotency_key": "arena-limit-over",
        "opponent_id": opponent["user_id"], "won": False,
        "duration_seconds": 30, "hp_remaining_pct": 0, "damage_dealt": 100,
    })
    assert res.status_code == 400


def test_guild_lifecycle_chat_contribute_buff(client):
    _leader, leader_token = make_player(
        client, "leader@test.local", "leader1", gold=200_000)
    res = client.post("/api/guilds", headers=auth(leader_token), json={
        "name": "Hội Rồng", "tag": "DRAGON", "description": "Săn boss mỗi tối",
        "is_open": True,
    })
    assert res.status_code == 200, res.text
    guild = res.json()["guild"]
    assert guild["my_role"] == "leader" and guild["member_count"] == 1
    # Thành viên 2 gia nhập thẳng (bang mở).
    _member, member_token = make_player(
        client, "member@test.local", "member1", gold=20_000)
    res = client.post(f"/api/guilds/{guild['id']}/join",
                      headers=auth(member_token), json={})
    assert res.json()["status"] == "joined"
    # Chat bang.
    res = client.post("/api/guilds/chat", headers=auth(member_token),
                      json={"message": "Chào bang!"})
    assert res.status_code == 200, res.text
    messages = client.get("/api/guilds/chat",
                          headers=auth(leader_token)).json()["messages"]
    assert messages and messages[-1]["message"] == "Chào bang!"
    # Cống hiến vàng -> điểm bang + buff áp vào final stats.
    before = client.get("/api/character", headers=auth(member_token)).json()
    dmg_before = before["character"]["final_stats"]["damage"]
    res = client.post("/api/guilds/contribute", headers=auth(leader_token),
                      json={"currency": "gold", "amount": 100_000})
    assert res.status_code == 200, res.text
    assert res.json()["points_gained"] == 1000
    assert res.json()["guild"]["level"] == 2  # buff tăng từ +1% lên +2%
    after = client.get("/api/character", headers=auth(member_token)).json()
    assert after["character"]["guild_buff"]["tag"] == "DRAGON"
    assert after["character"]["final_stats"]["damage"] > dmg_before
    # Bổ nhiệm phó bang rồi đuổi thành viên.
    member_id = res.json()["guild"]["members"][1]["user_id"] \
        if len(res.json()["guild"]["members"]) > 1 else None
    guilds = client.get("/api/guilds", headers=auth(leader_token)).json()
    member_id = [m["user_id"] for m in guilds["my_guild"]["members"]
                 if m["role"] != "leader"][0]
    res = client.post("/api/guilds/role", headers=auth(leader_token),
                      json={"user_id": member_id, "role": "deputy"})
    assert res.status_code == 200, res.text
    res = client.post("/api/guilds/kick", headers=auth(leader_token),
                      json={"user_id": member_id})
    assert res.status_code == 200, res.text
    # Bị đuổi thì mất buff.
    after_kick = client.get("/api/character", headers=auth(member_token)).json()
    assert after_kick["character"]["guild_buff"] is None
    # Giải tán bang.
    res = client.delete("/api/guilds/mine", headers=auth(leader_token))
    assert res.status_code == 200, res.text
    assert client.get("/api/guilds", headers=auth(leader_token)).json()["my_guild"] is None


def test_guild_closed_join_request_approve_and_leave(client):
    _leader, leader_token = make_player(
        client, "leader2@test.local", "leader2", gold=50_000)
    guild = client.post("/api/guilds", headers=auth(leader_token), json={
        "name": "Bang Kín", "tag": "KIN", "description": "", "is_open": False,
    }).json()["guild"]
    _member, member_token = make_player(client, "member2@test.local", "member2")
    res = client.post(f"/api/guilds/{guild['id']}/join",
                      headers=auth(member_token), json={})
    assert res.json()["status"] == "pending"
    guilds = client.get("/api/guilds", headers=auth(leader_token)).json()
    assert len(guilds["join_requests"]) == 1
    member_id = guilds["join_requests"][0]["user_id"]
    res = client.post("/api/guilds/requests/approve",
                      headers=auth(leader_token), json={"user_id": member_id})
    assert res.status_code == 200, res.text
    assert res.json()["guild"]["member_count"] == 2
    res = client.post("/api/guilds/leave", headers=auth(member_token), json={})
    assert res.json()["status"] == "left"


def test_guild_boss_damage_and_claim(client):
    _leader, leader_token = make_player(
        client, "leader3@test.local", "leader3", gold=50_000, level=30)
    client.post("/api/guilds", headers=auth(leader_token), json={
        "name": "Bang Boss", "tag": "BOSS", "description": "", "is_open": True,
    })
    boss = client.get("/api/guilds/boss", headers=auth(leader_token)).json()["boss"]
    assert boss["max_hp"] > 0 and boss["attempts_left"] == 3
    # Hạ boss bằng sát thương lớn nhưng trong trần (thời gian dài).
    damage = boss["max_hp"]
    res = client.post("/api/guilds/boss/damage", headers=auth(leader_token),
                      json={"idempotency_key": "gb-1", "damage": damage,
                            "duration_seconds": 1800, "hp_remaining_pct": 50})
    # Trần sát thương có thể thấp hơn máu boss với nhân vật yếu -> nộp nhiều lượt.
    attempts = 0
    while res.status_code == 400 and attempts < 3:
        attempts += 1
        res = client.post("/api/guilds/boss/damage", headers=auth(leader_token),
                          json={"idempotency_key": f"gb-{attempts}",
                                "damage": 200_000, "duration_seconds": 1800,
                                "hp_remaining_pct": 50})
    assert res.status_code == 200, res.text
    # Thu nhỏ máu boss trong DB để test claim trọn luồng.
    db = SessionLocal()
    try:
        from app.models import GuildBossState
        state = db.scalar(select(GuildBossState))
        state.max_hp = state.damage_total
        state.defeated = True
        db.commit()
    finally:
        db.close()
    boss = client.get("/api/guilds/boss", headers=auth(leader_token)).json()["boss"]
    assert boss["defeated"] is True and boss["can_claim"] is True
    res = client.post("/api/guilds/boss/claim", headers=auth(leader_token), json={})
    assert res.status_code == 200, res.text
    assert res.json()["rewards"]["gold"] > 0
    # Nhận lần 2 bị chặn.
    res = client.post("/api/guilds/boss/claim", headers=auth(leader_token), json={})
    assert res.status_code == 400


# ------------------------------------------------------------------ gói 3
def test_world_boss_schedule_pure():
    # 18:45 VN = 11:45 UTC -> chưa tới đợt 19h, đợt kế 19h cùng ngày.
    now = datetime(2026, 12, 23, 11, 45, tzinfo=timezone.utc)
    schedule = services.world_boss_schedule(now)
    assert schedule["active"] is None
    assert schedule["next"]["slot_key"] == "2026-12-23T19"
    assert schedule["next"]["boss_name"] == "Chúa Tể Hoàng Hôn"
    # 19:10 VN = 12:10 UTC -> đang trong đợt 19h.
    now = datetime(2026, 12, 23, 12, 10, tzinfo=timezone.utc)
    schedule = services.world_boss_schedule(now)
    assert schedule["active"]["slot_key"] == "2026-12-23T19"
    assert schedule["next"]["slot_key"] == "2026-12-23T21"
    # 23:00 VN -> đợt kế 9h hôm sau.
    now = datetime(2026, 12, 23, 16, 0, tzinfo=timezone.utc)
    schedule = services.world_boss_schedule(now)
    assert schedule["active"] is None
    assert schedule["next"]["slot_key"] == "2026-12-24T09"
    assert schedule["previous"]["slot_key"] == "2026-12-23T21"


def test_world_boss_admin_start_damage_claim(client):
    # User đầu tiên là admin.
    _admin, admin_token = make_player(
        client, "boss@test.local", "adminboss", level=40)
    res = client.post("/api/admin/world-boss/start", headers=auth(admin_token),
                      json={"boss_name": "Ma Vương Test", "max_hp": 50_000,
                            "duration_minutes": 30})
    assert res.status_code == 200, res.text
    wb = client.get("/api/world-boss", headers=auth(admin_token)).json()
    assert wb["active"]["boss_name"] == "Ma Vương Test"
    # Nộp sát thương hạ boss.
    res = client.post("/api/world-boss/damage", headers=auth(admin_token),
                      json={"idempotency_key": "wb-1", "damage": 50_000,
                            "duration_seconds": 600, "hp_remaining_pct": 80})
    assert res.status_code == 200, res.text
    assert res.json()["defeated"] is True
    assert res.json()["boss"]["leaderboard"][0]["damage"] == 50_000
    # Trùng khóa không nộp lại.
    dup = client.post("/api/world-boss/damage", headers=auth(admin_token),
                      json={"idempotency_key": "wb-1", "damage": 50_000,
                            "duration_seconds": 600, "hp_remaining_pct": 80})
    assert dup.json()["duplicate"] is True
    # Nhận thưởng hạng 1: có cánh rồng.
    res = client.post("/api/world-boss/claim", headers=auth(admin_token), json={})
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["rank"] == 1
    assert body["rewards"]["gems"] == 150
    assert body["wing"]["wing_id"] == "wing_dragon"
    # Nhận lần 2 bị chặn.
    res = client.post("/api/world-boss/claim", headers=auth(admin_token), json={})
    assert res.status_code == 400


def test_world_boss_non_admin_cannot_start(client):
    _admin, _admin_token = make_player(client, "boss@test.local", "adminboss")
    _player, player_token = make_player(client, "p2@test.local", "player2")
    res = client.post("/api/admin/world-boss/start", headers=auth(player_token),
                      json={"boss_name": "X", "max_hp": 50_000,
                            "duration_minutes": 30})
    assert res.status_code == 403


def test_events_checkin_and_weekly_event(client):
    _data, token = make_player(client)
    events = client.get("/api/events", headers=auth(token)).json()
    assert events["event"]["active"] is True
    assert events["event"]["hunt_stones_multiplier"] == 2
    assert events["checkin"]["can_claim"] is True
    assert len(events["checkin"]["rewards"]) == 7
    res = client.post("/api/events/checkin", headers=auth(token), json={})
    assert res.status_code == 200, res.text
    assert res.json()["reward"]["day"] == 1
    assert res.json()["reward"]["gold"] == 200
    # Điểm danh lần 2 trong ngày bị chặn.
    res = client.post("/api/events/checkin", headers=auth(token), json={})
    assert res.status_code == 400
    # Ngày 7 có trứng (logic thuần).
    save = services.default_save_data()
    save["checkin"] = {"last_date": "2000-01-01", "day": 6}
    reward = services.claim_checkin(save)
    assert reward["day"] == 7 and reward["eggs"] == 1


def test_hunt_run_event_bonus_and_pet_reward(client):
    _data, token = make_player(client, level=10, eggs=1)
    client.post("/api/companions/egg/hatch", headers=auth(token), json={"count": 1})
    res = client.post("/api/runs", headers=auth(token), json={
        "idempotency_key": "hunt-event", "score": 4000, "wave": 3,
        "kills": 120, "duration_seconds": 360, "gold_earned": 600,
        "towers_built": 0, "boss_kills": 3, "won": True,
        "mode": "hunt", "map_id": "royal_meadow", "difficulty": "normal",
        "zones_cleared": 3,
    })
    assert res.status_code == 200, res.text
    rewards = res.json()["rewards"]
    assert rewards["event"]["id"] == "boss_hunt_week"
    assert rewards["stones"] > 0
    assert rewards["pet"] is not None


def test_tower_submit_rewards_record_idempotency(client):
    _data, token = make_player(client)
    res = client.post("/api/tower/submit", headers=auth(token), json={
        "idempotency_key": "tower-1", "floor": 12, "kills": 180,
        "duration_seconds": 600, "score": 5000,
    })
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["is_record"] is True
    assert body["rewards"]["gold"] > 0 and body["rewards"]["stones"] == 6
    assert body["tower"]["best_floor"] == 12
    # Trùng khóa không nhận thưởng lần 2.
    dup = client.post("/api/tower/submit", headers=auth(token), json={
        "idempotency_key": "tower-1", "floor": 12, "kills": 180,
        "duration_seconds": 600, "score": 5000,
    }).json()
    assert dup["duplicate"] is True
    # Tầng ảo so với thời gian bị chặn.
    res = client.post("/api/tower/submit", headers=auth(token), json={
        "idempotency_key": "tower-cheat", "floor": 100, "kills": 500,
        "duration_seconds": 60, "score": 9999,
    })
    assert res.status_code == 400
    tower = client.get("/api/tower", headers=auth(token)).json()
    assert tower["tower"]["best_floor"] == 12
    assert tower["leaderboard"]


def test_full_save_data_has_all_companions():
    save = services.full_save_data("fighter")
    assert set(save["pets"]) == set(services.PET_IDS)
    assert all(p["level"] == 30 for p in save["pets"].values())
    assert save["selected_pet"] == "pet_dragon"
    assert set(save["owned_mounts"]) == set(services.MOUNT_IDS)
    assert set(save["owned_wings"]) == set(services.WING_IDS)
    assert all(v == 15 for v in save["wing_enhancements"].values())
    assert save["pet_eggs"] == 99
    assert save["arena"]["rating"] == 2500
    assert save["tower"]["best_floor"] == 50


def test_old_save_data_backward_compatible(client):
    # Profile kiểu cũ (thiếu khóa gói mới) vẫn đọc được.
    data, token = make_player(client)
    db = SessionLocal()
    try:
        user = db.scalar(select(User).where(User.email == "player@test.local"))
        user.profile.save_data = {"upgrades": {}, "owned_skins": ["skin_default"],
                                  "selected_skin": "skin_default", "gems": 5}
        db.commit()
    finally:
        db.close()
    me = client.get("/api/auth/me", headers=auth(token))
    assert me.status_code == 200, me.text
    companions = client.get("/api/companions", headers=auth(token))
    assert companions.status_code == 200, companions.text
    assert companions.json()["companions"]["pet_eggs"] == 0

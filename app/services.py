"""Logic nghiệp vụ: seed, catalog shop, rewards, achievements, daily/quest,
serialize user/run, validate config, audit."""
import copy
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Announcement, AuditLog, GameConfig, GameRun, PlayerProfile, User
from .security import DISABLED_PASSWORD_HASH

# ------------------------------------------------------------------- config
DEFAULT_CONFIG = {
    "difficulty": "normal",
    "monster_hp": 1.0,
    "monster_damage": 1.0,
    "gold_reward": 1.0,
    "xp_reward": 1.0,
    "tower_cost": 50,
    "boss_every": 5,
}

# khoảng giá trị hợp lệ cho từng key số
CONFIG_RANGES = {
    "monster_hp": (0.1, 10.0),
    "monster_damage": (0.1, 10.0),
    "gold_reward": (0.1, 10.0),
    "xp_reward": (0.1, 10.0),
    "tower_cost": (0, 10000),
    "boss_every": (1, 50),
}
DIFFICULTIES = ("easy", "normal", "hard")


def validate_config_patch(patch: dict, current: dict) -> dict:
    """Merge patch vào config hiện tại, raise ValueError nếu sai khoảng."""
    merged = dict(current)
    for key, value in (patch or {}).items():
        if key not in DEFAULT_CONFIG:
            raise ValueError(f"Khóa cấu hình không hợp lệ: {key}")
        if key == "difficulty":
            if value not in DIFFICULTIES:
                raise ValueError("difficulty phải là easy, normal hoặc hard")
            merged[key] = value
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{key} phải là số")
            low, high = CONFIG_RANGES[key]
            if not (low <= value <= high):
                raise ValueError(f"{key} phải nằm trong khoảng {low} - {high}")
            # tower_cost / boss_every giữ kiểu int
            merged[key] = int(value) if key in ("tower_cost", "boss_every") else float(value)
    return merged


def get_game_config(db: Session) -> dict:
    row = db.get(GameConfig, 1)
    if row is None:
        return dict(DEFAULT_CONFIG)
    merged = dict(DEFAULT_CONFIG)
    merged.update(row.config or {})
    return merged


# ---------------------------------------------------------------- save_data
UPGRADE_IDS = ("vitality", "power", "fortune", "swiftness")
SKIN_IDS = ("skin_default", "skin_royal", "skin_shadow", "skin_frost")

QUEST_DEFS = [
    {"id": "daily_kills", "title": "Tiêu diệt 100 quái hôm nay", "target": 100, "reward_gold": 100},
    {"id": "daily_wave", "title": "Đạt wave 5 trong một trận hôm nay", "target": 5, "reward_gold": 80},
    {"id": "daily_towers", "title": "Xây 3 tháp hôm nay", "target": 3, "reward_gold": 60},
]


def default_save_data() -> dict:
    return {
        "upgrades": {uid: 0 for uid in UPGRADE_IDS},
        "owned_skins": ["skin_default"],
        "selected_skin": "skin_default",
        "achievements": [],
        "daily": {
            "date": None,
            "last_claim_date": None,
            "streak": 0,
            "quests": {
                q["id"]: {"progress": 0, "claimed": False} for q in QUEST_DEFS
            },
        },
    }


def ensure_save_data(profile: PlayerProfile) -> dict:
    """Bổ sung khóa còn thiếu (dữ liệu cũ) và trả về dict dùng được.

    Lưu ý: phải gán lại profile.save_data = <dict mới> sau khi sửa để
    SQLAlchemy nhận biết thay đổi JSON.
    """
    data = copy.deepcopy(profile.save_data or {})
    defaults = default_save_data()
    for key, value in defaults.items():
        if key not in data:
            data[key] = value
    for uid in UPGRADE_IDS:
        data["upgrades"].setdefault(uid, 0)
    if not data["owned_skins"]:
        data["owned_skins"] = ["skin_default"]
    daily = data.setdefault("daily", defaults["daily"])
    quests = daily.setdefault("quests", {})
    for q in QUEST_DEFS:
        quests.setdefault(q["id"], {"progress": 0, "claimed": False})
    return data


# --------------------------------------------------------------------- shop
SHOP_CATALOG = [
    {"id": "vitality", "kind": "upgrade", "name": "Sinh lực",
     "description": "Tăng máu tối đa của hiệp sĩ và lâu đài.",
     "max_level": 5, "prices": [100, 200, 350, 550, 800]},
    {"id": "power", "kind": "upgrade", "name": "Sức mạnh",
     "description": "Tăng sát thương đạn và tháp.",
     "max_level": 5, "prices": [120, 240, 400, 650, 950]},
    {"id": "fortune", "kind": "upgrade", "name": "May mắn",
     "description": "Tăng vàng và kinh nghiệm nhận được.",
     "max_level": 5, "prices": [80, 160, 280, 450, 700]},
    {"id": "swiftness", "kind": "upgrade", "name": "Nhanh nhẹn",
     "description": "Tăng tốc độ di chuyển và tốc độ bắn.",
     "max_level": 5, "prices": [90, 180, 300, 500, 750]},
    {"id": "skin_default", "kind": "skin", "name": "Hiệp sĩ mặc định",
     "description": "Trang phục khởi đầu của vương quốc.",
     "max_level": 1, "prices": [0]},
    {"id": "skin_royal", "kind": "skin", "name": "Hoàng gia",
     "description": "Áo choàng tím thêu chỉ vàng.",
     "max_level": 1, "prices": [500]},
    {"id": "skin_shadow", "kind": "skin", "name": "Bóng đêm",
     "description": "Hắc giáp của đội cận vệ bóng tối.",
     "max_level": 1, "prices": [800]},
    {"id": "skin_frost", "kind": "skin", "name": "Băng giá",
     "description": "Giáp pha lê từ vùng đất băng vĩnh cửu.",
     "max_level": 1, "prices": [650]},
]
CATALOG_BY_ID = {item["id"]: item for item in SHOP_CATALOG}


def shop_payload(profile: PlayerProfile) -> dict:
    data = ensure_save_data(profile)
    return {
        "bank_gold": profile.bank_gold,
        "upgrades": {uid: int(data["upgrades"].get(uid, 0)) for uid in UPGRADE_IDS},
        "owned_skins": list(data["owned_skins"]),
        "selected_skin": data["selected_skin"],
        "catalog": copy.deepcopy(SHOP_CATALOG),
    }


# ------------------------------------------------------------- level/reward
XP_PER_LEVEL = 500


def level_for_xp(xp: int) -> int:
    return 1 + max(0, xp) // XP_PER_LEVEL


def compute_rewards(run: GameRun, cfg: dict) -> tuple[int, int]:
    """Server tự tính vàng ngân hàng + XP từ kết quả trận (không tin client)."""
    gold = (run.gold_earned * 0.5 + run.score / 100 + run.boss_kills * 25
            + (100 if run.won else 0)) * float(cfg.get("gold_reward", 1.0))
    xp = (run.kills * 2 + run.wave * 20 + run.score / 50
          + (200 if run.won else 0)) * float(cfg.get("xp_reward", 1.0))
    return max(0, round(gold)), max(0, round(xp))


ACHIEVEMENT_DEFS = [
    ("first_run", lambda p, r: p.total_runs >= 1),
    ("score_1000", lambda p, r: p.best_score >= 1000),
    ("score_10000", lambda p, r: p.best_score >= 10000),
    ("wave_10", lambda p, r: p.best_wave >= 10),
    ("wave_20", lambda p, r: p.best_wave >= 20),
    ("kills_500", lambda p, r: p.total_kills >= 500),
    ("boss_slayer", lambda p, r: r.boss_kills >= 1),
    ("champion", lambda p, r: p.wins >= 1),
    ("veteran", lambda p, r: p.total_runs >= 10),
]


def check_achievements(profile: PlayerProfile, run: GameRun, save: dict) -> list[str]:
    unlocked = []
    owned = set(save.get("achievements") or [])
    for ach_id, condition in ACHIEVEMENT_DEFS:
        if ach_id not in owned and condition(profile, run):
            owned.add(ach_id)
            unlocked.append(ach_id)
    save["achievements"] = sorted(owned)
    return unlocked


# -------------------------------------------------------------- daily/quest
def today_utc_str() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def refresh_daily(save: dict) -> dict:
    """Reset tiến độ quest khi sang ngày UTC mới."""
    daily = save["daily"]
    today = today_utc_str()
    if daily.get("date") != today:
        daily["date"] = today
        daily["quests"] = {
            q["id"]: {"progress": 0, "claimed": False} for q in QUEST_DEFS
        }
    return daily


def update_quest_progress(save: dict, run: GameRun) -> None:
    daily = refresh_daily(save)
    quests = daily["quests"]
    quests["daily_kills"]["progress"] = int(quests["daily_kills"]["progress"]) + run.kills
    quests["daily_wave"]["progress"] = max(int(quests["daily_wave"]["progress"]), run.wave)
    quests["daily_towers"]["progress"] = int(quests["daily_towers"]["progress"]) + run.towers_built


def daily_payload(save: dict) -> dict:
    daily = refresh_daily(save)
    today = today_utc_str()
    quests = []
    for q in QUEST_DEFS:
        state = daily["quests"][q["id"]]
        progress = int(state["progress"])
        quests.append({
            "id": q["id"],
            "title": q["title"],
            "progress": progress,
            "target": q["target"],
            "reward_gold": q["reward_gold"],
            "completed": progress >= q["target"],
            "claimed": bool(state["claimed"]),
        })
    return {
        "can_claim": daily.get("last_claim_date") != today,
        "streak": int(daily.get("streak") or 0),
        "quests": quests,
    }


def claim_daily_reward(save: dict) -> int:
    """Nhận thưởng đăng nhập hằng ngày; raise ValueError nếu đã nhận hôm nay."""
    daily = refresh_daily(save)
    today = datetime.now(timezone.utc).date()
    last = daily.get("last_claim_date")
    if last == today.isoformat():
        raise ValueError("Bạn đã nhận thưởng hôm nay rồi")
    yesterday = (today - timedelta(days=1)).isoformat()
    streak = int(daily.get("streak") or 0) + 1 if last == yesterday else 1
    daily["streak"] = streak
    daily["last_claim_date"] = today.isoformat()
    return min(50 + (streak - 1) * 10, 150)


# -------------------------------------------------------------- serializers
def _iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def profile_payload(profile: PlayerProfile) -> dict:
    data = ensure_save_data(profile)
    return {
        "level": profile.level,
        "xp": profile.xp,
        "bank_gold": profile.bank_gold,
        "best_score": profile.best_score,
        "best_wave": profile.best_wave,
        "total_runs": profile.total_runs,
        "total_kills": profile.total_kills,
        "total_play_seconds": profile.total_play_seconds,
        "wins": profile.wins,
        "save_data": {
            "upgrades": {uid: int(data["upgrades"].get(uid, 0)) for uid in UPGRADE_IDS},
            "owned_skins": list(data["owned_skins"]),
            "selected_skin": data["selected_skin"],
            "achievements": list(data["achievements"]),
        },
    }


def user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "display_name": user.display_name,
        "avatar_color": user.avatar_color,
        "role": user.role,
        "is_banned": user.is_banned,
        "is_demo": user.is_demo,
        "created_at": _iso(user.created_at),
        "profile": profile_payload(user.profile),
    }


def user_lite_payload(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "username": user.username,
        "display_name": user.display_name,
        "avatar_color": user.avatar_color,
        "role": user.role,
        "is_banned": user.is_banned,
        "is_demo": user.is_demo,
        "created_at": _iso(user.created_at),
    }


def run_payload(run: GameRun) -> dict:
    return {
        "id": run.id,
        "user_id": run.user_id,
        "score": run.score,
        "wave": run.wave,
        "kills": run.kills,
        "duration_seconds": run.duration_seconds,
        "gold_earned": run.gold_earned,
        "towers_built": run.towers_built,
        "boss_kills": run.boss_kills,
        "won": run.won,
        "created_at": _iso(run.created_at),
    }


def announcement_payload(a: Announcement, include_active: bool = False) -> dict:
    payload = {
        "id": a.id,
        "title": a.title,
        "body": a.body,
        "created_at": _iso(a.created_at),
    }
    if include_active:
        payload["active"] = a.active
    return payload


def audit_payload(log: AuditLog) -> dict:
    return {
        "id": log.id,
        "admin_username": log.admin_username,
        "action": log.action,
        "target_type": log.target_type,
        "target_id": log.target_id,
        "details": log.details or {},
        "created_at": _iso(log.created_at),
    }


def write_audit(db: Session, admin: User, action: str, target_type: str,
                target_id, details: dict | None = None) -> None:
    db.add(AuditLog(
        admin_id=admin.id,
        admin_username=admin.username,
        action=action,
        target_type=target_type,
        target_id=str(target_id) if target_id is not None else None,
        details=details or {},
    ))


def recompute_profile_from_runs(db: Session, profile: PlayerProfile) -> None:
    """Tính lại best/total từ các run còn lại (sau khi admin xoá run)."""
    runs = db.scalars(
        select(GameRun).where(GameRun.user_id == profile.user_id)
    ).all()
    profile.best_score = max((r.score for r in runs), default=0)
    profile.best_wave = max((r.wave for r in runs), default=0)
    profile.total_runs = len(runs)
    profile.total_kills = sum(r.kills for r in runs)
    profile.total_play_seconds = sum(r.duration_seconds for r in runs)
    profile.wins = sum(1 for r in runs if r.won)


# --------------------------------------------------------------------- seed
DEMO_PLAYERS = [
    # username, display_name, color, best_score, best_wave, total_kills, runs[(score,wave,kills,dur,gold,towers,boss,won)]
    ("demo_arthur", "Arthur Demo", "#e11d48", [
        (15200, 14, 420, 780, 900, 6, 2, False),
        (9800, 11, 300, 640, 650, 5, 2, False),
        (12400, 12, 350, 700, 720, 6, 2, False),
    ]),
    ("demo_luna", "Luna Demo", "#2563eb", [
        (11800, 12, 330, 690, 700, 5, 2, False),
        (8600, 10, 260, 560, 540, 4, 1, False),
    ]),
    ("demo_kai", "Kai Demo", "#059669", [
        (7400, 9, 220, 500, 460, 4, 1, False),
        (5200, 8, 170, 430, 350, 3, 1, False),
    ]),
    ("demo_mira", "Mira Demo", "#d97706", [
        (4600, 7, 150, 390, 300, 3, 1, False),
    ]),
]


def seed_defaults(db: Session) -> None:
    """Seed idempotent: config mặc định, thông báo chào mừng, demo players.

    Demo players có is_demo=True và password_hash vô hiệu nên không đăng
    nhập được; chỉ để leaderboard có dữ liệu mẫu. KHÔNG seed admin.
    """
    if db.get(GameConfig, 1) is None:
        db.add(GameConfig(id=1, config=dict(DEFAULT_CONFIG)))

    if db.scalar(select(Announcement.id).limit(1)) is None:
        db.add(Announcement(
            title="Chào mừng đến Kingdom Survivors!",
            body="Bảo vệ lâu đài qua từng wave quái, xây tháp, hạ boss và leo bảng xếp hạng.",
            active=True,
        ))

    for username, display_name, color, runs in DEMO_PLAYERS:
        email = f"{username}@demo.kingdom.local"
        existing = db.scalar(select(User).where(User.email == email))
        if existing is not None:
            continue
        user = User(
            email=email,
            username=username,
            display_name=display_name,
            avatar_color=color,
            password_hash=DISABLED_PASSWORD_HASH,
            role="player",
            is_banned=False,
            is_demo=True,
        )
        profile = PlayerProfile(
            user=user,
            level=1,
            xp=0,
            bank_gold=0,
            best_score=max(r[0] for r in runs),
            best_wave=max(r[1] for r in runs),
            total_runs=len(runs),
            total_kills=sum(r[2] for r in runs),
            total_play_seconds=sum(r[3] for r in runs),
            wins=sum(1 for r in runs if r[7]),
            save_data=default_save_data(),
        )
        profile.xp = sum(r[2] * 2 + r[1] * 20 + r[0] // 50 for r in runs)
        profile.level = level_for_xp(profile.xp)
        profile.bank_gold = sum(r[4] // 2 for r in runs)
        db.add(user)
        db.add(profile)
        db.flush()
        for i, (score, wave, kills, dur, gold, towers, boss, won) in enumerate(runs):
            db.add(GameRun(
                user_id=user.id,
                idempotency_key=f"seed-{username}-{i}",
                score=score, wave=wave, kills=kills, duration_seconds=dur,
                gold_earned=gold, towers_built=towers, boss_kills=boss, won=won,
            ))
    db.commit()

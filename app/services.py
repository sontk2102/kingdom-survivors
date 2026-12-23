"""Logic nghiệp vụ: seed, catalog shop, rewards, achievements, daily/quest,
serialize user/run, validate config, audit."""
import copy
import hashlib
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .models import Announcement, AuditLog, GameConfig, GameRun, PlayerProfile, User
from .security import DISABLED_PASSWORD_HASH, hash_password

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
SKIN_IDS = ("skin_default", "skin_royal", "skin_shadow", "skin_frost",
            "skin_ember", "skin_sakura", "skin_void", "skin_dragon")
EFFECT_IDS = ("effect_fire", "effect_ice", "effect_lightning",
              "effect_poison", "effect_void", "effect_rainbow")
EQUIPMENT_SLOTS = ("weapon", "armor", "charm")
WEAPON_TYPES = ("sword", "bow", "staff")
RARITIES = ("common", "rare", "epic", "legendary")
# Phẩm chất theo màu: xanh lá / xanh lam / tím / vàng.
RARITY_INFO = {
    "common": {"label": "Xanh lá", "color": "#4ade80"},
    "rare": {"label": "Xanh lam", "color": "#38bdf8"},
    "epic": {"label": "Tím", "color": "#c084fc"},
    "legendary": {"label": "Vàng", "color": "#fbbf24"},
}

# ------------------------------------------------------- lớp nhân vật
MAX_LEVEL = 60
STAT_KEYS = ("damage", "armor", "range", "magic", "hp", "speed")
STAT_LABELS = {"damage": "Sát thương", "armor": "Giáp", "range": "Tầm đánh",
               "magic": "Sức mạnh phép thuật", "hp": "Máu", "speed": "Tốc độ di chuyển"}
# Giá trị mỗi điểm chỉ số cộng tay (lên 1 cấp tài khoản được 5 điểm).
STAT_POINT_VALUES = {"damage": 2, "armor": 1, "range": 5, "magic": 2, "hp": 14, "speed": 2}
POINTS_PER_LEVEL = 5
CLASS_CHANGE_COST_GEMS = 50
RESET_STATS_COST_GOLD = 500
MAX_ENHANCEMENT = 15
ENHANCEMENT_STAT_BONUS = 0.08  # mỗi +1: chỉ số món đồ +8% (tuyến tính)

CLASSES = {
    "fighter": {
        "id": "fighter", "name": "Đấu sĩ", "weapon_type": "sword", "icon": "⚔",
        "description": "Cận chiến trâu bò: máu và giáp cao nhất, kiếm chém vòng cung trúng nhiều quái.",
        "playstyle": "Lao vào giữa bầy quái, chém vòng cung, dùng khiên và địa chấn mở đường.",
        "base_stats": {"damage": 30, "armor": 14, "range": 108, "magic": 5, "hp": 225, "speed": 205, "crit": 5},
        "growth": {"damage": 2.2, "armor": 0.8, "range": 1.0, "magic": 0.4, "hp": 14, "speed": 0.6, "crit": 0.1},
    },
    "archer": {
        "id": "archer", "name": "Cung thủ", "weapon_type": "bow", "icon": "🏹",
        "description": "Bắn xa nhất, chạy nhanh nhất, chí mạng cao; máu và giáp thấp.",
        "playstyle": "Giữ khoảng cách, thả diều quái, mưa tên và tên xuyên tâm dọn đội hình.",
        "base_stats": {"damage": 20, "armor": 6, "range": 385, "magic": 8, "hp": 148, "speed": 246, "crit": 13},
        "growth": {"damage": 1.8, "armor": 0.45, "range": 3.0, "magic": 0.6, "hp": 9, "speed": 1.0, "crit": 0.25},
    },
    "mage": {
        "id": "mage", "name": "Pháp sư", "weapon_type": "staff", "icon": "🔮",
        "description": "Sức mạnh phép thuật cao nhất, cầu phép nổ lan; máu thấp nhất, chạy chậm.",
        "playstyle": "Đứng tuyến sau ném phép diện rộng, đóng băng và dịch chuyển thoát vây.",
        "base_stats": {"damage": 12, "armor": 5, "range": 345, "magic": 34, "hp": 128, "speed": 196, "crit": 6},
        "growth": {"damage": 0.7, "armor": 0.4, "range": 2.2, "magic": 2.8, "hp": 8, "speed": 0.5, "crit": 0.12},
    },
}
CLASS_BY_WEAPON = {c["weapon_type"]: cid for cid, c in CLASSES.items()}


def _skill(sid, name, level, kind, cooldown, icon, description, passive=None):
    return {"id": sid, "name": name, "unlock_level": level, "type": kind,
            "cooldown": cooldown, "icon": icon, "description": description,
            "passive": passive or {}}


# Cây kỹ năng 12 mốc/lớp: mỗi 5 cấp mở 1 kỹ năng, cấp 60 là chiêu cuối.
# Chủ động gắn tối đa 4 ô phím 1-4; bị động tự áp dụng.
CLASS_SKILLS = {
    "fighter": [
        _skill("fighter_spin", "Xoáy Kiếm", 5, "active", 8, "🌀", "Xoay kiếm quanh người, gây sát thương lớn cho mọi quái xung quanh."),
        _skill("fighter_iron", "Thân Thể Thép", 10, "passive", 0, "🛡", "Bị động: +8 giáp, +8% máu tối đa.", {"armor": 8, "hp_pct": 8}),
        _skill("fighter_dash", "Khiên Xung Phong", 15, "active", 10, "💨", "Lao về phía trước, nhận khiên chắn sát thương và hất quái trên đường lao."),
        _skill("fighter_lifesteal", "Huyết Kiếm", 20, "passive", 0, "🩸", "Bị động: hút 4% sát thương gây ra thành máu.", {"lifesteal_pct": 4}),
        _skill("fighter_quake", "Địa Chấn", 25, "active", 14, "🌋", "Đập kiếm xuống đất: sát thương diện rộng quanh người và làm chậm quái."),
        _skill("fighter_rage", "Cuồng Nộ", 30, "passive", 0, "🔥", "Bị động: +10% sát thương; máu dưới 50% tăng thêm 15%.", {"damage_pct": 10, "rage_damage_pct": 15}),
        _skill("fighter_warcry", "Tiếng Gầm Chiến Trận", 35, "active", 18, "📣", "Hồi máu, nhận khiên lớn và tăng tốc chạy trong vài giây."),
        _skill("fighter_thorns", "Giáp Gai", 40, "passive", 0, "🌵", "Bị động: +12 giáp, +6% máu tối đa.", {"armor": 12, "hp_pct": 6}),
        _skill("fighter_skyblade", "Thiên Kiếm Giáng Thế", 45, "active", 16, "☄", "Triệu hồi kiếm trời rơi xuống cụm quái đông nhất."),
        _skill("fighter_undying", "Bất Tử Chiến Binh", 50, "passive", 0, "♾", "Bị động: mỗi ván hồi sinh 1 lần với 35% máu.", {"revive": 1}),
        _skill("fighter_execute", "Trảm Quyết", 55, "active", 12, "🗡", "Đòn chém cực mạnh vào quái/boss gần nhất, sát thương tăng theo máu đã mất của mục tiêu."),
        _skill("fighter_godform", "Hóa Thần Chiến Binh", 60, "ultimate", 45, "👑", "Chiêu cuối: hóa thần 8 giây — sát thương, giáp, tốc độ tăng vọt và xoáy kiếm liên tục."),
    ],
    "archer": [
        _skill("archer_rain", "Mưa Tên", 5, "active", 10, "🌧", "Trút mưa tên lên cụm quái đông nhất."),
        _skill("archer_eagle", "Mắt Ưng", 10, "passive", 0, "🦅", "Bị động: +8% chí mạng, +8% tầm đánh.", {"crit": 8, "range_pct": 8}),
        _skill("archer_dash", "Lướt Gió", 15, "active", 7, "🍃", "Lướt nhanh về hướng di chuyển và tăng tốc chạy ngắn hạn."),
        _skill("archer_swift", "Thân Pháp Nhẹ Nhàng", 20, "passive", 0, "🪶", "Bị động: +10% tốc độ di chuyển, bắn nhanh hơn 8%.", {"speed_pct": 10, "fire_rate_pct": 8}),
        _skill("archer_pierce", "Tên Xuyên Tâm", 25, "active", 9, "🎯", "Mũi tên xuyên qua mọi quái trên một đường thẳng, sát thương rất lớn."),
        _skill("archer_trap", "Bẫy Băng Giá", 30, "active", 13, "❄", "Đặt bẫy băng tại vị trí đứng: quái quanh đó bị sát thương và đóng băng làm chậm."),
        _skill("archer_deadly", "Sát Thủ Thầm Lặng", 35, "passive", 0, "🌑", "Bị động: sát thương chí mạng tăng từ x2 lên x2.5.", {"crit_damage_pct": 50}),
        _skill("archer_clone", "Ảnh Phân Thân", 40, "active", 18, "👥", "Tạo bóng phân thân bắn loạt tên vào mọi hướng."),
        _skill("archer_hunter", "Thợ Săn Boss", 45, "passive", 0, "🐉", "Bị động: +18% sát thương lên boss.", {"boss_damage_pct": 18}),
        _skill("archer_explosive", "Tên Bộc Phá", 50, "active", 12, "💥", "Mũi tên nổ lớn vào cụm quái đông nhất."),
        _skill("archer_phoenix", "Phượng Hoàng Tái Sinh", 55, "passive", 0, "🔥", "Bị động: mỗi ván hồi sinh 1 lần với 40% máu và tăng tốc.", {"revive": 1}),
        _skill("archer_storm", "Bão Tên Hoàng Gia", 60, "ultimate", 40, "👑", "Chiêu cuối: bão tên trút xuống khắp sân đấu trong vài giây."),
    ],
    "mage": [
        _skill("mage_meteor", "Thiên Thạch", 5, "active", 11, "☄", "Thiên thạch rơi xuống cụm quái đông nhất, nổ diện rộng."),
        _skill("mage_mind", "Trí Tuệ Ma Thuật", 10, "passive", 0, "📖", "Bị động: +12% sức mạnh phép thuật.", {"magic_pct": 12}),
        _skill("mage_freeze", "Băng Phong", 15, "active", 13, "🧊", "Nổ băng quanh người, đóng băng làm chậm mọi quái gần."),
        _skill("mage_shield", "Khiên Phép", 20, "passive", 0, "🔷", "Bị động: +8 giáp và khiên phép hấp thụ sát thương đầu ván.", {"armor": 8, "shield_pct": 18}),
        _skill("mage_teleport", "Dịch Chuyển", 25, "active", 8, "✨", "Dịch chuyển theo hướng di chuyển, để lại vụ nổ phép tại điểm đến."),
        _skill("mage_mastery", "Bậc Thầy Nguyên Tố", 30, "passive", 0, "🌈", "Bị động: +20% bán kính nổ lan, +8% phép thuật.", {"aoe_pct": 20, "magic_pct": 8}),
        _skill("mage_blackhole", "Hố Đen", 35, "active", 18, "🕳", "Hố đen hút quái về một điểm và gây sát thương liên tục."),
        _skill("mage_cooldown", "Dòng Chảy Ma Lực", 40, "passive", 0, "⏳", "Bị động: giảm 15% hồi chiêu kỹ năng lớp.", {"cooldown_pct": 15}),
        _skill("mage_storm", "Bão Ma Thuật", 45, "active", 16, "🌪", "Bão phép thuật quanh người gây sát thương theo thời gian."),
        _skill("mage_archmage", "Đại Pháp Sư", 50, "passive", 0, "🧙", "Bị động: +15% phép thuật, +10% máu tối đa.", {"magic_pct": 15, "hp_pct": 10}),
        _skill("mage_timestop", "Ngưng Đọng Thời Gian", 55, "active", 24, "⌛", "Đóng băng toàn bộ quái trên sân trong vài giây."),
        _skill("mage_apocalypse", "Tận Thế Ma Thuật", 60, "ultimate", 45, "🌌", "Chiêu cuối: mưa thiên thạch khắp sân kèm vụ nổ phép cực lớn quanh người."),
    ],
}
SKILL_BY_ID = {sk["id"]: {**sk, "class_id": cid}
               for cid, skills in CLASS_SKILLS.items() for sk in skills}

QUEST_DEFS = [
    {"id": "daily_kills", "title": "Tiêu diệt 100 quái hôm nay", "target": 100, "reward_gold": 100},
    {"id": "daily_wave", "title": "Đạt wave 5 trong một trận hôm nay", "target": 5, "reward_gold": 80},
    {"id": "daily_towers", "title": "Xây 3 tháp hôm nay", "target": 3, "reward_gold": 60},
]

# Gói nạp kim cương GIẢ LẬP (demo) — không có cổng thanh toán thật,
# không thu tiền thật. Giá VND chỉ để hiển thị như game thật.
TOPUP_PACKAGES = [
    {"id": "gems_10k", "name": "Túi kim cương nhỏ", "price_vnd": 10000, "gems": 60, "bonus_gems": 0},
    {"id": "gems_20k", "name": "Túi kim cương vừa", "price_vnd": 20000, "gems": 130, "bonus_gems": 10},
    {"id": "gems_50k", "name": "Rương kim cương", "price_vnd": 50000, "gems": 350, "bonus_gems": 50},
    {"id": "gems_100k", "name": "Rương kim cương lớn", "price_vnd": 100000, "gems": 750, "bonus_gems": 150},
    {"id": "gems_200k", "name": "Kho báu hoàng gia", "price_vnd": 200000, "gems": 1650, "bonus_gems": 450},
]
TOPUP_BY_ID = {pkg["id"]: pkg for pkg in TOPUP_PACKAGES}

# Độ khó chọn trước ván (khác config admin): hệ số quái + thưởng.
DIFFICULTY_TIERS = [
    {"id": "easy", "name": "Dễ", "monster_hp": 0.75, "monster_damage": 0.7, "reward_multiplier": 0.8},
    {"id": "normal", "name": "Thường", "monster_hp": 1.0, "monster_damage": 1.0, "reward_multiplier": 1.0},
    {"id": "hard", "name": "Khó", "monster_hp": 1.45, "monster_damage": 1.35, "reward_multiplier": 1.5},
    {"id": "nightmare", "name": "Ác mộng", "monster_hp": 2.1, "monster_damage": 1.8, "reward_multiplier": 2.2},
    {"id": "hell", "name": "Địa ngục", "monster_hp": 3.0, "monster_damage": 2.4, "reward_multiplier": 3.2},
]
DIFFICULTY_BY_ID = {d["id"]: d for d in DIFFICULTY_TIERS}

# Bản đồ: theme cho frontend vẽ, quái/boss riêng, 3 khu vực săn boss.
# Mở khóa khi đạt cấp tài khoản HOẶC wave kỷ lục (điều kiện nào trước).
MAPS = [
    {
        "id": "royal_meadow", "name": "Đồng Cỏ Hoàng Gia",
        "description": "Đồng cỏ xanh quanh lâu đài, nơi mọi hiệp sĩ bắt đầu.",
        "theme": {"bg": "#38592a", "bg2": "#27431f", "accent": "#8fce6a", "path": "rgba(190,160,105,.20)", "decor": "#2e5a26", "monster_tint": None},
        "monsters": {"goblin": "Goblin đồng cỏ", "orc": "Orc lực lưỡng", "spitter": "Pháp sư độc"},
        "boss_name": "Chúa Tể Goblin",
        "zones": ["Bãi cỏ phía tây", "Rừng thưa giữa đồng", "Đồi vua Goblin"],
        "recommended_level": 1, "unlock_level": 1, "unlock_best_wave": 0,
        "loot_tier": 1,
    },
    {
        "id": "poison_forest", "name": "Rừng Độc",
        "description": "Rừng rậm phủ sương độc, quái phun độc ẩn khắp nơi.",
        "theme": {"bg": "#1f4034", "bg2": "#122a22", "accent": "#58b368", "path": "rgba(120,160,110,.16)", "decor": "#173327", "monster_tint": "#58b368"},
        "monsters": {"goblin": "Goblin đầm lầy", "orc": "Orc rêu độc", "spitter": "Mụ phù thủy độc"},
        "boss_name": "Nữ Hoàng Nhện Độc",
        "zones": ["Lối mòn sương độc", "Đầm lầy tử khí", "Hang nhện chúa"],
        "recommended_level": 3, "unlock_level": 2, "unlock_best_wave": 5,
        "loot_tier": 2,
    },
    {
        "id": "golden_desert", "name": "Sa Mạc Cát Vàng",
        "description": "Cát vàng rực nắng, kho báu cổ chôn dưới cồn cát.",
        "theme": {"bg": "#8a6a35", "bg2": "#5f4722", "accent": "#e8b93e", "path": "rgba(240,210,140,.22)", "decor": "#6e5527", "monster_tint": "#d9a441"},
        "monsters": {"goblin": "Cướp cát", "orc": "Orc sa mạc", "spitter": "Thầy cúng cát"},
        "boss_name": "Vua Bọ Cạp Cát Vàng",
        "zones": ["Cồn cát đầu tiên", "Ốc đảo ma", "Kim tự tháp đổ nát"],
        "recommended_level": 5, "unlock_level": 4, "unlock_best_wave": 8,
        "loot_tier": 3,
    },
    {
        "id": "eternal_frost", "name": "Băng Giá Vĩnh Cửu",
        "description": "Vùng băng không bao giờ tan, quái giáp băng cực trâu.",
        "theme": {"bg": "#33566b", "bg2": "#1e3647", "accent": "#4fc3e8", "path": "rgba(190,225,245,.20)", "decor": "#27495e", "monster_tint": "#7fc7e8"},
        "monsters": {"goblin": "Goblin tuyết", "orc": "Orc băng giá", "spitter": "Pháp sư băng"},
        "boss_name": "Cự Nhân Băng Vĩnh Cửu",
        "zones": ["Cánh đồng tuyết", "Hồ băng nứt", "Ngai băng của cự nhân"],
        "recommended_level": 7, "unlock_level": 6, "unlock_best_wave": 10,
        "loot_tier": 4,
    },
    {
        "id": "hell_volcano", "name": "Núi Lửa Địa Ngục",
        "description": "Dung nham sôi sục, quê hương của rồng lửa cổ đại.",
        "theme": {"bg": "#4a2320", "bg2": "#2b1210", "accent": "#e8762d", "path": "rgba(232,118,45,.18)", "decor": "#381a16", "monster_tint": "#e8762d"},
        "monsters": {"goblin": "Quỷ lửa nhỏ", "orc": "Orc dung nham", "spitter": "Pháp sư lửa"},
        "boss_name": "Rồng Lửa Địa Ngục",
        "zones": ["Sườn núi tro tàn", "Sông dung nham", "Miệng núi lửa"],
        "recommended_level": 10, "unlock_level": 8, "unlock_best_wave": 12,
        "loot_tier": 5,
    },
]
MAP_BY_ID = {m["id"]: m for m in MAPS}


def map_unlocked(profile: PlayerProfile | None, game_map: dict) -> bool:
    if profile is None:
        return game_map["unlock_level"] <= 1
    return (profile.level >= game_map["unlock_level"]
            or profile.best_wave >= game_map["unlock_best_wave"])


def maps_payload(profile: PlayerProfile | None) -> dict:
    save = ensure_save_data(profile) if profile is not None else {}
    progress = save.get("map_progress") or {}
    maps = []
    for game_map in MAPS:
        entry = copy.deepcopy(game_map)
        entry["unlocked"] = map_unlocked(profile, game_map)
        entry["progress"] = progress.get(game_map["id"]) or {
            "defense_best_wave": 0, "hunt_best_zone": 0,
            "boss_kills": 0, "cleared": False, "difficulties_cleared": [],
        }
        maps.append(entry)
    return {"maps": maps, "difficulties": copy.deepcopy(DIFFICULTY_TIERS)}


def default_save_data() -> dict:
    return {
        "upgrades": {uid: 0 for uid in UPGRADE_IDS},
        "owned_skins": ["skin_default"],
        "selected_skin": "skin_default",
        "gems": 0,
        "wallet_transactions": [],
        "owned_effects": [],
        "selected_effect": None,
        "inventory": {},
        "equipment": {slot: None for slot in EQUIPMENT_SLOTS},
        "map_progress": {},
        "character_class": None,
        "stat_allocation": {key: 0 for key in STAT_KEYS},
        "skill_loadout": [],
        "enhancement_stones": 0,
        "enhancements": {},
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


def _safe_int(value, default=0, minimum=0):
    try:
        return max(minimum, int(value))
    except (TypeError, ValueError):
        return default


def ensure_save_data(profile: PlayerProfile) -> dict:
    """Bổ sung khóa còn thiếu (dữ liệu cũ) và trả về dict dùng được.

    Tương thích ngược: profile tạo trước bản mở rộng không có gems/
    inventory/... sẽ được bổ sung mặc định tại đây, không cần migration.
    Lưu ý: phải gán lại profile.save_data = <dict mới> sau khi sửa để
    SQLAlchemy nhận biết thay đổi JSON.
    """
    data = copy.deepcopy(profile.save_data or {})
    defaults = default_save_data()
    for key, value in defaults.items():
        if key not in data:
            data[key] = value
    if not isinstance(data.get("upgrades"), dict):
        data["upgrades"] = dict(defaults["upgrades"])
    for uid in UPGRADE_IDS:
        data["upgrades"][uid] = _safe_int(data["upgrades"].get(uid, 0))
    owned = [s for s in (data.get("owned_skins") or []) if s in SKIN_IDS]
    data["owned_skins"] = owned or ["skin_default"]
    if data.get("selected_skin") not in data["owned_skins"]:
        data["selected_skin"] = data["owned_skins"][0]
    data["gems"] = _safe_int(data.get("gems", 0))
    txs = data.get("wallet_transactions")
    data["wallet_transactions"] = txs[-50:] if isinstance(txs, list) else []
    data["owned_effects"] = [e for e in (data.get("owned_effects") or [])
                             if e in EFFECT_IDS]
    if data.get("selected_effect") not in data["owned_effects"]:
        data["selected_effect"] = None
    inventory = data.get("inventory")
    if not isinstance(inventory, dict):
        inventory = {}
    data["inventory"] = {
        item_id: _safe_int(count)
        for item_id, count in inventory.items()
        if item_id in CATALOG_BY_ID and _safe_int(count) > 0
    }
    equipment = data.get("equipment")
    if not isinstance(equipment, dict):
        equipment = {}
    clean_equipment = {}
    for slot in EQUIPMENT_SLOTS:
        item_id = equipment.get(slot)
        item = CATALOG_BY_ID.get(item_id) if item_id else None
        if item and item.get("slot") == slot and data["inventory"].get(item_id, 0) > 0:
            clean_equipment[slot] = item_id
        else:
            clean_equipment[slot] = None
    data["equipment"] = clean_equipment
    if data.get("character_class") not in CLASSES:
        data["character_class"] = None
    allocation = data.get("stat_allocation")
    if not isinstance(allocation, dict):
        allocation = {}
    data["stat_allocation"] = {key: _safe_int(allocation.get(key, 0)) for key in STAT_KEYS}
    loadout = data.get("skill_loadout")
    data["skill_loadout"] = [sid for sid in loadout if sid in SKILL_BY_ID] if isinstance(loadout, list) else []
    data["enhancement_stones"] = _safe_int(data.get("enhancement_stones", 0))
    enhancements = data.get("enhancements")
    if not isinstance(enhancements, dict):
        enhancements = {}
    data["enhancements"] = {
        item_id: min(MAX_ENHANCEMENT, _safe_int(level))
        for item_id, level in enhancements.items()
        if item_id in CATALOG_BY_ID and CATALOG_BY_ID[item_id].get("kind") == "equipment"
        and _safe_int(level) > 0
    }
    progress = data.get("map_progress")
    data["map_progress"] = progress if isinstance(progress, dict) else {}
    if not isinstance(data.get("achievements"), list):
        data["achievements"] = []
    daily = data.setdefault("daily", defaults["daily"])
    if not isinstance(daily, dict):
        daily = data["daily"] = defaults["daily"]
    quests = daily.setdefault("quests", {})
    for q in QUEST_DEFS:
        quests.setdefault(q["id"], {"progress": 0, "claimed": False})
    return data


# --------------------------------------------------------------------- shop
def _item(item_id, kind, name, description, prices, currency="gold", **extra):
    entry = {"id": item_id, "kind": kind, "name": name,
             "description": description, "currency": currency,
             "max_level": extra.pop("max_level", 1), "prices": prices}
    entry.update(extra)
    return entry


SHOP_CATALOG = [
    # Nâng cấp vĩnh viễn (giữ nguyên id/giá cũ)
    _item("vitality", "upgrade", "Sinh lực", "Tăng máu tối đa của hiệp sĩ và lâu đài.",
          [100, 200, 350, 550, 800], max_level=5),
    _item("power", "upgrade", "Sức mạnh", "Tăng sát thương vũ khí và tháp.",
          [120, 240, 400, 650, 950], max_level=5),
    _item("fortune", "upgrade", "May mắn", "Tăng vàng khởi đầu mỗi ván.",
          [80, 160, 280, 450, 700], max_level=5),
    _item("swiftness", "upgrade", "Nhanh nhẹn", "Tăng tốc độ di chuyển.",
          [90, 180, 300, 500, 750], max_level=5),
    # Skin (4 skin cũ giữ giá vàng; skin mới bán bằng kim cương/vàng).
    # visual: màu thân/áo choàng/điểm nhấn + ornament vẽ riêng.
    # signature_effect: hiệu ứng bắn riêng của skin (dùng khi chưa chọn
    # hiệu ứng độc lập; hiệu ứng đã chọn sẽ ghi đè).
    _item("skin_default", "skin", "Hiệp sĩ mặc định", "Trang phục khởi đầu của vương quốc.",
          [0], visual={"body": "#3b78d6", "cape": "#2c5aa0", "accent": "#e8b93e", "ornament": "plume"},
          signature_effect=None),
    _item("skin_royal", "skin", "Hoàng gia", "Áo choàng tím thêu chỉ vàng, vương miện sáng chói.",
          [500], visual={"body": "#7c3aed", "cape": "#5b21b6", "accent": "#ffd94d", "ornament": "crown"},
          signature_effect="effect_rainbow"),
    _item("skin_shadow", "skin", "Bóng đêm", "Hắc giáp của đội cận vệ bóng tối, sừng quỷ dữ tợn.",
          [800], visual={"body": "#3b3f4a", "cape": "#171a21", "accent": "#a78bfa", "ornament": "horns"},
          signature_effect="effect_void"),
    _item("skin_frost", "skin", "Băng giá", "Giáp pha lê từ vùng đất băng vĩnh cửu, hào quang lạnh giá.",
          [650], visual={"body": "#4fc3e8", "cape": "#2b7ea8", "accent": "#dff6ff", "ornament": "halo"},
          signature_effect="effect_ice"),
    _item("skin_ember", "skin", "Hỏa hiệp sĩ", "Giáp nung đỏ như than hồng, cánh lửa sau lưng.",
          [60], currency="gems",
          visual={"body": "#e8762d", "cape": "#9a3b12", "accent": "#ffd94d", "ornament": "wings"},
          signature_effect="effect_fire"),
    _item("skin_sakura", "skin", "Anh đào", "Áo choàng hồng phấn, vòng hoa anh đào dịu dàng.",
          [900], visual={"body": "#ec7fb0", "cape": "#c24d84", "accent": "#ffe3f0", "ornament": "halo"},
          signature_effect="effect_rainbow"),
    _item("skin_void", "skin", "Hư không", "Giáp tím đen hút ánh sáng, hào quang hư không xoay quanh.",
          [120], currency="gems",
          visual={"body": "#5b21b6", "cape": "#1e1033", "accent": "#c084fc", "ornament": "aura"},
          signature_effect="effect_void"),
    _item("skin_dragon", "skin", "Long hiệp sĩ", "Giáp vảy rồng, cánh rồng và sừng vàng — skin huyền thoại.",
          [200], currency="gems",
          visual={"body": "#b91c1c", "cape": "#450a0a", "accent": "#fbbf24", "ornament": "dragon"},
          signature_effect="effect_fire"),
    # Hiệu ứng bắn độc lập
    _item("effect_fire", "effect", "Hiệu ứng Lửa", "Đạn lửa cháy rực, thiêu đốt quái theo thời gian.",
          [50], currency="gems", visual={"color": "#e8762d", "trail": "#fbbf24", "shape": "flame"}),
    _item("effect_ice", "effect", "Hiệu ứng Băng", "Mảnh băng sắc lạnh, làm chậm quái trúng đạn.",
          [50], currency="gems", visual={"color": "#4fc3e8", "trail": "#dff6ff", "shape": "shard"}),
    _item("effect_lightning", "effect", "Hiệu ứng Sét", "Đạn sét nảy sang quái gần bên khi trúng.",
          [80], currency="gems", visual={"color": "#facc15", "trail": "#a5d8ff", "shape": "bolt"}),
    _item("effect_poison", "effect", "Hiệu ứng Độc", "Bong bóng độc ăn mòn quái theo thời gian.",
          [60], currency="gems", visual={"color": "#58b368", "trail": "#7ee08a", "shape": "bubble"}),
    _item("effect_void", "effect", "Hiệu ứng Hư không", "Cầu tím hư không, sát thương cộng thêm khi trúng.",
          [120], currency="gems", visual={"color": "#a855f7", "trail": "#e9d5ff", "shape": "orb"}),
    _item("effect_rainbow", "effect", "Hiệu ứng Cầu vồng", "Vệt cầu vồng rực rỡ, tăng nhẹ vàng nhặt được.",
          [180], currency="gems", visual={"color": "#ec4899", "trail": "#facc15", "shape": "rainbow"}),
    # Vũ khí: 3 loại lối đánh khác nhau. stats cộng thêm ngoài chỉ số nền
    # theo loại (kiếm +máu, cung +chí mạng/tốc chạy, gậy +sát thương lan).
    _item("weapon_sword_iron", "equipment", "Kiếm sắt", "Kiếm cận chiến chém vòng cung, trúng nhiều quái.",
          [300], slot="weapon", weapon_type="sword", rarity="common",
          stats={"damage_pct": 8, "max_hp": 15, "armor": 2}),
    _item("weapon_sword_knight", "equipment", "Kiếm hiệp sĩ", "Lưỡi kiếm rèn kỹ, chém nhanh và chắc tay.",
          [900], slot="weapon", weapon_type="sword", rarity="rare",
          stats={"damage_pct": 18, "max_hp": 30, "crit_pct": 3, "armor": 4}),
    _item("weapon_sword_dragon", "equipment", "Long kiếm", "Kiếm vảy rồng, vệt chém như lửa phụt.",
          [90], currency="gems", slot="weapon", weapon_type="sword", rarity="epic",
          stats={"damage_pct": 32, "max_hp": 55, "crit_pct": 6, "armor": 7}),
    _item("weapon_sword_kings", "equipment", "Kiếm của Vua", "Thanh kiếm huyền thoại của vị vua đầu tiên.",
          [220], currency="gems", slot="weapon", weapon_type="sword", rarity="legendary",
          stats={"damage_pct": 50, "max_hp": 90, "crit_pct": 10, "gold_pct": 10, "armor": 10}),
    _item("weapon_bow_wood", "equipment", "Cung gỗ", "Cung bắn xa quen thuộc, tốc độ bắn nhanh.",
          [300], slot="weapon", weapon_type="bow", rarity="common",
          stats={"damage_pct": 6, "crit_pct": 4, "speed_pct": 3, "range": 15}),
    _item("weapon_bow_elven", "equipment", "Cung tiên tộc", "Cung nhẹ như lông, tên bay vun vút.",
          [900], slot="weapon", weapon_type="bow", rarity="rare",
          stats={"damage_pct": 15, "crit_pct": 8, "speed_pct": 6, "range": 30}),
    _item("weapon_bow_storm", "equipment", "Cung bão tố", "Mỗi mũi tên mang theo sấm sét.",
          [90], currency="gems", slot="weapon", weapon_type="bow", rarity="epic",
          stats={"damage_pct": 26, "crit_pct": 13, "speed_pct": 9, "range": 45}),
    _item("weapon_bow_sun", "equipment", "Cung mặt trời", "Tên lửa mặt trời thiêu rụi mọi bóng tối.",
          [220], currency="gems", slot="weapon", weapon_type="bow", rarity="legendary",
          stats={"damage_pct": 40, "crit_pct": 18, "speed_pct": 12, "gold_pct": 10, "range": 65}),
    _item("weapon_staff_oak", "equipment", "Gậy sồi", "Cầu phép nổ lan, dọn đám quái đông.",
          [300], slot="weapon", weapon_type="staff", rarity="common",
          stats={"damage_pct": 10, "aoe_pct": 10, "magic": 5}),
    _item("weapon_staff_crystal", "equipment", "Gậy pha lê", "Pha lê khuếch đại phép thuật nổ lan.",
          [900], slot="weapon", weapon_type="staff", rarity="rare",
          stats={"damage_pct": 22, "aoe_pct": 20, "max_hp": 15, "magic": 11}),
    _item("weapon_staff_void", "equipment", "Gậy hư không", "Cầu hư không nuốt chửng cả bầy quái.",
          [90], currency="gems", slot="weapon", weapon_type="staff", rarity="epic",
          stats={"damage_pct": 38, "aoe_pct": 35, "crit_pct": 5, "magic": 19}),
    _item("weapon_staff_dragon", "equipment", "Gậy long thần", "Gậy khắc đầu rồng, phép nổ như núi lửa.",
          [220], currency="gems", slot="weapon", weapon_type="staff", rarity="legendary",
          stats={"damage_pct": 58, "aoe_pct": 55, "max_hp": 40, "gold_pct": 10, "magic": 30}),
    # Giáp + bùa
    _item("armor_leather", "equipment", "Giáp da", "Giáp da nhẹ, tăng máu tối đa.",
          [250], slot="armor", rarity="common", stats={"max_hp": 25, "armor": 5}),
    _item("armor_chain", "equipment", "Giáp xích", "Giáp xích chắc chắn của lính hoàng gia.",
          [750], slot="armor", rarity="rare", stats={"max_hp": 55, "speed_pct": 2, "armor": 10}),
    _item("armor_dragon", "equipment", "Giáp vảy rồng", "Vảy rồng cứng hơn thép, nhẹ như lụa.",
          [80], currency="gems", slot="armor", rarity="epic",
          stats={"max_hp": 100, "damage_pct": 6, "armor": 16}),
    _item("armor_kings", "equipment", "Giáp của Vua", "Bộ giáp truyền đời của hoàng tộc.",
          [200], currency="gems", slot="armor", rarity="legendary",
          stats={"max_hp": 160, "damage_pct": 10, "crit_pct": 5, "armor": 24}),
    _item("charm_lucky", "equipment", "Bùa may mắn", "Tăng vàng nhặt được trong ván.",
          [350], slot="charm", rarity="common", stats={"gold_pct": 10}),
    _item("charm_wind", "equipment", "Bùa gió", "Chạy nhanh như gió, bắn cũng nhanh hơn.",
          [800], slot="charm", rarity="rare", stats={"speed_pct": 8, "crit_pct": 4}),
    _item("charm_phoenix", "equipment", "Bùa phượng hoàng", "Lửa phượng hoàng tăng mạnh sát thương.",
          [85], currency="gems", slot="charm", rarity="epic",
          stats={"damage_pct": 16, "max_hp": 30, "magic": 8}),
    _item("charm_crown", "equipment", "Vương miện nhỏ", "Ai đeo cũng thành vua — tăng mọi chỉ số.",
          [210], currency="gems", slot="charm", rarity="legendary",
          stats={"damage_pct": 22, "max_hp": 60, "crit_pct": 8, "gold_pct": 15, "speed_pct": 6, "magic": 12, "armor": 6}),
    # Vật phẩm tiêu hao (dùng phím Q/E trong ván)
    _item("potion_hp", "consumable", "Bình máu", "Hồi 40% máu tối đa khi dùng (phím Q).",
          [80], rarity="common", heal_pct=40),
    _item("potion_greater", "consumable", "Bình máu lớn", "Hồi đầy máu khi dùng (phím Q).",
          [200], rarity="rare", heal_pct=100),
    _item("potion_elixir", "consumable", "Tiên dược", "Hồi đầy máu và tăng tốc chạy tạm thời (phím Q).",
          [25], currency="gems", rarity="epic", heal_pct=100),
    # Đá cường hóa để đập đồ +N (kiếm chủ yếu từ phó bản săn boss).
    _item("enhancement_stone_pack", "material", "Gói đá cường hóa x5",
          "5 đá cường hóa dùng để đập trang bị lên +N. Săn boss rơi đá miễn phí.",
          [30], currency="gems", rarity="rare", stone_amount=5),
]
CATALOG_BY_ID = {item["id"]: item for item in SHOP_CATALOG}
for _catalog_item in SHOP_CATALOG:
    _rarity = _catalog_item.get("rarity")
    if _rarity in RARITY_INFO:
        _catalog_item["rarity_label"] = RARITY_INFO[_rarity]["label"]
        _catalog_item["rarity_color"] = RARITY_INFO[_rarity]["color"]
EQUIPMENT_IDS = [i["id"] for i in SHOP_CATALOG if i["kind"] == "equipment"]
CONSUMABLE_IDS = [i["id"] for i in SHOP_CATALOG if i["kind"] == "consumable"]


def equipped_weapon_type(save: dict) -> str:
    """Loại vũ khí đang trang bị; chưa mặc thì theo lớp, chưa chọn lớp là cung."""
    weapon_id = (save.get("equipment") or {}).get("weapon")
    item = CATALOG_BY_ID.get(weapon_id) if weapon_id else None
    if item and item.get("weapon_type") in WEAPON_TYPES:
        return item["weapon_type"]
    class_id = save.get("character_class")
    if class_id in CLASSES:
        return CLASSES[class_id]["weapon_type"]
    return "bow"


def enhancement_level(save: dict, item_id: str) -> int:
    return min(MAX_ENHANCEMENT, _safe_int((save.get("enhancements") or {}).get(item_id, 0)))


def enhanced_item_stats(save: dict, item: dict) -> dict:
    """Chỉ số món đồ sau đập +N: mỗi +1 cộng 8% chỉ số gốc (tuyến tính)."""
    level = enhancement_level(save, item["id"])
    multiplier = 1 + ENHANCEMENT_STAT_BONUS * level
    return {key: round(value * multiplier, 2)
            for key, value in (item.get("stats") or {}).items()}


def item_display_name(save: dict, item: dict) -> str:
    level = enhancement_level(save, item["id"])
    return item["name"] + (f" +{level}" if level else "")


def equipment_stats(save: dict) -> dict:
    """Tổng chỉ số từ trang bị đang mặc (đã gồm bonus đập đồ)."""
    totals = {"damage_pct": 0, "max_hp": 0, "crit_pct": 0,
              "speed_pct": 0, "gold_pct": 0, "aoe_pct": 0,
              "armor": 0, "magic": 0, "range": 0, "speed": 0, "damage": 0}
    for item_id in (save.get("equipment") or {}).values():
        item = CATALOG_BY_ID.get(item_id) if item_id else None
        if not item:
            continue
        for key, value in enhanced_item_stats(save, item).items():
            if key in totals:
                totals[key] = round(totals[key] + value, 2)
    return totals


# ------------------------------------------------- nhân vật / chỉ số / skill
def clamp_level(level) -> int:
    return max(1, min(MAX_LEVEL, _safe_int(level, 1)))


def xp_for_level(level: int) -> int:
    """XP tích lũy để đạt cấp `level` (cấp đầu nhanh, về sau chậm dần)."""
    level = clamp_level(level)
    n = level - 1
    return 180 * n + 22 * n * n


def level_for_xp(xp: int) -> int:
    xp = max(0, int(xp or 0))
    level = 1
    while level < MAX_LEVEL and xp >= xp_for_level(level + 1):
        level += 1
    return level


def stat_points_total(level: int) -> int:
    return (clamp_level(level) - 1) * POINTS_PER_LEVEL


def unlocked_skills(class_id: str | None, level: int) -> list[dict]:
    if class_id not in CLASS_SKILLS:
        return []
    return [sk for sk in CLASS_SKILLS[class_id] if clamp_level(level) >= sk["unlock_level"]]


def default_skill_loadout(class_id: str | None, level: int) -> list[str]:
    actives = [sk["id"] for sk in unlocked_skills(class_id, level)
               if sk["type"] in ("active", "ultimate")]
    return actives[:4]


def effective_skill_loadout(save: dict, level: int) -> list[str]:
    class_id = save.get("character_class")
    unlocked_active = {sk["id"] for sk in unlocked_skills(class_id, level)
                       if sk["type"] in ("active", "ultimate")}
    loadout = []
    for sid in save.get("skill_loadout") or []:
        if sid in unlocked_active and sid not in loadout:
            loadout.append(sid)
    if not loadout:
        loadout = default_skill_loadout(class_id, level)
    return loadout[:4]


def passive_skill_stats(class_id: str | None, level: int) -> dict:
    totals = {}
    for sk in unlocked_skills(class_id, level):
        if sk["type"] != "passive":
            continue
        for key, value in (sk.get("passive") or {}).items():
            totals[key] = totals.get(key, 0) + value
    return totals


def character_payload(profile: PlayerProfile, save: dict | None = None) -> dict:
    if save is None:
        save = ensure_save_data(profile)
    level = clamp_level(profile.level)
    class_id = save.get("character_class")
    class_info = CLASSES.get(class_id) if class_id else None
    allocation = {key: _safe_int((save.get("stat_allocation") or {}).get(key, 0))
                  for key in STAT_KEYS}
    spent = sum(allocation.values())
    total_points = stat_points_total(level)
    skills = []
    if class_id:
        for sk in CLASS_SKILLS[class_id]:
            skills.append({**copy.deepcopy(sk), "class_id": class_id,
                           "unlocked": level >= sk["unlock_level"]})
    loadout = effective_skill_loadout(save, level)
    base_stats = None
    final_stats = None
    if class_info:
        base_stats = {}
        for key in STAT_KEYS + ("crit",):
            base_stats[key] = round(
                class_info["base_stats"][key]
                + class_info["growth"][key] * (level - 1), 2)
        equip = equipment_stats(save)
        upgrades = save.get("upgrades") or {}
        passive = passive_skill_stats(class_id, level)
        alloc_bonus = {key: allocation[key] * STAT_POINT_VALUES[key] for key in STAT_KEYS}
        damage = (base_stats["damage"] + alloc_bonus["damage"] + equip.get("damage", 0))
        damage *= (1 + equip.get("damage_pct", 0) / 100)
        damage *= (1 + 0.12 * _safe_int(upgrades.get("power", 0)))
        damage *= (1 + passive.get("damage_pct", 0) / 100)
        magic = (base_stats["magic"] + alloc_bonus["magic"] + equip.get("magic", 0))
        magic *= (1 + equip.get("damage_pct", 0) / 100)
        magic *= (1 + passive.get("magic_pct", 0) / 100)
        hp = (base_stats["hp"] + alloc_bonus["hp"] + equip.get("max_hp", 0)
              + 30 * _safe_int(upgrades.get("vitality", 0)))
        hp *= (1 + passive.get("hp_pct", 0) / 100)
        speed = (base_stats["speed"] + alloc_bonus["speed"] + equip.get("speed", 0))
        speed *= (1 + equip.get("speed_pct", 0) / 100)
        speed *= (1 + 0.04 * _safe_int(upgrades.get("swiftness", 0)))
        speed *= (1 + passive.get("speed_pct", 0) / 100)
        range_value = base_stats["range"] + alloc_bonus["range"] + equip.get("range", 0)
        range_value *= (1 + passive.get("range_pct", 0) / 100)
        armor = base_stats["armor"] + alloc_bonus["armor"] + equip.get("armor", 0) + passive.get("armor", 0)
        final_stats = {
            "damage": round(damage, 2),
            "armor": round(armor, 2),
            "range": round(range_value, 2),
            "magic": round(magic, 2),
            "hp": round(hp, 2),
            "speed": round(min(speed, 340), 2),
            "crit": round(min(85, base_stats["crit"] + equip.get("crit_pct", 0)
                              + passive.get("crit", 0)), 2),
            "aoe_pct": round(equip.get("aoe_pct", 0) + passive.get("aoe_pct", 0), 2),
            "gold_pct": round(equip.get("gold_pct", 0), 2),
            "armor_reduction_pct": round(armor / (armor + 100) * 100, 1) if armor > 0 else 0,
        }
    xp = max(0, int(profile.xp or 0))
    current_threshold = xp_for_level(level)
    next_threshold = xp_for_level(level + 1) if level < MAX_LEVEL else None
    return {
        "class": class_id,
        "class_info": copy.deepcopy(class_info) if class_info else None,
        "classes": copy.deepcopy(list(CLASSES.values())),
        "level": level,
        "max_level": MAX_LEVEL,
        "is_max_level": level >= MAX_LEVEL,
        "xp": xp,
        "xp_current_level": current_threshold,
        "xp_next_level": next_threshold,
        "xp_progress": (xp - current_threshold) if next_threshold else None,
        "xp_needed": (next_threshold - current_threshold) if next_threshold else None,
        "stat_points_total": total_points,
        "stat_points_spent": spent,
        "stat_points_available": max(0, total_points - spent),
        "allocation": allocation,
        "stat_point_values": dict(STAT_POINT_VALUES),
        "stat_labels": dict(STAT_LABELS),
        "base_stats": base_stats,
        "final_stats": final_stats,
        "skills": skills,
        "unlocked_skill_ids": [sk["id"] for sk in skills if sk["unlocked"]],
        "skill_loadout": loadout,
        "passive_stats": passive_skill_stats(class_id, level),
        "class_change_cost_gems": CLASS_CHANGE_COST_GEMS,
        "reset_stats_cost_gold": RESET_STATS_COST_GOLD,
        "enhancement_stones": _safe_int(save.get("enhancement_stones", 0)),
        "enhancements": dict(save.get("enhancements") or {}),
    }


def enhance_chance_range(current_level: int, stones: int) -> dict:
    """Khoảng tỉ lệ đập đồ dự kiến.

    Mỗi đá quay ngẫu nhiên 1-10%, cộng dồn; từ +5 trở đi mỗi cấp trừ
    thêm 4% (cấp hiện tại 5 trừ 4%, 6 trừ 8%, ...). Tỉ lệ cuối kẹp
    trong 1-95%. Thất bại từ +5 trở đi tụt 1 cấp, dưới +5 giữ nguyên.
    """
    penalty = max(0, current_level - 4) * 4
    low = max(1, min(95, stones * 1 - penalty))
    high = max(1, min(95, stones * 10 - penalty))
    expected = max(1, min(95, stones * 5.5 - penalty))
    return {"penalty": penalty, "min_chance": low, "max_chance": high,
            "expected_chance": round(expected, 1)}


def roll_enhancement(current_level: int, stones: int, rng=None) -> dict:
    rng = rng or random
    rolls = [rng.randint(1, 10) for _ in range(stones)]
    penalty = max(0, current_level - 4) * 4
    chance = max(1, min(95, sum(rolls) - penalty))
    success_roll = rng.randint(1, 100)
    success = success_roll <= chance
    if success:
        new_level = min(MAX_ENHANCEMENT, current_level + 1)
    elif current_level >= 5:
        new_level = current_level - 1
    else:
        new_level = current_level
    return {"rolls": rolls, "penalty": penalty, "chance": chance,
            "success_roll": success_roll, "success": success,
            "previous_level": current_level, "new_level": new_level}


def shop_payload(profile: PlayerProfile) -> dict:
    data = ensure_save_data(profile)
    return {
        "bank_gold": profile.bank_gold,
        "gems": data["gems"],
        "upgrades": {uid: int(data["upgrades"].get(uid, 0)) for uid in UPGRADE_IDS},
        "owned_skins": list(data["owned_skins"]),
        "selected_skin": data["selected_skin"],
        "owned_effects": list(data["owned_effects"]),
        "selected_effect": data["selected_effect"],
        "inventory": dict(data["inventory"]),
        "equipment": dict(data["equipment"]),
        "equipment_stats": equipment_stats(data),
        "weapon_type": equipped_weapon_type(data),
        "character": character_payload(profile, data),
        "enhancement_stones": data["enhancement_stones"],
        "enhancements": dict(data["enhancements"]),
        "rarities": copy.deepcopy(RARITY_INFO),
        "catalog": copy.deepcopy(SHOP_CATALOG),
    }


def wallet_payload(profile: PlayerProfile) -> dict:
    data = ensure_save_data(profile)
    return {
        "gems": data["gems"],
        "bank_gold": profile.bank_gold,
        "simulated": True,
        "note": "Nạp giả lập (demo) — không thu tiền thật, không có cổng thanh toán.",
        "packages": copy.deepcopy(TOPUP_PACKAGES),
        "transactions": list(reversed(data["wallet_transactions"][-20:])),
    }


def inventory_payload(profile: PlayerProfile) -> dict:
    data = ensure_save_data(profile)
    items = []
    for item_id, count in sorted(data["inventory"].items()):
        item = CATALOG_BY_ID[item_id]
        level = enhancement_level(data, item_id)
        entry = {**copy.deepcopy(item), "count": count,
                 "enhancement_level": level,
                 "display_name": item_display_name(data, item),
                 "equipped": data["equipment"].get(item.get("slot")) == item_id}
        if item.get("stats"):
            entry["base_stats"] = dict(item["stats"])
            entry["stats"] = enhanced_item_stats(data, item)
            if level < MAX_ENHANCEMENT:
                nxt = dict(data)
                nxt["enhancements"] = {**data["enhancements"], item_id: level + 1}
                entry["next_stats"] = enhanced_item_stats(nxt, item)
        items.append(entry)
    return {
        "inventory": dict(data["inventory"]),
        "items": items,
        "equipment": dict(data["equipment"]),
        "equipment_stats": equipment_stats(data),
        "weapon_type": equipped_weapon_type(data),
        "character": character_payload(profile, data),
        "enhancement_stones": data["enhancement_stones"],
        "enhancements": dict(data["enhancements"]),
        "max_enhancement": MAX_ENHANCEMENT,
        "rarities": copy.deepcopy(RARITY_INFO),
        "gems": data["gems"],
        "bank_gold": profile.bank_gold,
    }


# ------------------------------------------------------------- level/reward
XP_PER_LEVEL = 500  # giữ cho tương thích import cũ; đường cong thật: xp_for_level


def compute_rewards(run: GameRun, cfg: dict, difficulty: str = "normal",
                    mode: str = "defense") -> tuple[int, int]:
    """Server tự tính vàng ngân hàng + XP từ kết quả trận (không tin client).

    Thưởng nhân hệ số độ khó người chơi chọn; săn boss thưởng thêm
    theo số boss đã hạ.
    """
    mult = DIFFICULTY_BY_ID.get(difficulty, DIFFICULTY_BY_ID["normal"])["reward_multiplier"]
    boss_bonus = run.boss_kills * (60 if mode == "hunt" else 25)
    gold = (run.gold_earned * 0.5 + run.score / 100 + boss_bonus
            + (100 if run.won else 0)) * float(cfg.get("gold_reward", 1.0)) * mult
    xp = (run.kills * 2 + run.wave * 20 + run.score / 50
          + (200 if run.won else 0)) * float(cfg.get("xp_reward", 1.0)) * mult
    return max(0, round(gold)), max(0, round(xp))


# --------------------------------------------------------------------- loot
def _loot_pool(rarity_weights: dict) -> list[dict]:
    pool = []
    for item in SHOP_CATALOG:
        if item["kind"] in ("equipment", "consumable"):
            weight = rarity_weights.get(item.get("rarity", "common"), 0)
            if weight > 0:
                pool.append((item, weight))
    return pool


def roll_loot(seed_key: str, mode: str, game_map: dict, difficulty: str,
              boss_kills: int, zones_cleared: int, won: bool) -> list[dict]:
    """Quay đồ rơi phía server, seed theo idempotency_key (tất định).

    Săn boss: mỗi boss hạ cho 1 lượt quay đồ + vàng; thắng map chắc chắn
    rơi 1 trang bị. Thủ thành: cơ hội nhỏ rơi đồ khi hạ boss/thắng.
    Độ khó càng cao đồ càng hiếm và vàng/kim cương càng nhiều.
    """
    seed = int(hashlib.sha256(seed_key.encode()).hexdigest()[:16], 16)
    rng = random.Random(seed)
    tier = game_map.get("loot_tier", 1)
    mult = DIFFICULTY_BY_ID.get(difficulty, DIFFICULTY_BY_ID["normal"])["reward_multiplier"]
    # Trọng số độ hiếm tăng theo tier map + độ khó.
    boost = (tier - 1) + (mult - 1)
    weights = {
        "common": max(10, 60 - boost * 12),
        "rare": 26 + boost * 6,
        "epic": 9 + boost * 5,
        "legendary": 2 + boost * 2.2,
    }
    pool = _loot_pool(weights)
    total_weight = sum(w for _, w in pool)

    def pick_item(force_equipment=False):
        candidates = [(i, w) for i, w in pool
                      if not force_equipment or i["kind"] == "equipment"]
        tw = sum(w for _, w in candidates)
        roll = rng.random() * tw
        for item, w in candidates:
            roll -= w
            if roll <= 0:
                return item
        return candidates[-1][0]

    loot = []

    def add_item(item):
        rarity = item.get("rarity", "common")
        loot.append({"kind": "item", "item_id": item["id"], "name": item["name"],
                     "item_kind": item["kind"], "rarity": rarity,
                     "rarity_label": RARITY_INFO.get(rarity, {}).get("label"),
                     "rarity_color": RARITY_INFO.get(rarity, {}).get("color"),
                     "slot": item.get("slot"), "weapon_type": item.get("weapon_type"),
                     "amount": 1})

    def add_currency(kind, amount, name):
        if amount > 0:
            rarity = "rare" if kind == "stones" else None
            loot.append({"kind": kind, "item_id": None, "name": name,
                         "item_kind": kind, "rarity": rarity,
                         "rarity_label": RARITY_INFO.get(rarity, {}).get("label") if rarity else None,
                         "rarity_color": RARITY_INFO.get(rarity, {}).get("color") if rarity else None,
                         "slot": None, "weapon_type": None, "amount": int(amount)})

    if mode == "hunt":
        for _ in range(max(0, boss_kills)):
            add_currency("gold", round(rng.randint(40, 110) * tier * mult), "Vàng")
            if rng.random() < 0.30 + 0.08 * mult:
                add_currency("gems", rng.randint(2, 6) + tier, "Kim cương")
            # Mỗi boss: 75% rơi vật phẩm/trang bị, còn lại thêm vàng.
            if rng.random() < 0.75:
                add_item(pick_item())
            else:
                add_currency("gold", round(rng.randint(60, 140) * mult), "Vàng")
        # Đá cường hóa: phó bản săn boss là nguồn chính.
        stones = round((boss_kills * (1 + tier // 2) + (2 + tier if won else 0)) * (0.7 + 0.3 * mult))
        add_currency("stones", stones, "Đá cường hóa")
        if won:
            add_item(pick_item(force_equipment=True))
            add_currency("gems", round((5 + tier * 3) * mult), "Kim cương")
        elif zones_cleared > 0 and rng.random() < 0.5:
            add_item(pick_item())
    else:
        for _ in range(max(0, boss_kills)):
            if rng.random() < 0.35:
                add_item(pick_item())
            if rng.random() < 0.25:
                add_currency("gems", rng.randint(1, 4) + tier, "Kim cương")
        if won and rng.random() < 0.8:
            add_item(pick_item(force_equipment=True))
        defense_stones = boss_kills // 2 + (1 if won else 0)
        add_currency("stones", defense_stones, "Đá cường hóa")
    return loot


def grant_loot(profile: PlayerProfile, save: dict, loot: list[dict]) -> None:
    """Cộng loot vào túi đồ/số dư (save đã qua ensure_save_data)."""
    for entry in loot:
        if entry["kind"] == "gold":
            profile.bank_gold += int(entry["amount"])
        elif entry["kind"] == "gems":
            save["gems"] = _safe_int(save.get("gems", 0)) + int(entry["amount"])
        elif entry["kind"] == "stones":
            save["enhancement_stones"] = _safe_int(save.get("enhancement_stones", 0)) + int(entry["amount"])
        elif entry["kind"] == "item" and entry.get("item_id") in CATALOG_BY_ID:
            item_id = entry["item_id"]
            save["inventory"][item_id] = save["inventory"].get(item_id, 0) + int(entry.get("amount", 1))


def update_map_progress(save: dict, map_id: str, mode: str, difficulty: str,
                        wave: int, zones_cleared: int, boss_kills: int,
                        won: bool) -> None:
    progress = save.setdefault("map_progress", {})
    entry = progress.setdefault(map_id, {
        "defense_best_wave": 0, "hunt_best_zone": 0, "boss_kills": 0,
        "cleared": False, "difficulties_cleared": [],
    })
    if mode == "hunt":
        entry["hunt_best_zone"] = max(_safe_int(entry.get("hunt_best_zone")), zones_cleared)
    else:
        entry["defense_best_wave"] = max(_safe_int(entry.get("defense_best_wave")), wave)
    entry["boss_kills"] = _safe_int(entry.get("boss_kills")) + boss_kills
    if won:
        entry["cleared"] = True
        cleared = entry.setdefault("difficulties_cleared", [])
        if difficulty not in cleared:
            cleared.append(difficulty)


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
    ("boss_hunter", lambda p, r: (getattr(r, "_hunt_boss_kills", 0) or 0) >= 3),
    ("map_clear", lambda p, r: bool(getattr(r, "_map_cleared", False))),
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
        "level": clamp_level(profile.level),
        "max_level": MAX_LEVEL,
        "xp": profile.xp,
        "bank_gold": profile.bank_gold,
        "gems": data["gems"],
        "enhancement_stones": data["enhancement_stones"],
        "character": character_payload(profile, data),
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
            "gems": data["gems"],
            "owned_effects": list(data["owned_effects"]),
            "selected_effect": data["selected_effect"],
            "inventory": dict(data["inventory"]),
            "equipment": dict(data["equipment"]),
            "equipment_stats": equipment_stats(data),
            "weapon_type": equipped_weapon_type(data),
            "character_class": data["character_class"],
            "stat_allocation": dict(data["stat_allocation"]),
            "skill_loadout": effective_skill_loadout(data, clamp_level(profile.level)),
            "enhancement_stones": data["enhancement_stones"],
            "enhancements": dict(data["enhancements"]),
            "map_progress": copy.deepcopy(data["map_progress"]),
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


def full_save_data(class_id: str = "fighter") -> dict:
    """Save data 'full hết': mọi skin/hiệu ứng/đồ, đập +15, tiền đá dồi dào."""
    if class_id not in CLASSES:
        class_id = "fighter"
    data = default_save_data()
    data["upgrades"] = {uid: 5 for uid in UPGRADE_IDS}
    data["owned_skins"] = list(SKIN_IDS)
    data["selected_skin"] = "skin_dragon"
    data["gems"] = 1_000_000
    data["owned_effects"] = list(EFFECT_IDS)
    data["selected_effect"] = "effect_rainbow"
    data["inventory"] = {
        item_id: 99 for item_id in EQUIPMENT_IDS + CONSUMABLE_IDS
    }
    legendary_weapon = {
        "fighter": "weapon_sword_kings",
        "archer": "weapon_bow_sun",
        "mage": "weapon_staff_dragon",
    }[class_id]
    data["equipment"] = {
        "weapon": legendary_weapon,
        "armor": "armor_kings",
        "charm": "charm_crown",
    }
    data["character_class"] = class_id
    # Cộng hết 295 điểm cấp 60, thiên về dame/máu/giáp.
    data["stat_allocation"] = {
        "damage": 90, "armor": 45, "range": 20,
        "magic": 10, "hp": 80, "speed": 50,
    }
    actives = [sk["id"] for sk in CLASS_SKILLS[class_id]
               if sk["type"] in ("active", "ultimate")]
    # Gắn chiêu cuối + 3 skill chủ động mạnh nhất (cuối cây).
    data["skill_loadout"] = actives[-4:]
    data["enhancement_stones"] = 100_000
    data["enhancements"] = {item_id: MAX_ENHANCEMENT for item_id in EQUIPMENT_IDS}
    data["map_progress"] = {
        game_map["id"]: {
            "defense_best_wave": 30,
            "hunt_best_zone": 3,
            "boss_kills": 99,
            "cleared": True,
            "difficulties_cleared": [d["id"] for d in DIFFICULTY_TIERS],
        }
        for game_map in MAPS
    }
    data["achievements"] = [ach_id for ach_id, _ in ACHIEVEMENT_DEFS]
    return data


def seed_full_account(db: Session) -> None:
    """Seed tài khoản full đồ từ env FULL_ACCOUNT_* (nếu được đặt).

    Idempotent: chạy lại sẽ đưa tài khoản về trạng thái full và đặt lại
    mật khẩu theo env. Không đặt env thì không làm gì.
    """
    email = config.FULL_ACCOUNT_EMAIL
    password = config.FULL_ACCOUNT_PASSWORD
    if not email or not password:
        return
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(
            email=email,
            username=config.FULL_ACCOUNT_USERNAME or "fullkingdom",
            display_name=config.FULL_ACCOUNT_DISPLAY_NAME or "Vua Kingdom",
            avatar_color="#fbbf24",
            password_hash=hash_password(password),
            role="player",
            is_banned=False,
            is_demo=False,
        )
        db.add(user)
        db.flush()
    else:
        user.password_hash = hash_password(password)
        user.is_banned = False
        user.is_demo = False
    profile = user.profile
    if profile is None:
        profile = PlayerProfile(user=user)
        db.add(profile)
    profile.level = MAX_LEVEL
    profile.xp = xp_for_level(MAX_LEVEL)
    profile.bank_gold = 10_000_000
    profile.best_score = max(profile.best_score or 0, 50_000)
    profile.best_wave = max(profile.best_wave or 0, 30)
    profile.total_runs = max(profile.total_runs or 0, 100)
    profile.total_kills = max(profile.total_kills or 0, 50_000)
    profile.total_play_seconds = max(profile.total_play_seconds or 0, 360_000)
    profile.wins = max(profile.wins or 0, 100)
    profile.save_data = full_save_data(config.FULL_ACCOUNT_CLASS)
    db.flush()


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
        profile.level = clamp_level(level_for_xp(profile.xp))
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
    seed_full_account(db)
    db.commit()

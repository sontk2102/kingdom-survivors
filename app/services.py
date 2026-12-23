"""Logic nghiệp vụ: seed, catalog shop, rewards, achievements, daily/quest,
serialize user/run, validate config, audit."""
import copy
import hashlib
import random
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .models import (
    Announcement, AuditLog, GameConfig, GameRun, MarketListing,
    MarketTransaction, PlayerProfile, User,
)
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
        # Đồ KHÓA (bound): mua shop/quà điểm danh/seed full — không bán
        # được trên chợ. inventory là TỔNG số lượng; bound_inventory là
        # phần khóa trong đó, phần còn lại là không khóa (bán được).
        # Dữ liệu cũ không có các khóa này -> coi như không khóa hết.
        "bound_inventory": {},
        "bound_pet_eggs": 0,
        "bound_enhancement_stones": 0,
        "bound_wings": [],
        "unbound_wings": [],
        "equipment": {slot: None for slot in EQUIPMENT_SLOTS},
        "map_progress": {},
        "character_class": None,
        "stat_allocation": {key: 0 for key in STAT_KEYS},
        "skill_loadout": [],
        "enhancement_stones": 0,
        "enhancements": {},
        # Gói 1: pet / thú cưỡi / cánh / trứng.
        "pets": {},  # pet_id -> {level, xp, shards}
        "selected_pet": None,
        "pet_eggs": 0,
        "owned_mounts": [],
        "selected_mount": None,
        "owned_wings": [],
        "selected_wing": None,
        "wing_enhancements": {},
        # Gói 2: đấu trường + snapshot buff bang (đồng bộ khi thao tác bang).
        "arena": {"rating": 1000, "wins": 0, "losses": 0,
                  "date": None, "matches_today": 0},
        "guild_buff": None,  # {guild_id, name, tag, role, level, damage_pct, hp_pct, speed_pct}
        # Gói 3: tháp vô tận + điểm danh 7 ngày.
        "tower": {"best_floor": 0, "total_runs": 0, "processed_keys": []},
        "checkin": {"last_date": None, "day": 0},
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
    bound_inv = data.get("bound_inventory")
    if not isinstance(bound_inv, dict):
        bound_inv = {}
    data["bound_inventory"] = {
        item_id: min(_safe_int(count), data["inventory"].get(item_id, 0))
        for item_id, count in bound_inv.items()
        if item_id in CATALOG_BY_ID
        and min(_safe_int(count), data["inventory"].get(item_id, 0)) > 0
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
    data["bound_enhancement_stones"] = min(
        _safe_int(data.get("bound_enhancement_stones", 0)),
        data["enhancement_stones"])
    enhancements = data.get("enhancements")
    if not isinstance(enhancements, dict):
        enhancements = {}
    data["enhancements"] = {
        item_id: min(MAX_ENHANCEMENT, _safe_int(level))
        for item_id, level in enhancements.items()
        if item_id in CATALOG_BY_ID and CATALOG_BY_ID[item_id].get("kind") == "equipment"
        and _safe_int(level) > 0
    }
    # --- Gói 1/2/3: chuẩn hóa pet, cưỡi, cánh, arena, tháp, điểm danh ---
    pets = data.get("pets")
    if not isinstance(pets, dict):
        pets = {}
    clean_pets = {}
    for pet_id, state in pets.items():
        if pet_id not in PET_BY_ID or not isinstance(state, dict):
            continue
        clean_pets[pet_id] = {
            "level": max(1, min(PET_MAX_LEVEL, _safe_int(state.get("level", 1), 1))),
            "xp": _safe_int(state.get("xp", 0)),
            "shards": _safe_int(state.get("shards", 0)),
        }
    data["pets"] = clean_pets
    if data.get("selected_pet") is not None and data.get("selected_pet") not in clean_pets:
        data["selected_pet"] = next(iter(clean_pets), None)
    data["pet_eggs"] = _safe_int(data.get("pet_eggs", 0))
    data["bound_pet_eggs"] = min(
        _safe_int(data.get("bound_pet_eggs", 0)), data["pet_eggs"])
    data["owned_mounts"] = [m for m in (data.get("owned_mounts") or []) if m in MOUNT_IDS]
    if data.get("selected_mount") is not None and data.get("selected_mount") not in data["owned_mounts"]:
        data["selected_mount"] = data["owned_mounts"][0] if data["owned_mounts"] else None
    owned_wings = [w for w in (data.get("owned_wings") or []) if w in WING_IDS]
    bound_wings = [w for w in (data.get("bound_wings") or []) if w in WING_IDS]
    unbound_wings = [w for w in (data.get("unbound_wings") or []) if w in WING_IDS]
    # Cánh có trong owned nhưng chưa phân loại (dữ liệu cũ) -> không khóa.
    for wing_id in owned_wings:
        if wing_id not in bound_wings and wing_id not in unbound_wings:
            unbound_wings.append(wing_id)
    data["bound_wings"] = bound_wings
    data["unbound_wings"] = unbound_wings
    data["owned_wings"] = list(dict.fromkeys(bound_wings + unbound_wings + owned_wings))
    if data.get("selected_wing") is not None and data.get("selected_wing") not in data["owned_wings"]:
        data["selected_wing"] = data["owned_wings"][0] if data["owned_wings"] else None
    wing_enh = data.get("wing_enhancements")
    if not isinstance(wing_enh, dict):
        wing_enh = {}
    data["wing_enhancements"] = {
        wid: min(MAX_ENHANCEMENT, _safe_int(level))
        for wid, level in wing_enh.items()
        if wid in WING_IDS and _safe_int(level) > 0
    }
    arena = data.get("arena")
    if not isinstance(arena, dict):
        arena = {}
    data["arena"] = {
        "rating": max(100, _safe_int(arena.get("rating", 1000), 1000)),
        "wins": _safe_int(arena.get("wins", 0)),
        "losses": _safe_int(arena.get("losses", 0)),
        "date": arena.get("date") if isinstance(arena.get("date"), str) else None,
        "matches_today": _safe_int(arena.get("matches_today", 0)),
    }
    guild_buff = data.get("guild_buff")
    data["guild_buff"] = guild_buff if isinstance(guild_buff, dict) else None
    tower = data.get("tower")
    if not isinstance(tower, dict):
        tower = {}
    processed = tower.get("processed_keys")
    data["tower"] = {
        "best_floor": _safe_int(tower.get("best_floor", 0)),
        "total_runs": _safe_int(tower.get("total_runs", 0)),
        "processed_keys": [k for k in processed if isinstance(k, str)][-50:]
        if isinstance(processed, list) else [],
    }
    checkin = data.get("checkin")
    if not isinstance(checkin, dict):
        checkin = {}
    data["checkin"] = {
        "last_date": checkin.get("last_date") if isinstance(checkin.get("last_date"), str) else None,
        "day": max(0, min(7, _safe_int(checkin.get("day", 0)))),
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
    # Trứng pet: ấp ra pet ngẫu nhiên theo phẩm chất (server quay).
    _item("pet_egg", "material", "Trứng pet bí ẩn",
          "Ấp trứng nhận pet ngẫu nhiên (xanh lá/xanh lam/tím/vàng). Boss săn boss cũng rơi trứng.",
          [80], currency="gems", rarity="epic", egg_amount=1),
    # Thú cưỡi: tăng tốc độ + chỉ số phụ, cưỡi tự động khi di chuyển.
    _item("mount_horse", "mount", "Ngựa chiến hoàng gia", "Ngựa chiến khỏe, chạy nhanh hơn hẳn đi bộ.",
          [1200], rarity="common",
          stats={"speed_pct": 10, "max_hp": 30}, visual={"body": "#8a5a33", "mane": "#5a3a1e", "kind": "horse"}),
    _item("mount_snow_wolf", "mount", "Sói tuyết", "Sói tuyết phương bắc, nhanh và dữ tợn.",
          [2500], rarity="rare",
          stats={"speed_pct": 16, "damage_pct": 5, "crit_pct": 3}, visual={"body": "#dfe9f5", "mane": "#9fb6cc", "kind": "wolf"}),
    _item("mount_unicorn", "mount", "Kỳ lân ánh sáng", "Kỳ lân thần thánh, hào quang hồi phục và may mắn.",
          [160], currency="gems", rarity="epic",
          stats={"speed_pct": 22, "max_hp": 80, "magic": 12, "gold_pct": 8}, visual={"body": "#f5eefc", "mane": "#ec7fb0", "kind": "unicorn"}),
    _item("mount_dragon", "mount", "Rồng bay hoàng kim", "Cưỡi rồng bay — tốc độ và sức mạnh huyền thoại.",
          [350], currency="gems", rarity="legendary",
          stats={"speed_pct": 30, "damage_pct": 14, "max_hp": 140, "armor": 8}, visual={"body": "#b91c1c", "mane": "#fbbf24", "kind": "dragon"}),
    # Cánh: cộng chỉ số, đập +N bằng đá như trang bị.
    _item("wing_feather", "wing", "Cánh lông vũ", "Đôi cánh trắng nhẹ, bay lượn trên chiến trường.",
          [900], rarity="common",
          stats={"speed_pct": 5, "max_hp": 25, "damage_pct": 3}, visual={"color": "#eef4fb", "accent": "#b9c9dc", "kind": "feather"}),
    _item("wing_frost", "wing", "Cánh băng pha lê", "Cánh băng trong suốt, lạnh giá và sắc bén.",
          [2200], rarity="rare",
          stats={"speed_pct": 8, "armor": 8, "magic": 10, "damage_pct": 6}, visual={"color": "#8fd8f2", "accent": "#dff6ff", "kind": "crystal"}),
    _item("wing_void", "wing", "Cánh hư không", "Cánh tím đen hút ánh sáng, tăng mạnh sát thương.",
          [170], currency="gems", rarity="epic",
          stats={"speed_pct": 11, "damage_pct": 14, "crit_pct": 6, "max_hp": 60}, visual={"color": "#5b21b6", "accent": "#c084fc", "kind": "void"}),
    _item("wing_dragon", "wing", "Cánh rồng hoàng kim", "Cánh rồng vàng huyền thoại — biểu tượng của vua.",
          [380], currency="gems", rarity="legendary",
          stats={"speed_pct": 15, "damage_pct": 22, "armor": 14, "max_hp": 120, "magic": 16}, visual={"color": "#b91c1c", "accent": "#fbbf24", "kind": "dragon"}),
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
MOUNT_IDS = [i["id"] for i in SHOP_CATALOG if i["kind"] == "mount"]
WING_IDS = [i["id"] for i in SHOP_CATALOG if i["kind"] == "wing"]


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
        # Pet + thú cưỡi + cánh cộng thật vào chỉ số cuối.
        companion = companion_stats(save)
        for key, value in companion.items():
            if key in equip:
                equip[key] = round(equip[key] + value, 2)
        guild_buff = save.get("guild_buff") or {}
        upgrades = save.get("upgrades") or {}
        passive = passive_skill_stats(class_id, level)
        alloc_bonus = {key: allocation[key] * STAT_POINT_VALUES[key] for key in STAT_KEYS}
        damage = (base_stats["damage"] + alloc_bonus["damage"] + equip.get("damage", 0))
        damage *= (1 + equip.get("damage_pct", 0) / 100)
        damage *= (1 + 0.12 * _safe_int(upgrades.get("power", 0)))
        damage *= (1 + passive.get("damage_pct", 0) / 100)
        damage *= (1 + float(guild_buff.get("damage_pct", 0) or 0) / 100)
        magic = (base_stats["magic"] + alloc_bonus["magic"] + equip.get("magic", 0))
        magic *= (1 + equip.get("damage_pct", 0) / 100)
        magic *= (1 + passive.get("magic_pct", 0) / 100)
        hp = (base_stats["hp"] + alloc_bonus["hp"] + equip.get("max_hp", 0)
              + 30 * _safe_int(upgrades.get("vitality", 0)))
        hp *= (1 + passive.get("hp_pct", 0) / 100)
        hp *= (1 + float(guild_buff.get("hp_pct", 0) or 0) / 100)
        speed = (base_stats["speed"] + alloc_bonus["speed"] + equip.get("speed", 0))
        speed *= (1 + equip.get("speed_pct", 0) / 100)
        speed *= (1 + float(guild_buff.get("speed_pct", 0) or 0) / 100)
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
            "speed": round(min(speed, 430), 2),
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
        "passive_stats": {
            **passive_skill_stats(class_id, level),
            # Pet phượng hoàng/dơi cộng hồi sinh + hút máu vào bị động trong trận.
            "lifesteal_pct": round(
                passive_skill_stats(class_id, level).get("lifesteal_pct", 0)
                + companion_stats(save).get("lifesteal_pct", 0), 2),
            "revive": passive_skill_stats(class_id, level).get("revive", 0)
            + int(companion_stats(save).get("revive", 0)),
        },
        "companions": companions_payload(profile, save),
        "guild_buff": save.get("guild_buff"),
        "arena": dict(save.get("arena") or {}),
        "tower": dict(save.get("tower") or {}),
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
        "bound_inventory": dict(data["bound_inventory"]),
        "bound_pet_eggs": data["bound_pet_eggs"],
        "bound_enhancement_stones": data["bound_enhancement_stones"],
        "bound_wings": list(data["bound_wings"]),
        "unbound_wings": list(data["unbound_wings"]),
        "equipment": dict(data["equipment"]),
        "equipment_stats": equipment_stats(data),
        "weapon_type": equipped_weapon_type(data),
        "character": character_payload(profile, data),
        "enhancement_stones": data["enhancement_stones"],
        "enhancements": dict(data["enhancements"]),
        "rarities": copy.deepcopy(RARITY_INFO),
        "catalog": copy.deepcopy(SHOP_CATALOG),
        "companions": companions_payload(profile, data),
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
        bound_count = _safe_int(data["bound_inventory"].get(item_id, 0))
        entry = {**copy.deepcopy(item), "count": count,
                 "bound_count": bound_count,
                 "unbound_count": max(0, count - bound_count),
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
        "bound_inventory": dict(data["bound_inventory"]),
        "pet_eggs": data["pet_eggs"],
        "bound_pet_eggs": data["bound_pet_eggs"],
        "unbound_pet_eggs": max(0, data["pet_eggs"] - data["bound_pet_eggs"]),
        "bound_enhancement_stones": data["bound_enhancement_stones"],
        "unbound_enhancement_stones": max(
            0, data["enhancement_stones"] - data["bound_enhancement_stones"]),
        "bound_wings": list(data["bound_wings"]),
        "unbound_wings": list(data["unbound_wings"]),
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

    def add_special(kind, amount, name, rarity, item_id=None):
        loot.append({"kind": kind, "item_id": item_id, "name": name,
                     "item_kind": kind, "rarity": rarity,
                     "rarity_label": RARITY_INFO.get(rarity, {}).get("label"),
                     "rarity_color": RARITY_INFO.get(rarity, {}).get("color"),
                     "slot": None, "weapon_type": None, "amount": int(amount)})

    if mode == "hunt":
        for _ in range(max(0, boss_kills)):
            add_currency("gold", round(rng.randint(40, 110) * tier * mult), "Vàng")
            # Trứng pet rơi từ boss săn boss (sự kiện tuần tăng tỉ lệ ở tầng trên).
            if rng.random() < 0.28 + 0.04 * tier:
                add_special("egg", 1, "Trứng pet bí ẩn", "epic")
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
            # Thắng phó bản: cơ hội rơi cánh theo phẩm chất.
            if rng.random() < 0.16 + 0.03 * tier:
                wing_roll = rng.random()
                wing_id = ("wing_dragon" if wing_roll < 0.03 + 0.01 * tier else
                           "wing_void" if wing_roll < 0.16 else
                           "wing_frost" if wing_roll < 0.45 else "wing_feather")
                wing = CATALOG_BY_ID[wing_id]
                add_special("wing", 1, wing["name"], wing["rarity"], item_id=wing_id)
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
        elif entry["kind"] == "egg":
            save["pet_eggs"] = _safe_int(save.get("pet_eggs", 0)) + int(entry.get("amount", 1))
        elif entry["kind"] == "wing" and entry.get("item_id") in WING_IDS:
            wing_id = entry["item_id"]
            if wing_id in save.get("unbound_wings", []):
                # Đã có bản KHÔNG KHÓA: cánh trùng đổi thành đá + kim cương.
                save["enhancement_stones"] = _safe_int(save.get("enhancement_stones", 0)) + 10
                save["gems"] = _safe_int(save.get("gems", 0)) + 15
            else:
                # Loot boss là đồ KHÔNG KHÓA (bán được trên chợ), kể cả
                # khi đã có bản khóa mua từ shop.
                save.setdefault("unbound_wings", []).append(wing_id)
                if wing_id not in save.setdefault("owned_wings", []):
                    save["owned_wings"].append(wing_id)
                if not save.get("selected_wing"):
                    save["selected_wing"] = wing_id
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
            "bound_inventory": dict(data["bound_inventory"]),
            "bound_pet_eggs": data["bound_pet_eggs"],
            "bound_enhancement_stones": data["bound_enhancement_stones"],
            "bound_wings": list(data["bound_wings"]),
            "unbound_wings": list(data["unbound_wings"]),
            "equipment": dict(data["equipment"]),
            "equipment_stats": equipment_stats(data),
            "weapon_type": equipped_weapon_type(data),
            "character_class": data["character_class"],
            "stat_allocation": dict(data["stat_allocation"]),
            "skill_loadout": effective_skill_loadout(data, clamp_level(profile.level)),
            "enhancement_stones": data["enhancement_stones"],
            "enhancements": dict(data["enhancements"]),
            "map_progress": copy.deepcopy(data["map_progress"]),
            "pets": copy.deepcopy(data["pets"]),
            "selected_pet": data["selected_pet"],
            "pet_eggs": data["pet_eggs"],
            "owned_mounts": list(data["owned_mounts"]),
            "selected_mount": data["selected_mount"],
            "owned_wings": list(data["owned_wings"]),
            "selected_wing": data["selected_wing"],
            "wing_enhancements": dict(data["wing_enhancements"]),
            "companion_stats": companion_stats(data),
            "arena": dict(data["arena"]),
            "guild_buff": copy.deepcopy(data["guild_buff"]),
            "tower": {"best_floor": data["tower"]["best_floor"],
                      "total_runs": data["tower"]["total_runs"]},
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


# =====================================================================
# GÓI 1 — Pet + Thú cưỡi + Cánh
# =====================================================================
PET_MAX_LEVEL = 30
PET_EVOLUTION_LEVELS = (10, 20, 30)  # mốc tiến hóa: cấp 10/20/30


def _pet(pet_id, name, rarity, icon, description, skill_name, skill_desc,
         stats, visual):
    return {
        "id": pet_id, "name": name, "rarity": rarity,
        "rarity_label": RARITY_INFO[rarity]["label"],
        "rarity_color": RARITY_INFO[rarity]["color"],
        "icon": icon, "description": description,
        "skill_name": skill_name, "skill_description": skill_desc,
        "stats": stats, "visual": visual,
    }


# stats cộng cho chủ (scale theo cấp/tiến hóa); kỹ năng riêng chạy trong trận.
PETS = [
    _pet("pet_wolf", "Sói con", "common", "🐺",
         "Sói con trung thành, cắn xé kẻ thù không thương tiếc.",
         "Cắn chí mạng", "Đòn cắn của sói có tỉ lệ chí mạng cao, gây sát thương lớn.",
         {"damage_pct": 4, "crit_pct": 3, "speed_pct": 2},
         {"body": "#8d99ae", "accent": "#5a6a80", "kind": "wolf"}),
    _pet("pet_slime", "Slime xanh", "common", "🟢",
         "Slime mũm mĩm, đỡ đòn và tăng máu cho chủ.",
         "Thân mềm", "Tăng máu tối đa; thỉnh thoảng nhả cầu nhớt làm chậm quái.",
         {"max_hp": 45, "armor": 3},
         {"body": "#6fbf5a", "accent": "#3f7a2e", "kind": "slime"}),
    _pet("pet_fairy", "Tiên hoa", "rare", "🧚",
         "Tiên nhỏ xinh bay quanh chủ, rắc bụi hồi phục.",
         "Bụi tiên hồi phục", "Hồi máu cho chủ theo thời gian trong trận.",
         {"max_hp": 35, "magic": 8, "speed_pct": 3},
         {"body": "#ec7fb0", "accent": "#ffe3f0", "kind": "fairy"}),
    _pet("pet_golem", "Golem đá", "rare", "🗿",
         "Golem đá lầm lì, lá chắn sống của chủ nhân.",
         "Đỡ đòn", "Tăng giáp lớn; đấm đất gây sát thương quanh nó.",
         {"armor": 12, "max_hp": 70},
         {"body": "#8d939c", "accent": "#5f666f", "kind": "golem"}),
    _pet("pet_bat", "Dơi quỷ", "epic", "🦇",
         "Dơi quỷ hút máu kẻ thù, truyền sinh lực cho chủ.",
         "Hút máu", "Đòn đánh của dơi hút máu hồi cho chủ.",
         {"damage_pct": 8, "crit_pct": 5, "lifesteal_pct": 2},
         {"body": "#4a3a6b", "accent": "#a855f7", "kind": "bat"}),
    _pet("pet_phoenix", "Phượng hoàng nhỏ", "epic", "🔥",
         "Phượng hoàng con rực lửa, sẵn sàng tái sinh cùng chủ.",
         "Tái sinh phụ", "Khi chủ ngã xuống, phượng hoàng hồi sinh chủ 1 lần mỗi ván (25% máu).",
         {"damage_pct": 9, "max_hp": 55, "magic": 10, "revive": 1},
         {"body": "#e8762d", "accent": "#ffd94d", "kind": "phoenix"}),
    _pet("pet_unicorn", "Kỳ lân con", "legendary", "🦄",
         "Kỳ lân con mang lại may mắn và tốc độ thần thánh.",
         "Hào quang may mắn", "Tăng vàng nhặt được và tốc độ; sừng sáng đánh lan nhẹ.",
         {"speed_pct": 8, "gold_pct": 15, "max_hp": 80, "magic": 12},
         {"body": "#f5eefc", "accent": "#ec7fb0", "kind": "unicorn"}),
    _pet("pet_dragon", "Rồng con hoàng kim", "legendary", "🐉",
         "Rồng con dòng dõi hoàng kim, phun lửa thiêu rụi bầy quái.",
         "Phun lửa diện rộng", "Phun lửa AoE vào cụm quái, thiêu đốt theo thời gian.",
         {"damage_pct": 15, "max_hp": 100, "armor": 6, "crit_pct": 5},
         {"body": "#b91c1c", "accent": "#fbbf24", "kind": "dragon"}),
]
PET_BY_ID = {p["id"]: p for p in PETS}
PET_IDS = [p["id"] for p in PETS]
# Tỉ lệ ấp trứng theo phẩm chất (server quay).
PET_EGG_RARITY_WEIGHTS = {"common": 55, "rare": 28, "epic": 13, "legendary": 4}
PET_EGG_PRICE_GEMS = 80


def pet_evolution_stage(level: int) -> int:
    """0 = thường, 1/2/3 = tiến hóa tại cấp 10/20/30."""
    return sum(1 for milestone in PET_EVOLUTION_LEVELS if level >= milestone)


def pet_stat_multiplier(level: int) -> float:
    stage = pet_evolution_stage(level)
    return (1 + 0.05 * (max(1, level) - 1)) * (1 + 0.22 * stage)


def pet_xp_needed(level: int) -> int:
    """XP cần để lên cấp tiếp theo (xp lưu là tiến độ trong cấp hiện tại)."""
    return 80 + max(1, level) * 35


def pet_effective_stats(pet_id: str, level: int) -> dict:
    pet = PET_BY_ID.get(pet_id)
    if not pet:
        return {}
    mult = pet_stat_multiplier(level)
    out = {}
    for key, value in pet["stats"].items():
        if key == "revive":
            out[key] = value
        else:
            out[key] = round(value * mult, 2)
    return out


def pet_payload_entry(save: dict, pet: dict) -> dict:
    state = (save.get("pets") or {}).get(pet["id"])
    entry = copy.deepcopy(pet)
    entry["owned"] = state is not None
    entry["selected"] = save.get("selected_pet") == pet["id"]
    if state:
        level = state["level"]
        entry["level"] = level
        entry["xp"] = state["xp"]
        entry["xp_needed"] = pet_xp_needed(level) if level < PET_MAX_LEVEL else None
        entry["shards"] = state["shards"]
        entry["evolution_stage"] = pet_evolution_stage(level)
        entry["effective_stats"] = pet_effective_stats(pet["id"], level)
    else:
        entry["level"] = 0
        entry["xp"] = 0
        entry["xp_needed"] = pet_xp_needed(1)
        entry["shards"] = 0
        entry["evolution_stage"] = 0
        entry["effective_stats"] = pet_effective_stats(pet["id"], 1)
    return entry


def wing_enhancement_level(save: dict, wing_id: str) -> int:
    return min(MAX_ENHANCEMENT,
               _safe_int((save.get("wing_enhancements") or {}).get(wing_id, 0)))


def wing_effective_stats(save: dict, item: dict) -> dict:
    level = wing_enhancement_level(save, item["id"])
    multiplier = 1 + ENHANCEMENT_STAT_BONUS * level
    return {key: round(value * multiplier, 2)
            for key, value in (item.get("stats") or {}).items()}


def companion_stats(save: dict) -> dict:
    """Tổng chỉ số cộng từ pet đang chọn + thú cưỡi + cánh (đã gồm đập +N)."""
    totals = {"damage_pct": 0, "max_hp": 0, "crit_pct": 0, "speed_pct": 0,
              "gold_pct": 0, "aoe_pct": 0, "armor": 0, "magic": 0,
              "range": 0, "speed": 0, "damage": 0, "lifesteal_pct": 0,
              "revive": 0}
    pet_id = save.get("selected_pet")
    pet_state = (save.get("pets") or {}).get(pet_id) if pet_id else None
    if pet_id in PET_BY_ID and pet_state:
        for key, value in pet_effective_stats(pet_id, pet_state["level"]).items():
            if key in totals:
                totals[key] = round(totals[key] + value, 2)
    mount = CATALOG_BY_ID.get(save.get("selected_mount") or "")
    if mount and mount["kind"] == "mount":
        for key, value in (mount.get("stats") or {}).items():
            if key in totals:
                totals[key] = round(totals[key] + value, 2)
    wing = CATALOG_BY_ID.get(save.get("selected_wing") or "")
    if wing and wing["kind"] == "wing":
        for key, value in wing_effective_stats(save, wing).items():
            if key in totals:
                totals[key] = round(totals[key] + value, 2)
    return totals


def companions_payload(profile: PlayerProfile, save: dict | None = None) -> dict:
    if save is None:
        save = ensure_save_data(profile)
    mounts = []
    for mount_id in MOUNT_IDS:
        item = CATALOG_BY_ID[mount_id]
        mounts.append({**copy.deepcopy(item),
                       "owned": mount_id in save["owned_mounts"],
                       "selected": save.get("selected_mount") == mount_id})
    wings = []
    for wing_id in WING_IDS:
        item = CATALOG_BY_ID[wing_id]
        level = wing_enhancement_level(save, wing_id)
        entry = {**copy.deepcopy(item),
                 "owned": wing_id in save["owned_wings"],
                 "bound": wing_id in save["bound_wings"],
                 "unbound": wing_id in save["unbound_wings"],
                 "selected": save.get("selected_wing") == wing_id,
                 "enhancement_level": level,
                 "display_name": item["name"] + (f" +{level}" if level else ""),
                 "base_stats": dict(item.get("stats") or {}),
                 "stats": wing_effective_stats(save, item)}
        if level < MAX_ENHANCEMENT:
            nxt = dict(save)
            nxt["wing_enhancements"] = {**save["wing_enhancements"], wing_id: level + 1}
            entry["next_stats"] = wing_effective_stats(nxt, item)
        wings.append(entry)
    selected_pet = None
    if save.get("selected_pet") in PET_BY_ID:
        selected_pet = pet_payload_entry(save, PET_BY_ID[save["selected_pet"]])
    return {
        "pets": [pet_payload_entry(save, pet) for pet in PETS],
        "selected_pet": selected_pet,
        "pet_eggs": save["pet_eggs"],
        "bound_pet_eggs": save["bound_pet_eggs"],
        "unbound_pet_eggs": max(0, save["pet_eggs"] - save["bound_pet_eggs"]),
        "bound_enhancement_stones": save["bound_enhancement_stones"],
        "unbound_enhancement_stones": max(
            0, save["enhancement_stones"] - save["bound_enhancement_stones"]),
        "bound_wings": list(save["bound_wings"]),
        "unbound_wings": list(save["unbound_wings"]),
        "egg_price_gems": PET_EGG_PRICE_GEMS,
        "egg_rarity_weights": dict(PET_EGG_RARITY_WEIGHTS),
        "mounts": mounts,
        "selected_mount": save.get("selected_mount"),
        "wings": wings,
        "selected_wing": save.get("selected_wing"),
        "companion_stats": companion_stats(save),
        "enhancement_stones": save["enhancement_stones"],
        "max_enhancement": MAX_ENHANCEMENT,
        "pet_max_level": PET_MAX_LEVEL,
        "gems": save["gems"],
        "bank_gold": profile.bank_gold,
        "rarities": copy.deepcopy(RARITY_INFO),
    }


def hatch_pet_egg(save: dict, rng=None) -> dict:
    """Ấp 1 trứng: server quay phẩm chất rồi quay pet trong phẩm chất đó.

    Pet trùng chuyển thành mảnh + XP cho pet đó. Raise ValueError nếu hết trứng.
    """
    rng = rng or random
    if _safe_int(save.get("pet_eggs", 0)) <= 0:
        raise ValueError("Bạn không còn trứng pet nào. Mua trứng bằng kim cương hoặc săn boss để rơi trứng.")
    save["pet_eggs"] -= 1
    # Tiêu hao đồ KHÓA trước để giữ đồ không khóa bán được trên chợ.
    if _safe_int(save.get("bound_pet_eggs", 0)) > 0:
        save["bound_pet_eggs"] -= 1
    total = sum(PET_EGG_RARITY_WEIGHTS.values())
    roll = rng.random() * total
    rarity = "common"
    for name, weight in PET_EGG_RARITY_WEIGHTS.items():
        roll -= weight
        if roll <= 0:
            rarity = name
            break
    candidates = [p for p in PETS if p["rarity"] == rarity]
    pet = candidates[rng.randrange(len(candidates))]
    pets = save.setdefault("pets", {})
    duplicate = pet["id"] in pets
    shards_gained = 0
    if duplicate:
        shards_gained = {"common": 5, "rare": 10, "epic": 20, "legendary": 40}[rarity]
        pets[pet["id"]]["shards"] = _safe_int(pets[pet["id"]].get("shards", 0)) + shards_gained
        grant_pet_xp(save, 60 + shards_gained * 4)
    else:
        pets[pet["id"]] = {"level": 1, "xp": 0, "shards": 0}
        if not save.get("selected_pet"):
            save["selected_pet"] = pet["id"]
    return {
        "pet": pet_payload_entry(save, pet),
        "duplicate": duplicate,
        "shards_gained": shards_gained,
        "eggs_remaining": save["pet_eggs"],
    }


def grant_pet_xp(save: dict, amount: int) -> dict | None:
    """Cộng XP cho pet đang chọn; trả thông tin lên cấp/tiến hóa (nếu có pet)."""
    pet_id = save.get("selected_pet")
    state = (save.get("pets") or {}).get(pet_id) if pet_id else None
    if not state or amount <= 0:
        return None
    level_before = state["level"]
    stage_before = pet_evolution_stage(level_before)
    if state["level"] < PET_MAX_LEVEL:
        state["xp"] = _safe_int(state.get("xp", 0)) + int(amount)
        while state["level"] < PET_MAX_LEVEL and state["xp"] >= pet_xp_needed(state["level"]):
            state["xp"] -= pet_xp_needed(state["level"])
            state["level"] += 1
        if state["level"] >= PET_MAX_LEVEL:
            state["xp"] = 0
    return {
        "pet_id": pet_id,
        "pet_name": PET_BY_ID[pet_id]["name"],
        "xp_gained": int(amount),
        "level_before": level_before,
        "level": state["level"],
        "levels_gained": state["level"] - level_before,
        "evolved": pet_evolution_stage(state["level"]) > stage_before,
        "evolution_stage": pet_evolution_stage(state["level"]),
    }


def pet_xp_for_run(kills: int, wave: int, boss_kills: int, won: bool) -> int:
    return max(0, kills // 2 + wave * 6 + boss_kills * 45 + (60 if won else 0))


# =====================================================================
# GÓI 2 — Đấu trường PvP (ELO) + buff bang hội
# =====================================================================
ARENA_DAILY_LIMIT = 10
ARENA_BASE_RATING = 1000


def elo_expected(rating_a: int, rating_b: int) -> float:
    return 1.0 / (1.0 + 10 ** ((rating_b - rating_a) / 400.0))


def elo_change(rating: int, opponent_rating: int, won: bool, k: int = 32) -> int:
    expected = elo_expected(rating, opponent_rating)
    return round(k * ((1.0 if won else 0.0) - expected))


def arena_rewards(won: bool, opponent_level: int, opponent_rating: int) -> dict:
    if won:
        return {
            "gold": 150 + opponent_level * 12 + max(0, opponent_rating - 1000) // 10,
            "gems": 6 + opponent_level // 6,
            "stones": 2 + opponent_level // 10,
        }
    return {"gold": 40 + opponent_level * 3, "gems": 0, "stones": 0}


def refresh_arena_day(save: dict) -> dict:
    arena = save["arena"]
    today = today_vn_str()
    if arena.get("date") != today:
        arena["date"] = today
        arena["matches_today"] = 0
    return arena


def guild_buff_for_level(level: int) -> dict:
    """Buff bang theo cấp bang: mỗi cấp +1% dame/máu, +0.5% tốc (tối đa cấp 10)."""
    level = max(1, min(10, int(level or 1)))
    return {
        "damage_pct": float(level),
        "hp_pct": float(level),
        "speed_pct": round(level * 0.5, 1),
    }


def guild_level_for_points(points: int) -> int:
    thresholds = [0, 500, 1500, 3500, 7000, 12000, 20000, 32000, 50000, 80000]
    level = 1
    for idx, threshold in enumerate(thresholds, start=1):
        if points >= threshold:
            level = idx
    return level


# =====================================================================
# GÓI 3 — Boss thế giới (lịch giờ VN) + sự kiện + điểm danh + tháp
# =====================================================================
VN_TZ = timezone(timedelta(hours=7))
WORLD_BOSS_HOURS = (9, 13, 19, 21)  # giờ Việt Nam
WORLD_BOSS_DURATION_MINUTES = 30
WORLD_BOSS_NAMES = {
    9: "Cự Nhân Bình Minh", 13: "Rồng Cát Giữa Trưa",
    19: "Chúa Tể Hoàng Hôn", 21: "Ma Vương Nửa Đêm",
}
WORLD_BOSS_BASE_HP = 2_000_000
GUILD_BOSS_BASE_HP = 800_000


def today_vn_str(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    return now.astimezone(VN_TZ).date().isoformat()


def world_boss_schedule(now: datetime | None = None) -> dict:
    """Lịch boss thế giới: hàm thuần, test được.

    Trả đợt đang diễn ra (nếu trong khung giờ) và đợt kế tiếp, theo giờ VN.
    """
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)
    now_vn = now.astimezone(VN_TZ)
    slots = []
    for day_offset in (-1, 0, 1, 2):
        day = (now_vn + timedelta(days=day_offset)).date()
        for hour in WORLD_BOSS_HOURS:
            start_vn = datetime(day.year, day.month, day.day, hour, tzinfo=VN_TZ)
            slots.append({
                "slot_key": f"{day.isoformat()}T{hour:02d}",
                "boss_name": WORLD_BOSS_NAMES[hour],
                "starts_at": start_vn.astimezone(timezone.utc),
                "ends_at": (start_vn + timedelta(minutes=WORLD_BOSS_DURATION_MINUTES)).astimezone(timezone.utc),
                "hour_vn": hour,
            })
    slots.sort(key=lambda s: s["starts_at"])
    active = None
    next_slot = None
    previous = None
    for slot in slots:
        if slot["starts_at"] <= now < slot["ends_at"]:
            active = slot
        elif slot["starts_at"] > now and next_slot is None:
            next_slot = slot
        elif slot["ends_at"] <= now:
            previous = slot
    return {"active": active, "next": next_slot, "previous": previous,
            "hours_vn": list(WORLD_BOSS_HOURS),
            "duration_minutes": WORLD_BOSS_DURATION_MINUTES}


def world_boss_hp_for_slot(slot_key: str) -> int:
    hour = int(slot_key[-2:]) if slot_key[-2:].isdigit() else 19
    scale = {9: 0.8, 13: 1.0, 19: 1.3, 21: 1.6}.get(hour, 1.2)
    return round(WORLD_BOSS_BASE_HP * scale)


def guild_boss_hp(guild_level: int, member_count: int) -> int:
    return round(GUILD_BOSS_BASE_HP * (1 + 0.25 * (max(1, guild_level) - 1))
                 * (1 + 0.15 * max(0, member_count - 1)))


GUILD_BOSS_NAMES = ["Quỷ Vương Hang Sâu", "Cự Xà Đầm Lầy", "Người Đá Cổ Đại",
                    "Nữ Hoàng Bóng Tối", "Rồng Lửa Hầm Ngục"]


def guild_boss_name_for_date(date_str: str) -> str:
    seed = int(hashlib.sha256(date_str.encode()).hexdigest()[:8], 16)
    return GUILD_BOSS_NAMES[seed % len(GUILD_BOSS_NAMES)]


def damage_cap(duration_seconds: int, final_damage: float) -> int:
    """Trần sát thương hợp lý cho 1 lượt đánh boss/PvP (chống nộp số ảo)."""
    duration = max(1, min(int(duration_seconds or 0), 1800))
    dps_cap = max(600.0, float(final_damage or 0) * 9.0)
    return int(duration * dps_cap) + 5000


def world_boss_reward(rank: int, damage: int, defeated: bool) -> dict:
    """Thưởng boss thế giới theo hạng sát thương."""
    if damage <= 0:
        return {"gold": 0, "gems": 0, "stones": 0, "eggs": 0, "wing": None}
    if not defeated:
        return {"gold": min(800, 100 + damage // 5000), "gems": 2,
                "stones": 2, "eggs": 0, "wing": None}
    table = [
        (1, {"gold": 8000, "gems": 150, "stones": 60, "eggs": 3, "wing": "wing_dragon"}),
        (3, {"gold": 5000, "gems": 100, "stones": 40, "eggs": 2, "wing": "wing_void"}),
        (10, {"gold": 3000, "gems": 60, "stones": 25, "eggs": 1, "wing": "wing_frost"}),
        (50, {"gold": 1500, "gems": 30, "stones": 12, "eggs": 1, "wing": None}),
    ]
    for max_rank, reward in table:
        if rank <= max_rank:
            return dict(reward)
    return {"gold": 700, "gems": 12, "stones": 6, "eggs": 0, "wing": None}


def guild_boss_reward(damage: int, total_damage: int, defeated: bool) -> dict:
    if damage <= 0 or total_damage <= 0:
        return {"gold": 0, "gems": 0, "stones": 0, "eggs": 0}
    share = damage / total_damage
    if not defeated:
        return {"gold": round(200 + 800 * share), "gems": 2, "stones": 2, "eggs": 0}
    return {
        "gold": round(800 + 6000 * share),
        "gems": round(10 + 80 * share),
        "stones": round(5 + 45 * share),
        "eggs": 1 if share >= 0.15 else 0,
    }


# Sự kiện tuần: luôn có 1 sự kiện săn boss nhân thưởng đá/kim cương.
def weekly_event(now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    now_vn = now.astimezone(VN_TZ)
    monday = now_vn.date() - timedelta(days=now_vn.weekday())
    sunday = monday + timedelta(days=6)
    return {
        "id": "boss_hunt_week",
        "name": "Tuần lễ Săn Boss",
        "description": "Săn Boss nhận x2 đá cường hóa và x2 kim cương từ đồ rơi, trứng pet rơi nhiều hơn.",
        "starts_on": monday.isoformat(),
        "ends_on": sunday.isoformat(),
        "hunt_stones_multiplier": 2,
        "hunt_gems_multiplier": 2,
        "active": True,
    }


# Điểm danh 7 ngày: quà tăng dần, ngày 7 có trứng pet.
CHECKIN_REWARDS = [
    {"day": 1, "gold": 200, "gems": 0, "stones": 0, "eggs": 0},
    {"day": 2, "gold": 300, "gems": 10, "stones": 0, "eggs": 0},
    {"day": 3, "gold": 400, "gems": 0, "stones": 8, "eggs": 0},
    {"day": 4, "gold": 600, "gems": 20, "stones": 0, "eggs": 0},
    {"day": 5, "gold": 800, "gems": 0, "stones": 15, "eggs": 0},
    {"day": 6, "gold": 1000, "gems": 40, "stones": 0, "eggs": 0},
    {"day": 7, "gold": 2000, "gems": 80, "stones": 30, "eggs": 1},
]


def checkin_payload(save: dict) -> dict:
    checkin = save["checkin"]
    today = today_vn_str()
    claimed_today = checkin.get("last_date") == today
    next_day = checkin.get("day", 0) % 7 + 1
    return {
        "day": checkin.get("day", 0),
        "next_day": next_day,
        "can_claim": not claimed_today,
        "claimed_today": claimed_today,
        "rewards": copy.deepcopy(CHECKIN_REWARDS),
    }


def claim_checkin(save: dict) -> dict:
    checkin = save["checkin"]
    today = today_vn_str()
    if checkin.get("last_date") == today:
        raise ValueError("Bạn đã điểm danh hôm nay rồi")
    day = checkin.get("day", 0) % 7 + 1
    checkin["day"] = day
    checkin["last_date"] = today
    return dict(CHECKIN_REWARDS[day - 1])


def tower_rewards(floor: int, kills: int) -> dict:
    floor = max(0, int(floor or 0))
    return {
        "gold": floor * 90 + floor * floor * 6 + kills * 2,
        "xp": floor * 55 + kills * 3,
        "gems": floor // 3,
        "stones": floor // 2,
        "eggs": 1 if floor >= 15 else 0,
    }


# =====================================================================
# CHỢ THẾ GIỚI — rao bán đồ giữa người chơi (ký gửi, phí 5%, hạn 7 ngày)
# =====================================================================
MARKET_FEE_PCT = 5
MARKET_MAX_ACTIVE_LISTINGS = 20
MARKET_LISTING_DAYS = 7
MARKET_PRICE_LIMITS = {"gold": (1, 10_000_000), "gems": (1, 100_000)}
MARKET_CATEGORIES = {
    "weapon": "Vũ khí", "armor": "Giáp", "charm": "Bùa",
    "consumable": "Tiêu hao", "egg": "Trứng pet", "wing": "Cánh",
    "stone": "Đá cường hóa",
}
# Đá cường hóa không nằm trong SHOP_CATALOG (shop bán theo gói x5 cộng
# thẳng vào save_data.enhancement_stones) nên định nghĩa riêng cho chợ.
MARKET_STONE_ITEM = {
    "id": "enhancement_stone", "kind": "material", "name": "Đá cường hóa",
    "description": "Đá dùng để đập trang bị/cánh lên +N. Kiếm từ phó bản Săn Boss.",
    "rarity": "rare",
}


def market_item_info(item_id: str) -> dict | None:
    """Thông tin hiển thị của món bán được trên chợ; None nếu không bán được.

    Bán được: trang bị (vũ khí/giáp/bùa), tiêu hao, trứng pet, cánh,
    đá cường hóa. Không bán pet/thú cưỡi/skin/hiệu ứng/nâng cấp.
    """
    if item_id == "enhancement_stone":
        item = dict(MARKET_STONE_ITEM)
        category, icon = "stone", "⛏"
    else:
        catalog_item = CATALOG_BY_ID.get(item_id)
        if catalog_item is None:
            return None
        item = copy.deepcopy(catalog_item)
        kind = item.get("kind")
        if kind == "equipment":
            category = item.get("slot")  # weapon|armor|charm
            icon = {"sword": "⚔", "bow": "🏹", "staff": "🔮"}.get(
                item.get("weapon_type"), "🛡" if category == "armor" else "✨")
        elif kind == "consumable":
            category, icon = "consumable", "🧪"
        elif kind == "wing":
            category, icon = "wing", "🪽"
        elif item_id == "pet_egg":
            category, icon = "egg", "🥚"
        else:
            return None
    rarity = item.get("rarity") or "common"
    return {
        "id": item["id"], "name": item["name"],
        "description": item.get("description", ""),
        "kind": item.get("kind"), "category": category,
        "category_label": MARKET_CATEGORIES.get(category, category),
        "icon": icon, "rarity": rarity,
        "rarity_label": RARITY_INFO.get(rarity, {}).get("label", rarity),
        "rarity_color": RARITY_INFO.get(rarity, {}).get("color", "#4ade80"),
        "slot": item.get("slot"), "weapon_type": item.get("weapon_type"),
        "base_stats": dict(item.get("stats") or {}),
        "heal_pct": item.get("heal_pct"),
    }


def market_owned_count(save: dict, item_id: str) -> int:
    if item_id == "enhancement_stone":
        return _safe_int(save.get("enhancement_stones", 0))
    if item_id == "pet_egg":
        return _safe_int(save.get("pet_eggs", 0))
    item = CATALOG_BY_ID.get(item_id)
    if item is not None and item.get("kind") == "wing":
        return 1 if item_id in (save.get("owned_wings") or []) else 0
    return _safe_int((save.get("inventory") or {}).get(item_id, 0))


def market_bound_count(save: dict, item_id: str) -> int:
    """Số lượng KHÓA (không bán được) của một món bán được trên chợ."""
    if item_id == "enhancement_stone":
        return min(_safe_int(save.get("bound_enhancement_stones", 0)),
                   _safe_int(save.get("enhancement_stones", 0)))
    if item_id == "pet_egg":
        return min(_safe_int(save.get("bound_pet_eggs", 0)),
                   _safe_int(save.get("pet_eggs", 0)))
    item = CATALOG_BY_ID.get(item_id)
    if item is not None and item.get("kind") == "wing":
        return 1 if item_id in (save.get("bound_wings") or []) else 0
    return min(_safe_int((save.get("bound_inventory") or {}).get(item_id, 0)),
               _safe_int((save.get("inventory") or {}).get(item_id, 0)))


def market_unbound_count(save: dict, item_id: str) -> int:
    """Số lượng KHÔNG KHÓA (rao bán được). Cánh tính theo bản không khóa."""
    item = CATALOG_BY_ID.get(item_id)
    if item is not None and item.get("kind") == "wing":
        return 1 if item_id in (save.get("unbound_wings") or []) else 0
    return max(0, market_owned_count(save, item_id)
               - market_bound_count(save, item_id))


def add_bound_item(save: dict, item_id: str, quantity: int) -> None:
    """Cộng đồ KHÓA (mua shop, quà điểm danh/sự kiện, seed acc full)."""
    if quantity <= 0:
        return
    if item_id == "enhancement_stone":
        save["enhancement_stones"] = _safe_int(save.get("enhancement_stones", 0)) + quantity
        save["bound_enhancement_stones"] = _safe_int(
            save.get("bound_enhancement_stones", 0)) + quantity
    elif item_id == "pet_egg":
        save["pet_eggs"] = _safe_int(save.get("pet_eggs", 0)) + quantity
        save["bound_pet_eggs"] = _safe_int(save.get("bound_pet_eggs", 0)) + quantity
    else:
        item = CATALOG_BY_ID.get(item_id)
        if item is not None and item.get("kind") == "wing":
            if item_id not in save.setdefault("bound_wings", []):
                save["bound_wings"].append(item_id)
            if item_id not in save.setdefault("owned_wings", []):
                save["owned_wings"].append(item_id)
        else:
            save["inventory"][item_id] = _safe_int(
                save["inventory"].get(item_id, 0)) + quantity
            save.setdefault("bound_inventory", {})[item_id] = _safe_int(
                save["bound_inventory"].get(item_id, 0)) + quantity


def spend_bound_first(save: dict, item_id: str, quantity: int = 1) -> None:
    """Ghi nhận tiêu hao: trừ phần KHÓA trước, giữ đồ không khóa để bán.

    Chỉ trừ bộ đếm khóa; tổng số lượng do caller trừ như cũ.
    """
    if quantity <= 0:
        return
    if item_id == "enhancement_stone":
        save["bound_enhancement_stones"] = max(
            0, _safe_int(save.get("bound_enhancement_stones", 0)) - quantity)
    elif item_id == "pet_egg":
        save["bound_pet_eggs"] = max(
            0, _safe_int(save.get("bound_pet_eggs", 0)) - quantity)
    else:
        bound = save.setdefault("bound_inventory", {})
        remaining = _safe_int(bound.get(item_id, 0)) - quantity
        if remaining > 0:
            bound[item_id] = remaining
        else:
            bound.pop(item_id, None)


def market_enhancement_of(save: dict, item_id: str) -> int:
    item = CATALOG_BY_ID.get(item_id)
    if item is None:
        return 0
    if item.get("kind") == "wing":
        return wing_enhancement_level(save, item_id)
    if item.get("kind") == "equipment":
        return enhancement_level(save, item_id)
    return 0


def _market_scaled_stats(info: dict, enhancement_level_value: int) -> dict:
    multiplier = 1 + ENHANCEMENT_STAT_BONUS * max(0, enhancement_level_value)
    return {key: round(value * multiplier, 2)
            for key, value in (info.get("base_stats") or {}).items()}


def market_deduct_item(save: dict, item_id: str, quantity: int) -> int:
    """Trừ đồ KHÔNG KHÓA khỏi túi khi ký gửi; trả cấp đập +N ghi vào tin.

    Đồ KHÓA không bán được. Raise ValueError (tiếng Việt) nếu phần
    không khóa không đủ / đồ đang mặc duy nhất.
    Hệ đập là theo LOẠI đồ: bán hết số lượng đang có thì cấp đập chuyển
    theo tin (xóa khỏi người bán); còn giữ lại ít nhất 1 món thì cấp đập
    vẫn ở lại với món còn lại.
    """
    info = market_item_info(item_id)
    if info is None:
        raise ValueError("Món này không rao bán được trên chợ thế giới")
    owned = market_owned_count(save, item_id)
    bound = market_bound_count(save, item_id)
    unbound = market_unbound_count(save, item_id)
    if unbound < quantity:
        if bound > 0 and owned >= quantity:
            raise ValueError(
                f"{info['name']} của bạn có {bound} món KHÓA (mua shop/quà/seed — "
                f"không bán được) và {unbound} món không khóa; "
                f"chỉ rao bán được tối đa {unbound} món không khóa")
        raise ValueError(
            f"Bạn chỉ có {unbound} x {info['name']} không khóa "
            f"(tổng {owned}, khóa {bound}), không đủ {quantity} để rao bán")
    level = market_enhancement_of(save, item_id)
    category = info["category"]
    if category in EQUIPMENT_SLOTS:
        equipped_id = (save.get("equipment") or {}).get(category)
        # Đang mặc coi như mặc bản KHÓA trước: còn bản khóa thì bán hết
        # phần không khóa vẫn được. Chỉ chặn khi món đang mặc là bản
        # không khóa duy nhất còn lại.
        if equipped_id == item_id and bound == 0 and quantity >= owned:
            raise ValueError(
                f"{info['name']} đang được trang bị và là món duy nhất — "
                "hãy tháo trang bị trước khi rao bán")
        remaining = owned - quantity
        if remaining > 0:
            save["inventory"][item_id] = remaining
        else:
            save["inventory"].pop(item_id, None)
            save["enhancements"].pop(item_id, None)
    elif category == "wing":
        if save.get("selected_wing") == item_id and bound == 0:
            raise ValueError(
                f"{info['name']} đang được đeo — hãy tháo cánh (chọn cánh khác) "
                "trước khi rao bán")
        save["unbound_wings"] = [w for w in save["unbound_wings"] if w != item_id]
        if bound == 0:
            save["owned_wings"] = [w for w in save["owned_wings"] if w != item_id]
            save["wing_enhancements"].pop(item_id, None)
    elif category == "egg":
        save["pet_eggs"] = owned - quantity
    elif category == "stone":
        save["enhancement_stones"] = owned - quantity
    else:  # consumable
        remaining = owned - quantity
        if remaining > 0:
            save["inventory"][item_id] = remaining
        else:
            save["inventory"].pop(item_id, None)
    return level


def market_grant_item(save: dict, item_id: str, quantity: int,
                      enhancement_level_value: int = 0) -> None:
    """Cộng đồ KHÔNG KHÓA vào túi (mua chợ/hủy/hết hạn/admin gỡ).

    Đồ mua từ chợ vẫn không khóa, bán lại được. Cấp đập nhận =
    max(cấp của tin, cấp người nhận đã có cho món đó). Cánh nhận bản
    không khóa riêng, kể cả khi đã có bản khóa.
    """
    info = market_item_info(item_id)
    if info is None or quantity <= 0:
        return
    category = info["category"]
    level = max(0, min(MAX_ENHANCEMENT, _safe_int(enhancement_level_value)))
    if category in EQUIPMENT_SLOTS:
        save["inventory"][item_id] = _safe_int(
            save["inventory"].get(item_id, 0)) + quantity
        merged = max(level, enhancement_level(save, item_id))
        if merged > 0:
            save["enhancements"][item_id] = merged
    elif category == "wing":
        if item_id not in save.setdefault("unbound_wings", []):
            save["unbound_wings"].append(item_id)
        if item_id not in save["owned_wings"]:
            save["owned_wings"] = list(save["owned_wings"]) + [item_id]
        merged = max(level, wing_enhancement_level(save, item_id))
        if merged > 0:
            save["wing_enhancements"][item_id] = merged
    elif category == "egg":
        save["pet_eggs"] = _safe_int(save.get("pet_eggs", 0)) + quantity
    elif category == "stone":
        save["enhancement_stones"] = _safe_int(
            save.get("enhancement_stones", 0)) + quantity
    else:  # consumable
        save["inventory"][item_id] = _safe_int(
            save["inventory"].get(item_id, 0)) + quantity


def market_fee(total_price: int) -> int:
    return (max(0, int(total_price)) * MARKET_FEE_PCT) // 100


def _market_now(now: datetime | None = None) -> datetime:
    now = now or datetime.now(timezone.utc)
    return now if now.tzinfo is not None else now.replace(tzinfo=timezone.utc)


def _market_aware(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def market_listing_payload(listing, seller: User | None = None,
                           viewer_id: int | None = None,
                           now: datetime | None = None) -> dict:
    info = market_item_info(listing.item_id) or {
        "id": listing.item_id, "name": listing.item_id, "description": "",
        "kind": None, "category": listing.category,
        "category_label": MARKET_CATEGORIES.get(listing.category, listing.category),
        "icon": "📦", "rarity": "common", "rarity_label": "Xanh lá",
        "rarity_color": "#4ade80", "slot": None, "weapon_type": None,
        "base_stats": {}, "heal_pct": None,
    }
    level = _safe_int(listing.enhancement_level)
    expires_at = _market_aware(listing.expires_at)
    seconds_left = None
    if expires_at is not None:
        seconds_left = max(0, int((expires_at - _market_now(now)).total_seconds()))
    total = int(listing.unit_price) * int(listing.quantity)
    return {
        "id": listing.id,
        "item_id": listing.item_id,
        "item": {**info, "stats": _market_scaled_stats(info, level)},
        "display_name": info["name"] + (f" +{level}" if level else ""),
        "category": listing.category,
        "category_label": info["category_label"],
        "quantity": int(listing.quantity),
        "enhancement_level": level,
        "currency": listing.currency,
        "unit_price": int(listing.unit_price),
        "total_price": total,
        "fee_preview": market_fee(total),
        "seller_received_preview": total - market_fee(total),
        "status": listing.status,
        "is_mine": viewer_id is not None and viewer_id == listing.seller_id,
        "seller": {
            "id": listing.seller_id,
            "username": seller.username if seller else "",
            "display_name": seller.display_name if seller else "Người chơi",
            "avatar_color": seller.avatar_color if seller else "#7c3aed",
            "is_demo": bool(seller.is_demo) if seller else False,
        },
        "created_at": _iso(listing.created_at),
        "expires_at": _iso(listing.expires_at),
        "seconds_remaining": seconds_left,
        "sold_at": _iso(listing.sold_at),
    }


def market_transaction_payload(tx, viewer_id: int | None = None) -> dict:
    info = market_item_info(tx.item_id)
    level = _safe_int(tx.enhancement_level)
    name = info["name"] if info else tx.item_id
    role = None
    if viewer_id is not None:
        if viewer_id == tx.buyer_id:
            role = "bought"
        elif viewer_id == tx.seller_id:
            role = "sold"
    return {
        "id": tx.id,
        "listing_id": tx.listing_id,
        "item_id": tx.item_id,
        "item": ({**info, "stats": _market_scaled_stats(info, level)}
                 if info else None),
        "display_name": name + (f" +{level}" if level else ""),
        "quantity": int(tx.quantity),
        "enhancement_level": level,
        "currency": tx.currency,
        "unit_price": int(tx.unit_price),
        "total_price": int(tx.total_price),
        "fee": int(tx.fee),
        "seller_received": int(tx.seller_received),
        "role": role,
        "seller": {"id": tx.seller_id, "username": tx.seller_username,
                   "display_name": tx.seller_display_name},
        "buyer": {"id": tx.buyer_id, "username": tx.buyer_username,
                  "display_name": tx.buyer_display_name},
        "created_at": _iso(tx.created_at),
    }


def _market_lock(stmt, db: Session):
    """Khóa dòng khi DB hỗ trợ (PostgreSQL); SQLite test bỏ qua."""
    bind = db.get_bind()
    if bind is not None and bind.dialect.name != "sqlite":
        return stmt.with_for_update()
    return stmt


def expire_market_listings(db: Session, now: datetime | None = None) -> int:
    """Xử lý lười tin hết hạn: trả đồ về túi người bán, status=expired.

    Chỉ flush, caller tự commit. Trả số tin đã hết hạn.
    """
    now = _market_now(now)
    stmt = _market_lock(
        select(MarketListing).where(
            MarketListing.status == "active",
            MarketListing.expires_at <= now,
        ).order_by(MarketListing.id.asc()),
        db,
    )
    expired = db.scalars(stmt).all()
    for listing in expired:
        seller = db.get(User, listing.seller_id)
        if seller is not None and seller.profile is not None:
            save = ensure_save_data(seller.profile)
            market_grant_item(save, listing.item_id, listing.quantity,
                              listing.enhancement_level)
            seller.profile.save_data = save
        listing.status = "expired"
    if expired:
        db.flush()
    return len(expired)


# Tin rao mẫu của demo players để chợ không trống khi mới mở.
# (seed_key, username demo, item_id, quantity, +N, currency, unit_price)
MARKET_DEMO_LISTINGS = [
    ("demo-market-sword-knight", "demo_arthur", "weapon_sword_knight", 1, 5, "gold", 4500),
    ("demo-market-bow-storm", "demo_kai", "weapon_bow_storm", 1, 7, "gems", 180),
    ("demo-market-staff-crystal", "demo_luna", "weapon_staff_crystal", 1, 3, "gold", 3200),
    ("demo-market-sword-kings", "demo_arthur", "weapon_sword_kings", 1, 10, "gems", 650),
    ("demo-market-armor-dragon", "demo_arthur", "armor_dragon", 1, 8, "gems", 260),
    ("demo-market-charm-wind", "demo_mira", "charm_wind", 1, 4, "gold", 2600),
    ("demo-market-potion-greater", "demo_mira", "potion_greater", 10, 0, "gold", 150),
    ("demo-market-potion-elixir", "demo_luna", "potion_elixir", 5, 0, "gems", 18),
    ("demo-market-pet-egg", "demo_kai", "pet_egg", 3, 0, "gems", 65),
    ("demo-market-wing-frost", "demo_luna", "wing_frost", 1, 6, "gems", 180),
    ("demo-market-stones", "demo_kai", "enhancement_stone", 50, 0, "gold", 120),
]


def seed_market_demo(db: Session) -> None:
    """Seed tin rao mẫu từ demo players, idempotent theo seed_key.

    Tin mẫu còn active thì gia hạn thêm 7 ngày mỗi lần seed (server
    restart) để chợ không trống; tin đã bán/hết hạn không tạo lại.
    Đồ mẫu không trừ túi demo; mua tin demo tiền về demo player.
    """
    now = _market_now()
    for seed_key, username, item_id, quantity, level, currency, unit_price in \
            MARKET_DEMO_LISTINGS:
        existing = db.scalar(
            select(MarketListing).where(MarketListing.seed_key == seed_key))
        if existing is not None:
            if existing.status == "active":
                existing.expires_at = now + timedelta(days=MARKET_LISTING_DAYS)
            continue
        seller = db.scalar(select(User).where(User.username == username))
        info = market_item_info(item_id)
        if seller is None or info is None:
            continue
        db.add(MarketListing(
            seller_id=seller.id, item_id=item_id, category=info["category"],
            quantity=quantity, enhancement_level=level, currency=currency,
            unit_price=unit_price, status="active", seed_key=seed_key,
            created_at=now, expires_at=now + timedelta(days=MARKET_LISTING_DAYS),
        ))
    db.flush()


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
    # Gói 1: toàn bộ pet cấp 30 tiến hóa max, thú cưỡi, cánh +15, trứng.
    data["pets"] = {pet_id: {"level": PET_MAX_LEVEL, "xp": 0, "shards": 99}
                    for pet_id in PET_IDS}
    data["selected_pet"] = "pet_dragon"
    data["pet_eggs"] = 99
    data["owned_mounts"] = list(MOUNT_IDS)
    data["selected_mount"] = "mount_dragon"
    data["owned_wings"] = list(WING_IDS)
    # Đồ seed acc full là đồ KHÓA (không rao bán được trên chợ).
    data["bound_inventory"] = dict(data["inventory"])
    data["bound_pet_eggs"] = data["pet_eggs"]
    data["bound_enhancement_stones"] = data["enhancement_stones"]
    data["bound_wings"] = list(WING_IDS)
    data["unbound_wings"] = []
    data["selected_wing"] = "wing_dragon"
    data["wing_enhancements"] = {wing_id: MAX_ENHANCEMENT for wing_id in WING_IDS}
    data["enhancements"] = {**data["enhancements"]}
    # Gói 2/3: điểm đấu trường cao, kỷ lục tháp, điểm danh đủ 7 ngày.
    data["arena"] = {"rating": 2500, "wins": 200, "losses": 10,
                     "date": None, "matches_today": 0}
    data["tower"] = {"best_floor": 50, "total_runs": 50, "processed_keys": []}
    data["checkin"] = {"last_date": None, "day": 7}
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

    demo_loadouts = [
        # class, pet, pet_level, mount, wing, arena_rating, tower_best
        ("fighter", "pet_dragon", 24, "mount_dragon", "wing_dragon", 1680, 32),
        ("mage", "pet_phoenix", 20, "mount_unicorn", "wing_void", 1520, 27),
        ("archer", "pet_bat", 16, "mount_snow_wolf", "wing_frost", 1380, 21),
        ("archer", "pet_fairy", 12, "mount_horse", "wing_feather", 1210, 15),
    ]
    for demo_idx, (username, display_name, color, runs) in enumerate(DEMO_PLAYERS):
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
        # Demo có lớp/pet/cưỡi/cánh/điểm đấu trường để luôn có đối thủ PvP.
        cls_id, pet_id, pet_level, mount_id, wing_id, rating, tower_best = \
            demo_loadouts[demo_idx % len(demo_loadouts)]
        demo_save = default_save_data()
        demo_save["character_class"] = cls_id
        demo_save["skill_loadout"] = default_skill_loadout(cls_id, profile.level)
        demo_save["pets"] = {pet_id: {"level": pet_level, "xp": 0, "shards": 0}}
        demo_save["selected_pet"] = pet_id
        demo_save["owned_mounts"] = [mount_id]
        demo_save["selected_mount"] = mount_id
        demo_save["owned_wings"] = [wing_id]
        demo_save["bound_wings"] = [wing_id]
        demo_save["selected_wing"] = wing_id
        demo_save["arena"] = {"rating": rating, "wins": 40, "losses": 18,
                              "date": None, "matches_today": 0}
        demo_save["tower"] = {"best_floor": tower_best, "total_runs": 12,
                              "processed_keys": []}
        profile.save_data = demo_save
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
    seed_market_demo(db)
    seed_full_account(db)
    db.commit()

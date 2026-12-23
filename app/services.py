"""Logic nghiệp vụ: seed, catalog shop, rewards, achievements, daily/quest,
serialize user/run, validate config, audit."""
import copy
import hashlib
import random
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
SKIN_IDS = ("skin_default", "skin_royal", "skin_shadow", "skin_frost",
            "skin_ember", "skin_sakura", "skin_void", "skin_dragon")
EFFECT_IDS = ("effect_fire", "effect_ice", "effect_lightning",
              "effect_poison", "effect_void", "effect_rainbow")
EQUIPMENT_SLOTS = ("weapon", "armor", "charm")
WEAPON_TYPES = ("sword", "bow", "staff")
RARITIES = ("common", "rare", "epic", "legendary")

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
          stats={"damage_pct": 8, "max_hp": 15}),
    _item("weapon_sword_knight", "equipment", "Kiếm hiệp sĩ", "Lưỡi kiếm rèn kỹ, chém nhanh và chắc tay.",
          [900], slot="weapon", weapon_type="sword", rarity="rare",
          stats={"damage_pct": 18, "max_hp": 30, "crit_pct": 3}),
    _item("weapon_sword_dragon", "equipment", "Long kiếm", "Kiếm vảy rồng, vệt chém như lửa phụt.",
          [90], currency="gems", slot="weapon", weapon_type="sword", rarity="epic",
          stats={"damage_pct": 32, "max_hp": 55, "crit_pct": 6}),
    _item("weapon_sword_kings", "equipment", "Kiếm của Vua", "Thanh kiếm huyền thoại của vị vua đầu tiên.",
          [220], currency="gems", slot="weapon", weapon_type="sword", rarity="legendary",
          stats={"damage_pct": 50, "max_hp": 90, "crit_pct": 10, "gold_pct": 10}),
    _item("weapon_bow_wood", "equipment", "Cung gỗ", "Cung bắn xa quen thuộc, tốc độ bắn nhanh.",
          [300], slot="weapon", weapon_type="bow", rarity="common",
          stats={"damage_pct": 6, "crit_pct": 4, "speed_pct": 3}),
    _item("weapon_bow_elven", "equipment", "Cung tiên tộc", "Cung nhẹ như lông, tên bay vun vút.",
          [900], slot="weapon", weapon_type="bow", rarity="rare",
          stats={"damage_pct": 15, "crit_pct": 8, "speed_pct": 6}),
    _item("weapon_bow_storm", "equipment", "Cung bão tố", "Mỗi mũi tên mang theo sấm sét.",
          [90], currency="gems", slot="weapon", weapon_type="bow", rarity="epic",
          stats={"damage_pct": 26, "crit_pct": 13, "speed_pct": 9}),
    _item("weapon_bow_sun", "equipment", "Cung mặt trời", "Tên lửa mặt trời thiêu rụi mọi bóng tối.",
          [220], currency="gems", slot="weapon", weapon_type="bow", rarity="legendary",
          stats={"damage_pct": 40, "crit_pct": 18, "speed_pct": 12, "gold_pct": 10}),
    _item("weapon_staff_oak", "equipment", "Gậy sồi", "Cầu phép nổ lan, dọn đám quái đông.",
          [300], slot="weapon", weapon_type="staff", rarity="common",
          stats={"damage_pct": 10, "aoe_pct": 10}),
    _item("weapon_staff_crystal", "equipment", "Gậy pha lê", "Pha lê khuếch đại phép thuật nổ lan.",
          [900], slot="weapon", weapon_type="staff", rarity="rare",
          stats={"damage_pct": 22, "aoe_pct": 20, "max_hp": 15}),
    _item("weapon_staff_void", "equipment", "Gậy hư không", "Cầu hư không nuốt chửng cả bầy quái.",
          [90], currency="gems", slot="weapon", weapon_type="staff", rarity="epic",
          stats={"damage_pct": 38, "aoe_pct": 35, "crit_pct": 5}),
    _item("weapon_staff_dragon", "equipment", "Gậy long thần", "Gậy khắc đầu rồng, phép nổ như núi lửa.",
          [220], currency="gems", slot="weapon", weapon_type="staff", rarity="legendary",
          stats={"damage_pct": 58, "aoe_pct": 55, "max_hp": 40, "gold_pct": 10}),
    # Giáp + bùa
    _item("armor_leather", "equipment", "Giáp da", "Giáp da nhẹ, tăng máu tối đa.",
          [250], slot="armor", rarity="common", stats={"max_hp": 25}),
    _item("armor_chain", "equipment", "Giáp xích", "Giáp xích chắc chắn của lính hoàng gia.",
          [750], slot="armor", rarity="rare", stats={"max_hp": 55, "speed_pct": 2}),
    _item("armor_dragon", "equipment", "Giáp vảy rồng", "Vảy rồng cứng hơn thép, nhẹ như lụa.",
          [80], currency="gems", slot="armor", rarity="epic",
          stats={"max_hp": 100, "damage_pct": 6}),
    _item("armor_kings", "equipment", "Giáp của Vua", "Bộ giáp truyền đời của hoàng tộc.",
          [200], currency="gems", slot="armor", rarity="legendary",
          stats={"max_hp": 160, "damage_pct": 10, "crit_pct": 5}),
    _item("charm_lucky", "equipment", "Bùa may mắn", "Tăng vàng nhặt được trong ván.",
          [350], slot="charm", rarity="common", stats={"gold_pct": 10}),
    _item("charm_wind", "equipment", "Bùa gió", "Chạy nhanh như gió, bắn cũng nhanh hơn.",
          [800], slot="charm", rarity="rare", stats={"speed_pct": 8, "crit_pct": 4}),
    _item("charm_phoenix", "equipment", "Bùa phượng hoàng", "Lửa phượng hoàng tăng mạnh sát thương.",
          [85], currency="gems", slot="charm", rarity="epic",
          stats={"damage_pct": 16, "max_hp": 30}),
    _item("charm_crown", "equipment", "Vương miện nhỏ", "Ai đeo cũng thành vua — tăng mọi chỉ số.",
          [210], currency="gems", slot="charm", rarity="legendary",
          stats={"damage_pct": 22, "max_hp": 60, "crit_pct": 8, "gold_pct": 15, "speed_pct": 6}),
    # Vật phẩm tiêu hao (dùng phím Q/E trong ván)
    _item("potion_hp", "consumable", "Bình máu", "Hồi 40% máu tối đa khi dùng (phím Q).",
          [80], rarity="common", heal_pct=40),
    _item("potion_greater", "consumable", "Bình máu lớn", "Hồi đầy máu khi dùng (phím Q).",
          [200], rarity="rare", heal_pct=100),
    _item("potion_elixir", "consumable", "Tiên dược", "Hồi đầy máu và tăng tốc chạy tạm thời (phím Q).",
          [25], currency="gems", rarity="epic", heal_pct=100),
]
CATALOG_BY_ID = {item["id"]: item for item in SHOP_CATALOG}
EQUIPMENT_IDS = [i["id"] for i in SHOP_CATALOG if i["kind"] == "equipment"]
CONSUMABLE_IDS = [i["id"] for i in SHOP_CATALOG if i["kind"] == "consumable"]


def equipped_weapon_type(save: dict) -> str:
    """Loại vũ khí đang trang bị; mặc định cung (gameplay cũ)."""
    weapon_id = (save.get("equipment") or {}).get("weapon")
    item = CATALOG_BY_ID.get(weapon_id) if weapon_id else None
    if item and item.get("weapon_type") in WEAPON_TYPES:
        return item["weapon_type"]
    return "bow"


def equipment_stats(save: dict) -> dict:
    """Tổng chỉ số từ trang bị đang mặc (frontend áp dụng khi vào ván)."""
    totals = {"damage_pct": 0, "max_hp": 0, "crit_pct": 0,
              "speed_pct": 0, "gold_pct": 0, "aoe_pct": 0}
    for item_id in (save.get("equipment") or {}).values():
        item = CATALOG_BY_ID.get(item_id) if item_id else None
        if not item:
            continue
        for key, value in (item.get("stats") or {}).items():
            if key in totals:
                totals[key] += value
    return totals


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
        items.append({**copy.deepcopy(item), "count": count,
                      "equipped": data["equipment"].get(item.get("slot")) == item_id})
    return {
        "inventory": dict(data["inventory"]),
        "items": items,
        "equipment": dict(data["equipment"]),
        "equipment_stats": equipment_stats(data),
        "weapon_type": equipped_weapon_type(data),
        "gems": data["gems"],
        "bank_gold": profile.bank_gold,
    }


# ------------------------------------------------------------- level/reward
XP_PER_LEVEL = 500


def level_for_xp(xp: int) -> int:
    return 1 + max(0, xp) // XP_PER_LEVEL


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
        loot.append({"kind": "item", "item_id": item["id"], "name": item["name"],
                     "item_kind": item["kind"], "rarity": item.get("rarity", "common"),
                     "slot": item.get("slot"), "weapon_type": item.get("weapon_type"),
                     "amount": 1})

    def add_currency(kind, amount, name):
        if amount > 0:
            loot.append({"kind": kind, "item_id": None, "name": name,
                         "item_kind": kind, "rarity": None, "slot": None,
                         "weapon_type": None, "amount": int(amount)})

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
    return loot


def grant_loot(profile: PlayerProfile, save: dict, loot: list[dict]) -> None:
    """Cộng loot vào túi đồ/số dư (save đã qua ensure_save_data)."""
    for entry in loot:
        if entry["kind"] == "gold":
            profile.bank_gold += int(entry["amount"])
        elif entry["kind"] == "gems":
            save["gems"] = _safe_int(save.get("gems", 0)) + int(entry["amount"])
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
        "level": profile.level,
        "xp": profile.xp,
        "bank_gold": profile.bank_gold,
        "gems": data["gems"],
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

"""Pydantic schemas cho request body (response trả dict theo contract)."""
import re

from pydantic import BaseModel, Field, field_validator

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,30}$")
COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")


class RegisterRequest(BaseModel):
    email: str
    username: str
    display_name: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        v = v.strip().lower()
        if not EMAIL_RE.match(v):
            raise ValueError("Email không hợp lệ")
        return v

    @field_validator("username")
    @classmethod
    def check_username(cls, v: str) -> str:
        v = v.strip()
        if not USERNAME_RE.match(v):
            raise ValueError("Username phải gồm 3-30 ký tự chữ/số/gạch dưới")
        return v

    @field_validator("display_name")
    @classmethod
    def strip_display(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Tên hiển thị không được trống")
        return v


class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class ProfilePatchRequest(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=80)
    avatar_color: str | None = None

    @field_validator("avatar_color")
    @classmethod
    def check_color(cls, v: str | None) -> str | None:
        if v is not None and not COLOR_RE.match(v):
            raise ValueError("avatar_color phải có dạng #RRGGBB")
        return v


class RunSubmitRequest(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=128)
    score: int = Field(ge=0, le=10_000_000)
    wave: int = Field(ge=1, le=200)
    kills: int = Field(ge=0, le=100_000)
    duration_seconds: int = Field(ge=0, le=86_400)
    gold_earned: int = Field(ge=0, le=1_000_000)
    towers_built: int = Field(ge=0, le=500)
    boss_kills: int = Field(ge=0, le=200)
    won: bool = False
    # Mở rộng map/độ khó/săn boss — client cũ không gửi vẫn chạy mặc định.
    mode: str = "defense"  # defense | hunt
    map_id: str = "royal_meadow"
    difficulty: str = "normal"  # easy|normal|hard|nightmare|hell
    zones_cleared: int = Field(default=0, ge=0, le=3)

    @field_validator("mode")
    @classmethod
    def check_mode(cls, v: str) -> str:
        if v not in ("defense", "hunt"):
            raise ValueError("mode phải là defense hoặc hunt")
        return v

    @field_validator("difficulty")
    @classmethod
    def check_difficulty(cls, v: str) -> str:
        if v not in ("easy", "normal", "hard", "nightmare", "hell"):
            raise ValueError("difficulty không hợp lệ")
        return v

    @field_validator("map_id")
    @classmethod
    def check_map(cls, v: str) -> str:
        v = v.strip()
        if not v or len(v) > 64:
            raise ValueError("map_id không hợp lệ")
        return v


class PurchaseRequest(BaseModel):
    item_id: str = Field(min_length=1, max_length=64)


class TopUpRequest(BaseModel):
    package_id: str = Field(min_length=1, max_length=64)
    idempotency_key: str = Field(min_length=1, max_length=128)


class EquipRequest(BaseModel):
    item_id: str = Field(min_length=1, max_length=64)


class UnequipRequest(BaseModel):
    slot: str = Field(min_length=1, max_length=32)


class ConsumeRequest(BaseModel):
    item_id: str = Field(min_length=1, max_length=64)


class AdminUserPatchRequest(BaseModel):
    bank_gold: int | None = Field(default=None, ge=0, le=100_000_000)
    level: int | None = Field(default=None, ge=1, le=60)
    role: str | None = None

    @field_validator("role")
    @classmethod
    def check_role(cls, v: str | None) -> str | None:
        if v is not None and v not in ("player", "admin"):
            raise ValueError("role phải là player hoặc admin")
        return v


class BanRequest(BaseModel):
    banned: bool


class ConfigPutRequest(BaseModel):
    config: dict


class AnnouncementCreateRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    active: bool = True


class AnnouncementPatchRequest(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, min_length=1, max_length=5000)
    active: bool | None = None


class ClassSelectRequest(BaseModel):
    character_class: str = Field(min_length=1, max_length=32)


class AllocateRequest(BaseModel):
    stat: str = Field(min_length=1, max_length=32)
    points: int = Field(ge=1, le=295)


class SkillLoadoutRequest(BaseModel):
    skill_ids: list[str] = Field(max_length=4)


class EnhanceRequest(BaseModel):
    item_id: str = Field(min_length=1, max_length=64)
    stones: int = Field(ge=1, le=10)


# ------------------------------------------------- gói 1: pet/cưỡi/cánh
class SelectCompanionRequest(BaseModel):
    item_id: str | None = Field(default=None, max_length=64)


class HatchEggRequest(BaseModel):
    count: int = Field(default=1, ge=1, le=10)


# ------------------------------------------------- gói 2: PvP + bang hội
class ArenaSubmitRequest(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=128)
    opponent_id: int = Field(ge=1)
    won: bool
    duration_seconds: int = Field(ge=3, le=900)
    hp_remaining_pct: float = Field(default=0, ge=0, le=100)
    damage_dealt: int = Field(default=0, ge=0, le=100_000_000)


class GuildCreateRequest(BaseModel):
    name: str = Field(min_length=3, max_length=60)
    tag: str = Field(min_length=2, max_length=8)
    description: str = Field(default="", max_length=500)
    is_open: bool = True

    @field_validator("name", "description")
    @classmethod
    def strip_text(cls, v: str) -> str:
        return v.strip()

    @field_validator("tag")
    @classmethod
    def check_tag(cls, v: str) -> str:
        v = v.strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{2,8}", v):
            raise ValueError("Tag bang phải gồm 2-8 ký tự chữ/số")
        return v


class GuildChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=300)

    @field_validator("message")
    @classmethod
    def strip_message(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Tin nhắn không được trống")
        return v


class GuildContributeRequest(BaseModel):
    currency: str = Field(min_length=1, max_length=16)  # gold | gems
    amount: int = Field(ge=1, le=10_000_000)


class GuildRoleRequest(BaseModel):
    user_id: int = Field(ge=1)
    role: str = Field(min_length=1, max_length=16)  # deputy | member


class GuildMemberActionRequest(BaseModel):
    user_id: int = Field(ge=1)


class BossDamageRequest(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=128)
    damage: int = Field(ge=1, le=100_000_000)
    duration_seconds: int = Field(ge=3, le=1800)
    hp_remaining_pct: float = Field(default=0, ge=0, le=100)


# ------------------------------------------------- gói 3: tháp + admin boss
class TowerSubmitRequest(BaseModel):
    idempotency_key: str = Field(min_length=1, max_length=128)
    floor: int = Field(ge=0, le=500)
    kills: int = Field(ge=0, le=100_000)
    duration_seconds: int = Field(ge=0, le=86_400)
    score: int = Field(default=0, ge=0, le=10_000_000)


class AdminWorldBossStartRequest(BaseModel):
    boss_name: str = Field(default="Ma Vương Thử Nghiệm", min_length=1, max_length=80)
    max_hp: int = Field(default=500_000, ge=10_000, le=100_000_000)
    duration_minutes: int = Field(default=30, ge=5, le=240)


# ------------------------------------------------- chợ thế giới
class MarketListingCreateRequest(BaseModel):
    item_id: str = Field(min_length=1, max_length=64)
    quantity: int = Field(default=1, ge=1, le=100_000)
    currency: str = Field(min_length=1, max_length=16)  # gold | gems
    # Giá ĐƠN VỊ (mỗi món); tổng = đơn giá x số lượng.
    unit_price: int = Field(ge=1, le=10_000_000)

    @field_validator("currency")
    @classmethod
    def check_currency(cls, v: str) -> str:
        v = v.strip().lower()
        if v not in ("gold", "gems"):
            raise ValueError("Tiền tệ phải là gold (vàng) hoặc gems (kim cương)")
        return v


class MarketBuyRequest(BaseModel):
    # Bỏ trống = mua toàn bộ số lượng còn lại của tin.
    quantity: int | None = Field(default=None, ge=1, le=100_000)

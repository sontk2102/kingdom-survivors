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

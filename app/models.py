"""SQLAlchemy models: users, player_profiles, game_runs, announcements,
game_config, audit_logs + bang hội/boss bang/boss thế giới/trận đấu trường.

Cột JSON dùng JSONB trên PostgreSQL và tự hạ xuống JSON khi chạy SQLite
(test/local) nhờ ``with_variant``.
"""
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base

# JSONB thật trên PostgreSQL, JSON thường trên SQLite.
JSONB = postgresql.JSONB().with_variant(JSON, "sqlite")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(80))
    avatar_color: Mapped[str] = mapped_column(String(20), default="#7c3aed")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default="player")  # player | admin
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    profile: Mapped["PlayerProfile"] = relationship(
        back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    runs: Mapped[list["GameRun"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class PlayerProfile(Base):
    __tablename__ = "player_profiles"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True
    )
    level: Mapped[int] = mapped_column(Integer, default=1)
    xp: Mapped[int] = mapped_column(Integer, default=0)
    bank_gold: Mapped[int] = mapped_column(Integer, default=0)
    best_score: Mapped[int] = mapped_column(Integer, default=0)
    best_wave: Mapped[int] = mapped_column(Integer, default=0)
    total_runs: Mapped[int] = mapped_column(Integer, default=0)
    total_kills: Mapped[int] = mapped_column(Integer, default=0)
    total_play_seconds: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    # save_data: {upgrades, owned_skins, selected_skin, achievements, daily{...}}
    save_data: Mapped[dict] = mapped_column(JSONB, default=dict)

    user: Mapped[User] = relationship(back_populates="profile")


class GameRun(Base):
    __tablename__ = "game_runs"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_run_user_idempotency"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    idempotency_key: Mapped[str] = mapped_column(String(128))
    score: Mapped[int] = mapped_column(Integer, default=0)
    wave: Mapped[int] = mapped_column(Integer, default=1)
    kills: Mapped[int] = mapped_column(Integer, default=0)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    gold_earned: Mapped[int] = mapped_column(Integer, default=0)
    towers_built: Mapped[int] = mapped_column(Integer, default=0)
    boss_kills: Mapped[int] = mapped_column(Integer, default=0)
    won: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )

    user: Mapped[User] = relationship(back_populates="runs")


class Announcement(Base):
    __tablename__ = "announcements"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GameConfig(Base):
    __tablename__ = "game_config"

    id: Mapped[int] = mapped_column(primary_key=True)  # luôn là 1 (singleton)
    config: Mapped[dict] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    admin_username: Mapped[str] = mapped_column(String(50))
    action: Mapped[str] = mapped_column(String(80))
    target_type: Mapped[str] = mapped_column(String(50))
    target_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    details: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True
    )


# ------------------------------------------------------------- bang hội
class Guild(Base):
    __tablename__ = "guilds"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    tag: Mapped[str] = mapped_column(String(8), unique=True, index=True)
    description: Mapped[str] = mapped_column(Text, default="")
    leader_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    # is_open=True: vào thẳng; False: phải xin vào và chờ duyệt.
    is_open: Mapped[bool] = mapped_column(Boolean, default=True)
    level: Mapped[int] = mapped_column(Integer, default=1)
    points: Mapped[int] = mapped_column(Integer, default=0)  # điểm cống hiến tích lũy
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GuildMember(Base):
    __tablename__ = "guild_members"

    id: Mapped[int] = mapped_column(primary_key=True)
    guild_id: Mapped[int] = mapped_column(
        ForeignKey("guilds.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True)
    role: Mapped[str] = mapped_column(String(20), default="member")  # leader|deputy|member
    contribution: Mapped[int] = mapped_column(Integer, default=0)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GuildJoinRequest(Base):
    __tablename__ = "guild_join_requests"
    __table_args__ = (
        UniqueConstraint("guild_id", "user_id", name="uq_guild_request_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    guild_id: Mapped[int] = mapped_column(
        ForeignKey("guilds.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class GuildChatMessage(Base):
    __tablename__ = "guild_chat"

    id: Mapped[int] = mapped_column(primary_key=True)
    guild_id: Mapped[int] = mapped_column(
        ForeignKey("guilds.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    username: Mapped[str] = mapped_column(String(50))
    display_name: Mapped[str] = mapped_column(String(80))
    message: Mapped[str] = mapped_column(String(300))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True)


class GuildBossState(Base):
    """Boss bang theo ngày: máu dùng chung, đóng góp từng thành viên trong JSONB."""
    __tablename__ = "guild_boss_states"
    __table_args__ = (
        UniqueConstraint("guild_id", "boss_date", name="uq_guild_boss_day"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    guild_id: Mapped[int] = mapped_column(
        ForeignKey("guilds.id", ondelete="CASCADE"), index=True)
    boss_date: Mapped[str] = mapped_column(String(10), index=True)  # YYYY-MM-DD (giờ VN)
    boss_name: Mapped[str] = mapped_column(String(80))
    max_hp: Mapped[int] = mapped_column(Integer)
    damage_total: Mapped[int] = mapped_column(Integer, default=0)
    defeated: Mapped[bool] = mapped_column(Boolean, default=False)
    # contributions: {user_id(str): {"damage": int, "attempts": int, "claimed": bool}}
    contributions: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


# --------------------------------------------------------- boss thế giới
class WorldBossEvent(Base):
    __tablename__ = "world_boss_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    # slot_key: "2026-12-23T19" theo lịch giờ VN hoặc "manual-<timestamp>".
    slot_key: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    boss_name: Mapped[str] = mapped_column(String(80))
    max_hp: Mapped[int] = mapped_column(Integer)
    damage_total: Mapped[int] = mapped_column(Integer, default=0)
    defeated: Mapped[bool] = mapped_column(Boolean, default=False)
    manual: Mapped[bool] = mapped_column(Boolean, default=False)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class WorldBossDamage(Base):
    __tablename__ = "world_boss_damage"
    __table_args__ = (
        UniqueConstraint("event_id", "user_id", name="uq_world_boss_user"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_id: Mapped[int] = mapped_column(
        ForeignKey("world_boss_events.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    username: Mapped[str] = mapped_column(String(50))
    display_name: Mapped[str] = mapped_column(String(80))
    damage: Mapped[int] = mapped_column(Integer, default=0)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    claimed: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow)


# ------------------------------------------------------------- đấu trường
class ArenaMatch(Base):
    """Kết quả trận PvP đã nộp (idempotency + lịch sử)."""
    __tablename__ = "arena_matches"
    __table_args__ = (
        UniqueConstraint("user_id", "idempotency_key", name="uq_arena_user_key"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    opponent_id: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str] = mapped_column(String(128))
    won: Mapped[bool] = mapped_column(Boolean, default=False)
    rating_before: Mapped[int] = mapped_column(Integer, default=1000)
    rating_after: Mapped[int] = mapped_column(Integer, default=1000)
    result: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True)


# ---------------------------------------------------------- chợ thế giới
class MarketListing(Base):
    """Tin rao bán ký gửi: đồ đã bị trừ khỏi túi người bán khi đăng.

    status: active | sold | cancelled | expired | removed (admin gỡ).
    Mua một phần: quantity giảm dần, tin vẫn active tới khi quantity = 0
    thì chuyển sold. seed_key dùng cho tin mẫu của demo players
    (idempotent, không tạo trùng khi seed lại).
    """
    __tablename__ = "market_listings"

    id: Mapped[int] = mapped_column(primary_key=True)
    seller_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True)
    # item_id thuộc catalog (trang bị/tiêu hao/cánh/trứng) hoặc
    # "enhancement_stone" (đá cường hóa, đếm riêng trong save_data).
    item_id: Mapped[str] = mapped_column(String(64), index=True)
    # category: weapon|armor|charm|consumable|egg|wing|stone
    category: Mapped[str] = mapped_column(String(32), index=True)
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    # Cấp đập +N ghi kèm tin (trang bị/cánh); người mua nhận tối đa
    # giữa cấp này và cấp họ đã có cho món đó.
    enhancement_level: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(16), default="gold")  # gold|gems
    unit_price: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(20), default="active", index=True)
    seed_key: Mapped[str | None] = mapped_column(
        String(80), unique=True, nullable=True)
    buyer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    sold_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True)


class MarketTransaction(Base):
    """Lịch sử mua/bán chợ thế giới (snapshot tên để xem lại khi user bị xóa)."""
    __tablename__ = "market_transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    listing_id: Mapped[int | None] = mapped_column(
        ForeignKey("market_listings.id", ondelete="SET NULL"),
        nullable=True, index=True)
    seller_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    buyer_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    seller_username: Mapped[str] = mapped_column(String(50), default="")
    seller_display_name: Mapped[str] = mapped_column(String(80), default="")
    buyer_username: Mapped[str] = mapped_column(String(50), default="")
    buyer_display_name: Mapped[str] = mapped_column(String(80), default="")
    item_id: Mapped[str] = mapped_column(String(64))
    quantity: Mapped[int] = mapped_column(Integer, default=1)
    enhancement_level: Mapped[int] = mapped_column(Integer, default=0)
    currency: Mapped[str] = mapped_column(String(16), default="gold")
    unit_price: Mapped[int] = mapped_column(Integer)
    total_price: Mapped[int] = mapped_column(Integer)
    fee: Mapped[int] = mapped_column(Integer, default=0)  # phí chợ 5%
    seller_received: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, index=True)

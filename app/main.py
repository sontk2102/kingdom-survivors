"""Kingdom Survivors — FastAPI backend + phục vụ frontend tĩnh.

Frontend (app/static/index.html, styles.css, game.js) được phục vụ tại /
và /static; API JSON nằm dưới /api. Lỗi luôn có dạng {"detail": "..."}.
"""
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from . import config, services
from .database import get_db, init_db
from .models import (
    Announcement, ArenaMatch, AuditLog, GameConfig, GameRun, Guild,
    GuildBossState, GuildChatMessage, GuildJoinRequest, GuildMember,
    MarketListing, MarketTransaction, PlayerProfile, User,
    WorldBossDamage, WorldBossEvent,
)
from .schemas import (
    AdminUserPatchRequest,
    AdminWorldBossStartRequest,
    ArenaSubmitRequest,
    BossDamageRequest,
    GuildChatRequest,
    GuildContributeRequest,
    GuildCreateRequest,
    GuildMemberActionRequest,
    GuildRoleRequest,
    HatchEggRequest,
    SelectCompanionRequest,
    TowerSubmitRequest,
    AnnouncementCreateRequest,
    AnnouncementPatchRequest,
    BanRequest,
    ConfigPutRequest,
    AllocateRequest,
    ClassSelectRequest,
    ConsumeRequest,
    EnhanceRequest,
    EquipRequest,
    LoginRequest,
    MarketBuyRequest,
    MarketListingCreateRequest,
    ProfilePatchRequest,
    PurchaseRequest,
    RegisterRequest,
    RunSubmitRequest,
    SkillLoadoutRequest,
    TopUpRequest,
    UnequipRequest,
)
from .security import create_access_token, decode_access_token, hash_password, verify_password

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Kingdom Survivors API", lifespan=lifespan)


# ------------------------------------------------------------ error format
@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(_request: Request, exc: RequestValidationError):
    errors = exc.errors()
    message = "Dữ liệu không hợp lệ"
    if errors:
        first = errors[0]
        message = str(first.get("msg", message)).removeprefix("Value error, ")
    return JSONResponse(status_code=422, content={"detail": message})


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
        "script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
    )
    return response


# -------------------------------------------------------------- rate limit
_rate_buckets: dict[str, deque] = defaultdict(deque)


def rate_limit(key: str, limit: int, window_seconds: int) -> None:
    now = time.monotonic()
    bucket = _rate_buckets[key]
    while bucket and bucket[0] <= now - window_seconds:
        bucket.popleft()
    if len(bucket) >= limit:
        raise HTTPException(status_code=429, detail="Quá nhiều yêu cầu, thử lại sau ít phút")
    bucket.append(now)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


# --------------------------------------------------------------------- auth
def _user_from_token(request: Request, db: Session) -> User | None:
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    payload = decode_access_token(header[7:].strip())
    if not payload:
        return None
    try:
        user_id = int(payload.get("sub", ""))
    except (TypeError, ValueError):
        return None
    return db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == user_id)
    )


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    user = _user_from_token(request, db)
    if user is None or user.is_demo:
        raise HTTPException(status_code=401, detail="Chưa đăng nhập hoặc phiên đã hết hạn")
    if user.is_banned:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa")
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    user = _user_from_token(request, db)
    if user is None or user.is_demo or user.is_banned:
        return None
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Chỉ admin mới được truy cập")
    return user


def auth_response(user: User) -> dict:
    return {
        "access_token": create_access_token(user.id, user.email),
        "token_type": "bearer",
        "user": services.user_payload(user),
    }


AVATAR_COLORS = ["#7c3aed", "#e11d48", "#2563eb", "#059669", "#d97706", "#0891b2"]


# ------------------------------------------------------------------- health
@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/health/db")
def health_db(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"status": "ok", "database": "connected"}


# ---------------------------------------------------------------- auth APIs
@app.post("/api/auth/register")
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"auth:{client_ip(request)}", limit=60, window_seconds=300)
    if db.scalar(select(User.id).where(User.email == payload.email)):
        raise HTTPException(status_code=400, detail="Email đã được sử dụng")
    if db.scalar(select(User.id).where(func.lower(User.username) == payload.username.lower())):
        raise HTTPException(status_code=400, detail="Username đã được sử dụng")

    # User thật đầu tiên (không tính demo) thành admin; email khớp
    # ADMIN_EMAIL cũng thành admin. Không seed admin mặc định.
    real_users = db.scalar(
        select(func.count(User.id)).where(User.is_demo.is_(False))
    ) or 0
    is_admin = real_users == 0 or (
        bool(config.ADMIN_EMAIL) and payload.email == config.ADMIN_EMAIL
    )
    user = User(
        email=payload.email,
        username=payload.username,
        display_name=payload.display_name,
        avatar_color=AVATAR_COLORS[sum(payload.username.encode()) % len(AVATAR_COLORS)],
        password_hash=hash_password(payload.password),
        role="admin" if is_admin else "player",
        is_banned=False,
        is_demo=False,
    )
    user.profile = PlayerProfile(save_data=services.default_save_data())
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="Email hoặc username đã được sử dụng")
    db.refresh(user)
    return auth_response(user)


@app.post("/api/auth/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    rate_limit(f"auth:{client_ip(request)}", limit=60, window_seconds=300)
    user = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.email == payload.email)
    )
    if user is None or user.is_demo or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Email hoặc mật khẩu không đúng")
    if user.is_banned:
        raise HTTPException(status_code=403, detail="Tài khoản đã bị khóa")
    return auth_response(user)


@app.get("/api/auth/me")
def me(user: User = Depends(get_current_user)):
    return services.user_payload(user)


@app.patch("/api/profile")
def patch_profile(
    payload: ProfilePatchRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.display_name is not None:
        name = payload.display_name.strip()
        if not name:
            raise HTTPException(status_code=400, detail="Tên hiển thị không được trống")
        user.display_name = name
    if payload.avatar_color is not None:
        user.avatar_color = payload.avatar_color
    db.commit()
    db.refresh(user)
    return services.user_payload(user)


@app.get("/api/profile/history")
def profile_history(
    limit: int = Query(default=20),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 100))
    runs = db.scalars(
        select(GameRun)
        .where(GameRun.user_id == user.id)
        .order_by(GameRun.created_at.desc(), GameRun.id.desc())
        .limit(limit)
    ).all()
    return {"runs": [services.run_payload(r) for r in runs]}


# -------------------------------------------------------------- leaderboard
@app.get("/api/leaderboard")
def leaderboard(
    metric: str = Query(default="score"),
    q: str = Query(default=""),
    limit: int = Query(default=50),
    me_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    if metric not in ("score", "wave", "kills"):
        raise HTTPException(status_code=400, detail="metric phải là score, wave hoặc kills")
    limit = max(1, min(limit, 100))
    metric_column = {
        "score": PlayerProfile.best_score,
        "wave": PlayerProfile.best_wave,
        "kills": PlayerProfile.total_kills,
    }[metric]

    stmt = (
        select(User, PlayerProfile)
        .join(PlayerProfile, PlayerProfile.user_id == User.id)
        .where(User.is_banned.is_(False))
    )
    if q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(User.username.ilike(pattern), User.display_name.ilike(pattern))
        )
    rows = db.execute(
        stmt.order_by(metric_column.desc(), PlayerProfile.best_score.desc(), User.username.asc())
        .limit(limit)
    ).all()

    # Hạng toàn cục: đếm số người có metric cao hơn (không phụ thuộc q/limit).
    def global_rank(value: int) -> int:
        higher = db.scalar(
            select(func.count(PlayerProfile.id))
            .join(User, User.id == PlayerProfile.user_id)
            .where(User.is_banned.is_(False), metric_column > value)
        ) or 0
        return higher + 1

    entries = []
    for user, profile in rows:
        value = {
            "score": profile.best_score,
            "wave": profile.best_wave,
            "kills": profile.total_kills,
        }[metric]
        entries.append({
            "rank": global_rank(value),
            "user_id": user.id,
            "username": user.username,
            "display_name": user.display_name,
            "avatar_color": user.avatar_color,
            "is_demo": user.is_demo,
            "best_score": profile.best_score,
            "best_wave": profile.best_wave,
            "total_kills": profile.total_kills,
            "total_runs": profile.total_runs,
        })

    me_payload = None
    if me_user is not None:
        p = me_user.profile
        value = {"score": p.best_score, "wave": p.best_wave, "kills": p.total_kills}[metric]
        me_payload = {
            "rank": global_rank(value),
            "best_score": p.best_score,
            "best_wave": p.best_wave,
            "total_kills": p.total_kills,
        }
    return {"entries": entries, "me": me_payload}


# --------------------------------------------------------------------- runs
def validate_run_relations(payload: RunSubmitRequest) -> None:
    """Kiểm tra quan hệ hợp lý lỏng để chặn điểm ảo, tránh chặn trận thật."""
    problems = []
    if payload.mode == "hunt":
        # Săn boss: tối đa 1 boss mỗi khu vực (3 khu vực), không xây tháp.
        if payload.boss_kills > payload.zones_cleared:
            problems.append("boss_kills không thể lớn hơn zones_cleared ở chế độ săn boss")
        if payload.won and payload.zones_cleared < 3:
            problems.append("Thắng săn boss phải qua đủ 3 khu vực")
    else:
        if payload.boss_kills > payload.wave:
            problems.append("boss_kills không thể lớn hơn wave")
    if payload.boss_kills > payload.kills:
        problems.append("boss_kills không thể lớn hơn kills")
    if payload.kills > payload.duration_seconds * 20 + 100:
        problems.append("kills quá cao so với thời gian chơi")
    if payload.score > payload.kills * 1000 + payload.wave * 5000 + payload.boss_kills * 5000 + 10000:
        problems.append("score quá cao so với kills/wave")
    if payload.gold_earned > payload.kills * 200 + payload.wave * 500 + payload.boss_kills * 500 + 1000:
        problems.append("gold_earned quá cao so với kills/wave")
    if payload.towers_built > payload.duration_seconds + 50:
        problems.append("towers_built quá cao so với thời gian chơi")
    if problems:
        raise HTTPException(status_code=400, detail="; ".join(problems))


@app.post("/api/runs")
def submit_run(
    payload: RunSubmitRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rate_limit(f"run:{user.id}", limit=60, window_seconds=60)
    validate_run_relations(payload)

    game_map = services.MAP_BY_ID.get(payload.map_id)
    if game_map is None:
        raise HTTPException(status_code=400, detail="Bản đồ không tồn tại")
    profile = user.profile
    if not services.map_unlocked(profile, game_map):
        raise HTTPException(
            status_code=403,
            detail=f"Bản đồ {game_map['name']} chưa mở khóa "
                   f"(cần cấp {game_map['unlock_level']} hoặc wave kỷ lục {game_map['unlock_best_wave']})",
        )

    def duplicate_response(existing):
        return {
            "run": services.run_payload(existing),
            "mode": payload.mode, "map_id": payload.map_id,
            "difficulty": payload.difficulty,
            "rewards": {
                "bank_gold": 0, "xp": 0, "gems": 0, "stones": 0, "loot": [],
                "level": services.clamp_level(profile.level),
                "level_before": services.clamp_level(profile.level),
                "levels_gained": 0, "stat_points_gained": 0,
                "achievements_unlocked": [],
            },
            "profile": services.profile_payload(profile),
            "duplicate": True,
        }

    existing = db.scalar(
        select(GameRun).where(
            GameRun.user_id == user.id,
            GameRun.idempotency_key == payload.idempotency_key,
        )
    )
    if existing is not None:
        return duplicate_response(existing)

    # Săn boss không có wave/tháp: lưu wave = số khu vực đã qua để
    # lịch sử/bảng xếp hạng giữ nguyên cấu trúc cũ.
    stored_wave = max(1, payload.zones_cleared) if payload.mode == "hunt" else payload.wave
    run = GameRun(
        user_id=user.id,
        idempotency_key=payload.idempotency_key,
        score=payload.score,
        wave=stored_wave,
        kills=payload.kills,
        duration_seconds=payload.duration_seconds,
        gold_earned=payload.gold_earned,
        towers_built=0 if payload.mode == "hunt" else payload.towers_built,
        boss_kills=payload.boss_kills,
        won=payload.won,
    )
    db.add(run)

    cfg = services.get_game_config(db)
    gold_reward, xp_reward = services.compute_rewards(
        run, cfg, difficulty=payload.difficulty, mode=payload.mode)
    level_before = services.clamp_level(profile.level)
    profile.bank_gold += gold_reward
    profile.xp += xp_reward
    profile.level = services.clamp_level(
        max(level_before, services.level_for_xp(profile.xp)))
    level_after = profile.level
    profile.best_score = max(profile.best_score, run.score)
    if payload.mode == "defense":
        profile.best_wave = max(profile.best_wave, run.wave)
    profile.total_runs += 1
    profile.total_kills += run.kills
    profile.total_play_seconds += run.duration_seconds
    if run.won:
        profile.wins += 1

    save = services.ensure_save_data(profile)
    # Loot quay phía server theo seed idempotency — gửi trùng không nhân đôi
    # vì request trùng bị chặn ở nhánh duplicate phía trên.
    loot = services.roll_loot(
        f"{user.id}:{payload.idempotency_key}", payload.mode, game_map,
        payload.difficulty, payload.boss_kills, payload.zones_cleared, payload.won)
    # Sự kiện tuần: săn boss x2 đá + x2 kim cương từ đồ rơi.
    event = services.weekly_event()
    event_bonus = {"stones": 0, "gems": 0}
    if payload.mode == "hunt" and event.get("active"):
        for entry in loot:
            if entry["kind"] == "stones":
                extra = entry["amount"] * (event["hunt_stones_multiplier"] - 1)
                entry["amount"] += extra
                event_bonus["stones"] += extra
            elif entry["kind"] == "gems":
                extra = entry["amount"] * (event["hunt_gems_multiplier"] - 1)
                entry["amount"] += extra
                event_bonus["gems"] += extra
    gems_before = save["gems"]
    stones_before = save["enhancement_stones"]
    services.grant_loot(profile, save, loot)
    gems_reward = save["gems"] - gems_before
    stones_reward = save["enhancement_stones"] - stones_before
    services.update_map_progress(
        save, payload.map_id, payload.mode, payload.difficulty,
        payload.wave, payload.zones_cleared, payload.boss_kills, payload.won)
    services.update_quest_progress(save, run)
    # Pet đang chọn nhận XP theo kết quả ván (server tính).
    pet_xp = services.pet_xp_for_run(payload.kills, stored_wave,
                                     payload.boss_kills, payload.won)
    pet_progress = services.grant_pet_xp(save, pet_xp)
    run._hunt_boss_kills = payload.boss_kills if payload.mode == "hunt" else 0
    run._map_cleared = bool(payload.won)
    unlocked = services.check_achievements(profile, run, save)
    profile.save_data = save

    try:
        db.commit()
    except IntegrityError:
        # Hai request trùng idempotency_key chạy song song: trả bản đã lưu.
        db.rollback()
        existing = db.scalar(
            select(GameRun).where(
                GameRun.user_id == user.id,
                GameRun.idempotency_key == payload.idempotency_key,
            )
        )
        db.refresh(profile)
        return duplicate_response(existing)
    db.refresh(run)
    db.refresh(profile)
    return {
        "run": services.run_payload(run),
        "mode": payload.mode, "map_id": payload.map_id,
        "difficulty": payload.difficulty,
        "rewards": {
            "bank_gold": gold_reward,
            "xp": xp_reward,
            "gems": gems_reward,
            "stones": stones_reward,
            "loot": loot,
            "level": level_after,
            "level_before": level_before,
            "levels_gained": max(0, level_after - level_before),
            "stat_points_gained": max(0, level_after - level_before) * services.POINTS_PER_LEVEL,
            "achievements_unlocked": unlocked,
            "pet": pet_progress,
            "event": {"id": event["id"], "name": event["name"],
                      "bonus_stones": event_bonus["stones"],
                      "bonus_gems": event_bonus["gems"]},
            "eggs": sum(e["amount"] for e in loot if e["kind"] == "egg"),
        },
        "profile": services.profile_payload(profile),
        "duplicate": False,
    }


# --------------------------------------------------------------------- shop
@app.get("/api/shop")
def get_shop(user: User = Depends(get_current_user)):
    return services.shop_payload(user.profile)


def _spend(profile, save, item, price):
    """Trừ tiền theo loại tiền của vật phẩm; raise 400 nếu không đủ."""
    if item.get("currency") == "gems":
        if save["gems"] < price:
            raise HTTPException(status_code=400, detail="Không đủ kim cương")
        save["gems"] -= price
    else:
        if profile.bank_gold < price:
            raise HTTPException(status_code=400, detail="Không đủ vàng")
        profile.bank_gold -= price


@app.post("/api/shop/purchase")
def purchase(
    payload: PurchaseRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = services.CATALOG_BY_ID.get(payload.item_id)
    if item is None:
        raise HTTPException(status_code=400, detail="Vật phẩm không tồn tại")
    profile = user.profile
    save = services.ensure_save_data(profile)
    kind = item["kind"]

    if kind == "skin":
        if item["id"] in save["owned_skins"]:
            # Mua lại skin đã có = chọn skin đó, không trừ tiền.
            save["selected_skin"] = item["id"]
        else:
            _spend(profile, save, item, item["prices"][0])
            save["owned_skins"] = list(save["owned_skins"]) + [item["id"]]
            save["selected_skin"] = item["id"]
    elif kind == "effect":
        if item["id"] in save["owned_effects"]:
            # Đã sở hữu: chọn hiệu ứng; chọn lại lần nữa = tắt (dùng hiệu
            # ứng riêng của skin).
            save["selected_effect"] = None if save["selected_effect"] == item["id"] else item["id"]
        else:
            _spend(profile, save, item, item["prices"][0])
            save["owned_effects"] = list(save["owned_effects"]) + [item["id"]]
            save["selected_effect"] = item["id"]
    elif kind == "material":
        _spend(profile, save, item, item["prices"][0])
        # Mua trong shop là đồ KHÓA (không rao bán được trên chợ).
        services.add_bound_item(save, "enhancement_stone",
                                int(item.get("stone_amount", 0)))
        services.add_bound_item(save, "pet_egg", int(item.get("egg_amount", 0)))
    elif kind == "mount":
        if item["id"] in save["owned_mounts"]:
            save["selected_mount"] = item["id"]
        else:
            _spend(profile, save, item, item["prices"][0])
            save["owned_mounts"] = list(save["owned_mounts"]) + [item["id"]]
            save["selected_mount"] = item["id"]
    elif kind == "wing":
        if item["id"] in save["owned_wings"]:
            save["selected_wing"] = item["id"]
        else:
            _spend(profile, save, item, item["prices"][0])
            services.add_bound_item(save, item["id"], 1)  # cánh mua shop: KHÓA
            save["selected_wing"] = item["id"]
    elif kind in ("equipment", "consumable"):
        _spend(profile, save, item, item["prices"][0])
        services.add_bound_item(save, item["id"], 1)  # mua shop: KHÓA
        # Trang bị mua lần đầu tự mặc nếu hợp lớp nhân vật (vũ khí phải
        # đúng loại của lớp; chưa chọn lớp thì không tự mặc vũ khí).
        if kind == "equipment" and not save["equipment"].get(item["slot"]):
            class_id = save.get("character_class")
            weapon_ok = item["slot"] != "weapon" or (
                class_id in services.CLASSES
                and services.CLASSES[class_id]["weapon_type"] == item.get("weapon_type"))
            if weapon_ok:
                save["equipment"][item["slot"]] = item["id"]
    else:  # upgrade
        current_level = int(save["upgrades"].get(item["id"], 0))
        if current_level >= item["max_level"]:
            raise HTTPException(status_code=400, detail="Nâng cấp đã đạt cấp tối đa")
        _spend(profile, save, item, item["prices"][current_level])
        save["upgrades"][item["id"]] = current_level + 1

    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"shop": services.shop_payload(profile),
            "profile": services.profile_payload(profile)}


# ------------------------------------------------------------------- wallet
@app.get("/api/wallet")
def get_wallet(user: User = Depends(get_current_user)):
    return services.wallet_payload(user.profile)


@app.post("/api/wallet/topup")
def topup(
    payload: TopUpRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Nạp kim cương GIẢ LẬP (demo): không thu tiền thật.

    Idempotent theo idempotency_key: gửi trùng không cộng kim cương lần 2.
    """
    rate_limit(f"topup:{user.id}", limit=30, window_seconds=300)
    package = services.TOPUP_BY_ID.get(payload.package_id)
    if package is None:
        raise HTTPException(status_code=400, detail="Gói nạp không tồn tại")
    profile = user.profile
    save = services.ensure_save_data(profile)
    for tx in save["wallet_transactions"]:
        if tx.get("idempotency_key") == payload.idempotency_key:
            return {"wallet": services.wallet_payload(profile),
                    "profile": services.profile_payload(profile),
                    "transaction": tx, "duplicate": True}
    total_gems = package["gems"] + package["bonus_gems"]
    save["gems"] += total_gems
    tx = {
        "idempotency_key": payload.idempotency_key,
        "package_id": package["id"],
        "package_name": package["name"],
        "price_vnd": package["price_vnd"],
        "gems": total_gems,
        "simulated": True,
        "created_at": services._iso(services.datetime.now(services.timezone.utc)),
    }
    save["wallet_transactions"] = (save["wallet_transactions"] + [tx])[-50:]
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"wallet": services.wallet_payload(profile),
            "profile": services.profile_payload(profile),
            "transaction": tx, "duplicate": False}


# --------------------------------------------------------------------- maps
@app.get("/api/maps")
def get_maps(me_user: User | None = Depends(get_optional_user)):
    profile = me_user.profile if me_user is not None else None
    return services.maps_payload(profile)


# ---------------------------------------------------------------- inventory
@app.get("/api/inventory")
def get_inventory(user: User = Depends(get_current_user)):
    return services.inventory_payload(user.profile)


@app.post("/api/inventory/equip")
def equip_item(
    payload: EquipRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = services.CATALOG_BY_ID.get(payload.item_id)
    if item is None or item["kind"] != "equipment":
        raise HTTPException(status_code=400, detail="Trang bị không tồn tại")
    if item.get("slot") not in services.EQUIPMENT_SLOTS:
        raise HTTPException(status_code=400, detail="Ô trang bị không hợp lệ")
    if item["slot"] == "weapon" and item.get("weapon_type") not in services.WEAPON_TYPES:
        raise HTTPException(status_code=400, detail="Loại vũ khí không hợp lệ")
    profile = user.profile
    save = services.ensure_save_data(profile)
    if save["inventory"].get(item["id"], 0) <= 0:
        raise HTTPException(status_code=400, detail="Bạn chưa sở hữu trang bị này")
    if item["slot"] == "weapon":
        class_id = save.get("character_class")
        if class_id not in services.CLASSES:
            raise HTTPException(status_code=400,
                                detail="Hãy chọn lớp nhân vật (Đấu sĩ/Cung thủ/Pháp sư) trước khi trang bị vũ khí")
        required = services.CLASSES[class_id]["weapon_type"]
        if item.get("weapon_type") != required:
            weapon_names = {"sword": "Kiếm", "bow": "Cung", "staff": "Gậy phép"}
            raise HTTPException(
                status_code=400,
                detail=f"{services.CLASSES[class_id]['name']} chỉ trang bị được "
                       f"{weapon_names[required]}, không dùng được {weapon_names.get(item.get('weapon_type'), 'vũ khí này')}")
    save["equipment"][item["slot"]] = item["id"]
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"inventory": services.inventory_payload(profile),
            "profile": services.profile_payload(profile)}


@app.post("/api/inventory/unequip")
def unequip_item(
    payload: UnequipRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.slot not in services.EQUIPMENT_SLOTS:
        raise HTTPException(status_code=400, detail="Ô trang bị không hợp lệ")
    profile = user.profile
    save = services.ensure_save_data(profile)
    save["equipment"][payload.slot] = None
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"inventory": services.inventory_payload(profile),
            "profile": services.profile_payload(profile)}


@app.post("/api/inventory/consume")
def consume_item(
    payload: ConsumeRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = services.CATALOG_BY_ID.get(payload.item_id)
    if item is None or item["kind"] != "consumable":
        raise HTTPException(status_code=400, detail="Vật phẩm tiêu hao không tồn tại")
    profile = user.profile
    save = services.ensure_save_data(profile)
    if save["inventory"].get(item["id"], 0) <= 0:
        raise HTTPException(status_code=400, detail="Bạn không còn vật phẩm này")
    services.spend_bound_first(save, item["id"], 1)
    remaining = save["inventory"][item["id"]] - 1
    if remaining > 0:
        save["inventory"][item["id"]] = remaining
    else:
        del save["inventory"][item["id"]]
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"consumed": item["id"], "heal_pct": item.get("heal_pct", 0),
            "inventory": services.inventory_payload(profile),
            "profile": services.profile_payload(profile)}


# --------------------------------------------------------------- character
@app.get("/api/character")
def get_character(user: User = Depends(get_current_user)):
    profile = user.profile
    save = services.ensure_save_data(profile)
    return {"character": services.character_payload(profile, save),
            "profile": services.profile_payload(profile)}


@app.post("/api/character/class")
def select_class(
    payload: ClassSelectRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    class_id = payload.character_class.strip().lower()
    if class_id not in services.CLASSES:
        raise HTTPException(status_code=400,
                            detail="Lớp nhân vật phải là fighter, archer hoặc mage")
    profile = user.profile
    save = services.ensure_save_data(profile)
    current = save.get("character_class")
    cost = 0
    if current is not None and current != class_id:
        cost = services.CLASS_CHANGE_COST_GEMS
        if save["gems"] < cost:
            raise HTTPException(
                status_code=400,
                detail=f"Đổi lớp cần {cost} kim cương (lần chọn đầu tiên miễn phí)")
        save["gems"] -= cost
    save["character_class"] = class_id
    # Vũ khí đang mặc không hợp lớp mới thì tháo ra.
    weapon_id = save["equipment"].get("weapon")
    weapon = services.CATALOG_BY_ID.get(weapon_id) if weapon_id else None
    if weapon and weapon.get("weapon_type") != services.CLASSES[class_id]["weapon_type"]:
        save["equipment"]["weapon"] = None
    # Loadout skill của lớp cũ không còn hợp lệ -> gắn mặc định lớp mới.
    save["skill_loadout"] = services.default_skill_loadout(
        class_id, services.clamp_level(profile.level))
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"character": services.character_payload(profile, services.ensure_save_data(profile)),
            "profile": services.profile_payload(profile),
            "cost_gems": cost}


@app.post("/api/character/allocate")
def allocate_stat(
    payload: AllocateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.stat not in services.STAT_KEYS:
        raise HTTPException(status_code=400, detail="Chỉ số không hợp lệ")
    profile = user.profile
    save = services.ensure_save_data(profile)
    character = services.character_payload(profile, save)
    if payload.points > character["stat_points_available"]:
        raise HTTPException(
            status_code=400,
            detail=f"Không đủ điểm chỉ số (còn {character['stat_points_available']} điểm)")
    save["stat_allocation"][payload.stat] += payload.points
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"character": services.character_payload(profile, services.ensure_save_data(profile)),
            "profile": services.profile_payload(profile)}


@app.post("/api/character/reset-stats")
def reset_stats(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = user.profile
    save = services.ensure_save_data(profile)
    if sum(save["stat_allocation"].values()) <= 0:
        raise HTTPException(status_code=400, detail="Bạn chưa cộng điểm chỉ số nào")
    if profile.bank_gold < services.RESET_STATS_COST_GOLD:
        raise HTTPException(
            status_code=400,
            detail=f"Tẩy điểm cần {services.RESET_STATS_COST_GOLD} vàng")
    profile.bank_gold -= services.RESET_STATS_COST_GOLD
    save["stat_allocation"] = {key: 0 for key in services.STAT_KEYS}
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"character": services.character_payload(profile, services.ensure_save_data(profile)),
            "profile": services.profile_payload(profile),
            "cost_gold": services.RESET_STATS_COST_GOLD}


@app.post("/api/character/skill-loadout")
def set_skill_loadout(
    payload: SkillLoadoutRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = user.profile
    save = services.ensure_save_data(profile)
    class_id = save.get("character_class")
    if class_id not in services.CLASSES:
        raise HTTPException(status_code=400, detail="Hãy chọn lớp nhân vật trước")
    level = services.clamp_level(profile.level)
    unlocked_active = {sk["id"] for sk in services.unlocked_skills(class_id, level)
                       if sk["type"] in ("active", "ultimate")}
    skill_ids = []
    for sid in payload.skill_ids:
        if sid not in unlocked_active:
            raise HTTPException(
                status_code=400,
                detail="Chỉ gắn được kỹ năng chủ động/chiêu cuối đã mở khóa của lớp hiện tại")
        if sid not in skill_ids:
            skill_ids.append(sid)
    save["skill_loadout"] = skill_ids[:4]
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"character": services.character_payload(profile, services.ensure_save_data(profile)),
            "profile": services.profile_payload(profile)}


@app.post("/api/inventory/enhance")
def enhance_item(
    payload: EnhanceRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Đập đồ +N bằng đá cường hóa.

    Mỗi đá quay 1-10%, cộng dồn (trừ dần từ +5), tỉ lệ cuối 1-95%.
    Đá bị tiêu dù thành công hay thất bại; thất bại từ +5 tụt 1 cấp.
    """
    rate_limit(f"enhance:{user.id}", limit=60, window_seconds=300)
    item = services.CATALOG_BY_ID.get(payload.item_id)
    if item is None or item["kind"] not in ("equipment", "wing"):
        raise HTTPException(status_code=400, detail="Chỉ đập được trang bị (vũ khí/giáp/bùa) và cánh")
    profile = user.profile
    save = services.ensure_save_data(profile)
    is_wing = item["kind"] == "wing"
    if is_wing:
        if item["id"] not in save["owned_wings"]:
            raise HTTPException(status_code=400, detail="Bạn chưa sở hữu cánh này")
        current = services.wing_enhancement_level(save, item["id"])
    else:
        if save["inventory"].get(item["id"], 0) <= 0:
            raise HTTPException(status_code=400, detail="Bạn chưa sở hữu trang bị này")
        current = services.enhancement_level(save, item["id"])
    if current >= services.MAX_ENHANCEMENT:
        raise HTTPException(status_code=400,
                            detail=f"Trang bị đã đạt +{services.MAX_ENHANCEMENT} tối đa")
    if save["enhancement_stones"] < payload.stones:
        raise HTTPException(
            status_code=400,
            detail=f"Không đủ đá cường hóa (có {save['enhancement_stones']}, cần {payload.stones}). "
                   "Đi phó bản Săn Boss để kiếm đá.")
    services.spend_bound_first(save, "enhancement_stone", payload.stones)
    save["enhancement_stones"] -= payload.stones
    result = services.roll_enhancement(current, payload.stones)
    enh_map = save["wing_enhancements"] if is_wing else save["enhancements"]
    if result["new_level"] > 0:
        enh_map[item["id"]] = result["new_level"]
    else:
        enh_map.pop(item["id"], None)
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    fresh = services.ensure_save_data(profile)
    return {
        "enhancement": {
            **result,
            "item_id": item["id"],
            "item_name": item["name"],
            "display_name": (item["name"] + (f" +{result['new_level']}" if result["new_level"] else ""))
            if is_wing else services.item_display_name(fresh, item),
            "stones_used": payload.stones,
            "stones_remaining": fresh["enhancement_stones"],
            "chance_range": services.enhance_chance_range(current, payload.stones),
        },
        "companions": services.companions_payload(profile, fresh),
        "inventory": services.inventory_payload(profile),
        "profile": services.profile_payload(profile),
    }


# =====================================================================
# GÓI 1 — Pet / Thú cưỡi / Cánh
# =====================================================================
@app.get("/api/companions")
def get_companions(user: User = Depends(get_current_user)):
    return {"companions": services.companions_payload(user.profile),
            "profile": services.profile_payload(user.profile)}


@app.post("/api/companions/pet/select")
def select_pet(payload: SelectCompanionRequest,
               user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    profile = user.profile
    save = services.ensure_save_data(profile)
    if payload.item_id is None:
        save["selected_pet"] = None
    elif payload.item_id in save["pets"]:
        save["selected_pet"] = payload.item_id
    else:
        raise HTTPException(status_code=400, detail="Bạn chưa sở hữu pet này. Ấp trứng để nhận pet.")
    profile.save_data = save
    db.commit(); db.refresh(profile)
    return {"companions": services.companions_payload(profile),
            "profile": services.profile_payload(profile)}


@app.post("/api/companions/egg/hatch")
def hatch_egg(payload: HatchEggRequest,
              user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    rate_limit(f"hatch:{user.id}", limit=60, window_seconds=300)
    profile = user.profile
    save = services.ensure_save_data(profile)
    if save["pet_eggs"] < payload.count:
        raise HTTPException(
            status_code=400,
            detail=f"Không đủ trứng pet (có {save['pet_eggs']}, cần {payload.count}). "
                   "Mua trứng bằng kim cương hoặc săn boss để rơi trứng.")
    results = [services.hatch_pet_egg(save) for _ in range(payload.count)]
    profile.save_data = save
    db.commit(); db.refresh(profile)
    return {"hatched": results,
            "companions": services.companions_payload(profile),
            "profile": services.profile_payload(profile)}


@app.post("/api/companions/mount/select")
def select_mount(payload: SelectCompanionRequest,
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    profile = user.profile
    save = services.ensure_save_data(profile)
    if payload.item_id is None:
        save["selected_mount"] = None
    elif payload.item_id in save["owned_mounts"]:
        save["selected_mount"] = payload.item_id
    else:
        raise HTTPException(status_code=400, detail="Bạn chưa sở hữu thú cưỡi này")
    profile.save_data = save
    db.commit(); db.refresh(profile)
    return {"companions": services.companions_payload(profile),
            "profile": services.profile_payload(profile)}


@app.post("/api/companions/wing/select")
def select_wing(payload: SelectCompanionRequest,
                user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    profile = user.profile
    save = services.ensure_save_data(profile)
    if payload.item_id is None:
        save["selected_wing"] = None
    elif payload.item_id in save["owned_wings"]:
        save["selected_wing"] = payload.item_id
    else:
        raise HTTPException(status_code=400, detail="Bạn chưa sở hữu cánh này")
    profile.save_data = save
    db.commit(); db.refresh(profile)
    return {"companions": services.companions_payload(profile),
            "profile": services.profile_payload(profile)}


# =====================================================================
# GÓI 2 — Đấu trường PvP
# =====================================================================
def _arena_snapshot(db: Session, target: User) -> dict:
    """Bản sao AI của người chơi: lớp/chỉ số/đồ/skill/pet thật từ DB."""
    profile = target.profile
    save = services.ensure_save_data(profile)
    if save.get("character_class") not in services.CLASSES:
        # Tài khoản cũ/demo chưa chọn lớp: gán lớp theo username để đấu được.
        classes = list(services.CLASSES)
        save["character_class"] = classes[sum(target.username.encode()) % len(classes)]
        save["skill_loadout"] = services.default_skill_loadout(
            save["character_class"], services.clamp_level(profile.level))
    character = services.character_payload(profile, save)
    arena = save.get("arena") or {}
    pet = None
    if save.get("selected_pet") in services.PET_BY_ID:
        pet = services.pet_payload_entry(save, services.PET_BY_ID[save["selected_pet"]])
    guild_buff = save.get("guild_buff") or {}
    return {
        "user_id": target.id,
        "username": target.username,
        "display_name": target.display_name,
        "avatar_color": target.avatar_color,
        "is_demo": target.is_demo,
        "level": services.clamp_level(profile.level),
        "class": save["character_class"],
        "class_name": services.CLASSES[save["character_class"]]["name"],
        "weapon_type": services.equipped_weapon_type(save),
        "skin": save.get("selected_skin"),
        "selected_effect": save.get("selected_effect"),
        "rating": int(arena.get("rating", 1000)),
        "wins": int(arena.get("wins", 0)),
        "losses": int(arena.get("losses", 0)),
        "final_stats": character["final_stats"],
        "passive_stats": character["passive_stats"],
        "skill_loadout": character["skill_loadout"],
        "pet": pet,
        "selected_mount": save.get("selected_mount"),
        "selected_wing": save.get("selected_wing"),
        "guild_tag": guild_buff.get("tag"),
        "tower_best_floor": (save.get("tower") or {}).get("best_floor", 0),
    }


def _arena_leaderboard(db: Session, limit: int = 50) -> list[dict]:
    rows = db.execute(
        select(User, PlayerProfile)
        .join(PlayerProfile, PlayerProfile.user_id == User.id)
        .where(User.is_banned.is_(False))
    ).all()
    entries = []
    for target, profile in rows:
        save = services.ensure_save_data(profile)
        arena = save.get("arena") or {}
        entries.append({
            "user_id": target.id, "username": target.username,
            "display_name": target.display_name,
            "avatar_color": target.avatar_color, "is_demo": target.is_demo,
            "level": services.clamp_level(profile.level),
            "class": save.get("character_class"),
            "rating": int(arena.get("rating", 1000)),
            "wins": int(arena.get("wins", 0)),
            "losses": int(arena.get("losses", 0)),
        })
    entries.sort(key=lambda e: (-e["rating"], -e["wins"], e["username"]))
    for idx, entry in enumerate(entries, start=1):
        entry["rank"] = idx
    return entries[:limit]


@app.get("/api/arena")
def get_arena(user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    profile = user.profile
    save = services.ensure_save_data(profile)
    arena = services.refresh_arena_day(save)
    profile.save_data = save
    db.commit()
    # Đối thủ gợi ý: gần điểm đấu trường nhất (gồm demo để luôn có đối thủ).
    rows = db.execute(
        select(User, PlayerProfile)
        .join(PlayerProfile, PlayerProfile.user_id == User.id)
        .where(User.is_banned.is_(False), User.id != user.id)
    ).all()
    opponents = []
    for target, _profile in rows:
        snap = _arena_snapshot(db, target)
        snap["rating_diff"] = abs(snap["rating"] - arena["rating"])
        opponents.append(snap)
    opponents.sort(key=lambda o: (o["rating_diff"], -o["level"]))
    return {
        "arena": {**arena, "daily_limit": services.ARENA_DAILY_LIMIT,
                  "matches_left": max(0, services.ARENA_DAILY_LIMIT - arena["matches_today"])},
        "opponents": opponents[:8],
        "leaderboard": _arena_leaderboard(db),
        "profile": services.profile_payload(profile),
    }


@app.post("/api/arena/submit")
def submit_arena(payload: ArenaSubmitRequest,
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    rate_limit(f"arena:{user.id}", limit=30, window_seconds=300)
    existing = db.scalar(select(ArenaMatch).where(
        ArenaMatch.user_id == user.id,
        ArenaMatch.idempotency_key == payload.idempotency_key))
    if existing is not None:
        return {**(existing.result or {}), "duplicate": True,
                "profile": services.profile_payload(user.profile)}
    if payload.opponent_id == user.id:
        raise HTTPException(status_code=400, detail="Không thể đấu với chính mình")
    opponent = db.scalar(select(User).options(joinedload(User.profile))
                         .where(User.id == payload.opponent_id))
    if opponent is None or opponent.is_banned:
        raise HTTPException(status_code=404, detail="Đối thủ không tồn tại")
    if payload.won and payload.hp_remaining_pct <= 0:
        raise HTTPException(status_code=400, detail="Thắng trận thì máu còn lại phải lớn hơn 0")
    profile = user.profile
    save = services.ensure_save_data(profile)
    arena = services.refresh_arena_day(save)
    if arena["matches_today"] >= services.ARENA_DAILY_LIMIT:
        raise HTTPException(
            status_code=400,
            detail=f"Đã hết lượt đấu trường hôm nay ({services.ARENA_DAILY_LIMIT} trận). Mai đấu tiếp nhé!")
    my_character = services.character_payload(profile, save)
    my_damage = (my_character["final_stats"] or {}).get("damage", 30)
    cap = services.damage_cap(payload.duration_seconds, my_damage)
    if payload.damage_dealt > cap:
        raise HTTPException(status_code=400, detail="Sát thương nộp lên quá cao so với thời gian trận")

    opp_snapshot = _arena_snapshot(db, opponent)
    opp_save = services.ensure_save_data(opponent.profile)
    opp_arena = services.refresh_arena_day(opp_save)
    rating_before = arena["rating"]
    change = services.elo_change(rating_before, opp_snapshot["rating"], payload.won)
    arena["rating"] = max(100, rating_before + change)
    arena["matches_today"] += 1
    if payload.won:
        arena["wins"] += 1
        opp_arena["losses"] += 1
    else:
        arena["losses"] += 1
        opp_arena["wins"] += 1
    # Đối thủ (kể cả demo) cũng cộng/trừ điểm theo ELO ngược lại.
    opp_change = services.elo_change(opp_snapshot["rating"], rating_before, not payload.won)
    opp_arena["rating"] = max(100, opp_snapshot["rating"] + opp_change)
    opponent.profile.save_data = opp_save

    rewards = services.arena_rewards(payload.won, opp_snapshot["level"],
                                     opp_snapshot["rating"])
    profile.bank_gold += rewards["gold"]
    save["gems"] += rewards["gems"]
    save["enhancement_stones"] += rewards["stones"]
    pet_progress = services.grant_pet_xp(save, 40 if payload.won else 15)
    profile.save_data = save
    result = {
        "won": payload.won,
        "opponent": {k: opp_snapshot[k] for k in
                     ("user_id", "username", "display_name", "level", "class", "rating")},
        "rating_before": rating_before,
        "rating_after": arena["rating"],
        "rating_change": arena["rating"] - rating_before,
        "rewards": rewards,
        "pet": pet_progress,
        "matches_left": max(0, services.ARENA_DAILY_LIMIT - arena["matches_today"]),
        "duplicate": False,
    }
    db.add(ArenaMatch(user_id=user.id, opponent_id=opponent.id,
                      idempotency_key=payload.idempotency_key, won=payload.won,
                      rating_before=rating_before, rating_after=arena["rating"],
                      result=result))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(ArenaMatch).where(
            ArenaMatch.user_id == user.id,
            ArenaMatch.idempotency_key == payload.idempotency_key))
        return {**(existing.result or {}), "duplicate": True,
                "profile": services.profile_payload(user.profile)}
    db.refresh(profile)
    return {**result, "profile": services.profile_payload(profile)}


# =====================================================================
# GÓI 2 — Bang hội
# =====================================================================
GUILD_CREATE_COST_GOLD = 5000
GUILD_MAX_MEMBERS = 50


def _my_membership(db: Session, user_id: int) -> GuildMember | None:
    return db.scalar(select(GuildMember).where(GuildMember.user_id == user_id))


def _sync_guild_buff(db: Session, guild: Guild | None) -> None:
    """Đồng bộ snapshot buff bang vào save_data của mọi thành viên."""
    if guild is None:
        return
    buff = services.guild_buff_for_level(guild.level)
    members = db.scalars(select(GuildMember).where(
        GuildMember.guild_id == guild.id)).all()
    for member in members:
        target = db.get(User, member.user_id)
        if target is None or target.profile is None:
            continue
        save = services.ensure_save_data(target.profile)
        save["guild_buff"] = {
            "guild_id": guild.id, "name": guild.name, "tag": guild.tag,
            "role": member.role, "level": guild.level, **buff,
        }
        target.profile.save_data = save


def _clear_guild_buff(db: Session, user_id: int) -> None:
    target = db.get(User, user_id)
    if target is not None and target.profile is not None:
        save = services.ensure_save_data(target.profile)
        save["guild_buff"] = None
        target.profile.save_data = save


def _guild_payload(db: Session, guild: Guild, viewer: User | None = None) -> dict:
    members = db.scalars(select(GuildMember).where(
        GuildMember.guild_id == guild.id)).all()
    member_rows = []
    for member in members:
        target = db.get(User, member.user_id)
        if target is None:
            continue
        member_rows.append({
            "user_id": target.id, "username": target.username,
            "display_name": target.display_name,
            "avatar_color": target.avatar_color,
            "level": services.clamp_level(target.profile.level) if target.profile else 1,
            "role": member.role, "contribution": member.contribution,
            "joined_at": services._iso(member.joined_at),
        })
    member_rows.sort(key=lambda m: ({"leader": 0, "deputy": 1}.get(m["role"], 2),
                                    -m["contribution"], m["username"]))
    my_role = None
    if viewer is not None:
        mine = next((m for m in members if m.user_id == viewer.id), None)
        my_role = mine.role if mine else None
    return {
        "id": guild.id, "name": guild.name, "tag": guild.tag,
        "description": guild.description, "is_open": guild.is_open,
        "level": guild.level, "points": guild.points,
        "buff": services.guild_buff_for_level(guild.level),
        "member_count": len(member_rows), "max_members": GUILD_MAX_MEMBERS,
        "members": member_rows, "my_role": my_role,
        "created_at": services._iso(guild.created_at),
    }


@app.get("/api/guilds")
def list_guilds(user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    guilds = db.scalars(select(Guild).order_by(
        Guild.level.desc(), Guild.points.desc(), Guild.name.asc())).all()
    membership = _my_membership(db, user.id)
    my_guild = None
    join_requests = []
    if membership is not None:
        guild = db.get(Guild, membership.guild_id)
        if guild is not None:
            my_guild = _guild_payload(db, guild, viewer=user)
            if membership.role in ("leader", "deputy"):
                requests = db.scalars(select(GuildJoinRequest).where(
                    GuildJoinRequest.guild_id == guild.id)).all()
                for req in requests:
                    target = db.get(User, req.user_id)
                    if target is not None:
                        join_requests.append({
                            "user_id": target.id, "username": target.username,
                            "display_name": target.display_name,
                            "level": services.clamp_level(target.profile.level) if target.profile else 1,
                            "created_at": services._iso(req.created_at),
                        })
    pending_ids = [r.guild_id for r in db.scalars(select(GuildJoinRequest).where(
        GuildJoinRequest.user_id == user.id)).all()]
    return {
        "guilds": [_guild_payload(db, g, viewer=user) for g in guilds],
        "my_guild": my_guild,
        "join_requests": join_requests,
        "pending_guild_ids": pending_ids,
        "create_cost_gold": GUILD_CREATE_COST_GOLD,
        "profile": services.profile_payload(user.profile),
    }


@app.post("/api/guilds")
def create_guild(payload: GuildCreateRequest,
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    rate_limit(f"guild-create:{user.id}", limit=5, window_seconds=3600)
    if _my_membership(db, user.id) is not None:
        raise HTTPException(status_code=400, detail="Bạn đã ở trong một bang hội rồi")
    if not payload.name:
        raise HTTPException(status_code=400, detail="Tên bang không được trống")
    if db.scalar(select(Guild.id).where(func.lower(Guild.name) == payload.name.lower())):
        raise HTTPException(status_code=400, detail="Tên bang đã được sử dụng")
    if db.scalar(select(Guild.id).where(Guild.tag == payload.tag)):
        raise HTTPException(status_code=400, detail="Tag bang đã được sử dụng")
    profile = user.profile
    if profile.bank_gold < GUILD_CREATE_COST_GOLD:
        raise HTTPException(
            status_code=400,
            detail=f"Tạo bang cần {GUILD_CREATE_COST_GOLD} vàng (bạn có {profile.bank_gold})")
    profile.bank_gold -= GUILD_CREATE_COST_GOLD
    guild = Guild(name=payload.name, tag=payload.tag,
                  description=payload.description, leader_id=user.id,
                  is_open=payload.is_open, level=1, points=0)
    db.add(guild)
    db.flush()
    db.add(GuildMember(guild_id=guild.id, user_id=user.id, role="leader"))
    db.flush()
    _sync_guild_buff(db, guild)
    db.commit(); db.refresh(guild); db.refresh(profile)
    return {"guild": _guild_payload(db, guild, viewer=user),
            "profile": services.profile_payload(profile)}


@app.post("/api/guilds/{guild_id}/join")
def join_guild(guild_id: int, user: User = Depends(get_current_user),
               db: Session = Depends(get_db)):
    if _my_membership(db, user.id) is not None:
        raise HTTPException(status_code=400, detail="Bạn đã ở trong một bang hội rồi")
    guild = db.get(Guild, guild_id)
    if guild is None:
        raise HTTPException(status_code=404, detail="Bang hội không tồn tại")
    member_count = db.scalar(select(func.count(GuildMember.id)).where(
        GuildMember.guild_id == guild.id)) or 0
    if member_count >= GUILD_MAX_MEMBERS:
        raise HTTPException(status_code=400, detail="Bang đã đầy thành viên")
    if not guild.is_open:
        existing = db.scalar(select(GuildJoinRequest).where(
            GuildJoinRequest.guild_id == guild.id,
            GuildJoinRequest.user_id == user.id))
        if existing is None:
            db.add(GuildJoinRequest(guild_id=guild.id, user_id=user.id))
            db.commit()
        return {"status": "pending", "guild": _guild_payload(db, guild, viewer=user),
                "message": "Đã gửi đơn xin vào bang, chờ bang chủ/phó bang duyệt."}
    db.add(GuildMember(guild_id=guild.id, user_id=user.id, role="member"))
    db.flush()
    _sync_guild_buff(db, guild)
    db.commit(); db.refresh(guild)
    return {"status": "joined", "guild": _guild_payload(db, guild, viewer=user),
            "profile": services.profile_payload(user.profile)}


@app.post("/api/guilds/requests/approve")
def approve_join_request(payload: GuildMemberActionRequest,
                         user: User = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    membership = _my_membership(db, user.id)
    if membership is None or membership.role not in ("leader", "deputy"):
        raise HTTPException(status_code=403, detail="Chỉ bang chủ/phó bang mới duyệt đơn")
    guild = db.get(Guild, membership.guild_id)
    request_row = db.scalar(select(GuildJoinRequest).where(
        GuildJoinRequest.guild_id == guild.id,
        GuildJoinRequest.user_id == payload.user_id))
    if request_row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy đơn xin vào bang")
    if _my_membership(db, payload.user_id) is not None:
        db.delete(request_row); db.commit()
        raise HTTPException(status_code=400, detail="Người này đã ở trong bang khác")
    db.delete(request_row)
    db.add(GuildMember(guild_id=guild.id, user_id=payload.user_id, role="member"))
    db.flush()
    _sync_guild_buff(db, guild)
    db.commit(); db.refresh(guild)
    return {"guild": _guild_payload(db, guild, viewer=user)}


@app.post("/api/guilds/requests/reject")
def reject_join_request(payload: GuildMemberActionRequest,
                        user: User = Depends(get_current_user),
                        db: Session = Depends(get_db)):
    membership = _my_membership(db, user.id)
    if membership is None or membership.role not in ("leader", "deputy"):
        raise HTTPException(status_code=403, detail="Chỉ bang chủ/phó bang mới duyệt đơn")
    request_row = db.scalar(select(GuildJoinRequest).where(
        GuildJoinRequest.guild_id == membership.guild_id,
        GuildJoinRequest.user_id == payload.user_id))
    if request_row is not None:
        db.delete(request_row)
        db.commit()
    guild = db.get(Guild, membership.guild_id)
    return {"guild": _guild_payload(db, guild, viewer=user)}


@app.post("/api/guilds/leave")
def leave_guild(user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    membership = _my_membership(db, user.id)
    if membership is None:
        raise HTTPException(status_code=400, detail="Bạn chưa ở trong bang hội nào")
    if membership.role == "leader":
        raise HTTPException(
            status_code=400,
            detail="Bang chủ không rời bang trực tiếp được — hãy giải tán bang hoặc chuyển quyền trước")
    _clear_guild_buff(db, user.id)
    db.delete(membership)
    db.commit()
    return {"status": "left", "profile": services.profile_payload(user.profile)}


@app.post("/api/guilds/kick")
def kick_member(payload: GuildMemberActionRequest,
                user: User = Depends(get_current_user),
                db: Session = Depends(get_db)):
    membership = _my_membership(db, user.id)
    if membership is None or membership.role != "leader":
        raise HTTPException(status_code=403, detail="Chỉ bang chủ mới đuổi thành viên")
    if payload.user_id == user.id:
        raise HTTPException(status_code=400, detail="Không thể tự đuổi chính mình")
    target = db.scalar(select(GuildMember).where(
        GuildMember.guild_id == membership.guild_id,
        GuildMember.user_id == payload.user_id))
    if target is None:
        raise HTTPException(status_code=404, detail="Thành viên không ở trong bang")
    _clear_guild_buff(db, payload.user_id)
    db.delete(target)
    db.commit()
    guild = db.get(Guild, membership.guild_id)
    return {"guild": _guild_payload(db, guild, viewer=user)}


@app.post("/api/guilds/role")
def set_member_role(payload: GuildRoleRequest,
                    user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    if payload.role not in ("deputy", "member"):
        raise HTTPException(status_code=400, detail="role phải là deputy hoặc member")
    membership = _my_membership(db, user.id)
    if membership is None or membership.role != "leader":
        raise HTTPException(status_code=403, detail="Chỉ bang chủ mới bổ nhiệm phó bang")
    target = db.scalar(select(GuildMember).where(
        GuildMember.guild_id == membership.guild_id,
        GuildMember.user_id == payload.user_id))
    if target is None or target.role == "leader":
        raise HTTPException(status_code=404, detail="Thành viên không hợp lệ")
    target.role = payload.role
    db.flush()
    guild = db.get(Guild, membership.guild_id)
    _sync_guild_buff(db, guild)
    db.commit(); db.refresh(guild)
    return {"guild": _guild_payload(db, guild, viewer=user)}


@app.delete("/api/guilds/mine")
def disband_guild(user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    membership = _my_membership(db, user.id)
    if membership is None or membership.role != "leader":
        raise HTTPException(status_code=403, detail="Chỉ bang chủ mới giải tán bang")
    guild = db.get(Guild, membership.guild_id)
    member_ids = [m.user_id for m in db.scalars(select(GuildMember).where(
        GuildMember.guild_id == guild.id)).all()]
    for member_id in member_ids:
        _clear_guild_buff(db, member_id)
    # Xóa thủ công các bảng con (SQLite test không bật FK cascade).
    for model in (GuildChatMessage, GuildJoinRequest, GuildBossState, GuildMember):
        for row in db.scalars(select(model).where(model.guild_id == guild.id)).all():
            db.delete(row)
    db.delete(guild)
    db.commit()
    return {"status": "disbanded", "profile": services.profile_payload(user.profile)}


@app.get("/api/guilds/chat")
def get_guild_chat(user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    membership = _my_membership(db, user.id)
    if membership is None:
        raise HTTPException(status_code=400, detail="Bạn chưa ở trong bang hội nào")
    rows = db.scalars(select(GuildChatMessage).where(
        GuildChatMessage.guild_id == membership.guild_id)
        .order_by(GuildChatMessage.id.desc()).limit(50)).all()
    messages = [{
        "id": row.id, "user_id": row.user_id, "username": row.username,
        "display_name": row.display_name, "message": row.message,
        "created_at": services._iso(row.created_at),
    } for row in reversed(rows)]
    return {"messages": messages}


@app.post("/api/guilds/chat")
def post_guild_chat(payload: GuildChatRequest,
                    user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    rate_limit(f"guild-chat:{user.id}", limit=20, window_seconds=60)
    membership = _my_membership(db, user.id)
    if membership is None:
        raise HTTPException(status_code=400, detail="Bạn chưa ở trong bang hội nào")
    row = GuildChatMessage(guild_id=membership.guild_id, user_id=user.id,
                           username=user.username, display_name=user.display_name,
                           message=payload.message)
    db.add(row)
    db.commit(); db.refresh(row)
    return {"message": {"id": row.id, "user_id": row.user_id,
                        "username": row.username, "display_name": row.display_name,
                        "message": row.message,
                        "created_at": services._iso(row.created_at)}}


@app.post("/api/guilds/contribute")
def contribute_guild(payload: GuildContributeRequest,
                     user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    rate_limit(f"guild-contribute:{user.id}", limit=30, window_seconds=300)
    if payload.currency not in ("gold", "gems"):
        raise HTTPException(status_code=400, detail="currency phải là gold hoặc gems")
    membership = _my_membership(db, user.id)
    if membership is None:
        raise HTTPException(status_code=400, detail="Bạn chưa ở trong bang hội nào")
    guild = db.get(Guild, membership.guild_id)
    profile = user.profile
    save = services.ensure_save_data(profile)
    if payload.currency == "gold":
        if profile.bank_gold < payload.amount:
            raise HTTPException(status_code=400, detail="Không đủ vàng")
        profile.bank_gold -= payload.amount
        points = payload.amount // 100
    else:
        if save["gems"] < payload.amount:
            raise HTTPException(status_code=400, detail="Không đủ kim cương")
        save["gems"] -= payload.amount
        points = payload.amount * 2
    if points <= 0:
        raise HTTPException(status_code=400,
                            detail="Cống hiến tối thiểu 100 vàng hoặc 1 kim cương")
    level_before = guild.level
    guild.points += points
    guild.level = services.guild_level_for_points(guild.points)
    membership.contribution += points
    profile.save_data = save
    db.flush()
    _sync_guild_buff(db, guild)
    db.commit(); db.refresh(guild); db.refresh(profile)
    return {"points_gained": points, "guild_level_before": level_before,
            "guild": _guild_payload(db, guild, viewer=user),
            "profile": services.profile_payload(profile)}


def _guild_boss_today(db: Session, guild: Guild) -> GuildBossState:
    today = services.today_vn_str()
    state = db.scalar(select(GuildBossState).where(
        GuildBossState.guild_id == guild.id,
        GuildBossState.boss_date == today))
    if state is None:
        member_count = db.scalar(select(func.count(GuildMember.id)).where(
            GuildMember.guild_id == guild.id)) or 1
        state = GuildBossState(
            guild_id=guild.id, boss_date=today,
            boss_name=services.guild_boss_name_for_date(today),
            max_hp=services.guild_boss_hp(guild.level, member_count),
            damage_total=0, defeated=False, contributions={})
        db.add(state)
        db.flush()
    return state


def _guild_boss_payload(db: Session, state: GuildBossState, viewer_id: int) -> dict:
    contributions = state.contributions or {}
    rows = []
    for uid_str, entry in contributions.items():
        target = db.get(User, int(uid_str))
        rows.append({
            "user_id": int(uid_str),
            "username": target.username if target else uid_str,
            "display_name": target.display_name if target else uid_str,
            "damage": int(entry.get("damage", 0)),
            "attempts": int(entry.get("attempts", 0)),
            "claimed": bool(entry.get("claimed", False)),
        })
    rows.sort(key=lambda r: -r["damage"])
    for idx, row in enumerate(rows, start=1):
        row["rank"] = idx
    mine = contributions.get(str(viewer_id)) or {}
    return {
        "id": state.id, "date": state.boss_date, "boss_name": state.boss_name,
        "max_hp": state.max_hp,
        "current_hp": max(0, state.max_hp - state.damage_total),
        "damage_total": state.damage_total, "defeated": state.defeated,
        "contributions": rows,
        "my_damage": int(mine.get("damage", 0)),
        "my_attempts": int(mine.get("attempts", 0)),
        "attempts_left": max(0, 3 - int(mine.get("attempts", 0))),
        "can_claim": state.defeated and int(mine.get("damage", 0)) > 0
        and not mine.get("claimed"),
    }


@app.get("/api/guilds/boss")
def get_guild_boss(user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)):
    membership = _my_membership(db, user.id)
    if membership is None:
        raise HTTPException(status_code=400, detail="Bạn chưa ở trong bang hội nào")
    guild = db.get(Guild, membership.guild_id)
    state = _guild_boss_today(db, guild)
    db.commit(); db.refresh(state)
    return {"boss": _guild_boss_payload(db, state, user.id),
            "guild": _guild_payload(db, guild, viewer=user)}


@app.post("/api/guilds/boss/damage")
def submit_guild_boss_damage(payload: BossDamageRequest,
                             user: User = Depends(get_current_user),
                             db: Session = Depends(get_db)):
    rate_limit(f"guild-boss:{user.id}", limit=20, window_seconds=300)
    membership = _my_membership(db, user.id)
    if membership is None:
        raise HTTPException(status_code=400, detail="Bạn chưa ở trong bang hội nào")
    guild = db.get(Guild, membership.guild_id)
    state = _guild_boss_today(db, guild)
    if state.defeated:
        raise HTTPException(status_code=400, detail="Boss bang hôm nay đã bị hạ, nhận thưởng nhé!")
    contributions = dict(state.contributions or {})
    mine = dict(contributions.get(str(user.id)) or
                {"damage": 0, "attempts": 0, "claimed": False})
    processed = mine.get("processed_keys") or []
    if payload.idempotency_key in processed:
        return {"boss": _guild_boss_payload(db, state, user.id), "duplicate": True}
    if mine["attempts"] >= 3:
        raise HTTPException(status_code=400, detail="Đã hết 3 lượt đánh boss bang hôm nay")
    profile = user.profile
    character = services.character_payload(profile)
    cap = services.damage_cap(payload.duration_seconds,
                              (character["final_stats"] or {}).get("damage", 30))
    if payload.damage > cap:
        raise HTTPException(status_code=400, detail="Sát thương nộp lên quá cao so với thời gian trận")
    remaining = max(0, state.max_hp - state.damage_total)
    applied = min(payload.damage, remaining)
    state.damage_total += applied
    if state.damage_total >= state.max_hp:
        state.defeated = True
    mine["damage"] = int(mine.get("damage", 0)) + applied
    mine["attempts"] = int(mine.get("attempts", 0)) + 1
    mine["processed_keys"] = (processed + [payload.idempotency_key])[-10:]
    contributions[str(user.id)] = mine
    state.contributions = contributions
    save = services.ensure_save_data(profile)
    pet_progress = services.grant_pet_xp(save, 50)
    profile.save_data = save
    db.commit(); db.refresh(state); db.refresh(profile)
    return {"boss": _guild_boss_payload(db, state, user.id),
            "damage_applied": applied, "defeated": state.defeated,
            "pet": pet_progress, "duplicate": False,
            "profile": services.profile_payload(profile)}


@app.post("/api/guilds/boss/claim")
def claim_guild_boss(user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    membership = _my_membership(db, user.id)
    if membership is None:
        raise HTTPException(status_code=400, detail="Bạn chưa ở trong bang hội nào")
    guild = db.get(Guild, membership.guild_id)
    state = _guild_boss_today(db, guild)
    contributions = dict(state.contributions or {})
    mine = dict(contributions.get(str(user.id)) or {})
    if not state.defeated:
        raise HTTPException(status_code=400, detail="Boss bang chưa bị hạ")
    if int(mine.get("damage", 0)) <= 0:
        raise HTTPException(status_code=400, detail="Bạn chưa gây sát thương lên boss bang hôm nay")
    if mine.get("claimed"):
        raise HTTPException(status_code=400, detail="Bạn đã nhận thưởng boss bang hôm nay rồi")
    rewards = services.guild_boss_reward(int(mine["damage"]),
                                         state.damage_total, True)
    profile = user.profile
    save = services.ensure_save_data(profile)
    profile.bank_gold += rewards["gold"]
    save["gems"] += rewards["gems"]
    save["enhancement_stones"] += rewards["stones"]
    save["pet_eggs"] += rewards["eggs"]
    mine["claimed"] = True
    contributions[str(user.id)] = mine
    state.contributions = contributions
    profile.save_data = save
    db.commit(); db.refresh(state); db.refresh(profile)
    return {"rewards": rewards, "boss": _guild_boss_payload(db, state, user.id),
            "profile": services.profile_payload(profile)}


# =====================================================================
# GÓI 3 — Boss thế giới / Sự kiện / Điểm danh / Tháp vô tận
# =====================================================================
def _world_boss_event_for_slot(db: Session, slot: dict) -> WorldBossEvent:
    event = db.scalar(select(WorldBossEvent).where(
        WorldBossEvent.slot_key == slot["slot_key"]))
    if event is None:
        event = WorldBossEvent(
            slot_key=slot["slot_key"], boss_name=slot["boss_name"],
            max_hp=services.world_boss_hp_for_slot(slot["slot_key"]),
            damage_total=0, defeated=False, manual=False,
            starts_at=slot["starts_at"], ends_at=slot["ends_at"])
        db.add(event)
        db.flush()
    return event


def _active_world_boss(db: Session) -> WorldBossEvent | None:
    """Đợt boss đang diễn ra: ưu tiên đợt admin mở thủ công còn hạn."""
    now = services.datetime.now(services.timezone.utc)
    manual = db.scalars(select(WorldBossEvent).where(
        WorldBossEvent.manual.is_(True)).order_by(
        WorldBossEvent.id.desc())).all()
    for event in manual:
        ends = event.ends_at
        if ends.tzinfo is None:
            ends = ends.replace(tzinfo=services.timezone.utc)
        starts = event.starts_at
        if starts.tzinfo is None:
            starts = starts.replace(tzinfo=services.timezone.utc)
        if starts <= now < ends:
            return event
    schedule = services.world_boss_schedule(now)
    if schedule["active"] is not None:
        return _world_boss_event_for_slot(db, schedule["active"])
    return None


def _world_boss_payload(db: Session, event: WorldBossEvent | None,
                        viewer_id: int | None) -> dict | None:
    if event is None:
        return None
    rows = db.scalars(select(WorldBossDamage).where(
        WorldBossDamage.event_id == event.id)
        .order_by(WorldBossDamage.damage.desc())).all()
    leaderboard = []
    my_row = None
    for idx, row in enumerate(rows, start=1):
        entry = {"rank": idx, "user_id": row.user_id, "username": row.username,
                 "display_name": row.display_name, "damage": row.damage,
                 "attempts": row.attempts, "claimed": row.claimed}
        leaderboard.append(entry)
        if viewer_id is not None and row.user_id == viewer_id:
            my_row = entry
    now = services.datetime.now(services.timezone.utc)
    ends = event.ends_at
    if ends.tzinfo is None:
        ends = ends.replace(tzinfo=services.timezone.utc)
    ended = now >= ends
    return {
        "id": event.id, "slot_key": event.slot_key,
        "boss_name": event.boss_name, "max_hp": event.max_hp,
        "current_hp": max(0, event.max_hp - event.damage_total),
        "damage_total": event.damage_total, "defeated": event.defeated,
        "manual": event.manual,
        "starts_at": services._iso(event.starts_at),
        "ends_at": services._iso(event.ends_at),
        "ended": ended,
        "leaderboard": leaderboard[:50],
        "my": my_row,
        "can_claim": bool(my_row and my_row["damage"] > 0 and not my_row["claimed"]
                          and (event.defeated or ended)),
    }


@app.get("/api/world-boss")
def get_world_boss(me_user: User | None = Depends(get_optional_user),
                   db: Session = Depends(get_db)):
    now = services.datetime.now(services.timezone.utc)
    schedule = services.world_boss_schedule(now)
    active_event = _active_world_boss(db)
    previous_payload = None
    if schedule["previous"] is not None:
        prev_event = db.scalar(select(WorldBossEvent).where(
            WorldBossEvent.slot_key == schedule["previous"]["slot_key"]))
        if prev_event is not None and (active_event is None or prev_event.id != active_event.id):
            previous_payload = _world_boss_payload(
                db, prev_event, me_user.id if me_user else None)
    db.commit()
    next_slot = schedule["next"]
    return {
        "active": _world_boss_payload(db, active_event, me_user.id if me_user else None),
        "previous": previous_payload,
        "schedule": {
            "hours_vn": schedule["hours_vn"],
            "duration_minutes": schedule["duration_minutes"],
            "next_boss_name": next_slot["boss_name"] if next_slot else None,
            "next_starts_at": services._iso(next_slot["starts_at"]) if next_slot else None,
        },
        "event": services.weekly_event(now),
    }


@app.post("/api/world-boss/damage")
def submit_world_boss_damage(payload: BossDamageRequest,
                             user: User = Depends(get_current_user),
                             db: Session = Depends(get_db)):
    rate_limit(f"world-boss:{user.id}", limit=20, window_seconds=300)
    event = _active_world_boss(db)
    if event is None:
        raise HTTPException(
            status_code=400,
            detail="Hiện không có đợt boss thế giới nào. Boss xuất hiện lúc 9h, 13h, 19h, 21h (giờ VN).")
    profile = user.profile
    save = services.ensure_save_data(profile)
    processed = save.get("world_boss_keys") or []
    if payload.idempotency_key in processed:
        return {"boss": _world_boss_payload(db, event, user.id), "duplicate": True}
    if event.defeated:
        raise HTTPException(status_code=400, detail="Boss thế giới đợt này đã bị hạ, nhận thưởng nhé!")
    row = db.scalar(select(WorldBossDamage).where(
        WorldBossDamage.event_id == event.id,
        WorldBossDamage.user_id == user.id))
    character = services.character_payload(profile, save)
    cap = services.damage_cap(payload.duration_seconds,
                              (character["final_stats"] or {}).get("damage", 30))
    if payload.damage > cap:
        raise HTTPException(status_code=400, detail="Sát thương nộp lên quá cao so với thời gian trận")
    remaining = max(0, event.max_hp - event.damage_total)
    applied = min(payload.damage, remaining)
    event.damage_total += applied
    if event.damage_total >= event.max_hp:
        event.defeated = True
    if row is None:
        row = WorldBossDamage(event_id=event.id, user_id=user.id,
                              username=user.username,
                              display_name=user.display_name,
                              damage=0, attempts=0, claimed=False)
        db.add(row)
    row.damage += applied
    row.attempts += 1
    save["world_boss_keys"] = (processed + [payload.idempotency_key])[-20:]
    pet_progress = services.grant_pet_xp(save, 60)
    profile.save_data = save
    db.commit(); db.refresh(event); db.refresh(profile)
    return {"boss": _world_boss_payload(db, event, user.id),
            "damage_applied": applied, "defeated": event.defeated,
            "pet": pet_progress, "duplicate": False,
            "profile": services.profile_payload(profile)}


@app.post("/api/world-boss/claim")
def claim_world_boss(user: User = Depends(get_current_user),
                     db: Session = Depends(get_db)):
    # Nhận thưởng đợt đang diễn ra (đã hạ) hoặc đợt gần nhất đã kết thúc.
    now = services.datetime.now(services.timezone.utc)
    candidates = db.scalars(select(WorldBossEvent).order_by(
        WorldBossEvent.id.desc()).limit(5)).all()
    target_event = None
    target_row = None
    for event in candidates:
        row = db.scalar(select(WorldBossDamage).where(
            WorldBossDamage.event_id == event.id,
            WorldBossDamage.user_id == user.id))
        if row is None or row.damage <= 0 or row.claimed:
            continue
        ends = event.ends_at
        if ends.tzinfo is None:
            ends = ends.replace(tzinfo=services.timezone.utc)
        if event.defeated or now >= ends:
            target_event, target_row = event, row
            break
    if target_event is None:
        raise HTTPException(
            status_code=400,
            detail="Chưa có thưởng boss thế giới để nhận (boss chưa bị hạ hoặc bạn đã nhận rồi)")
    rank = (db.scalar(select(func.count(WorldBossDamage.id)).where(
        WorldBossDamage.event_id == target_event.id,
        WorldBossDamage.damage > target_row.damage)) or 0) + 1
    rewards = services.world_boss_reward(rank, target_row.damage,
                                         target_event.defeated)
    profile = user.profile
    save = services.ensure_save_data(profile)
    profile.bank_gold += rewards["gold"]
    save["gems"] += rewards["gems"]
    save["enhancement_stones"] += rewards["stones"]
    save["pet_eggs"] += rewards["eggs"]
    wing_granted = None
    if rewards.get("wing"):
        wing_id = rewards["wing"]
        if wing_id in save["unbound_wings"]:
            save["enhancement_stones"] += 15
            save["gems"] += 20
            wing_granted = {"wing_id": wing_id, "duplicate": True,
                            "converted_stones": 15, "converted_gems": 20}
        else:
            # Thưởng boss thế giới là đồ KHÔNG KHÓA.
            save["unbound_wings"] = list(save["unbound_wings"]) + [wing_id]
            if wing_id not in save["owned_wings"]:
                save["owned_wings"] = list(save["owned_wings"]) + [wing_id]
            if not save.get("selected_wing"):
                save["selected_wing"] = wing_id
            wing_granted = {"wing_id": wing_id, "duplicate": False,
                            "name": services.CATALOG_BY_ID[wing_id]["name"]}
    target_row.claimed = True
    profile.save_data = save
    db.commit(); db.refresh(target_event); db.refresh(profile)
    return {"rewards": rewards, "rank": rank, "wing": wing_granted,
            "boss": _world_boss_payload(db, target_event, user.id),
            "profile": services.profile_payload(profile)}


@app.post("/api/admin/world-boss/start")
def admin_start_world_boss(payload: AdminWorldBossStartRequest,
                           admin: User = Depends(require_admin),
                           db: Session = Depends(get_db)):
    """Admin mở đợt boss thế giới thủ công (demo/test ngoài lịch giờ)."""
    now = services.datetime.now(services.timezone.utc)
    event = WorldBossEvent(
        slot_key=f"manual-{int(now.timestamp())}",
        boss_name=payload.boss_name.strip() or "Ma Vương Thử Nghiệm",
        max_hp=payload.max_hp, damage_total=0, defeated=False, manual=True,
        starts_at=now,
        ends_at=now + services.timedelta(minutes=payload.duration_minutes))
    db.add(event)
    services.write_audit(db, admin, "world_boss_start", "world_boss",
                         event.slot_key, {"max_hp": payload.max_hp})
    db.commit(); db.refresh(event)
    return {"boss": _world_boss_payload(db, event, admin.id)}


@app.get("/api/events")
def get_events(user: User = Depends(get_current_user)):
    save = services.ensure_save_data(user.profile)
    return {
        "event": services.weekly_event(),
        "checkin": services.checkin_payload(save),
        "profile": services.profile_payload(user.profile),
    }


@app.post("/api/events/checkin")
def claim_checkin(user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    profile = user.profile
    save = services.ensure_save_data(profile)
    try:
        reward = services.claim_checkin(save)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    profile.bank_gold += reward["gold"]
    save["gems"] += reward["gems"]
    # Quà điểm danh là đồ KHÓA.
    services.add_bound_item(save, "enhancement_stone", reward["stones"])
    services.add_bound_item(save, "pet_egg", reward["eggs"])
    profile.save_data = save
    db.commit(); db.refresh(profile)
    return {"reward": reward,
            "checkin": services.checkin_payload(services.ensure_save_data(profile)),
            "event": services.weekly_event(),
            "profile": services.profile_payload(profile)}


def _tower_leaderboard(db: Session, limit: int = 50) -> list[dict]:
    rows = db.execute(
        select(User, PlayerProfile)
        .join(PlayerProfile, PlayerProfile.user_id == User.id)
        .where(User.is_banned.is_(False))
    ).all()
    entries = []
    for target, profile in rows:
        save = services.ensure_save_data(profile)
        tower = save.get("tower") or {}
        entries.append({
            "user_id": target.id, "username": target.username,
            "display_name": target.display_name,
            "avatar_color": target.avatar_color, "is_demo": target.is_demo,
            "level": services.clamp_level(profile.level),
            "class": save.get("character_class"),
            "best_floor": int(tower.get("best_floor", 0)),
            "total_runs": int(tower.get("total_runs", 0)),
        })
    entries.sort(key=lambda e: (-e["best_floor"], e["username"]))
    for idx, entry in enumerate(entries, start=1):
        entry["rank"] = idx
    return entries[:limit]


@app.get("/api/tower")
def get_tower(user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    save = services.ensure_save_data(user.profile)
    return {"tower": {"best_floor": save["tower"]["best_floor"],
                      "total_runs": save["tower"]["total_runs"]},
            "leaderboard": _tower_leaderboard(db),
            "profile": services.profile_payload(user.profile)}


@app.post("/api/tower/submit")
def submit_tower(payload: TowerSubmitRequest,
                 user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)):
    rate_limit(f"tower:{user.id}", limit=30, window_seconds=300)
    profile = user.profile
    save = services.ensure_save_data(profile)
    tower = save["tower"]
    if payload.idempotency_key in tower["processed_keys"]:
        return {"duplicate": True, "rewards": {"gold": 0, "xp": 0, "gems": 0,
                                              "stones": 0, "eggs": 0},
                "tower": {"best_floor": tower["best_floor"],
                          "total_runs": tower["total_runs"]},
                "profile": services.profile_payload(profile)}
    # Validate hợp lý: mỗi tầng cần thời gian/quái tối thiểu.
    if payload.floor > payload.duration_seconds // 8 + 2:
        raise HTTPException(status_code=400, detail="Số tầng quá cao so với thời gian leo tháp")
    if payload.kills > payload.duration_seconds * 20 + 100:
        raise HTTPException(status_code=400, detail="kills quá cao so với thời gian chơi")
    if payload.floor > 0 and payload.kills < payload.floor * 2:
        raise HTTPException(status_code=400, detail="kills quá thấp so với số tầng đã leo")
    rewards = services.tower_rewards(payload.floor, payload.kills)
    level_before = services.clamp_level(profile.level)
    profile.bank_gold += rewards["gold"]
    profile.xp += rewards["xp"]
    profile.level = services.clamp_level(
        max(level_before, services.level_for_xp(profile.xp)))
    save["gems"] += rewards["gems"]
    save["enhancement_stones"] += rewards["stones"]
    save["pet_eggs"] += rewards["eggs"]
    is_record = payload.floor > tower["best_floor"]
    tower["best_floor"] = max(tower["best_floor"], payload.floor)
    tower["total_runs"] += 1
    tower["processed_keys"] = (tower["processed_keys"] + [payload.idempotency_key])[-50:]
    pet_progress = services.grant_pet_xp(
        save, services.pet_xp_for_run(payload.kills, payload.floor,
                                      payload.floor // 5, False))
    profile.save_data = save
    db.commit(); db.refresh(profile)
    return {"duplicate": False, "rewards": rewards, "is_record": is_record,
            "floor": payload.floor,
            "level": profile.level,
            "levels_gained": max(0, profile.level - level_before),
            "pet": pet_progress,
            "tower": {"best_floor": tower["best_floor"],
                      "total_runs": tower["total_runs"]},
            "leaderboard": _tower_leaderboard(db),
            "profile": services.profile_payload(profile)}


# --------------------------------------------------------------- daily/quest
# =====================================================================
# CHỢ THẾ GIỚI — rao bán đồ giữa người chơi
# =====================================================================
def _market_balances(user: User) -> dict:
    save = services.ensure_save_data(user.profile)
    return {"bank_gold": user.profile.bank_gold, "gems": save["gems"],
            "enhancement_stones": save["enhancement_stones"],
            "pet_eggs": save["pet_eggs"]}


def _market_meta() -> dict:
    return {
        "fee_pct": services.MARKET_FEE_PCT,
        "max_active_listings": services.MARKET_MAX_ACTIVE_LISTINGS,
        "listing_days": services.MARKET_LISTING_DAYS,
        "categories": [{"id": cid, "label": label}
                       for cid, label in services.MARKET_CATEGORIES.items()],
        "rarities": services.copy.deepcopy(services.RARITY_INFO),
        "price_limits": {k: {"min": v[0], "max": v[1]}
                         for k, v in services.MARKET_PRICE_LIMITS.items()},
    }


@app.get("/api/market")
def list_market(
    q: str = Query(default=""),
    category: str = Query(default=""),
    rarity: str = Query(default=""),
    currency: str = Query(default=""),
    sort: str = Query(default="newest"),
    page: int = Query(default=1),
    page_size: int = Query(default=24),
    me_user: User | None = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Danh sách tin rao đang active — khách chưa đăng nhập xem được."""
    if category and category not in services.MARKET_CATEGORIES:
        raise HTTPException(status_code=400, detail="Loại đồ lọc không hợp lệ")
    if rarity and rarity not in services.RARITIES:
        raise HTTPException(status_code=400, detail="Phẩm chất lọc không hợp lệ")
    if currency and currency not in ("gold", "gems"):
        raise HTTPException(status_code=400, detail="Tiền tệ lọc phải là gold hoặc gems")
    if sort not in ("newest", "price_asc", "price_desc"):
        raise HTTPException(
            status_code=400,
            detail="Sắp xếp phải là newest, price_asc hoặc price_desc")
    if services.expire_market_listings(db):
        db.commit()
    stmt = (
        select(MarketListing, User)
        .join(User, User.id == MarketListing.seller_id)
        .where(MarketListing.status == "active",
               MarketListing.quantity > 0)
    )
    if category:
        stmt = stmt.where(MarketListing.category == category)
    if currency:
        stmt = stmt.where(MarketListing.currency == currency)
    rows = db.execute(stmt).all()
    needle = q.strip().lower()
    filtered = []
    for listing, seller in rows:
        info = services.market_item_info(listing.item_id)
        if info is None:
            continue
        if rarity and info["rarity"] != rarity:
            continue
        if needle and needle not in info["name"].lower() \
                and needle not in listing.item_id.lower():
            continue
        filtered.append((listing, seller))
    if sort == "price_asc":
        filtered.sort(key=lambda r: (r[0].unit_price, -r[0].id))
    elif sort == "price_desc":
        filtered.sort(key=lambda r: (-r[0].unit_price, -r[0].id))
    else:
        filtered.sort(key=lambda r: (r[0].created_at, r[0].id), reverse=True)
    page_size = max(1, min(page_size, 60))
    total = len(filtered)
    pages = max(1, (total + page_size - 1) // page_size)
    page = max(1, min(page, pages))
    chunk = filtered[(page - 1) * page_size: page * page_size]
    viewer_id = me_user.id if me_user is not None else None
    return {
        "listings": [services.market_listing_payload(listing, seller, viewer_id)
                     for listing, seller in chunk],
        "total": total, "page": page, "pages": pages, "page_size": page_size,
        "meta": _market_meta(),
        "balances": _market_balances(me_user) if me_user is not None else None,
        "my_active_count": (
            db.scalar(select(func.count(MarketListing.id)).where(
                MarketListing.seller_id == me_user.id,
                MarketListing.status == "active")) or 0
        ) if me_user is not None else 0,
    }


@app.post("/api/market/listings")
def create_market_listing(
    payload: MarketListingCreateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Đăng rao bán: server ký gửi (trừ đồ khỏi túi ngay). Giá là đơn giá."""
    rate_limit(f"market-list:{user.id}", limit=30, window_seconds=300)
    info = services.market_item_info(payload.item_id)
    if info is None:
        raise HTTPException(
            status_code=400,
            detail="Món này không rao bán được. Chỉ bán trang bị, bình máu, "
                   "trứng pet, cánh và đá cường hóa.")
    low, high = services.MARKET_PRICE_LIMITS[payload.currency]
    if not (low <= payload.unit_price <= high):
        currency_name = "vàng" if payload.currency == "gold" else "kim cương"
        raise HTTPException(
            status_code=400,
            detail=f"Đơn giá phải từ {low} đến {high:,} {currency_name}".replace(",", "."))
    if info["category"] == "wing" and payload.quantity != 1:
        raise HTTPException(status_code=400, detail="Cánh chỉ rao bán được 1 chiếc mỗi tin")
    if services.expire_market_listings(db):
        db.commit()
    active_count = db.scalar(
        select(func.count(MarketListing.id)).where(
            MarketListing.seller_id == user.id,
            MarketListing.status == "active")) or 0
    if active_count >= services.MARKET_MAX_ACTIVE_LISTINGS:
        raise HTTPException(
            status_code=400,
            detail=f"Bạn đang có {active_count} tin rao, tối đa "
                   f"{services.MARKET_MAX_ACTIVE_LISTINGS} tin. Hãy hủy bớt tin cũ.")
    profile = user.profile
    save = services.ensure_save_data(profile)
    try:
        level = services.market_deduct_item(save, payload.item_id, payload.quantity)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    now = services.datetime.now(services.timezone.utc)
    listing = MarketListing(
        seller_id=user.id, item_id=payload.item_id, category=info["category"],
        quantity=payload.quantity, enhancement_level=level,
        currency=payload.currency, unit_price=payload.unit_price,
        status="active", created_at=now,
        expires_at=now + services.timedelta(days=services.MARKET_LISTING_DAYS),
    )
    profile.save_data = save
    db.add(listing)
    db.commit()
    db.refresh(listing)
    db.refresh(profile)
    return {
        "listing": services.market_listing_payload(listing, user, user.id),
        "profile": services.profile_payload(profile),
        "inventory": services.inventory_payload(profile),
        "companions": services.companions_payload(profile),
        "balances": _market_balances(user),
    }


@app.get("/api/market/mine")
def my_market(user: User = Depends(get_current_user),
              db: Session = Depends(get_db)):
    """Tin đang rao của tôi + lịch sử mua/bán của tôi."""
    if services.expire_market_listings(db):
        db.commit()
    listings = db.scalars(
        select(MarketListing)
        .where(MarketListing.seller_id == user.id,
               MarketListing.status == "active")
        .order_by(MarketListing.created_at.desc(), MarketListing.id.desc())
    ).all()
    transactions = db.scalars(
        select(MarketTransaction)
        .where(or_(MarketTransaction.buyer_id == user.id,
                   MarketTransaction.seller_id == user.id))
        .order_by(MarketTransaction.created_at.desc(),
                  MarketTransaction.id.desc())
        .limit(50)
    ).all()
    return {
        "listings": [services.market_listing_payload(listing, user, user.id)
                     for listing in listings],
        "history": [services.market_transaction_payload(tx, user.id)
                    for tx in transactions],
        "balances": _market_balances(user),
        "meta": _market_meta(),
    }


@app.post("/api/market/listings/{listing_id}/buy")
def buy_market_listing(
    listing_id: int,
    payload: MarketBuyRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Mua đứt (hoặc mua một phần) — giao dịch nguyên tử một transaction.

    Khóa dòng tin rao + profile hai bên (PostgreSQL) để hai người mua
    cùng lúc không nhân đôi đồ/tiền. Phí chợ 5% trừ vào tiền người bán.
    """
    rate_limit(f"market-buy:{user.id}", limit=60, window_seconds=300)
    if services.expire_market_listings(db):
        db.commit()
    stmt = services._market_lock(
        select(MarketListing).where(MarketListing.id == listing_id), db)
    listing = db.scalar(stmt)
    if listing is None:
        raise HTTPException(status_code=404, detail="Tin rao không tồn tại")
    if listing.status != "active" or listing.quantity <= 0:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Tin rao này đã bán, đã hủy hoặc đã hết hạn")
    if listing.seller_id == user.id:
        db.rollback()
        raise HTTPException(status_code=400, detail="Bạn không thể mua tin rao của chính mình")
    quantity = payload.quantity if payload.quantity is not None else listing.quantity
    if quantity > listing.quantity:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=f"Tin này chỉ còn {listing.quantity} món, không đủ {quantity}")
    seller = db.get(User, listing.seller_id)
    if seller is None or seller.profile is None:
        db.rollback()
        raise HTTPException(status_code=409, detail="Người bán không còn tồn tại")
    # Khóa profile hai bên theo thứ tự user_id tăng dần tránh deadlock.
    profile_stmt = services._market_lock(
        select(PlayerProfile)
        .where(PlayerProfile.user_id.in_([user.id, seller.id]))
        .order_by(PlayerProfile.user_id.asc()),
        db,
    )
    profiles = {p.user_id: p for p in db.scalars(profile_stmt).all()}
    buyer_profile = profiles.get(user.id) or user.profile
    seller_profile = profiles.get(seller.id) or seller.profile
    buyer_save = services.ensure_save_data(buyer_profile)
    seller_save = services.ensure_save_data(seller_profile)
    total = int(listing.unit_price) * int(quantity)
    fee = services.market_fee(total)
    seller_received = total - fee
    if listing.currency == "gems":
        if buyer_save["gems"] < total:
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail=f"Không đủ kim cương (có {buyer_save['gems']}, cần {total})")
        buyer_save["gems"] -= total
        seller_save["gems"] += seller_received
    else:
        if buyer_profile.bank_gold < total:
            db.rollback()
            raise HTTPException(
                status_code=400,
                detail=f"Không đủ vàng (có {buyer_profile.bank_gold}, cần {total})")
        buyer_profile.bank_gold -= total
        seller_profile.bank_gold += seller_received
    services.market_grant_item(buyer_save, listing.item_id, quantity,
                               listing.enhancement_level)
    buyer_profile.save_data = buyer_save
    seller_profile.save_data = seller_save
    listing.quantity -= quantity
    if listing.quantity <= 0:
        listing.quantity = 0
        listing.status = "sold"
        listing.buyer_id = user.id
        listing.sold_at = services.datetime.now(services.timezone.utc)
    tx = MarketTransaction(
        listing_id=listing.id, seller_id=seller.id, buyer_id=user.id,
        seller_username=seller.username,
        seller_display_name=seller.display_name,
        buyer_username=user.username, buyer_display_name=user.display_name,
        item_id=listing.item_id, quantity=quantity,
        enhancement_level=listing.enhancement_level,
        currency=listing.currency, unit_price=listing.unit_price,
        total_price=total, fee=fee, seller_received=seller_received,
    )
    db.add(tx)
    db.commit()
    db.refresh(listing)
    db.refresh(tx)
    db.refresh(buyer_profile)
    return {
        "listing": services.market_listing_payload(listing, seller, user.id),
        "transaction": services.market_transaction_payload(tx, user.id),
        "profile": services.profile_payload(buyer_profile),
        "inventory": services.inventory_payload(buyer_profile),
        "companions": services.companions_payload(buyer_profile),
        "balances": _market_balances(user),
    }


@app.delete("/api/market/listings/{listing_id}")
def cancel_market_listing(
    listing_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Hủy tin rao của mình — đồ ký gửi trả về túi."""
    rate_limit(f"market-cancel:{user.id}", limit=60, window_seconds=300)
    if services.expire_market_listings(db):
        db.commit()
    stmt = services._market_lock(
        select(MarketListing).where(MarketListing.id == listing_id), db)
    listing = db.scalar(stmt)
    if listing is None:
        raise HTTPException(status_code=404, detail="Tin rao không tồn tại")
    if listing.seller_id != user.id:
        db.rollback()
        raise HTTPException(status_code=403, detail="Đây không phải tin rao của bạn")
    if listing.status != "active":
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Tin rao đã bán, đã hủy hoặc đã hết hạn")
    profile = user.profile
    save = services.ensure_save_data(profile)
    services.market_grant_item(save, listing.item_id, listing.quantity,
                               listing.enhancement_level)
    profile.save_data = save
    listing.status = "cancelled"
    db.commit()
    db.refresh(listing)
    db.refresh(profile)
    return {
        "listing": services.market_listing_payload(listing, user, user.id),
        "profile": services.profile_payload(profile),
        "inventory": services.inventory_payload(profile),
        "companions": services.companions_payload(profile),
        "balances": _market_balances(user),
    }


@app.get("/api/admin/market")
def admin_market(admin: User = Depends(require_admin),
                 db: Session = Depends(get_db)):
    """Admin xem toàn bộ tin đang rao + giao dịch gần đây."""
    if services.expire_market_listings(db):
        db.commit()
    rows = db.execute(
        select(MarketListing, User)
        .join(User, User.id == MarketListing.seller_id)
        .where(MarketListing.status == "active")
        .order_by(MarketListing.created_at.desc(), MarketListing.id.desc())
        .limit(200)
    ).all()
    transactions = db.scalars(
        select(MarketTransaction)
        .order_by(MarketTransaction.created_at.desc(),
                  MarketTransaction.id.desc())
        .limit(50)
    ).all()
    return {
        "listings": [services.market_listing_payload(listing, seller, admin.id)
                     for listing, seller in rows],
        "transactions": [services.market_transaction_payload(tx, admin.id)
                         for tx in transactions],
        "meta": _market_meta(),
    }


@app.delete("/api/admin/market/listings/{listing_id}")
def admin_delete_market_listing(
    listing_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin gỡ tin vi phạm — đồ ký gửi trả về túi người bán, ghi audit."""
    if services.expire_market_listings(db):
        db.commit()
    stmt = services._market_lock(
        select(MarketListing).where(MarketListing.id == listing_id), db)
    listing = db.scalar(stmt)
    if listing is None:
        raise HTTPException(status_code=404, detail="Tin rao không tồn tại")
    if listing.status != "active":
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Tin rao đã bán, đã hủy hoặc đã hết hạn")
    seller = db.get(User, listing.seller_id)
    if seller is not None and seller.profile is not None:
        save = services.ensure_save_data(seller.profile)
        services.market_grant_item(save, listing.item_id, listing.quantity,
                                   listing.enhancement_level)
        seller.profile.save_data = save
    listing.status = "removed"
    services.write_audit(
        db, admin, "market.listing.remove", "market_listing", listing.id,
        {"item_id": listing.item_id, "quantity": listing.quantity,
         "enhancement_level": listing.enhancement_level,
         "currency": listing.currency, "unit_price": listing.unit_price,
         "seller_id": listing.seller_id,
         "seller_username": seller.username if seller else None},
    )
    db.commit()
    db.refresh(listing)
    return {"ok": True,
            "listing": services.market_listing_payload(listing, seller, admin.id)}


@app.get("/api/daily")
def get_daily(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = user.profile
    save = services.ensure_save_data(profile)
    payload = services.daily_payload(save)  # có thể reset quest theo ngày
    profile.save_data = save
    db.commit()
    return payload


@app.post("/api/daily/claim")
def claim_daily(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = user.profile
    save = services.ensure_save_data(profile)
    try:
        reward = services.claim_daily_reward(save)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    profile.bank_gold += reward
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {
        "reward_gold": reward,
        "profile": services.profile_payload(profile),
        "daily": services.daily_payload(services.ensure_save_data(profile)),
    }


@app.post("/api/quests/{quest_id}/claim")
def claim_quest(
    quest_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    quest_def = next((q for q in services.QUEST_DEFS if q["id"] == quest_id), None)
    if quest_def is None:
        raise HTTPException(status_code=404, detail="Nhiệm vụ không tồn tại")
    profile = user.profile
    save = services.ensure_save_data(profile)
    daily = services.refresh_daily(save)
    state = daily["quests"][quest_id]
    if state["claimed"]:
        raise HTTPException(status_code=400, detail="Nhiệm vụ đã được nhận thưởng")
    if int(state["progress"]) < quest_def["target"]:
        raise HTTPException(status_code=400, detail="Nhiệm vụ chưa hoàn thành")
    state["claimed"] = True
    profile.bank_gold += quest_def["reward_gold"]
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {
        "reward_gold": quest_def["reward_gold"],
        "profile": services.profile_payload(profile),
        "daily": services.daily_payload(services.ensure_save_data(profile)),
    }


# -------------------------------------------------------- config/announce
@app.get("/api/config")
def get_config(db: Session = Depends(get_db)):
    return {"config": services.get_game_config(db)}


@app.get("/api/announcements")
def get_announcements(db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Announcement)
        .where(Announcement.active.is_(True))
        .order_by(Announcement.created_at.desc(), Announcement.id.desc())
    ).all()
    return {"announcements": [services.announcement_payload(a) for a in rows]}


# -------------------------------------------------------------------- admin
def _get_user_or_404(db: Session, user_id: int) -> User:
    user = db.scalar(
        select(User).options(joinedload(User.profile)).where(User.id == user_id)
    )
    if user is None:
        raise HTTPException(status_code=404, detail="Người dùng không tồn tại")
    return user


def _admin_count(db: Session) -> int:
    return db.scalar(
        select(func.count(User.id)).where(
            User.role == "admin", User.is_demo.is_(False)
        )
    ) or 0


def _guard_admin_removal(db: Session, admin: User, target: User, action: str) -> None:
    """Chặn tự khóa/hạ quyền/xóa chính mình và xử lý admin cuối cùng."""
    if target.id == admin.id:
        raise HTTPException(
            status_code=400,
            detail=f"Không thể tự {action} chính mình",
        )
    if target.role == "admin" and _admin_count(db) <= 1:
        raise HTTPException(
            status_code=400,
            detail=f"Không thể {action} admin cuối cùng",
        )


@app.get("/api/admin/dashboard")
def admin_dashboard(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    total_users = db.scalar(
        select(func.count(User.id)).where(User.is_demo.is_(False))
    ) or 0
    banned_users = db.scalar(
        select(func.count(User.id)).where(
            User.is_demo.is_(False), User.is_banned.is_(True)
        )
    ) or 0
    total_runs = db.scalar(select(func.count(GameRun.id))) or 0
    avg_score = db.scalar(select(func.avg(GameRun.score))) or 0
    avg_wave = db.scalar(select(func.avg(GameRun.wave))) or 0
    total_gems = sum(
        services.ensure_save_data(p)["gems"]
        for p in db.scalars(
            select(PlayerProfile)
            .join(User, User.id == PlayerProfile.user_id)
            .where(User.is_demo.is_(False))
        ).all()
    )
    total_stones = sum(
        services.ensure_save_data(p)["enhancement_stones"]
        for p in db.scalars(
            select(PlayerProfile)
            .join(User, User.id == PlayerProfile.user_id)
            .where(User.is_demo.is_(False))
        ).all()
    )
    total_bank_gold = db.scalar(
        select(func.coalesce(func.sum(PlayerProfile.bank_gold), 0))
        .join(User, User.id == PlayerProfile.user_id)
        .where(User.is_demo.is_(False))
    ) or 0
    recent_users = db.scalars(
        select(User).order_by(User.created_at.desc(), User.id.desc()).limit(10)
    ).all()
    recent_run_rows = db.execute(
        select(GameRun, User.username)
        .join(User, User.id == GameRun.user_id)
        .order_by(GameRun.created_at.desc(), GameRun.id.desc())
        .limit(10)
    ).all()
    return {
        "stats": {
            "total_users": total_users,
            "active_users": total_users - banned_users,
            "banned_users": banned_users,
            "total_runs": total_runs,
            "avg_score": round(float(avg_score), 2),
            "avg_wave": round(float(avg_wave), 2),
            "total_bank_gold": int(total_bank_gold),
            "total_gems": int(total_gems),
            "total_enhancement_stones": int(total_stones),
        },
        "recent_users": [services.user_lite_payload(u) for u in recent_users],
        "recent_runs": [
            {**services.run_payload(run), "username": username}
            for run, username in recent_run_rows
        ],
    }


@app.get("/api/admin/users")
def admin_users(
    q: str = Query(default=""),
    role: str = Query(default=""),
    status: str = Query(default=""),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    stmt = select(User).options(joinedload(User.profile))
    if q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(or_(
            User.email.ilike(pattern),
            User.username.ilike(pattern),
            User.display_name.ilike(pattern),
        ))
    if role:
        if role not in ("player", "admin"):
            raise HTTPException(status_code=400, detail="role phải là player hoặc admin")
        stmt = stmt.where(User.role == role)
    if status:
        if status == "active":
            stmt = stmt.where(User.is_banned.is_(False), User.is_demo.is_(False))
        elif status == "banned":
            stmt = stmt.where(User.is_banned.is_(True))
        elif status == "demo":
            stmt = stmt.where(User.is_demo.is_(True))
        else:
            raise HTTPException(
                status_code=400, detail="status phải là active, banned hoặc demo"
            )
    users = db.scalars(stmt.order_by(User.id.asc())).all()
    return {"users": [services.user_payload(u) for u in users]}


@app.get("/api/admin/users/{user_id}")
def admin_get_user(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    return services.user_payload(_get_user_or_404(db, user_id))


@app.patch("/api/admin/users/{user_id}")
def admin_patch_user(
    user_id: int,
    payload: AdminUserPatchRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = _get_user_or_404(db, user_id)
    changes = {}
    if payload.role is not None and payload.role != target.role:
        if target.is_demo:
            raise HTTPException(status_code=400, detail="Không thể đổi quyền tài khoản demo")
        if payload.role != "admin":
            _guard_admin_removal(db, admin, target, "hạ quyền")
        changes["role"] = {"from": target.role, "to": payload.role}
        target.role = payload.role
    if payload.bank_gold is not None:
        changes["bank_gold"] = {"from": target.profile.bank_gold, "to": payload.bank_gold}
        target.profile.bank_gold = payload.bank_gold
    if payload.level is not None:
        changes["level"] = {"from": target.profile.level, "to": payload.level}
        target.profile.level = payload.level
    services.write_audit(db, admin, "user.update", "user", target.id, changes)
    db.commit()
    db.refresh(target)
    return services.user_payload(target)


@app.post("/api/admin/users/{user_id}/ban")
def admin_ban_user(
    user_id: int,
    payload: BanRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = _get_user_or_404(db, user_id)
    if payload.banned:
        _guard_admin_removal(db, admin, target, "khóa")
    target.is_banned = payload.banned
    services.write_audit(
        db, admin, "user.ban" if payload.banned else "user.unban",
        "user", target.id, {"banned": payload.banned, "username": target.username},
    )
    db.commit()
    db.refresh(target)
    return services.user_payload(target)


@app.post("/api/admin/users/{user_id}/reset")
def admin_reset_user(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = _get_user_or_404(db, user_id)
    for run in db.scalars(select(GameRun).where(GameRun.user_id == target.id)).all():
        db.delete(run)
    profile = target.profile
    profile.level = 1
    profile.xp = 0
    profile.bank_gold = 0
    profile.best_score = 0
    profile.best_wave = 0
    profile.total_runs = 0
    profile.total_kills = 0
    profile.total_play_seconds = 0
    profile.wins = 0
    profile.save_data = services.default_save_data()
    services.write_audit(
        db, admin, "user.reset", "user", target.id, {"username": target.username}
    )
    db.commit()
    db.refresh(target)
    return services.user_payload(target)


@app.delete("/api/admin/users/{user_id}")
def admin_delete_user(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    target = _get_user_or_404(db, user_id)
    _guard_admin_removal(db, admin, target, "xóa")
    username = target.username
    services.write_audit(
        db, admin, "user.delete", "user", target.id, {"username": username}
    )
    db.flush()  # ghi audit trước khi xóa user (admin_id của log khác -> SET NULL)
    # Dọn bang hội: là bang chủ thì giải tán bang, còn lại rời bang.
    membership = _my_membership(db, target.id)
    if membership is not None:
        if membership.role == "leader":
            guild = db.get(Guild, membership.guild_id)
            if guild is not None:
                for member in db.scalars(select(GuildMember).where(
                        GuildMember.guild_id == guild.id)).all():
                    _clear_guild_buff(db, member.user_id)
                    db.delete(member)
                for model in (GuildChatMessage, GuildJoinRequest, GuildBossState):
                    for row in db.scalars(select(model).where(
                            model.guild_id == guild.id)).all():
                        db.delete(row)
                db.delete(guild)
        else:
            db.delete(membership)
    for row in db.scalars(select(GuildJoinRequest).where(
            GuildJoinRequest.user_id == target.id)).all():
        db.delete(row)
    db.delete(target)
    db.commit()
    return {"ok": True}


@app.get("/api/admin/runs")
def admin_runs(
    limit: int = Query(default=50),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 200))
    rows = db.execute(
        select(GameRun, User.username, User.display_name)
        .join(User, User.id == GameRun.user_id)
        .order_by(GameRun.created_at.desc(), GameRun.id.desc())
        .limit(limit)
    ).all()
    return {
        "runs": [
            {**services.run_payload(run), "username": username, "display_name": display}
            for run, username, display in rows
        ]
    }


@app.delete("/api/admin/runs/{run_id}")
def admin_delete_run(
    run_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    run = db.get(GameRun, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Trận đấu không tồn tại")
    owner_id = run.user_id
    services.write_audit(
        db, admin, "run.delete", "run", run.id,
        {"user_id": owner_id, "score": run.score, "wave": run.wave},
    )
    db.delete(run)
    db.flush()
    profile = db.scalar(
        select(PlayerProfile).where(PlayerProfile.user_id == owner_id)
    )
    if profile is not None:
        services.recompute_profile_from_runs(db, profile)
    db.commit()
    return {"ok": True}


@app.get("/api/admin/config")
def admin_get_config(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    return {"config": services.get_game_config(db)}


@app.put("/api/admin/config")
def admin_put_config(
    payload: ConfigPutRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    current = services.get_game_config(db)
    try:
        merged = services.validate_config_patch(payload.config, current)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    row = db.get(GameConfig, 1)
    if row is None:
        row = GameConfig(id=1, config=merged)
        db.add(row)
    else:
        row.config = merged
    services.write_audit(db, admin, "config.update", "config", 1, {"config": merged})
    db.commit()
    return {"config": merged}


@app.get("/api/admin/announcements")
def admin_announcements(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(Announcement).order_by(Announcement.created_at.desc(), Announcement.id.desc())
    ).all()
    return {
        "announcements": [
            services.announcement_payload(a, include_active=True) for a in rows
        ]
    }


@app.post("/api/admin/announcements")
def admin_create_announcement(
    payload: AnnouncementCreateRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    announcement = Announcement(
        title=payload.title.strip(), body=payload.body.strip(), active=payload.active
    )
    db.add(announcement)
    db.flush()
    services.write_audit(
        db, admin, "announcement.create", "announcement", announcement.id,
        {"title": announcement.title},
    )
    db.commit()
    db.refresh(announcement)
    return services.announcement_payload(announcement, include_active=True)


@app.patch("/api/admin/announcements/{announcement_id}")
def admin_patch_announcement(
    announcement_id: int,
    payload: AnnouncementPatchRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise HTTPException(status_code=404, detail="Thông báo không tồn tại")
    changes = {}
    if payload.title is not None:
        changes["title"] = payload.title
        announcement.title = payload.title.strip()
    if payload.body is not None:
        changes["body"] = payload.body
        announcement.body = payload.body.strip()
    if payload.active is not None:
        changes["active"] = payload.active
        announcement.active = payload.active
    services.write_audit(
        db, admin, "announcement.update", "announcement", announcement.id, changes
    )
    db.commit()
    db.refresh(announcement)
    return services.announcement_payload(announcement, include_active=True)


@app.delete("/api/admin/announcements/{announcement_id}")
def admin_delete_announcement(
    announcement_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    announcement = db.get(Announcement, announcement_id)
    if announcement is None:
        raise HTTPException(status_code=404, detail="Thông báo không tồn tại")
    services.write_audit(
        db, admin, "announcement.delete", "announcement", announcement.id,
        {"title": announcement.title},
    )
    db.delete(announcement)
    db.commit()
    return {"ok": True}


@app.get("/api/admin/audit")
def admin_audit(
    limit: int = Query(default=50),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    limit = max(1, min(limit, 200))
    logs = db.scalars(
        select(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(limit)
    ).all()
    return {"logs": [services.audit_payload(log) for log in logs]}


# ------------------------------------------------------------------- static
if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", include_in_schema=False)
def index():
    index_file = STATIC_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(str(index_file))
    return JSONResponse(
        content={"status": "ok", "message": "Kingdom Survivors API — frontend chưa được gắn"}
    )

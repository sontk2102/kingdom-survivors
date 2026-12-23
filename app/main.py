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
from .models import Announcement, AuditLog, GameConfig, GameRun, PlayerProfile, User
from .schemas import (
    AdminUserPatchRequest,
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
    gems_before = save["gems"]
    stones_before = save["enhancement_stones"]
    services.grant_loot(profile, save, loot)
    gems_reward = save["gems"] - gems_before
    stones_reward = save["enhancement_stones"] - stones_before
    services.update_map_progress(
        save, payload.map_id, payload.mode, payload.difficulty,
        payload.wave, payload.zones_cleared, payload.boss_kills, payload.won)
    services.update_quest_progress(save, run)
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
        save["enhancement_stones"] += int(item.get("stone_amount", 0))
    elif kind in ("equipment", "consumable"):
        _spend(profile, save, item, item["prices"][0])
        save["inventory"][item["id"]] = save["inventory"].get(item["id"], 0) + 1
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
    if item is None or item["kind"] != "equipment":
        raise HTTPException(status_code=400, detail="Chỉ đập được trang bị (vũ khí/giáp/bùa)")
    profile = user.profile
    save = services.ensure_save_data(profile)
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
    save["enhancement_stones"] -= payload.stones
    result = services.roll_enhancement(current, payload.stones)
    if result["new_level"] > 0:
        save["enhancements"][item["id"]] = result["new_level"]
    else:
        save["enhancements"].pop(item["id"], None)
    profile.save_data = save
    db.commit()
    db.refresh(profile)
    fresh = services.ensure_save_data(profile)
    return {
        "enhancement": {
            **result,
            "item_id": item["id"],
            "item_name": item["name"],
            "display_name": services.item_display_name(fresh, item),
            "stones_used": payload.stones,
            "stones_remaining": fresh["enhancement_stones"],
            "chance_range": services.enhance_chance_range(current, payload.stones),
        },
        "inventory": services.inventory_payload(profile),
        "profile": services.profile_payload(profile),
    }


# --------------------------------------------------------------- daily/quest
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

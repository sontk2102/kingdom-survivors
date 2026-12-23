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
    LoginRequest,
    ProfilePatchRequest,
    PurchaseRequest,
    RegisterRequest,
    RunSubmitRequest,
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
    if payload.boss_kills > payload.wave:
        problems.append("boss_kills không thể lớn hơn wave")
    if payload.boss_kills > payload.kills:
        problems.append("boss_kills không thể lớn hơn kills")
    if payload.kills > payload.duration_seconds * 20 + 100:
        problems.append("kills quá cao so với thời gian chơi")
    if payload.score > payload.kills * 1000 + payload.wave * 5000 + 10000:
        problems.append("score quá cao so với kills/wave")
    if payload.gold_earned > payload.kills * 200 + payload.wave * 500 + 1000:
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

    existing = db.scalar(
        select(GameRun).where(
            GameRun.user_id == user.id,
            GameRun.idempotency_key == payload.idempotency_key,
        )
    )
    profile = user.profile
    if existing is not None:
        return {
            "run": services.run_payload(existing),
            "rewards": {
                "bank_gold": 0,
                "xp": 0,
                "level": profile.level,
                "achievements_unlocked": [],
            },
            "profile": services.profile_payload(profile),
            "duplicate": True,
        }

    run = GameRun(
        user_id=user.id,
        idempotency_key=payload.idempotency_key,
        score=payload.score,
        wave=payload.wave,
        kills=payload.kills,
        duration_seconds=payload.duration_seconds,
        gold_earned=payload.gold_earned,
        towers_built=payload.towers_built,
        boss_kills=payload.boss_kills,
        won=payload.won,
    )
    db.add(run)

    cfg = services.get_game_config(db)
    gold_reward, xp_reward = services.compute_rewards(run, cfg)
    profile.bank_gold += gold_reward
    profile.xp += xp_reward
    profile.level = max(profile.level, services.level_for_xp(profile.xp))
    profile.best_score = max(profile.best_score, run.score)
    profile.best_wave = max(profile.best_wave, run.wave)
    profile.total_runs += 1
    profile.total_kills += run.kills
    profile.total_play_seconds += run.duration_seconds
    if run.won:
        profile.wins += 1

    save = services.ensure_save_data(profile)
    services.update_quest_progress(save, run)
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
        return {
            "run": services.run_payload(existing),
            "rewards": {
                "bank_gold": 0,
                "xp": 0,
                "level": profile.level,
                "achievements_unlocked": [],
            },
            "profile": services.profile_payload(profile),
            "duplicate": True,
        }
    db.refresh(run)
    db.refresh(profile)
    return {
        "run": services.run_payload(run),
        "rewards": {
            "bank_gold": gold_reward,
            "xp": xp_reward,
            "level": profile.level,
            "achievements_unlocked": unlocked,
        },
        "profile": services.profile_payload(profile),
        "duplicate": False,
    }


# --------------------------------------------------------------------- shop
@app.get("/api/shop")
def get_shop(user: User = Depends(get_current_user)):
    return services.shop_payload(user.profile)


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

    if item["kind"] == "skin":
        if item["id"] in save["owned_skins"]:
            # Mua lại skin đã có = chọn skin đó, không trừ vàng.
            save["selected_skin"] = item["id"]
            profile.save_data = save
            db.commit()
            db.refresh(profile)
            return {"shop": services.shop_payload(profile),
                    "profile": services.profile_payload(profile)}
        price = item["prices"][0]
        if profile.bank_gold < price:
            raise HTTPException(status_code=400, detail="Không đủ vàng")
        profile.bank_gold -= price
        save["owned_skins"] = list(save["owned_skins"]) + [item["id"]]
        save["selected_skin"] = item["id"]
    else:
        current_level = int(save["upgrades"].get(item["id"], 0))
        if current_level >= item["max_level"]:
            raise HTTPException(status_code=400, detail="Nâng cấp đã đạt cấp tối đa")
        price = item["prices"][current_level]
        if profile.bank_gold < price:
            raise HTTPException(status_code=400, detail="Không đủ vàng")
        profile.bank_gold -= price
        save["upgrades"][item["id"]] = current_level + 1

    profile.save_data = save
    db.commit()
    db.refresh(profile)
    return {"shop": services.shop_payload(profile),
            "profile": services.profile_payload(profile)}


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

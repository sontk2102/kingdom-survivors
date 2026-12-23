"""Cấu hình ứng dụng đọc từ biến môi trường."""
import os


def normalize_database_url(url: str) -> str:
    """Chuẩn hoá DATABASE_URL về driver psycopg (v3) cho SQLAlchemy.

    Render/Heroku cấp dạng ``postgres://...`` hoặc ``postgresql://...``;
    SQLAlchemy cần chỉ rõ driver nên ta đổi thành ``postgresql+psycopg://``.
    """
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]
    return url


# Mặc định SQLite chỉ để chạy thử local khi chưa có PostgreSQL.
# Production (Render/docker-compose) luôn truyền DATABASE_URL PostgreSQL.
DATABASE_URL = normalize_database_url(
    os.environ.get("DATABASE_URL", "sqlite:///./kingdom_survivors.db")
)

# Render Blueprint tự sinh JWT_SECRET (generateValue). Giá trị mặc định
# dưới đây chỉ dùng cho local dev — KHÔNG dùng ở production.
JWT_SECRET = os.environ.get("JWT_SECRET", "dev-only-change-me-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_DAYS = int(os.environ.get("JWT_EXPIRE_DAYS", "7"))

# Email này khi đăng ký sẽ được cấp quyền admin (ngoài rule user đầu tiên).
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "").strip().lower()

# Số vòng PBKDF2-HMAC-SHA256. 600k theo khuyến nghị OWASP; test hạ xuống
# qua env để chạy nhanh.
PBKDF2_ITERATIONS = int(os.environ.get("PBKDF2_ITERATIONS", "600000"))

PORT = int(os.environ.get("PORT", "8000"))

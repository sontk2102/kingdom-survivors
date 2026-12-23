"""Cấu hình ứng dụng đọc từ biến môi trường."""
import os
import re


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


def validate_db_schema(schema: str) -> str:
    """Validate tên PostgreSQL schema để dùng an toàn trong DDL/search_path."""
    schema = schema.strip()
    if schema and not re.fullmatch(r"[a-z_][a-z0-9_]*", schema):
        raise ValueError(
            "DB_SCHEMA chỉ được chứa chữ thường, số và dấu gạch dưới, "
            "không bắt đầu bằng số"
        )
    return schema


# Khi dùng chung một PostgreSQL với app khác, đặt DB_SCHEMA=kingdom để
# toàn bộ bảng của game nằm trong schema riêng, tránh trùng bảng users.
# Để trống khi database chỉ dành cho Kingdom Survivors (schema public).
DB_SCHEMA = validate_db_schema(os.environ.get("DB_SCHEMA", ""))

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

# Tài khoản full đồ (tùy chọn, chỉ seed khi đặt cả email + mật khẩu qua
# env trên server; không commit giá trị thật vào git). Sau khi seed xong
# nên xóa hai biến này khỏi môi trường deploy.
FULL_ACCOUNT_EMAIL = os.environ.get("FULL_ACCOUNT_EMAIL", "").strip().lower()
FULL_ACCOUNT_PASSWORD = os.environ.get("FULL_ACCOUNT_PASSWORD", "")
FULL_ACCOUNT_USERNAME = os.environ.get("FULL_ACCOUNT_USERNAME", "fullkingdom").strip()
FULL_ACCOUNT_DISPLAY_NAME = os.environ.get(
    "FULL_ACCOUNT_DISPLAY_NAME", "Vua Kingdom").strip()
FULL_ACCOUNT_CLASS = os.environ.get("FULL_ACCOUNT_CLASS", "fighter").strip().lower()

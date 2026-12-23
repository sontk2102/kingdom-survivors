"""Kết nối database SQLAlchemy 2."""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import DATABASE_URL, DB_SCHEMA


class Base(DeclarativeBase):
    pass


_connect_args = {}
if DATABASE_URL.startswith("sqlite"):
    _connect_args = {"check_same_thread": False}
elif DB_SCHEMA:
    # Mọi connection đều trỏ search_path vào schema riêng của game.
    # Tên schema đã được validate trong config nên an toàn để nội suy.
    _connect_args = {"options": f"-csearch_path={DB_SCHEMA}"}

engine = create_engine(DATABASE_URL, connect_args=_connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Tạo schema/bảng (nếu chưa có) và seed dữ liệu mặc định idempotent."""
    from . import models  # noqa: F401  (đăng ký model vào metadata)
    from .services import seed_defaults

    if DB_SCHEMA and not DATABASE_URL.startswith("sqlite"):
        with engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{DB_SCHEMA}"'))

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()

"""Thiết lập env test TRƯỚC khi import app: SQLite tạm + hash nhanh."""
import os
import tempfile

os.environ.setdefault(
    "DATABASE_URL",
    "sqlite:///" + os.path.join(tempfile.mkdtemp(prefix="kingdom-test-"), "test.db"),
)
os.environ.setdefault("JWT_SECRET", "test-secret")
os.environ.setdefault("ADMIN_EMAIL", "boss@test.local")
os.environ.setdefault("PBKDF2_ITERATIONS", "1000")

import pytest
from fastapi.testclient import TestClient

from app import main as main_module
from app.database import Base, SessionLocal, engine
from app.services import seed_defaults


@pytest.fixture()
def client():
    # Reset sạch DB cho mỗi test rồi seed lại demo/config/thông báo.
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_defaults(db)
    finally:
        db.close()
    main_module._rate_buckets.clear()
    with TestClient(main_module.app) as test_client:
        yield test_client


def register(client, email, username, display_name=None, password="secret123"):
    response = client.post("/api/auth/register", json={
        "email": email,
        "username": username,
        "display_name": display_name or username,
        "password": password,
    })
    assert response.status_code == 200, response.text
    return response.json()


def auth(token):
    return {"Authorization": f"Bearer {token}"}


VALID_RUN = {
    "idempotency_key": "run-1",
    "score": 2000,
    "wave": 5,
    "kills": 100,
    "duration_seconds": 300,
    "gold_earned": 400,
    "towers_built": 3,
    "boss_kills": 1,
    "won": False,
}

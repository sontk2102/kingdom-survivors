from app import config, services
from tests.conftest import auth


def test_full_account_seed(client, monkeypatch):
    monkeypatch.setattr(config, "FULL_ACCOUNT_EMAIL", "full@test.local")
    monkeypatch.setattr(config, "FULL_ACCOUNT_PASSWORD", "FullKingdom123")
    monkeypatch.setattr(config, "FULL_ACCOUNT_USERNAME", "fullkingdom")
    monkeypatch.setattr(config, "FULL_ACCOUNT_DISPLAY_NAME", "Vua Kingdom")
    monkeypatch.setattr(config, "FULL_ACCOUNT_CLASS", "fighter")

    from app.database import SessionLocal

    db = SessionLocal()
    try:
        services.seed_full_account(db)
        db.commit()
        # Idempotent: chạy lại không tạo trùng, vẫn full.
        services.seed_full_account(db)
        db.commit()
    finally:
        db.close()

    login = client.post("/api/auth/login", json={
        "email": "full@test.local", "password": "FullKingdom123",
    })
    assert login.status_code == 200, login.text
    token = login.json()["access_token"]
    me = client.get("/api/auth/me", headers=auth(token)).json()
    profile = me["profile"]
    assert profile["level"] == 60
    assert profile["bank_gold"] == 10_000_000

    character = client.get("/api/character", headers=auth(token)).json()
    char = character["character"]
    assert char["class"] == "fighter"
    assert char["stat_points_available"] == 0
    assert char["stat_points_total"] == 295
    assert len(char["skills"]) == 12
    assert all(s["unlocked"] for s in char["skills"])

    shop = client.get("/api/shop", headers=auth(token)).json()
    assert shop["gems"] == 1_000_000
    assert len(shop["owned_skins"]) == 8
    assert len(shop["owned_effects"]) == 6
    assert shop["enhancement_stones"] == 100_000
    assert all(v == 15 for v in shop["enhancements"].values())
    assert shop["equipment"]["weapon"] == "weapon_sword_kings"

    maps = client.get("/api/maps", headers=auth(token)).json()["maps"]
    assert all(m["unlocked"] and m["progress"]["cleared"] for m in maps)

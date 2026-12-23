from conftest import VALID_RUN, auth, register


def test_health_and_public_endpoints(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    db_health = client.get("/api/health/db")
    assert db_health.status_code == 200
    assert db_health.json() == {"status": "ok", "database": "connected"}

    config = client.get("/api/config").json()["config"]
    assert set(config) == {
        "difficulty", "monster_hp", "monster_damage", "gold_reward",
        "xp_reward", "tower_cost", "boss_every",
    }
    announcements = client.get("/api/announcements").json()["announcements"]
    assert len(announcements) >= 1
    assert {"id", "title", "body", "created_at"} <= set(announcements[0])


def test_first_user_becomes_admin_and_second_is_player(client):
    first = register(client, "first@test.local", "first_user")
    assert first["token_type"] == "bearer"
    assert first["user"]["role"] == "admin"
    assert first["user"]["profile"]["save_data"]["selected_skin"] == "skin_default"

    second = register(client, "second@test.local", "second_user")
    assert second["user"]["role"] == "player"

    me = client.get("/api/auth/me", headers=auth(second["access_token"]))
    assert me.status_code == 200
    assert me.json()["username"] == "second_user"

    # Không token -> 401 dạng {detail}
    denied = client.get("/api/auth/me")
    assert denied.status_code == 401
    assert "detail" in denied.json()


def test_admin_email_becomes_admin_even_when_not_first(client):
    register(client, "someone@test.local", "someone")
    boss = register(client, "boss@test.local", "boss_user")
    assert boss["user"]["role"] == "admin"


def test_register_duplicate_and_login_errors(client):
    register(client, "dup@test.local", "dup_user")
    dup_email = client.post("/api/auth/register", json={
        "email": "dup@test.local", "username": "other_user",
        "display_name": "Other", "password": "secret123",
    })
    assert dup_email.status_code == 400
    dup_username = client.post("/api/auth/register", json={
        "email": "other@test.local", "username": "dup_user",
        "display_name": "Other", "password": "secret123",
    })
    assert dup_username.status_code == 400

    wrong = client.post("/api/auth/login", json={
        "email": "dup@test.local", "password": "wrong-password",
    })
    assert wrong.status_code == 401

    ok = client.post("/api/auth/login", json={
        "email": "dup@test.local", "password": "secret123",
    })
    assert ok.status_code == 200
    assert ok.json()["user"]["username"] == "dup_user"


def test_demo_players_cannot_login(client):
    response = client.post("/api/auth/login", json={
        "email": "demo_arthur@demo.kingdom.local", "password": "anything123",
    })
    assert response.status_code == 401


def test_profile_patch_and_history(client):
    data = register(client, "hero@test.local", "hero_user")
    headers = auth(data["access_token"])
    patched = client.patch("/api/profile", headers=headers, json={
        "display_name": "Anh Hùng", "avatar_color": "#ff0000",
    })
    assert patched.status_code == 200
    assert patched.json()["display_name"] == "Anh Hùng"
    assert patched.json()["avatar_color"] == "#ff0000"

    bad_color = client.patch("/api/profile", headers=headers,
                             json={"avatar_color": "red"})
    assert bad_color.status_code == 422

    client.post("/api/runs", headers=headers, json=VALID_RUN)
    history = client.get("/api/profile/history?limit=20", headers=headers)
    assert history.status_code == 200
    assert len(history.json()["runs"]) == 1
    assert history.json()["runs"][0]["score"] == VALID_RUN["score"]


def test_run_submit_rewards_and_idempotency(client):
    data = register(client, "runner@test.local", "runner_user")
    headers = auth(data["access_token"])

    first = client.post("/api/runs", headers=headers, json=VALID_RUN)
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["duplicate"] is False
    # gold = 400*0.5 + 2000/100 + 1*25 = 245 ; xp = 100*2 + 5*20 + 2000/50 = 340
    assert body["rewards"]["bank_gold"] == 245
    assert body["rewards"]["xp"] == 340
    assert "first_run" in body["rewards"]["achievements_unlocked"]
    assert body["profile"]["bank_gold"] == 245
    assert body["profile"]["total_runs"] == 1
    assert body["profile"]["best_score"] == 2000

    duplicate = client.post("/api/runs", headers=headers, json=VALID_RUN)
    assert duplicate.status_code == 200
    dup_body = duplicate.json()
    assert dup_body["duplicate"] is True
    assert dup_body["run"]["id"] == body["run"]["id"]
    assert dup_body["profile"]["total_runs"] == 1
    assert dup_body["profile"]["bank_gold"] == 245


def test_run_validation_rejects_fake_scores(client):
    data = register(client, "cheater@test.local", "cheater_user")
    headers = auth(data["access_token"])

    fake_score = dict(VALID_RUN, idempotency_key="fake-1", score=999999,
                      kills=0, wave=1, duration_seconds=10, gold_earned=0,
                      towers_built=0, boss_kills=0)
    assert client.post("/api/runs", headers=headers, json=fake_score).status_code == 400

    fake_boss = dict(VALID_RUN, idempotency_key="fake-2", boss_kills=99)
    assert client.post("/api/runs", headers=headers, json=fake_boss).status_code == 400

    out_of_range = dict(VALID_RUN, idempotency_key="fake-3", wave=0)
    assert client.post("/api/runs", headers=headers, json=out_of_range).status_code == 422


def test_banned_user_cannot_login_or_submit(client):
    admin = register(client, "admin@test.local", "admin_user")
    player = register(client, "player@test.local", "player_user")
    ban = client.post(
        f"/api/admin/users/{player['user']['id']}/ban",
        headers=auth(admin["access_token"]), json={"banned": True},
    )
    assert ban.status_code == 200
    assert ban.json()["is_banned"] is True

    login = client.post("/api/auth/login", json={
        "email": "player@test.local", "password": "secret123",
    })
    assert login.status_code == 403

    submit = client.post("/api/runs", headers=auth(player["access_token"]),
                         json=VALID_RUN)
    assert submit.status_code == 403


def test_leaderboard_demo_me_and_search(client):
    data = register(client, "champ@test.local", "champ_user")
    headers = auth(data["access_token"])
    big_run = {
        "idempotency_key": "big-1", "score": 20000, "wave": 15, "kills": 500,
        "duration_seconds": 900, "gold_earned": 1000, "towers_built": 6,
        "boss_kills": 3, "won": False,
    }
    assert client.post("/api/runs", headers=headers, json=big_run).status_code == 200

    board = client.get("/api/leaderboard?metric=score&limit=50", headers=headers)
    assert board.status_code == 200
    payload = board.json()
    assert payload["entries"][0]["username"] == "champ_user"
    assert payload["entries"][0]["rank"] == 1
    assert any(e["is_demo"] for e in payload["entries"])
    assert payload["me"]["rank"] == 1
    assert payload["me"]["best_score"] == 20000

    # Không đăng nhập thì me = null; tìm kiếm lọc theo username.
    anon = client.get("/api/leaderboard?q=demo_luna").json()
    assert anon["me"] is None
    assert [e["username"] for e in anon["entries"]] == ["demo_luna"]

    kills_board = client.get("/api/leaderboard?metric=kills", headers=headers).json()
    assert kills_board["entries"][0]["total_kills"] >= kills_board["entries"][1]["total_kills"]
    assert kills_board["me"]["total_kills"] == 500

    assert client.get("/api/leaderboard?metric=nope").status_code == 400

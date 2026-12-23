from conftest import VALID_RUN, auth, register


def make_admin_and_player(client):
    admin = register(client, "root@test.local", "root_user")
    player = register(client, "pleb@test.local", "pleb_user")
    return admin, player


def test_admin_authorization(client):
    admin, player = make_admin_and_player(client)
    assert client.get("/api/admin/dashboard").status_code == 401
    forbidden = client.get("/api/admin/dashboard",
                           headers=auth(player["access_token"]))
    assert forbidden.status_code == 403

    dashboard = client.get("/api/admin/dashboard",
                           headers=auth(admin["access_token"]))
    assert dashboard.status_code == 200
    stats = dashboard.json()["stats"]
    assert stats["total_users"] == 2
    assert stats["active_users"] == 2
    assert stats["banned_users"] == 0
    assert stats["total_runs"] >= 8  # run của demo players
    assert dashboard.json()["recent_users"]
    assert dashboard.json()["recent_runs"]
    assert "username" in dashboard.json()["recent_runs"][0]


def test_admin_users_filter_patch_reset_delete(client):
    admin, player = make_admin_and_player(client)
    headers = auth(admin["access_token"])
    player_id = player["user"]["id"]

    demo_users = client.get("/api/admin/users?status=demo", headers=headers).json()["users"]
    assert demo_users and all(u["is_demo"] for u in demo_users)
    found = client.get("/api/admin/users?q=pleb", headers=headers).json()["users"]
    assert [u["username"] for u in found] == ["pleb_user"]
    admins = client.get("/api/admin/users?role=admin", headers=headers).json()["users"]
    assert [u["username"] for u in admins] == ["root_user"]

    patched = client.patch(f"/api/admin/users/{player_id}", headers=headers,
                           json={"bank_gold": 777, "level": 9})
    assert patched.status_code == 200
    assert patched.json()["profile"]["bank_gold"] == 777
    assert patched.json()["profile"]["level"] == 9

    client.post("/api/runs", headers=auth(player["access_token"]), json=VALID_RUN)
    reset = client.post(f"/api/admin/users/{player_id}/reset", headers=headers)
    assert reset.status_code == 200
    assert reset.json()["profile"]["total_runs"] == 0
    assert reset.json()["profile"]["bank_gold"] == 0
    assert reset.json()["profile"]["level"] == 1

    deleted = client.delete(f"/api/admin/users/{player_id}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json() == {"ok": True}
    assert client.get(f"/api/admin/users/{player_id}", headers=headers).status_code == 404


def test_admin_cannot_demote_ban_or_delete_self(client):
    admin, _player = make_admin_and_player(client)
    headers = auth(admin["access_token"])
    admin_id = admin["user"]["id"]

    demote = client.patch(f"/api/admin/users/{admin_id}", headers=headers,
                          json={"role": "player"})
    assert demote.status_code == 400
    ban = client.post(f"/api/admin/users/{admin_id}/ban", headers=headers,
                      json={"banned": True})
    assert ban.status_code == 400
    delete = client.delete(f"/api/admin/users/{admin_id}", headers=headers)
    assert delete.status_code == 400

    # Vẫn còn là admin sau các lần thử trên.
    me = client.get("/api/auth/me", headers=headers).json()
    assert me["role"] == "admin"
    assert me["is_banned"] is False


def test_admin_config_and_announcements_and_audit(client):
    admin, _player = make_admin_and_player(client)
    headers = auth(admin["access_token"])

    current = client.get("/api/admin/config", headers=headers).json()["config"]
    assert current["boss_every"] == 5

    invalid = client.put("/api/admin/config", headers=headers,
                         json={"config": {"monster_hp": 99}})
    assert invalid.status_code == 400
    invalid_key = client.put("/api/admin/config", headers=headers,
                             json={"config": {"unknown_key": 1}})
    assert invalid_key.status_code == 400

    updated = client.put("/api/admin/config", headers=headers, json={"config": {
        "difficulty": "hard", "monster_hp": 1.5, "tower_cost": 60,
    }})
    assert updated.status_code == 200
    assert updated.json()["config"]["difficulty"] == "hard"
    assert updated.json()["config"]["monster_hp"] == 1.5
    # API public thấy config mới
    public = client.get("/api/config").json()["config"]
    assert public["tower_cost"] == 60

    created = client.post("/api/admin/announcements", headers=headers, json={
        "title": "Sự kiện cuối tuần", "body": "Nhân đôi vàng!", "active": True,
    })
    assert created.status_code == 200
    announcement_id = created.json()["id"]
    assert created.json()["active"] is True
    titles = [a["title"] for a in client.get("/api/announcements").json()["announcements"]]
    assert "Sự kiện cuối tuần" in titles

    hidden = client.patch(f"/api/admin/announcements/{announcement_id}",
                          headers=headers, json={"active": False})
    assert hidden.status_code == 200
    titles = [a["title"] for a in client.get("/api/announcements").json()["announcements"]]
    assert "Sự kiện cuối tuần" not in titles
    admin_list = client.get("/api/admin/announcements", headers=headers).json()["announcements"]
    assert any(a["id"] == announcement_id and a["active"] is False for a in admin_list)

    deleted = client.delete(f"/api/admin/announcements/{announcement_id}",
                            headers=headers)
    assert deleted.json() == {"ok": True}

    logs = client.get("/api/admin/audit?limit=50", headers=headers).json()["logs"]
    actions = {log["action"] for log in logs}
    assert {"config.update", "announcement.create",
            "announcement.update", "announcement.delete"} <= actions
    assert all(log["admin_username"] == "root_user" for log in logs)


def test_admin_delete_run_recomputes_profile(client):
    admin, player = make_admin_and_player(client)
    admin_headers = auth(admin["access_token"])
    player_headers = auth(player["access_token"])

    client.post("/api/runs", headers=player_headers, json=VALID_RUN)
    better = dict(VALID_RUN, idempotency_key="run-2", score=5000, wave=8,
                  kills=200, duration_seconds=500, gold_earned=800,
                  towers_built=4, boss_kills=1)
    client.post("/api/runs", headers=player_headers, json=better)

    runs = client.get("/api/admin/runs?limit=50", headers=admin_headers).json()["runs"]
    player_runs = [r for r in runs if r["username"] == "pleb_user"]
    assert len(player_runs) == 2
    best_run = max(player_runs, key=lambda r: r["score"])

    deleted = client.delete(f"/api/admin/runs/{best_run['id']}",
                            headers=admin_headers)
    assert deleted.json() == {"ok": True}

    profile = client.get("/api/auth/me", headers=player_headers).json()["profile"]
    assert profile["best_score"] == VALID_RUN["score"]
    assert profile["best_wave"] == VALID_RUN["wave"]
    assert profile["total_runs"] == 1
    assert profile["total_kills"] == VALID_RUN["kills"]

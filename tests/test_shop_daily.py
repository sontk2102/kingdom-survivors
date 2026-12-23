from conftest import VALID_RUN, auth, register


def test_shop_catalog_and_insufficient_gold(client):
    data = register(client, "shopper@test.local", "shopper_user")
    headers = auth(data["access_token"])

    shop = client.get("/api/shop", headers=headers)
    assert shop.status_code == 200
    payload = shop.json()
    assert payload["bank_gold"] == 0
    assert payload["upgrades"] == {
        "vitality": 0, "power": 0, "fortune": 0, "swiftness": 0,
    }
    assert payload["owned_skins"] == ["skin_default"]
    assert payload["selected_skin"] == "skin_default"
    catalog = {item["id"]: item for item in payload["catalog"]}
    for upgrade_id in ("vitality", "power", "fortune", "swiftness"):
        assert catalog[upgrade_id]["kind"] == "upgrade"
        assert catalog[upgrade_id]["max_level"] == 5
        prices = catalog[upgrade_id]["prices"]
        assert len(prices) == 5 and prices == sorted(prices)
    for skin_id in ("skin_default", "skin_royal", "skin_shadow", "skin_frost"):
        assert catalog[skin_id]["kind"] == "skin"
    assert catalog["skin_default"]["prices"] == [0]

    # Chưa có vàng -> 400
    poor = client.post("/api/shop/purchase", headers=headers,
                       json={"item_id": "vitality"})
    assert poor.status_code == 400

    unknown = client.post("/api/shop/purchase", headers=headers,
                          json={"item_id": "no_such_item"})
    assert unknown.status_code == 400


def test_shop_purchase_upgrade_and_skin(client):
    # User đầu tiên là admin, tự cấp vàng qua API admin để test mua sắm.
    data = register(client, "buyer@test.local", "buyer_user")
    headers = auth(data["access_token"])
    client.patch(f"/api/admin/users/{data['user']['id']}", headers=headers,
                 json={"bank_gold": 2000})

    bought = client.post("/api/shop/purchase", headers=headers,
                         json={"item_id": "vitality"})
    assert bought.status_code == 200, bought.text
    assert bought.json()["shop"]["upgrades"]["vitality"] == 1
    assert bought.json()["shop"]["bank_gold"] == 1900
    assert bought.json()["profile"]["bank_gold"] == 1900

    skin = client.post("/api/shop/purchase", headers=headers,
                       json={"item_id": "skin_royal"})
    assert skin.status_code == 200
    assert skin.json()["shop"]["selected_skin"] == "skin_royal"
    assert "skin_royal" in skin.json()["shop"]["owned_skins"]
    assert skin.json()["shop"]["bank_gold"] == 1400

    # Mua lại skin đã có -> chỉ chọn, không trừ vàng.
    reselect = client.post("/api/shop/purchase", headers=headers,
                           json={"item_id": "skin_default"})
    assert reselect.status_code == 200
    assert reselect.json()["shop"]["selected_skin"] == "skin_default"
    assert reselect.json()["shop"]["bank_gold"] == 1400


def test_shop_max_level(client):
    data = register(client, "maxed@test.local", "maxed_user")
    headers = auth(data["access_token"])
    client.patch(f"/api/admin/users/{data['user']['id']}", headers=headers,
                 json={"bank_gold": 100000})
    for _ in range(5):
        response = client.post("/api/shop/purchase", headers=headers,
                               json={"item_id": "swiftness"})
        assert response.status_code == 200
    assert response.json()["shop"]["upgrades"]["swiftness"] == 5
    over = client.post("/api/shop/purchase", headers=headers,
                       json={"item_id": "swiftness"})
    assert over.status_code == 400


def test_daily_claim_once(client):
    data = register(client, "daily@test.local", "daily_user")
    headers = auth(data["access_token"])

    daily = client.get("/api/daily", headers=headers).json()
    assert daily["can_claim"] is True
    assert daily["streak"] == 0
    quest_ids = {q["id"] for q in daily["quests"]}
    assert quest_ids == {"daily_kills", "daily_wave", "daily_towers"}

    claimed = client.post("/api/daily/claim", headers=headers)
    assert claimed.status_code == 200
    assert claimed.json()["reward_gold"] == 50
    assert claimed.json()["profile"]["bank_gold"] == 50
    assert claimed.json()["daily"]["can_claim"] is False
    assert claimed.json()["daily"]["streak"] == 1

    again = client.post("/api/daily/claim", headers=headers)
    assert again.status_code == 400


def test_quest_progress_and_claim(client):
    data = register(client, "quester@test.local", "quester_user")
    headers = auth(data["access_token"])

    # Chưa chơi -> chưa claim được
    early = client.post("/api/quests/daily_kills/claim", headers=headers)
    assert early.status_code == 400
    assert client.post("/api/quests/nope/claim", headers=headers).status_code == 404

    # VALID_RUN: 100 kills, wave 5, 3 tháp -> hoàn thành cả 3 quest.
    assert client.post("/api/runs", headers=headers, json=VALID_RUN).status_code == 200
    daily = client.get("/api/daily", headers=headers).json()
    for quest in daily["quests"]:
        assert quest["completed"] is True, quest
        assert quest["claimed"] is False

    claimed = client.post("/api/quests/daily_kills/claim", headers=headers)
    assert claimed.status_code == 200
    assert claimed.json()["reward_gold"] == 100
    # 245 vàng từ run + 100 quest
    assert claimed.json()["profile"]["bank_gold"] == 345
    quest_state = {q["id"]: q for q in claimed.json()["daily"]["quests"]}
    assert quest_state["daily_kills"]["claimed"] is True

    again = client.post("/api/quests/daily_kills/claim", headers=headers)
    assert again.status_code == 400

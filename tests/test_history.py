"""Each logged-in user's history of farm checks."""
CHECK = {"lat": 33.3224, "lon": 35.4723, "crop": "olives", "irrigated": False, "lang": "en"}


def test_each_check_is_saved_in_my_history(client, make_user):
    h = make_user()["headers"]
    assert client.get("/api/history").status_code == 401
    assert client.get("/api/history", headers=h).get_json() == {"total": 0, "items": []}
    first = client.post("/api/recommend", json=CHECK, headers=h).get_json()
    client.post("/api/recommend", json={**CHECK, "crop": "wheat", "lat": 33.8258, "lon": 35.9031}, headers=h)
    hist = client.get("/api/history", headers=h).get_json()
    assert hist["total"] == 2
    newest, oldest = hist["items"]
    assert newest["crop"] == "wheat" and oldest["crop"] == "olives"          # newest first
    assert oldest["id"] == first["history_id"] and oldest["level"] == first["forecast"]["level"]
    assert oldest["summary"] == first["recommendation"]["summary"]
    full = client.get(f"/api/history/{oldest['id']}", headers=h).get_json()
    assert full["result"]["recommendation"] == first["recommendation"]       # the exact saved answer
    assert full["result"]["forecast"]["drivers"] == first["forecast"]["drivers"]


def test_delete_one_and_clear_all(client, make_user):
    h = make_user()["headers"]
    ids = [client.post("/api/recommend", json=CHECK, headers=h).get_json()["history_id"] for _ in range(3)]
    assert client.delete(f"/api/history/{ids[0]}", headers=h).status_code == 204
    assert client.get("/api/history", headers=h).get_json()["total"] == 2
    assert client.delete("/api/history", headers=h).status_code == 204
    assert client.get("/api/history", headers=h).get_json()["total"] == 0


def test_users_only_see_their_own_history(client, make_user):
    a, b = make_user()["headers"], make_user()["headers"]
    hid = client.post("/api/recommend", json=CHECK, headers=a).get_json()["history_id"]
    assert client.get("/api/history", headers=b).get_json()["total"] == 0
    assert client.get(f"/api/history/{hid}", headers=b).status_code == 404
    assert client.delete(f"/api/history/{hid}", headers=b).status_code == 404
    assert client.get("/api/history", headers=a).get_json()["total"] == 1

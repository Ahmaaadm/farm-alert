"""Accounts and saved farms (real database, see conftest.py)."""
FARM = {"name": "Olive grove", "lat": 33.3224, "lon": 35.4723, "crop": "olives", "irrigated": False}
RECOMMEND = {"lat": 33.3224, "lon": 35.4723, "crop": "olives", "irrigated": False, "lang": "en"}


def test_register_login_me(client, make_user):
    u = make_user(name="Mohammad")
    assert u["user"]["name"] == "Mohammad" and "password" not in str(u["user"])
    r = client.post("/api/auth/login", json={"email": u["email"].upper(), "password": u["password"]})
    assert r.status_code == 200 and r.get_json()["token"]
    me = client.get("/api/auth/me", headers=u["headers"]).get_json()
    assert me["user"]["email"] == u["email"]


def test_wrong_password_and_unknown_email_same_answer(client, make_user):
    u = make_user()
    bad = client.post("/api/auth/login", json={"email": u["email"], "password": "wrong-password"})
    unknown = client.post("/api/auth/login", json={"email": "nobody-xyz@example.com", "password": "whatever1"})
    assert bad.status_code == unknown.status_code == 401
    assert bad.get_json() == unknown.get_json()


def test_duplicate_email_and_weak_password(client, make_user):
    u = make_user()
    r = client.post("/api/auth/register", json={"name": "X", "email": u["email"], "password": "another-pass"})
    assert r.status_code == 409
    r = client.post("/api/auth/register", json={"name": "X", "email": "new-pytest@example.com", "password": "short"})
    assert r.status_code == 400


def test_password_is_stored_hashed(app, make_user):
    from sqlalchemy import text
    from backend.app.database import engine
    u = make_user(password="my-secret-pass")
    with engine().connect() as conn:
        stored = conn.execute(text("SELECT password_hash FROM users WHERE email = :e"), {"e": u["email"]}).scalar()
    assert "my-secret-pass" not in stored


def test_browsing_is_public_but_testing_a_farm_needs_login(client, make_user):
    assert client.get("/api/map").status_code == 200
    assert client.get("/api/points/P001").status_code == 200
    r = client.post("/api/recommend", json=RECOMMEND)
    assert r.status_code == 401 and "log in" in r.get_json()["error"]
    r = client.post("/api/recommend", json=RECOMMEND, headers={"Authorization": "Bearer forged.token"})
    assert r.status_code == 401
    u = make_user()
    r = client.post("/api/recommend", json=RECOMMEND, headers=u["headers"])
    assert r.status_code == 200 and r.get_json()["forecast"]["level"] in ("normal", "watch", "stress")


def test_farms_crud(client, make_user):
    u = make_user()
    h = u["headers"]
    assert client.get("/api/farms").status_code == 401
    r = client.post("/api/farms", json=FARM, headers=h)
    assert r.status_code == 201
    farm = r.get_json()
    assert farm["point"]["point_id"] == "P253" and farm["forecast"]["level"] in ("normal", "watch", "stress")
    client.post("/api/farms", json={**FARM, "name": "Wheat field", "crop": "wheat", "lat": 34.0, "lon": 36.2}, headers=h)
    farms = client.get("/api/farms", headers=h).get_json()["farms"]
    assert [f["name"] for f in farms] == ["Olive grove", "Wheat field"]
    r = client.put(f"/api/farms/{farm['id']}", json={**FARM, "irrigated": True}, headers=h)
    assert r.status_code == 200 and r.get_json()["irrigated"] is True
    assert client.delete(f"/api/farms/{farm['id']}", headers=h).status_code == 204
    assert len(client.get("/api/farms", headers=h).get_json()["farms"]) == 1


def test_farm_validation(client, make_user):
    h = make_user()["headers"]
    assert client.post("/api/farms", json={**FARM, "lat": 33.0, "lon": 34.5}, headers=h).status_code == 400  # sea
    assert client.post("/api/farms", json={**FARM, "crop": "bananas"}, headers=h).status_code == 400
    assert client.post("/api/farms", json={**FARM, "name": ""}, headers=h).status_code == 400


def test_users_cannot_touch_each_others_farms(client, make_user):
    a, b = make_user(), make_user()
    farm = client.post("/api/farms", json=FARM, headers=a["headers"]).get_json()
    assert client.get("/api/farms", headers=b["headers"]).get_json()["farms"] == []
    assert client.put(f"/api/farms/{farm['id']}", json=FARM, headers=b["headers"]).status_code == 404
    assert client.delete(f"/api/farms/{farm['id']}", headers=b["headers"]).status_code == 404
    assert len(client.get("/api/farms", headers=a["headers"]).get_json()["farms"]) == 1

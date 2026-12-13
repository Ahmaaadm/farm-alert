"""Flask API tests (real database, see conftest.py)."""
from backend.app.services.forecasts import all_points


def test_map_shape(client):
    r = client.get("/api/map")
    assert r.status_code == 200
    body = r.get_json()
    assert set(body) == {"target_month", "districts", "national"}
    assert len(body["districts"]) == 26
    d = next(x for x in body["districts"] if x["n_points"] > 0)
    assert {"code", "name", "level", "pct_normal", "pct_watch", "pct_stress", "n_points",
            "mean_rain_3m_anomaly"} <= set(d)
    assert d["level"] in ("normal", "watch", "stress")
    assert abs(d["pct_normal"] + d["pct_watch"] + d["pct_stress"] - 100) < 0.5
    assert {"pct_stress", "pct_watch", "top_districts"} <= set(body["national"])


def test_map_bad_month_is_400(client):
    r = client.get("/api/map?month=2026-13")
    assert r.status_code == 400 and "error" in r.get_json()


def test_meta_lists_crops_from_db(client):
    body = client.get("/api/meta").get_json()
    assert len(body["crops"]) == 8 and "olives" in body["crops"]
    assert body["latest_target_month"] == body["available_months"][-1]


def test_outside_lebanon_is_400(client):
    for lat, lon in [(33.0, 34.5), (35.5, 36.0), (33.5, 36.6)]:   # sea, Syria, Syria
        r = client.get(f"/api/points/nearest?lat={lat}&lon={lon}")
        assert r.status_code == 400
        assert r.get_json() == {"error": "Location is outside Lebanon"}


def test_nearest_point_is_correct_for_a_known_point(app, client):
    with app.app_context():
        p = next(x for x in all_points() if x["point_id"] == "P076")
    r = client.get(f"/api/points/nearest?lat={p['lat']}&lon={p['lon']}")
    body = r.get_json()
    assert r.status_code == 200 and body["point_id"] == "P076" and body["distance_km"] == 0
    assert body["warning"] is None


def test_every_monitored_point_counts_as_inside_lebanon(app, client):
    with app.app_context():
        points = all_points()
    for p in points:
        r = client.get(f"/api/points/nearest?lat={p['lat']}&lon={p['lon']}")
        assert r.status_code == 200, p["point_id"]


def test_point_detail_and_404(client):
    body = client.get("/api/points/P001").get_json()
    assert body["forecast"]["level"] in ("normal", "watch", "stress")
    assert len(body["history"]) == 24 and len(body["forecast"]["top_drivers"]) == 3
    assert client.get("/api/points/P999").status_code == 404


def test_district_page(client):
    code = client.get("/api/points/P001").get_json()["point"]["district_code"]
    body = client.get(f"/api/districts/{code}").get_json()
    assert len(body["history"]) == 60 and body["points"]
    assert client.get("/api/districts/XX99").status_code == 404


def test_model_metrics(client):
    body = client.get("/api/model/metrics").get_json()
    assert body["regression"]["LightGBM"]["MAE"] < body["regression"]["Persistence (next = now)"]["MAE"]
    assert body["regression"]["LightGBM"]["MAE"] < body["regression"]["Climatology (next = normal)"]["MAE"]


def test_why_reasons_with_normals_stress_first(client):
    for pid in ["P253", "P001", "P076"]:
        drivers = client.get(f"/api/points/{pid}").get_json()["forecast"]["top_drivers"]
        assert 1 <= len(drivers) <= 3          # only factors that really move the forecast are shown
        assert all(d["normal_text"] for d in drivers)
        dirs = [d["direction"] for d in drivers]
        assert dirs == sorted(dirs)          # stress reasons ("negative") first
    ar = client.get("/api/points/P253?lang=ar").get_json()["forecast"]["top_drivers"]
    assert "المعدل هنا" in ar[0]["normal_text"]

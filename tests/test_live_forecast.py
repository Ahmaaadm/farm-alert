"""The API runs LightGBM and kNN live: its answers must equal the pipeline's saved ones."""
import pytest

from backend.app.database import db
from backend.app.models import SimilarSeason
from backend.app.services import forecasts
from backend.app.services.live_forecast import forecast_point


def test_live_forecast_equals_the_saved_one_for_every_point(app):
    with app.app_context():
        models = app.extensions["models"]
        for point in forecasts.all_points():
            live, similar = forecast_point(models, dict(point))
            saved = forecasts.latest_prediction(point["point_id"])
            assert (live.target_month, live.level, live.ndvi_pred, live.z_score, live.ndvi_normal) == \
                   (saved.target_month, saved.level, saved.ndvi_pred, pytest.approx(saved.z_score, abs=1e-6),
                    saved.ndvi_normal), point["point_id"]
            assert live.top_drivers == saved.top_drivers, point["point_id"]
            saved_similar = db().get(SimilarSeason, (point["point_id"], saved.target_month))
            assert similar.neighbours == saved_similar.neighbours, point["point_id"]
            assert similar.stressed_count == saved_similar.stressed_count


def test_point_page_and_check_my_farm_call_the_models(app, client, make_user, monkeypatch):
    import backend.app.routes.points as points_route
    import backend.app.routes.recommend as recommend_route
    calls = []

    def counting(models, point):
        calls.append(point["point_id"])
        return forecast_point(models, point)

    monkeypatch.setattr(points_route, "forecast_point", counting)
    monkeypatch.setattr(recommend_route, "forecast_point", counting)
    assert client.get("/api/points/P253").status_code == 200
    user = make_user()
    r = client.post("/api/recommend", headers=user["headers"],
                    json={"lat": 33.3224, "lon": 35.4723, "crop": "olives", "irrigated": False, "lang": "en"})
    assert r.status_code == 200, r.get_json()
    assert calls == ["P253", "P253"]

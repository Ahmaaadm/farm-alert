"""The 'Why' reasons: always 2 toward stress + 1 toward normal, shown with their normal value."""
import numpy as np
import pandas as pd
import pytest

from backend.app.services.drivers import driver_sentences, format_drivers, normal_text
from ml import config as C
from ml.predict import drivers_from_effects, select_reasons


def test_two_stress_and_one_normal_reason():
    push = {"a": -0.05, "b": -0.01, "c": -0.002, "d": 0.03, "e": 0.001}
    assert select_reasons(push) == ["a", "b", "d"]


def test_missing_side_is_filled_from_the_other_side():
    assert select_reasons({"a": -0.05, "b": -0.02, "c": -0.01}) == ["a", "b", "c"]       # no push toward normal
    assert select_reasons({"a": -0.05, "d": 0.03, "e": 0.02}) == ["a", "d", "e"]         # only one toward stress


def _row():
    return pd.Series({"month_num": 9, "ndvi_now": 0.22, "ndvi_anomaly": -0.04, "rain_1m": 7.0, "rain_normal": 3.0,
                      "rain_3m_anomaly": -0.45, "rain3_normal": 100.0, "rain_6m_anomaly": 0.1,
                      "rain6_normal": 200.0, "temp_anomaly": 1.5, "temp_normal": 25.0})


def test_reasons_with_normal_values():
    effects = pd.Series({"greenness_now": -0.045, "rain_month": 0.0, "rain_3m": -0.008, "rain_6m": 0.001,
                         "temperature": 0.004})
    out = drivers_from_effects(_row(), effects)
    assert [d["feature"] for d in out] == ["greenness_now", "rain_3m", "temperature"]
    g = out[0]
    assert np.isclose(g["shap"], -0.045) and g["value"] == 0.22 and np.isclose(g["normal"], 0.26)
    assert out[1]["value"] == 55.0 and out[1]["normal"] == 100.0        # 45% below a 100 mm normal
    assert out[2]["value"] == 26.5 and out[2]["normal"] == 25.0 and out[2]["direction"] == "positive"


def test_a_factor_without_effect_is_not_shown():
    assert select_reasons({"a": -0.05, "b": 0.0, "c": 0.0}) == ["a"]


def test_rain_above_normal_never_pushes_toward_stress():
    """The real model, on real forecasts: thanks to the monotonic rules, rain above its normal
    is never shown as pushing toward stress (and rain below normal never toward normal)."""
    import json
    if not C.PREDICTIONS_FILE.exists():
        pytest.skip("run the pipeline first")
    drivers = [d for x in pd.read_parquet(C.PREDICTIONS_FILE, columns=["top_drivers"]).top_drivers for d in json.loads(x)]
    rain = [d for d in drivers if d["unit"] == "mm" and d["value"] != d["normal"]]
    assert len(rain) > 1000
    wrong = [d for d in rain if (d["value"] > d["normal"]) == (d["direction"] == "negative")]
    assert wrong == []


def test_monotonic_rules_are_set_for_rain():
    for f in ["rain_1m", "rain_3m_anomaly", "rain_6m_anomaly"]:
        assert C.LGBM_PARAMS["monotone_constraints"][C.LGBM_FEATURES.index(f)] == 1


def test_text_with_normal_in_english_and_arabic():
    d = {"feature": "greenness_now", "label": "Greenness this month", "value": 0.22, "normal": 0.26,
         "unit": "ndvi", "month": 9, "span": 1, "shap": -0.04, "direction": "negative"}
    assert normal_text(d) == "normal for September here: 0.26"
    assert driver_sentences([d])[0] == ("Greenness this month: 0.22 (normal for September here: 0.26)"
                                        " - pushes toward stress (strong effect)")
    ar = format_drivers([d], "ar")[0]
    assert ar["label"] == "الاخضرار هذا الشهر" and "أيلول" in ar["normal_text"]
    rain = {**d, "feature": "rain_3m", "label": "Rain over the last 3 months", "value": 55, "normal": 100,
            "unit": "mm", "span": 3, "shap": 0.003, "direction": "positive"}
    f = format_drivers([rain])[0]
    assert f["value_text"] == "55 mm" and f["normal_text"] == "normal for these 3 months here: 100 mm"
    assert f["strength"] == "small"

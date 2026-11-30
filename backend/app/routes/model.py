"""GET /api/model/metrics : the evaluation results (metrics.json) of the current model."""
from flask import Blueprint, jsonify

from backend.app.db import fetch_one
from backend.app.services.data import NotFound

bp = Blueprint("model", __name__)


@bp.get("/model/metrics")
def metrics():
    row = fetch_one("SELECT model_version, trained_at, metrics FROM model_metrics ORDER BY trained_at DESC LIMIT 1")
    if not row:
        raise NotFound("No model metrics yet: run python -m ml.run_pipeline")
    return jsonify(row["metrics"])

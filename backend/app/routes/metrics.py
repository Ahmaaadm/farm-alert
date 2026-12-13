"""How good is the model?

GET /api/model/metrics     the test results of the current model (saved by the ML pipeline)
"""
from flask import Blueprint, jsonify
from sqlalchemy import select

from backend.app.database import db
from backend.app.errors import NotFound
from backend.app.models import ModelMetrics

bp = Blueprint("metrics", __name__)


@bp.get("/model/metrics")
def metrics():
    newest = db().scalar(select(ModelMetrics).order_by(ModelMetrics.trained_at.desc()).limit(1))
    if newest is None:
        raise NotFound("No model metrics yet: run python -m ml.run_pipeline")
    return jsonify(newest.metrics)

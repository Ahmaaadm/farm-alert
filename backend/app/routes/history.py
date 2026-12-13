"""My history: every farm check a user made (needs a login).

GET    /api/history          my checks, newest first (a short summary of each)
GET    /api/history/<id>     one check, with the full result as it was shown then
DELETE /api/history/<id>     delete one check
DELETE /api/history          delete all my checks
"""
from flask import Blueprint, g, jsonify, request
from sqlalchemy import delete, func, select

from backend.app.database import db, ym
from backend.app.errors import NotFound
from backend.app.models import Check
from backend.app.services.accounts import login_required

bp = Blueprint("history", __name__)
MAX_ROWS = 200


def _summary(check: Check) -> dict:
    """The short version of a check, for the list."""
    result = check.result or {}
    return {"id": check.id, "created_at": check.created_at.isoformat(), "lat": check.lat, "lon": check.lon,
            "crop": check.crop, "irrigated": check.irrigated, "lang": check.lang, "point_id": check.point_id,
            "district": check.district, "target_month": ym(check.target_month), "level": check.level,
            "summary": (result.get("recommendation") or {}).get("summary"), "source": result.get("source")}


def _my_check(check_id: int) -> Check:
    """One of my checks (someone else's check counts as "not found")."""
    check = db().scalar(select(Check).where(Check.id == check_id, Check.user_id == g.user.id))
    if check is None:
        raise NotFound("History entry not found")
    return check


@bp.get("/history")
@login_required
def list_history():
    limit = max(1, min(request.args.get("limit", default=MAX_ROWS, type=int) or MAX_ROWS, MAX_ROWS))
    checks = db().scalars(select(Check).where(Check.user_id == g.user.id)
                          .order_by(Check.created_at.desc(), Check.id.desc()).limit(limit))
    total = db().scalar(select(func.count()).select_from(Check).where(Check.user_id == g.user.id))
    return jsonify({"total": total, "items": [_summary(c) for c in checks]})


@bp.get("/history/<int:check_id>")
@login_required
def get_check(check_id: int):
    check = _my_check(check_id)
    return jsonify({**_summary(check), "result": check.result})


@bp.delete("/history/<int:check_id>")
@login_required
def delete_check(check_id: int):
    db().delete(_my_check(check_id))
    db().commit()
    return "", 204


@bp.delete("/history")
@login_required
def clear_history():
    db().execute(delete(Check).where(Check.user_id == g.user.id))
    db().commit()
    return "", 204

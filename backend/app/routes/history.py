"""The logged-in user's history of farm checks.

GET    /api/history          my past checks, newest first (summary of each)
GET    /api/history/<id>     one past check with its full saved result
DELETE /api/history/<id>     delete one entry
DELETE /api/history          clear my whole history
"""
from flask import Blueprint, g, jsonify, request
from sqlalchemy import text

from backend.app.db import engine, fetch_all, fetch_one, ym
from backend.app.services.auth import login_required
from backend.app.services.data import NotFound

bp = Blueprint("history", __name__)
MAX_ROWS = 200


def _summary(r: dict) -> dict:
    rec = (r["result"] or {}).get("recommendation") or {}
    return {"id": r["id"], "created_at": r["created_at"].isoformat(), "lat": r["lat"], "lon": r["lon"],
            "crop": r["crop"], "irrigated": r["irrigated"], "lang": r["lang"], "point_id": r["point_id"],
            "district": r["district"], "target_month": ym(r["target_month"]), "level": r["level"],
            "summary": rec.get("summary"), "source": (r["result"] or {}).get("source")}


@bp.get("/history")
@login_required
def list_history():
    limit = max(1, min(request.args.get("limit", default=MAX_ROWS, type=int) or MAX_ROWS, MAX_ROWS))
    rows = fetch_all("""SELECT * FROM checks WHERE user_id = :u ORDER BY created_at DESC, id DESC LIMIT :n""",
                     u=g.user["id"], n=limit)
    total = fetch_one("SELECT count(*) AS n FROM checks WHERE user_id = :u", u=g.user["id"])["n"]
    return jsonify({"total": total, "items": [_summary(r) for r in rows]})


@bp.get("/history/<int:check_id>")
@login_required
def get_check(check_id: int):
    r = fetch_one("SELECT * FROM checks WHERE id = :i AND user_id = :u", i=check_id, u=g.user["id"])
    if not r:
        raise NotFound("History entry not found")
    return jsonify({**_summary(r), "result": r["result"]})


@bp.delete("/history/<int:check_id>")
@login_required
def delete_check(check_id: int):
    with engine().begin() as conn:
        n = conn.execute(text("DELETE FROM checks WHERE id = :i AND user_id = :u"),
                         {"i": check_id, "u": g.user["id"]}).rowcount
    if not n:
        raise NotFound("History entry not found")
    return "", 204


@bp.delete("/history")
@login_required
def clear_history():
    with engine().begin() as conn:
        conn.execute(text("DELETE FROM checks WHERE user_id = :u"), {"u": g.user["id"]})
    return "", 204

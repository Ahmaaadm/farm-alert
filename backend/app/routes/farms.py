"""The logged-in farmer's saved lands.

GET    /api/farms          list my farms, each with its nearest point and latest forecast
POST   /api/farms          add a farm   {name, lat, lon, crop, irrigated}
PUT    /api/farms/<id>     change a farm
DELETE /api/farms/<id>     delete a farm
A user only ever sees and changes his own farms.
"""
from flask import Blueprint, g, jsonify, request
from sqlalchemy import text

from backend.app.db import engine, fetch_all, fetch_one, ym
from backend.app.routes.points import locate
from backend.app.schemas import FarmRequest
from backend.app.services.auth import login_required
from backend.app.services.data import BadRequest, NotFound, crop_rule

bp = Blueprint("farms", __name__)
MAX_FARMS = 50


def _body() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise BadRequest("Send a JSON body: {name, lat, lon, crop, irrigated}")
    return body


def _validated() -> FarmRequest:
    req = FarmRequest.model_validate(_body())
    locate(req.lat, req.lon)          # 400 if outside Lebanon
    crop_rule(req.crop)               # 400 if the crop is unknown
    return req


def _farm_json(f: dict) -> dict:
    point, km, warning = locate(f["lat"], f["lon"])
    pred = fetch_one("""SELECT target_month, level, z_score FROM predictions WHERE point_id = :p
                        ORDER BY target_month DESC LIMIT 1""", p=point["point_id"])
    return {"id": f["id"], "name": f["name"], "lat": f["lat"], "lon": f["lon"], "crop": f["crop"],
            "irrigated": f["irrigated"],
            "point": {"point_id": point["point_id"], "district": point["district"], "distance_km": km},
            "warning": warning,
            "forecast": None if not pred else {"target_month": ym(pred["target_month"]), "level": pred["level"],
                                               "z_score": round(pred["z_score"], 2)}}


def _own_farm(farm_id: int) -> dict:
    f = fetch_one("SELECT * FROM farms WHERE id = :i AND user_id = :u", i=farm_id, u=g.user["id"])
    if not f:
        raise NotFound("Farm not found")
    return f


@bp.get("/farms")
@login_required
def list_farms():
    rows = fetch_all("SELECT * FROM farms WHERE user_id = :u ORDER BY created_at, id", u=g.user["id"])
    return jsonify({"farms": [_farm_json(f) for f in rows]})


@bp.post("/farms")
@login_required
def add_farm():
    req = _validated()
    n = fetch_one("SELECT count(*) AS n FROM farms WHERE user_id = :u", u=g.user["id"])["n"]
    if n >= MAX_FARMS:
        raise BadRequest(f"You can save at most {MAX_FARMS} farms.")
    with engine().begin() as conn:
        new_id = conn.execute(text("""INSERT INTO farms (user_id, name, lat, lon, crop, irrigated)
                                      VALUES (:u, :n, :la, :lo, :c, :i) RETURNING id"""),
                              {"u": g.user["id"], "n": req.name.strip(), "la": req.lat, "lo": req.lon,
                               "c": req.crop, "i": req.irrigated}).scalar_one()
    return jsonify(_farm_json(_own_farm(new_id))), 201


@bp.put("/farms/<int:farm_id>")
@login_required
def update_farm(farm_id: int):
    _own_farm(farm_id)
    req = _validated()
    with engine().begin() as conn:
        conn.execute(text("""UPDATE farms SET name = :n, lat = :la, lon = :lo, crop = :c, irrigated = :i
                             WHERE id = :id AND user_id = :u"""),
                     {"n": req.name.strip(), "la": req.lat, "lo": req.lon, "c": req.crop, "i": req.irrigated,
                      "id": farm_id, "u": g.user["id"]})
    return jsonify(_farm_json(_own_farm(farm_id)))


@bp.delete("/farms/<int:farm_id>")
@login_required
def delete_farm(farm_id: int):
    _own_farm(farm_id)
    with engine().begin() as conn:
        conn.execute(text("DELETE FROM farms WHERE id = :id AND user_id = :u"), {"id": farm_id, "u": g.user["id"]})
    return "", 204

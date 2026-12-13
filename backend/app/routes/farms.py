"""My farms: the fields a user saved. Everything here needs a login,
and a user only ever sees and changes their own farms.

GET    /api/farms          my farms, each with its nearest point and latest forecast
POST   /api/farms          add a farm      {name, lat, lon, crop, irrigated}
PUT    /api/farms/<id>     change a farm
DELETE /api/farms/<id>     delete a farm
"""
from flask import Blueprint, g, jsonify
from sqlalchemy import func, select

from backend.app.database import db, ym
from backend.app.errors import BadRequest, NotFound
from backend.app.models import Farm
from backend.app.schemas import FarmRequest, read_json
from backend.app.services.accounts import login_required
from backend.app.services.forecasts import crop_rule, latest_prediction, locate

bp = Blueprint("farms", __name__)
MAX_FARMS = 50


def _read_farm() -> FarmRequest:
    """The farm sent by the website, checked: right fields, inside Lebanon, a crop we know."""
    req = read_json(FarmRequest, "Send a JSON body: {name, lat, lon, crop, irrigated}")
    locate(req.lat, req.lon)          # error 400 if outside Lebanon
    crop_rule(req.crop)               # error 400 if the crop is unknown
    return req


def _farm_json(farm: Farm) -> dict:
    """A farm as the website shows it: with its nearest point and that point's latest forecast."""
    point, km, warning = locate(farm.lat, farm.lon)
    pred = latest_prediction(point["point_id"])
    return {"id": farm.id, "name": farm.name, "lat": farm.lat, "lon": farm.lon, "crop": farm.crop,
            "irrigated": farm.irrigated,
            "point": {"point_id": point["point_id"], "district": point["district"], "distance_km": km},
            "warning": warning,
            "forecast": {"target_month": ym(pred.target_month), "level": pred.level,
                         "z_score": round(pred.z_score, 2)}}


def _my_farm(farm_id: int) -> Farm:
    """One of my farms (someone else's farm counts as "not found")."""
    farm = db().scalar(select(Farm).where(Farm.id == farm_id, Farm.user_id == g.user.id))
    if farm is None:
        raise NotFound("Farm not found")
    return farm


@bp.get("/farms")
@login_required
def list_farms():
    farms = db().scalars(select(Farm).where(Farm.user_id == g.user.id).order_by(Farm.created_at, Farm.id))
    return jsonify({"farms": [_farm_json(f) for f in farms]})


@bp.post("/farms")
@login_required
def add_farm():
    req = _read_farm()
    count = db().scalar(select(func.count()).select_from(Farm).where(Farm.user_id == g.user.id))
    if count >= MAX_FARMS:
        raise BadRequest(f"You can save at most {MAX_FARMS} farms.")
    farm = Farm(user_id=g.user.id, name=req.name.strip(), lat=req.lat, lon=req.lon, crop=req.crop,
                irrigated=req.irrigated)
    db().add(farm)
    db().commit()
    return jsonify(_farm_json(farm)), 201


@bp.put("/farms/<int:farm_id>")
@login_required
def update_farm(farm_id: int):
    farm = _my_farm(farm_id)
    req = _read_farm()
    farm.name, farm.lat, farm.lon = req.name.strip(), req.lat, req.lon
    farm.crop, farm.irrigated = req.crop, req.irrigated
    db().commit()
    return jsonify(_farm_json(farm))


@bp.delete("/farms/<int:farm_id>")
@login_required
def delete_farm(farm_id: int):
    db().delete(_my_farm(farm_id))
    db().commit()
    return "", 204

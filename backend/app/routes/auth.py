"""POST /api/auth/register, POST /api/auth/login, GET /api/auth/me"""
from flask import Blueprint, g, jsonify, request
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from backend.app.db import engine, fetch_one
from backend.app.schemas import LoginRequest, RegisterRequest
from backend.app.services.auth import (hash_password, login_required, make_token, password_ok,
                                       public_user)
from backend.app.services.data import BadRequest, Conflict, Unauthorized

bp = Blueprint("auth", __name__)
WRONG_LOGIN = "Wrong e-mail or password."


def _body() -> dict:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise BadRequest("Send a JSON body")
    return body


@bp.post("/auth/register")
def register():
    req = RegisterRequest.model_validate(_body())
    email = req.email.strip().lower()
    try:
        with engine().begin() as conn:
            row = conn.execute(text("""INSERT INTO users (email, name, password_hash)
                                       VALUES (:e, :n, :h) RETURNING id, name, email"""),
                               {"e": email, "n": req.name.strip(), "h": hash_password(req.password)}).mappings().one()
    except IntegrityError as err:
        raise Conflict("An account with this e-mail already exists. Please log in.") from err
    return jsonify({"token": make_token(row["id"]), "user": public_user(row)}), 201


@bp.post("/auth/login")
def login():
    req = LoginRequest.model_validate(_body())
    user = fetch_one("SELECT id, name, email, password_hash FROM users WHERE email = :e",
                     e=req.email.strip().lower())
    # same message for unknown e-mail and wrong password (does not reveal which accounts exist)
    if not user or not password_ok(user["password_hash"], req.password):
        raise Unauthorized(WRONG_LOGIN)
    return jsonify({"token": make_token(user["id"]), "user": public_user(user)})


@bp.get("/auth/me")
@login_required
def me():
    return jsonify({"user": public_user(g.user)})

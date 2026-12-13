"""Accounts: register, log in, and "who am I".

POST /api/auth/register    {name, email, password}  -> a login token
POST /api/auth/login       {email, password}        -> a login token
GET  /api/auth/me          the logged-in user (needs the token)
"""
from flask import Blueprint, g, jsonify
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from backend.app.database import db
from backend.app.errors import Conflict, Unauthorized
from backend.app.models import User
from backend.app.schemas import LoginRequest, RegisterRequest, read_json
from backend.app.services.accounts import hash_password, login_required, make_token, password_ok, public_user

bp = Blueprint("auth", __name__)
WRONG_LOGIN = "Wrong e-mail or password."


@bp.post("/auth/register")
def register():
    req = read_json(RegisterRequest)
    user = User(email=req.email.strip().lower(), name=req.name.strip(), password_hash=hash_password(req.password))
    db().add(user)
    try:
        db().commit()
    except IntegrityError as err:            # the e-mail is already in the users table
        db().rollback()
        raise Conflict("An account with this e-mail already exists. Please log in.") from err
    return jsonify({"token": make_token(user.id), "user": public_user(user)}), 201


@bp.post("/auth/login")
def login():
    req = read_json(LoginRequest)
    user = db().scalar(select(User).where(User.email == req.email.strip().lower()))
    # the same message for an unknown e-mail and a wrong password, so nobody can test which e-mails exist
    if user is None or not password_ok(user.password_hash, req.password):
        raise Unauthorized(WRONG_LOGIN)
    return jsonify({"token": make_token(user.id), "user": public_user(user)})


@bp.get("/auth/me")
@login_required
def me():
    return jsonify({"user": public_user(g.user)})

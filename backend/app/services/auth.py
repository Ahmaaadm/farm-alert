"""Accounts: password hashing and login tokens.

- Passwords are stored only as a salted hash (werkzeug, scrypt). The password
  itself is never stored or logged.
- After register/login the user gets a signed token (itsdangerous). The front
  end sends it back in the header  Authorization: Bearer <token>.
  The token holds only the user id, is signed with SECRET_KEY and expires
  after 7 days.
"""
from functools import wraps

from flask import current_app, g, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from backend.app.db import fetch_one
from backend.app.services.data import Unauthorized

TOKEN_MAX_AGE_S = 7 * 24 * 3600
LOGIN_NEEDED = "Please log in or register to test a farm."


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def password_ok(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="drought-watch-login")


def make_token(user_id: int) -> str:
    return _serializer().dumps({"uid": int(user_id)})


def user_from_token(token: str) -> dict | None:
    """The user the token belongs to, or None if it is invalid or expired."""
    try:
        data = _serializer().loads(token, max_age=TOKEN_MAX_AGE_S)
    except (SignatureExpired, BadSignature):
        return None
    return fetch_one("SELECT id, name, email, created_at FROM users WHERE id = :i", i=data.get("uid"))


def current_user() -> dict | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    return user_from_token(header[7:].strip())


def login_required(fn):
    """Route decorator: 401 unless a valid token is sent; the user is in g.user."""
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user:
            raise Unauthorized(LOGIN_NEEDED)
        g.user = user
        return fn(*args, **kwargs)
    return wrapper


def public_user(u: dict) -> dict:
    """What the API returns about a user (never the password hash)."""
    return {"id": u["id"], "name": u["name"], "email": u["email"]}

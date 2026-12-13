"""Accounts: passwords and login tokens.

- Passwords are never saved. We save only a salted hash of them (werkzeug, scrypt),
  which can check a password but can't be turned back into it.
- After register or login, the user gets a token: a small signed "ticket" that holds
  only their user id. The website sends it back with every request, in the header
      Authorization: Bearer <token>
  It is signed with SECRET_KEY (so nobody can fake one) and expires after 7 days.
- @login_required on a route means: no valid token, no access (401).
"""
from functools import wraps

from flask import current_app, g, request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from werkzeug.security import check_password_hash, generate_password_hash

from backend.app.database import db
from backend.app.errors import Unauthorized
from backend.app.models import User

TOKEN_DAYS = 7
LOGIN_NEEDED = "Please log in or register to test a farm."


def hash_password(password: str) -> str:
    return generate_password_hash(password)


def password_ok(password_hash: str, password: str) -> bool:
    return check_password_hash(password_hash, password)


def _signer() -> URLSafeTimedSerializer:
    # the salt is an old name of the project; changing it would log everybody out
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="drought-watch-login")


def make_token(user_id: int) -> str:
    return _signer().dumps({"uid": int(user_id)})


def user_from_token(token: str) -> User | None:
    """The user this token belongs to, or None if it is fake or expired."""
    try:
        data = _signer().loads(token, max_age=TOKEN_DAYS * 24 * 3600)
    except (SignatureExpired, BadSignature):
        return None
    user_id = data.get("uid") if isinstance(data, dict) else None
    return db().get(User, user_id) if isinstance(user_id, int) else None


def current_user() -> User | None:
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return None
    return user_from_token(header[len("Bearer "):].strip())


def login_required(route):
    """Put @login_required above a route: it only runs for a logged-in user, who is then in g.user."""
    @wraps(route)
    def check_login(*args, **kwargs):
        user = current_user()
        if user is None:
            raise Unauthorized(LOGIN_NEEDED)
        g.user = user
        return route(*args, **kwargs)
    return check_login


def public_user(user: User) -> dict:
    """What the API shows about a user (never the password hash)."""
    return {"id": user.id, "name": user.name, "email": user.email}

"""The errors the API can answer with.

A route just raises one of these, for example  raise NotFound("Farm not found"),
and the user gets that message as JSON with the right HTTP status code:
    {"error": "Farm not found"}   status 404
"""
from flask import Flask, jsonify
from pydantic import ValidationError


class ApiError(Exception):
    status = 500


class BadRequest(ApiError):
    """400: the request is wrong (missing field, unknown crop, outside Lebanon...)."""
    status = 400


class Unauthorized(ApiError):
    """401: not logged in, or wrong password."""
    status = 401


class NotFound(ApiError):
    """404: this thing doesn't exist (or isn't yours)."""
    status = 404


class Conflict(ApiError):
    """409: it already exists (an e-mail that's already registered)."""
    status = 409


class TooManyRequests(ApiError):
    """429: daily limit reached."""
    status = 429


class ServiceUnavailable(ApiError):
    """503: the AI is not available right now."""
    status = 503


def _pydantic_message(err: ValidationError) -> str:
    """'lat: Input should be a valid number; crop: Field required'"""
    parts = []
    for e in err.errors(include_url=False):
        where = ".".join(str(x) for x in e["loc"]) or "body"
        parts.append(f"{where}: {e['msg']}")
    return "; ".join(parts)


def register_error_handlers(app: Flask) -> None:
    """Turn every error into a JSON answer."""

    @app.errorhandler(ApiError)
    def on_api_error(err: ApiError):
        return jsonify({"error": str(err)}), err.status

    @app.errorhandler(ValidationError)          # a request that doesn't match schemas.py
    def on_validation_error(err: ValidationError):
        return jsonify({"error": _pydantic_message(err)}), 400

    @app.errorhandler(404)                      # an address that doesn't exist
    def on_unknown_address(_err):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(500)
    def on_crash(_err):
        return jsonify({"error": "Internal server error"}), 500

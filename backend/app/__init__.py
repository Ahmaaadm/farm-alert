"""Flask application factory."""
import logging
import secrets

from flask import Flask, jsonify
from flask_cors import CORS
from pydantic import ValidationError

from backend.app import db
from backend.app.config import Settings, get_settings
from backend.app.routes import auth, districts, farms, history, map as map_routes, model, points, recommend
from backend.app.services.data import BadRequest, Conflict, NotFound, Unauthorized
from backend.app.services.geo import LebanonShape
from backend.app.services.llm import make_llm


def _validation_message(err: ValidationError) -> str:
    parts = []
    for e in err.errors(include_url=False):
        loc = ".".join(str(x) for x in e["loc"]) or "body"
        parts.append(f"{loc}: {e['msg']}")
    return "; ".join(parts)


def create_app(settings: Settings | None = None) -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = settings or get_settings()
    app = Flask(__name__)
    app.json.sort_keys = False
    app.json.ensure_ascii = False
    app.config["SETTINGS"] = settings
    if settings.secret_key:
        app.config["SECRET_KEY"] = settings.secret_key
    else:   # development only: tokens stop working when the server restarts
        logging.getLogger("backend").warning("SECRET_KEY not set in .env: using a temporary key")
        app.config["SECRET_KEY"] = secrets.token_hex(32)

    db.init_engine(settings.database_url)
    app.extensions["lebanon"] = LebanonShape(settings.districts_geojson, settings.border_tolerance_km)
    app.extensions["llm"] = make_llm(settings.llm_provider, settings.llm_model, settings.openai_api_key,
                                     settings.anthropic_api_key, settings.llm_timeout_s)
    CORS(app, resources={r"/api/*": {"origins": settings.cors_origins}})

    for bp in (map_routes.bp, districts.bp, points.bp, recommend.bp, model.bp, auth.bp, farms.bp, history.bp):
        app.register_blueprint(bp, url_prefix="/api")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    @app.errorhandler(ValidationError)
    def on_validation(err: ValidationError):
        return jsonify({"error": _validation_message(err)}), 400

    @app.errorhandler(BadRequest)
    def on_bad_request(err: BadRequest):
        return jsonify({"error": str(err)}), 400

    @app.errorhandler(Unauthorized)
    def on_unauthorized(err: Unauthorized):
        return jsonify({"error": str(err)}), 401

    @app.errorhandler(Conflict)
    def on_conflict(err: Conflict):
        return jsonify({"error": str(err)}), 409

    @app.errorhandler(NotFound)
    def on_not_found(err: NotFound):
        return jsonify({"error": str(err)}), 404

    @app.errorhandler(404)
    def on_404(_err):
        return jsonify({"error": "Not found"}), 404

    @app.errorhandler(500)
    def on_500(_err):
        return jsonify({"error": "Internal server error"}), 500

    return app

"""Builds the back end (a Flask app). Start it with:  flask --app backend.wsgi run --port 5000

The back end is organised like this:
    settings.py   all the settings, read from .env (database address, AI key...)
    database.py   the connection to PostgreSQL
    models.py     the database tables, as Python classes
    schemas.py    what each request must look like
    errors.py     the errors the API can answer with (400, 401, 404...)
    routes/       the API's addresses, one file per part of the website
    services/     the work behind the routes: forecasts, the live models (LightGBM + kNN),
                  accounts, locations, reasons, and services/ai/ for everything that uses AI
"""
import logging
import secrets

from flask import Flask, jsonify
from flask_cors import CORS

from backend.app import database
from backend.app.errors import register_error_handlers
from backend.app.routes import ALL_ROUTES
from backend.app.services.ai.provider import make_llm
from backend.app.services.live_forecast import load_models
from backend.app.services.location import LebanonShape
from backend.app.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> Flask:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = settings or get_settings()

    app = Flask(__name__)
    app.json.sort_keys = False        # keep our field order in the JSON answers
    app.json.ensure_ascii = False     # send Arabic as Arabic, not م...
    app.config["SETTINGS"] = settings
    if settings.secret_key:
        app.config["SECRET_KEY"] = settings.secret_key
    else:   # fine while developing, but logins stop working every time the server restarts
        logging.getLogger("backend").warning("SECRET_KEY not set in .env: using a temporary key")
        app.config["SECRET_KEY"] = secrets.token_hex(32)

    # things made once and shared by every request
    database.connect(settings.database_url)
    app.teardown_appcontext(database.close_session)
    app.extensions["models"] = load_models()          # the trained LightGBM and kNN, from artifacts/
    app.extensions["lebanon"] = LebanonShape(settings.districts_geojson, settings.border_tolerance_km)
    app.extensions["llm"] = make_llm(settings.llm_provider, settings.llm_model, settings.openai_api_key,
                                     settings.anthropic_api_key, settings.llm_timeout_s, settings.openai_base_url)

    # only our website may call the API from a browser
    CORS(app, resources={r"/api/*": {"origins": list(settings.cors_origins)}})

    for routes in ALL_ROUTES:
        app.register_blueprint(routes, url_prefix="/api")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok"})

    register_error_handlers(app)
    return app

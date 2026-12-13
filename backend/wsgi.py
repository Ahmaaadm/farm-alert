"""The back end's starting point. Run it with:

    flask --app backend.wsgi run --port 5000

then the API answers at http://localhost:5000/api (for example /api/meta).
"""
from backend.app import create_app

app = create_app()

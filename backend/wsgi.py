"""WSGI entry point:  flask --app backend.wsgi run --port 5000"""
from backend.app import create_app

app = create_app()

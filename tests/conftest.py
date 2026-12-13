"""Shared fixtures. API tests use the database in DATABASE_URL (.env) after
`python -m ml.run_pipeline`; they are skipped if it cannot be reached."""
import pytest


@pytest.fixture(scope="session")
def app():
    try:
        from sqlalchemy import text
        from backend.app import create_app
        from backend.app.database import engine
        application = create_app()
        with engine().connect() as conn:
            n = conn.execute(text("SELECT count(*) FROM predictions")).scalar()
    except Exception as err:          # no .env, DB down, tables missing...
        pytest.skip(f"database not available: {err}")
    if not n:
        pytest.skip("database is empty: run python -m ml.run_pipeline")
    application.config["TESTING"] = True
    application.extensions["llm"] = None   # tests never call the real AI (it costs requests)
    return application


@pytest.fixture()
def client(app):
    return app.test_client()


@pytest.fixture()
def make_user(app, client):
    """Register throw-away test users; they (and their farms) are deleted afterwards."""
    import uuid
    from sqlalchemy import text
    from backend.app.database import engine
    emails = []

    def _make(name="Test Farmer", password="good-password-1"):
        email = f"pytest-{uuid.uuid4().hex[:10]}@example.com"
        emails.append(email)
        r = client.post("/api/auth/register", json={"name": name, "email": email, "password": password})
        assert r.status_code == 201, r.get_json()
        body = r.get_json()
        return {"email": email, "password": password, "token": body["token"], "user": body["user"],
                "headers": {"Authorization": f"Bearer {body['token']}"}}

    yield _make
    with engine().begin() as conn:
        for e in emails:
            conn.execute(text("DELETE FROM users WHERE email = :e"), {"e": e})

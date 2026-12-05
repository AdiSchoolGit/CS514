import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    database = tmp_path / "care.db"
    application = create_app(str(database))
    application.config["TESTING"] = True
    return application


@pytest.fixture
def client(app):
    #most tests exercise features, so they skip sign-in; test_auth.py covers it
    app.config["LOGIN_REQUIRED"] = False
    return app.test_client()


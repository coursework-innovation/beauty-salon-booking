import bcrypt
import pytest
from flask import g
from werkzeug.exceptions import BadRequest, Forbidden, Unauthorized

from salon import create_app
from salon.auth import email_value, hash_password, local_next, roles


@pytest.fixture
def app(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-at-least-32-chars-long")
    flask_app = create_app()
    flask_app.config["TESTING"] = True
    return flask_app


def test_hash_password_valid():
    hashed = hash_password("StrongPass123")
    assert bcrypt.checkpw(b"StrongPass123", hashed.encode())


def test_hash_password_invalid():
    with pytest.raises(BadRequest):
        hash_password("short")
    with pytest.raises(BadRequest):
        hash_password("a" * 73)


def test_email_value_valid(app):
    with app.test_request_context(method="POST", data={"email": "  User@Example.COM  "}):
        assert email_value() == "user@example.com"


def test_email_value_invalid(app):
    with app.test_request_context(method="POST", data={"email": "not-an-email"}):
        with pytest.raises(BadRequest):
            email_value()


def test_local_next(app):
    with app.test_request_context("/login?next=/book?service=2"):
        assert local_next() == "/book?service=2"
    with app.test_request_context("/login?next=https://evil.com"):
        assert local_next() == "/cabinet"


def test_roles_unauthorized_post(app):
    @roles("admin")
    def admin_view():
        return "ok"

    with app.test_request_context("/admin", method="POST"):
        g.user = None
        with pytest.raises(Unauthorized):
            admin_view()


def test_roles_forbidden(app):
    @roles("admin")
    def admin_view():
        return "ok"

    with app.test_request_context("/admin", method="GET"):
        g.user = {"id": 1, "role": "client"}
        with pytest.raises(Forbidden):
            admin_view()


def test_roles_allowed(app):
    @roles("admin", "master")
    def staff_view():
        return "ok"

    with app.test_request_context("/staff", method="GET"):
        g.user = {"id": 2, "role": "admin"}
        assert staff_view() == "ok"


def test_create_app_short_secret_key(monkeypatch):
    monkeypatch.setenv("SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError):
        create_app()


def test_health_endpoint(app, monkeypatch):
    monkeypatch.setattr("salon.db.fetch_one", lambda query: (1,))
    client = app.test_client()
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}

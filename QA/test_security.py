# -*- coding: utf-8 -*-
"""הגנה בסיסית: סיסמה, אורך הודעה, כותרות."""
import pytest
import app as app_module
import database
import security


@pytest.fixture
def open_client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "sec.db")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("CALENDAR_PASSWORD", raising=False)
    database.init_db()
    app_module.app.config.update(TESTING=True)
    with app_module.app.test_client() as c:
        yield c


@pytest.fixture
def locked_client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "sec.db")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("CALENDAR_PASSWORD", "secret-pass")
    monkeypatch.setenv("FLASK_SECRET_KEY", "test-secret")
    database.init_db()
    app_module.app.config.update(TESTING=True)
    app_module.app.secret_key = "test-secret"
    with app_module.app.test_client() as c:
        yield c


def test_health_reports_auth_not_required(open_client):
    body = open_client.get("/api/health").get_json()
    assert body["auth_required"] is False
    assert body["authenticated"] is True
    assert "X-Content-Type-Options" in open_client.get("/api/health").headers


def test_events_open_without_password(open_client):
    assert open_client.get("/api/events").status_code == 200


def test_events_require_login_when_password_set(locked_client):
    res = locked_client.get("/api/events")
    assert res.status_code == 401


def test_login_wrong_password(locked_client):
    res = locked_client.post("/api/login", json={"password": "nope"})
    assert res.status_code == 401
    assert locked_client.get("/api/events").status_code == 401


def test_login_then_events(locked_client):
    res = locked_client.post("/api/login", json={"password": "secret-pass"})
    assert res.status_code == 200
    assert locked_client.get("/api/events").status_code == 200


def test_health_stays_public_when_locked(locked_client):
    res = locked_client.get("/api/health")
    assert res.status_code == 200
    assert res.get_json()["auth_required"] is True
    assert res.get_json()["authenticated"] is False


def test_chat_rejects_too_long_text(open_client):
    res = open_client.post("/api/chat", json={"text": "א" * (security.CHAT_MAX_CHARS + 1)})
    assert res.status_code == 422
    assert res.get_json()["action"] == "error"

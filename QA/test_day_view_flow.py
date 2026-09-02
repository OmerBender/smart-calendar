# -*- coding: utf-8 -*-
"""
זרימת לחיצה על יום בלוח: רשימה, עריכה, הוספה, מחיקה — דרך ה-API הקיים.

אין endpoint חדש. המודל משתמש ב:
GET /api/events, POST /api/events/manual, PUT /api/events/<id>, DELETE.
הצ'אט מרענן לפי action create/update/delete.
"""
from pathlib import Path

import pytest
import app as app_module
import database

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "day_view.db")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("CALENDAR_PASSWORD", raising=False)
    database.init_db()
    app_module.app.config.update(TESTING=True)
    with app_module.app.test_client() as c:
        yield c


def _overlaps(ev, iso):
    """אותו כלל כמו App.jsx eventOverlapsDate."""
    return ev["date"] <= iso and (ev.get("end_date") or ev["date"]) >= iso


def test_day_view_lists_events_on_that_day_including_ranges(client):
    client.post("/api/events/manual", json={"title": "ישיבה", "date": "2026-09-10", "time": "09:00"})
    client.post("/api/events/manual",
                json={"title": "חופשה", "date": "2026-09-08", "end_date": "2026-09-12"})
    client.post("/api/events/manual", json={"title": "אחר", "date": "2026-09-20"})

    listed = client.get("/api/events").get_json()
    on_day = [e for e in listed if _overlaps(e, "2026-09-10")]
    titles = {e["title"] for e in on_day}
    assert titles == {"ישיבה", "חופשה"}


def test_day_view_edit_then_add_on_same_day(client):
    created = client.post(
        "/api/events/manual",
        json={"title": "פגישה", "date": "2026-09-15", "time": "10:00"},
    ).get_json()

    updated = client.put(
        f"/api/events/{created['id']}",
        json={"title": "פגישה עם דני", "date": "2026-09-15", "time": "16:00"},
    )
    assert updated.status_code == 200
    assert updated.get_json()["title"] == "פגישה עם דני"
    assert updated.get_json()["time"] == "16:00"

    added = client.post(
        "/api/events/manual",
        json={"title": "עוד אירוע", "date": "2026-09-15"},
    )
    assert added.status_code == 201

    listed = client.get("/api/events").get_json()
    on_day = [e for e in listed if _overlaps(e, "2026-09-15")]
    assert {e["title"] for e in on_day} == {"פגישה עם דני", "עוד אירוע"}


def test_day_view_delete_leaves_the_rest(client):
    a = client.post("/api/events/manual", json={"title": "א", "date": "2026-09-15"}).get_json()
    client.post("/api/events/manual", json={"title": "ב", "date": "2026-09-15"})
    assert client.delete(f"/api/events/{a['id']}").status_code == 204
    left = [e for e in client.get("/api/events").get_json() if _overlaps(e, "2026-09-15")]
    assert [e["title"] for e in left] == ["ב"]


def test_chatbox_refreshes_on_create_update_delete():
    src = (ROOT / "frontend/src/components/ChatBox.jsx").read_text(encoding="utf-8")
    assert '["create", "update", "delete"].includes(res.action)' in src


def test_day_modal_can_edit_and_create():
    src = (ROOT / "frontend/src/components/EventModal.jsx").read_text(encoding="utf-8")
    assert "updateEvent" in src
    assert "createEventManual" in src
    assert "editingId" in src
    assert "onSaved" in src


def test_app_passes_day_events_into_the_modal():
    src = (ROOT / "frontend/src/App.jsx").read_text(encoding="utf-8")
    assert "eventOverlapsDate" in src
    assert "dayEvents" in src
    assert "onEventsChanged={loadEvents}" in src

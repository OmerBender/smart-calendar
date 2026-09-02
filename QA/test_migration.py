# -*- coding: utf-8 -*-
"""בדיקות לסקריפט המיגרציה - בדגש על כך שהרצה חוזרת לא מכפילה נתונים."""
import json

import repository
from migrate_json_to_db import migrate

SAMPLE = [
    {"id": "aaa-111", "title": "חתונה", "date": "2027-03-04", "time": None,
     "raw_text": "בתאריך 04-03-2027 חתונה"},
    {"id": "bbb-222", "title": "בוקרשט", "date": "2027-02-10",
     "end_date": "2027-02-13", "time": None},
]


def write_json(tmp_path, data):
    path = tmp_path / "events.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def test_migration_imports_all_events(db, tmp_path):
    result = migrate(write_json(tmp_path, SAMPLE))
    assert result["imported"] == 2
    assert result["skipped"] == 0
    assert len(repository.list_all()) == 2


def test_migration_preserves_ids_and_ranges(db, tmp_path):
    migrate(write_json(tmp_path, SAMPLE))
    event = repository.get_by_id("bbb-222")
    assert event.title == "בוקרשט"
    assert event.event_date == "2027-02-10"
    assert event.end_date == "2027-02-13"


def test_running_migration_twice_does_not_duplicate(db, tmp_path):
    path = write_json(tmp_path, SAMPLE)
    migrate(path)
    second = migrate(path)
    assert second["imported"] == 0
    assert second["skipped"] == 2
    assert len(repository.list_all()) == 2


def test_migration_deduplicates_records_without_ids(db, tmp_path):
    """רשומה ישנה בלי id מזוהה לפי כותרת+תאריך+שעה."""
    no_id = [{"title": "ישן", "date": "2026-09-10", "time": "10:00"}]
    path = write_json(tmp_path, no_id)
    migrate(path)
    second = migrate(path)
    assert second["skipped"] == 1
    assert len(repository.list_all()) == 1


def test_migration_imports_far_future_events(db, tmp_path):
    """נתונים רחוקים בעתיד נכנסים כפי שהם, בלי שום מגבלת מרחק."""
    far = [{"id": "far-1", "title": "רחוק", "date": "2035-01-01"}]
    result = migrate(write_json(tmp_path, far))
    assert result["imported"] == 1
    assert repository.get_by_id("far-1") is not None


def test_migration_reports_malformed_records_without_crashing(db, tmp_path):
    bad = [{"title": "", "date": "2026-09-10"}, {"id": "ok", "title": "תקין",
                                                 "date": "2026-09-11"}]
    result = migrate(write_json(tmp_path, bad))
    assert result["imported"] == 1
    assert len(result["failed"]) == 1


def test_dry_run_does_not_write(db, tmp_path):
    result = migrate(write_json(tmp_path, SAMPLE), dry_run=True)
    assert result["imported"] == 2
    assert repository.list_all() == []


def test_missing_json_file_is_not_an_error(db, tmp_path):
    result = migrate(tmp_path / "does_not_exist.json")
    assert result["total_in_json"] == 0
    assert result["imported"] == 0

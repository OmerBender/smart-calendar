# -*- coding: utf-8 -*-
"""
שכבת החיבור למסד הנתונים (SQLite).

האחריות של המודול הזה מסתיימת בחיבור ובסכימה בלבד - כל השאילתות
נמצאות ב-repository.py, כדי שלא יהיה SQL מפוזר ב-app.py.
"""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

BASE_DIR = Path(__file__).parent

# ניתן לדרוס בבדיקות ובסביבות שונות דרך משתנה סביבה.
DB_PATH = Path(os.environ.get("CALENDAR_DB_PATH", BASE_DIR / "calendar.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id          TEXT PRIMARY KEY,
    title       TEXT NOT NULL,
    description TEXT,
    event_date  TEXT NOT NULL,          -- YYYY-MM-DD
    end_date    TEXT,                   -- YYYY-MM-DD, לאירוע רב-ימים
    event_time  TEXT,                   -- HH:MM
    created_at  TEXT NOT NULL,
    updated_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_events_date ON events (event_date);
CREATE INDEX IF NOT EXISTS idx_events_span ON events (event_date, end_date);
"""


def _resolve_path() -> Path:
    """
    נקרא בכל חיבור (ולא רק פעם אחת בטעינת המודול) כדי שבדיקות שמשנות
    את DB_PATH ל-tmp_path יקבלו באמת מסד נפרד, ולא את מסד הפרודקשן.
    """
    return Path(DB_PATH)


@contextmanager
def get_connection():
    """חיבור לשימוש חד-פעמי, עם commit אוטומטי ו-rollback על שגיאה."""
    path = _resolve_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    """יוצר את הסכימה אם היא לא קיימת. בטוח להרצה חוזרת."""
    with get_connection() as conn:
        conn.executescript(SCHEMA)

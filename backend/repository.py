# -*- coding: utf-8 -*-
"""
כל ה-SQL של האפליקציה נמצא כאן, ורק כאן.

שום מודול אחר (ובוודאי לא ה-LLM) לא כותב SQL. ה-LLM בוחר כלי ומעביר
ארגומנטים מובנים; הכלי קורא לפונקציה כאן, והפונקציה מרכיבה שאילתה
פרמטרית. כך אין שום מסלול שבו טקסט מהמודל מגיע למסד כקוד.
"""
import uuid
from datetime import date, datetime, timedelta
from typing import List, Optional

from database import get_connection
from models import Event

# מיפוי יום-בשבוע: SQLite strftime('%w') מחזיר 0=ראשון ... 6=שבת,
# וזו בדיוק המוסכמה שבה משתמשים גם הכלים וגם date_parser.
WEEKDAY_SUNDAY_BASED = {0: "ראשון", 1: "שני", 2: "שלישי", 3: "רביעי",
                        4: "חמישי", 5: "שישי", 6: "שבת"}


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _month_bounds(year: int, month: int):
    start = date(year, month, 1)
    end = (date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)) - timedelta(days=1)
    return start.isoformat(), end.isoformat()


def _rows_to_events(rows) -> List[Event]:
    return [Event.from_row(r) for r in rows]


def create(title: str, event_date: str, event_time: Optional[str] = None,
           end_date: Optional[str] = None, description: Optional[str] = None,
           event_id: Optional[str] = None) -> Event:
    """
    יוצר אירוע. מניח שהערכים כבר עברו ולידציה (calendar_tools אחראי לזה) -
    התפקיד כאן הוא כתיבה בלבד.
    """
    now = _now_iso()
    new_id = event_id or str(uuid.uuid4())
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO events
               (id, title, description, event_date, end_date, event_time, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (new_id, title, description, event_date, end_date, event_time, now, now),
        )
    return get_by_id(new_id)


def get_by_id(event_id: str) -> Optional[Event]:
    with get_connection() as conn:
        row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
    return Event.from_row(row) if row else None


def list_all() -> List[Event]:
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM events ORDER BY event_date, COALESCE(event_time, '99:99')"
        ).fetchall()
    return _rows_to_events(rows)


def search(event_date: Optional[str] = None,
           event_time: Optional[str] = None,
           weekday: Optional[int] = None,
           day_of_month: Optional[int] = None,
           month: Optional[int] = None,
           year: Optional[int] = None,
           date_from: Optional[str] = None,
           date_to: Optional[str] = None,
           title_contains: Optional[str] = None,
           limit: int = 100) -> List[Event]:
    """
    חיפוש שבו *כל* המסננים אופציונליים, וניתן לשלב ביניהם בחופשיות.
    בלי אף מסנן - מוחזרים כל האירועים (עד limit).

    שתי סמנטיקות, בכוונה:
    - מסנני טווח (event_date / date_from / date_to / month / year) בודקים
      *חפיפה* לטווח האירוע, כדי שאירוע רב-ימים יימצא גם באמצע הטווח שלו.
      זו ההתנהגות שהייתה קיימת ונשמרת.
    - מסנני יום-בשבוע / יום-בחודש נבדקים מול תאריך *ההתחלה* של האירוע,
      כי "בספטמבר בימי שני" מתייחס ליום שבו האירוע מתחיל.
    """
    clauses, params = [], []
    span_end = "COALESCE(end_date, event_date)"

    if event_date:
        clauses.append(f"(? BETWEEN event_date AND {span_end})")
        params.append(event_date)

    if date_from:
        clauses.append(f"{span_end} >= ?")
        params.append(date_from)

    if date_to:
        clauses.append("event_date <= ?")
        params.append(date_to)

    if year and month:
        m_start, m_end = _month_bounds(year, month)
        clauses.append(f"(event_date <= ? AND {span_end} >= ?)")
        params.extend([m_end, m_start])
    elif month:
        clauses.append("CAST(strftime('%m', event_date) AS INTEGER) = ?")
        params.append(month)
    elif year:
        clauses.append("CAST(strftime('%Y', event_date) AS INTEGER) = ?")
        params.append(year)

    if weekday is not None:
        clauses.append("CAST(strftime('%w', event_date) AS INTEGER) = ?")
        params.append(weekday)

    if day_of_month is not None:
        clauses.append("CAST(strftime('%d', event_date) AS INTEGER) = ?")
        params.append(day_of_month)

    if event_time:
        clauses.append("event_time = ?")
        params.append(event_time)

    if title_contains:
        clauses.append("title LIKE ?")
        params.append(f"%{title_contains}%")

    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    sql = (f"SELECT * FROM events {where} "
           f"ORDER BY event_date, COALESCE(event_time, '99:99') LIMIT ?")
    params.append(limit)

    with get_connection() as conn:
        rows = conn.execute(sql, params).fetchall()
    return _rows_to_events(rows)


def list_for_month(year: int, month: int, limit: int = 100) -> List[Event]:
    """כל האירועים שחופפים לחודש נתון, כולל אירוע חד-יומי באמצע החודש."""
    return search(year=year, month=month, limit=limit)


def update(event_id: str, **fields) -> Optional[Event]:
    """
    עדכון אירוע *בודד* לפי מזהה. שדות מותרים בלבד - כדי שלא ניתן יהיה
    להזריק שם עמודה שרירותי דרך ארגומנטים של הכלי.
    """
    allowed = {"title", "description", "event_date", "end_date", "event_time"}
    updates = {k: v for k, v in fields.items() if k in allowed}
    if not updates:
        return get_by_id(event_id)

    if get_by_id(event_id) is None:
        return None

    set_clause = ", ".join(f"{k} = ?" for k in updates)
    params = list(updates.values()) + [_now_iso(), event_id]
    with get_connection() as conn:
        conn.execute(
            f"UPDATE events SET {set_clause}, updated_at = ? WHERE id = ?", params
        )
    return get_by_id(event_id)


def delete(event_id: str) -> bool:
    """מוחק אירוע בודד לפי מזהה. מחזיר True אם באמת נמחק משהו."""
    with get_connection() as conn:
        cur = conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
        return cur.rowcount > 0


def exists_same_event(title: str, event_date: str, event_time: Optional[str]) -> bool:
    """משמש את סקריפט המיגרציה כדי לא לייבא אותו אירוע פעמיים."""
    with get_connection() as conn:
        row = conn.execute(
            """SELECT 1 FROM events
               WHERE title = ? AND event_date = ?
                 AND COALESCE(event_time, '') = COALESCE(?, '')
               LIMIT 1""",
            (title, event_date, event_time),
        ).fetchone()
    return row is not None

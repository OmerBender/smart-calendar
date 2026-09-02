# -*- coding: utf-8 -*-
"""
שרת ה-API של היומן.

הפרדת אחריות:
- app.py     : HTTP בלבד. אין כאן SQL ואין כאן קריאות ל-OpenAI.
- repository : כל השאילתות למסד.
- calendar_tools : הכלים שה-LLM רשאי להפעיל, כולל ולידציה.
- llm        : התקשורת עם OpenAI ולולאת בחירת הכלים.
"""
import re
from datetime import date

from flask import Flask, jsonify, request
from flask_cors import CORS
from pathlib import Path

import calendar_tools
import llm
import repository
import security
from database import init_db
from date_parser import (
    MONTH_NAMES,
    ParseError,
    is_pure_date_search,
    parse_date_query,
    parse_event_text,
    parse_month_query,
    parse_title_query,
)

FRONTEND_DIST = Path(__file__).parent.parent / "frontend" / "dist"

app = Flask(__name__, static_folder=str(FRONTEND_DIST), static_url_path="")
# בפרודקשן הפרונט מגיע מאותו מקור. CORS רק לשרת Vite המקומי.
CORS(app, origins=["http://localhost:5173", "http://127.0.0.1:5173"], supports_credentials=True)

init_db()
security.configure_app(app)

# ביטויים שמזהים כוונת "חיפוש" בצ'אט. משמשים רק את מסלול הגיבוי
# הדטרמיניסטי, כשאין מפתח OPENAI_API_KEY בסביבה.
SEARCH_MARKERS = [
    "מה יש לי", "מה יש", "מה קורה", "מה מתוכנן",
    "תראה לי", "הראה לי", "תראי לי", "הראי לי", "חפש", "חפשי",
    "איזה אירועים", "אילו אירועים", "איזה אירוע",
]


@app.get("/")
def index():
    return app.send_static_file("index.html")


# ---------------------------------------------------------------------------
# יצירת אירועים
# ---------------------------------------------------------------------------

def _create_event_from_text(text):
    """מפרש טקסט חופשי, שומר את האירוע ומחזיר את ייצוג ה-API שלו."""
    parsed = parse_event_text(text)
    event = repository.create(
        title=parsed.title,
        event_date=parsed.event_date.isoformat(),
        event_time=parsed.event_time.strftime("%H:%M") if parsed.event_time else None,
        end_date=parsed.end_date.isoformat() if parsed.end_date else None,
    )
    return event.to_api_dict()


def _parse_iso_date(value, field_name):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(f"{field_name} לא תקין - נדרש פורמט YYYY-MM-DD")


def _parse_time_str(value, field_name):
    if not value:
        return None
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
        raise ValueError(f"{field_name} לא תקין - נדרש פורמט HH:MM")
    return value


def _fields_from_body(title, event_date_str, end_date_str, time_str, require_date=True):
    """מפרש שדות טופס מובנה. מחזיר dict לשמירה ב-repository."""
    if require_date and not event_date_str:
        raise ValueError("חסר תאריך")
    event_date = _parse_iso_date(event_date_str, "תאריך") if event_date_str else None
    end_date = _parse_iso_date(end_date_str, "תאריך סיום") if end_date_str else None
    if event_date and end_date and end_date < event_date:
        raise ValueError("תאריך הסיום מוקדם מתאריך ההתחלה")
    time_value = _parse_time_str(time_str, "שעה")
    return {
        "title": (title or "").strip() or "אירוע",
        "event_date": event_date.isoformat() if event_date else None,
        "event_time": time_value,
        "end_date": end_date.isoformat() if end_date else None,
    }


def _create_event_from_fields(title, event_date_str, end_date_str, time_str):
    """יצירת אירוע משדות מובנים (טופס לחיצה על יום), בלי פרשן שפה טבעית."""
    fields = _fields_from_body(title, event_date_str, end_date_str, time_str)
    event = repository.create(**fields)
    return event.to_api_dict()


# ---------------------------------------------------------------------------
# חיפוש (משמש גם את /api/query וגם את מסלול הגיבוי של הצ'אט)
# ---------------------------------------------------------------------------

def _search_by_day(text):
    target_date = parse_date_query(text)
    target_iso = target_date.isoformat()
    matches = [e.to_api_dict() for e in repository.search(event_date=target_iso)]
    return target_iso, matches


def _search_by_month(text):
    year, month = parse_month_query(text)
    matches = [e.to_api_dict() for e in repository.search(year=year, month=month)]
    return year, month, matches


def _looks_like_search(text: str) -> bool:
    stripped = text.strip()
    if stripped.startswith("מתי"):
        return True
    # «יש לי חתונה?» היא שאלת חיפוש. «יש לי פגישה מחר» בלי סימן שאלה נשארת יצירה.
    if re.match(r"^יש\s+לי\s+.+\?$", stripped):
        return True
    return any(marker in stripped for marker in SEARCH_MARKERS)


def _search_by_title(text):
    query = parse_title_query(text)
    matches = [e.to_api_dict() for e in repository.search(title_contains=query)]
    return query, matches


def _format_create_reply(event):
    if event["end_date"]:
        when = f'מ-{event["date"]} עד {event["end_date"]}'
    else:
        when = f'בתאריך {event["date"]}'
    if event["time"]:
        when += f' בשעה {event["time"]}'
    return f'✅ הוספתי ליומן: "{event["title"]}" {when}.'


def _format_day_search_reply(target_iso, matches):
    if not matches:
        return f"אין אירועים בתאריך {target_iso}."
    lines = [f"יש {len(matches)} אירועים בתאריך {target_iso}:"]
    for e in matches:
        line = f'- {e["title"]}'
        if e.get("time"):
            line += f' בשעה {e["time"]}'
        lines.append(line)
    return "\n".join(lines)


def _format_title_search_reply(query, matches):
    if not matches:
        return f'לא נמצאו אירועים עם "{query}" בכותרת.'
    lines = [f'מצאתי {len(matches)} אירועים עם "{query}":']
    for e in matches:
        line = f'- {e["date"]}: {e["title"]}'
        if e.get("time"):
            line += f' בשעה {e["time"]}'
        lines.append(line)
    return "\n".join(lines)


def _format_month_search_reply(year, month, matches):
    month_name = MONTH_NAMES[month - 1]
    if not matches:
        return f"אין אירועים בחודש {month_name} {year}."
    lines = [f"יש {len(matches)} אירועים בחודש {month_name} {year}:"]
    for e in matches:
        line = f'- {e["date"]}: {e["title"]}'
        if e.get("time"):
            line += f' ({e["time"]})'
        lines.append(line)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/api/events")
def get_events():
    return jsonify([e.to_api_dict() for e in repository.list_all()])


@app.post("/api/parse")
def parse_preview():
    """תצוגה מקדימה של פירוש טקסט, בלי לשמור."""
    body = request.get_json(force=True) or {}
    try:
        parsed = parse_event_text(body.get("text", ""))
    except ParseError as e:
        return jsonify({"error": str(e)}), 422
    return jsonify({
        "title": parsed.title,
        "date": parsed.event_date.isoformat(),
        "end_date": parsed.end_date.isoformat() if parsed.end_date else None,
        "time": parsed.event_time.strftime("%H:%M") if parsed.event_time else None,
    })


@app.post("/api/events")
def create_event():
    body = request.get_json(force=True) or {}
    try:
        event = _create_event_from_text(body.get("text", ""))
    except ParseError as e:
        return jsonify({"error": str(e)}), 422
    return jsonify(event), 201


@app.post("/api/events/manual")
def create_event_manual():
    """יצירת אירוע משדות מובנים - לטופס שנפתח בלחיצה על יום בלוח."""
    body = request.get_json(force=True) or {}
    try:
        event = _create_event_from_fields(
            body.get("title", ""),
            body.get("date", ""),
            body.get("end_date") or None,
            body.get("time") or None,
        )
    except ValueError as e:
        return jsonify({"error": str(e)}), 422
    return jsonify(event), 201


@app.post("/api/query")
def query_events():
    """חיפוש דטרמיניסטי לפי יום או לפי חודש (בלי LLM)."""
    body = request.get_json(force=True) or {}
    text = body.get("text", "")

    try:
        target_iso, matches = _search_by_day(text)
        return jsonify({"type": "day", "date": target_iso, "events": matches})
    except ParseError:
        pass

    try:
        year, month, matches = _search_by_month(text)
    except ParseError as e:
        return jsonify({"error": str(e)}), 422

    return jsonify({"type": "month", "year": year, "month": month, "events": matches})


def _chat_fallback(text):
    """
    מסלול גיבוי דטרמיניסטי, לשימוש כשאין מפתח OPENAI_API_KEY.
    זו ההתנהגות שהייתה קיימת לפני שילוב ה-LLM - היא נשמרת כדי
    שהאפליקציה תמשיך לעבוד גם בלי גישה ל-API חיצוני.
    """
    if _looks_like_search(text):
        try:
            if not is_pure_date_search(text):
                raise ParseError("השאלה אינה חיפוש לפי תאריך בלבד")
            target_iso, matches = _search_by_day(text)
            return jsonify({
                "reply": _format_day_search_reply(target_iso, matches),
                "action": "search_day",
                "date": target_iso,
                "events": matches,
            })
        except ParseError:
            pass

        try:
            year, month, matches = _search_by_month(text)
            return jsonify({
                "reply": _format_month_search_reply(year, month, matches),
                "action": "search_month",
                "year": year,
                "month": month,
                "events": matches,
            })
        except ParseError:
            pass

        try:
            query, matches = _search_by_title(text)
            return jsonify({
                "reply": _format_title_search_reply(query, matches),
                "action": "search_title",
                "query": query,
                "events": matches,
            })
        except ParseError as e:
            return jsonify({"reply": str(e), "action": "error"}), 422

    try:
        event = _create_event_from_text(text)
    except ParseError as e:
        return jsonify({"reply": str(e), "action": "error"}), 422

    return jsonify({
        "reply": _format_create_reply(event),
        "action": "create",
        "event": event,
    }), 201


@app.post("/api/chat")
def chat():
    """
    צ'אט בשפה טבעית. המסלול הראשי עובר דרך OpenAI עם function calling:
    המודל בוחר כלי, השרת מריץ אותו, והמודל מנסח תשובה בעברית.
    """
    body = request.get_json(force=True) or {}
    text = body.get("text", "")
    if not text.strip():
        return jsonify({"reply": "לא הוזן טקסט.", "action": "error"}), 422
    if len(text) > security.CHAT_MAX_CHARS:
        return jsonify({
            "reply": f"ההודעה ארוכה מדי (מעל {security.CHAT_MAX_CHARS} תווים).",
            "action": "error",
        }), 422

    if not llm.is_configured():
        return _chat_fallback(text)

    history = body.get("history") or []
    try:
        result = llm.run_agent(text, history=history)
    except llm.LLMNotConfigured:
        return _chat_fallback(text)
    except llm.LLMUnavailable as e:
        # תקלה זמנית (מכסה/קצב/רשת): במקום להציג שגיאה, ממשיכים במסלול
        # הדטרמיניסטי כדי שהיומן יישאר שמיש.
        app.logger.warning("שירות ה-AI לא זמין (%s) - מעבר למסלול הדטרמיניסטי", e)
        return _chat_fallback(text)
    except Exception:                               # noqa: BLE001
        # הפירוט נשאר בלוג בלבד - לא מוחזר טקסט שגיאה גולמי למשתמש.
        app.logger.exception("כשל בלתי צפוי בקריאה ל-OpenAI")
        return jsonify({
            "reply": "אירעה שגיאה בשירות ה-AI. אפשר לנסות שוב בעוד רגע.",
            "action": "error",
        }), 502

    status = 201 if result["action"] == "create" else 200
    return jsonify(result), status


@app.put("/api/events/<event_id>")
def update_event(event_id):
    """עדכון אירוע בודד משדות מובנים (עריכה מהלוח)."""
    existing = repository.get_by_id(event_id)
    if existing is None:
        return jsonify({"error": "אירוע לא נמצא"}), 404

    body = request.get_json(force=True) or {}
    try:
        fields = _fields_from_body(
            body.get("title", existing.title),
            body.get("date", existing.event_date),
            body.get("end_date") if "end_date" in body else existing.end_date,
            body.get("time") if "time" in body else existing.event_time,
        )
    except ValueError as e:
        return jsonify({"error": str(e)}), 422

    event = repository.update(event_id, **fields)
    return jsonify(event.to_api_dict())


@app.delete("/api/events/<event_id>")
def delete_event(event_id):
    if not repository.delete(event_id):
        return jsonify({"error": "אירוע לא נמצא"}), 404
    return "", 204


@app.get("/api/today")
def today():
    return jsonify({"date": date.today().isoformat()})


@app.post("/api/login")
def login():
    body = request.get_json(force=True) or {}
    return security.try_login(body.get("password") or "")


@app.post("/api/logout")
def logout():
    return security.logout()


@app.get("/api/health")
def health():
    """בדיקת בריאות - כולל האם ה-LLM מוגדר. לא חושף את המפתח עצמו."""
    payload = {
        "status": "ok",
        "llm_configured": llm.is_configured(),
        "model": llm.MODEL if llm.is_configured() else None,
        "tools": list(calendar_tools.TOOL_REGISTRY),
    }
    payload.update(security.health_auth_fields())
    return jsonify(payload)


if __name__ == "__main__":
    app.run(port=5001, debug=True)

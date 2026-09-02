# -*- coding: utf-8 -*-
"""
הכלים (tools) שה-LLM רשאי לקרוא להם - וזו הרשימה הסגורה היחידה.

גבול האחריות:
- ה-LLM בוחר *שם כלי* ו*ארגומנטים מובנים*. זה כל מה שהוא עושה.
- הוא לא מקבל גישה למסד, לא מייצר SQL, ולא כותב לאחסון בעצמו.
- כל ארגומנט עובר ולידציה כאן לפני שהוא מגיע ל-repository.

ארגומנט שלא עומד בסכימה נדחה בשגיאה מפורשת שחוזרת למודל, כדי שיוכל
לשאול את המשתמש שאלת הבהרה במקום להמציא ערך.
"""
from datetime import date
from typing import Optional

import repository
from date_parser import ParseError, validate_iso_date, validate_iso_time


class ToolError(Exception):
    """שגיאה צפויה בהרצת כלי - מוחזרת למודל כתוצאה, לא מפילה את הבקשה."""


class UnknownToolError(ToolError):
    """המודל ביקש כלי שלא קיים ברשימה המותרת."""


# SQLite strftime('%w'): 0=ראשון ... 6=שבת
WEEKDAY_TO_INDEX = {
    "ראשון": 0, "שני": 1, "שלישי": 2, "רביעי": 3,
    "חמישי": 4, "שישי": 5, "שבת": 6,
}

MAX_RESULTS = 50


# ---------------------------------------------------------------------------
# עזרי ולידציה
# ---------------------------------------------------------------------------

def _reject_unknown_args(args: dict, allowed: set, tool_name: str) -> None:
    unknown = set(args) - allowed
    if unknown:
        raise ToolError(
            f"הכלי {tool_name} קיבל שדות לא מוכרים: {', '.join(sorted(unknown))}"
        )


def _opt_int(args: dict, key: str, low: int, high: int) -> Optional[int]:
    value = args.get(key)
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        raise ToolError(f"השדה {key} חייב להיות מספר שלם")
    if not (low <= value <= high):
        raise ToolError(f"השדה {key} חייב להיות בין {low} ל-{high}")
    return value


def _opt_str(args: dict, key: str) -> Optional[str]:
    value = args.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ToolError(f"השדה {key} חייב להיות מחרוזת")
    value = value.strip()
    return value or None


def _opt_bool(args: dict, key: str) -> bool:
    value = args.get(key)
    if value is None:
        return False
    if not isinstance(value, bool):
        raise ToolError(f"השדה {key} חייב להיות true או false")
    return value


def relevant_year_for_month(month: int, today: date) -> int:
    """
    השנה שאליה מתכוון משתמש שאמר שם חודש בלי שנה.

    חודש שכבר עבר השנה מתפרש כחודש הקרוב בשנה הבאה - אותה מוסכמה
    שכבר קיימת ב-date_parser.parse_month_query, כדי ששני המסלולים
    (LLM ודטרמיניסטי) יענו אותו דבר על אותה שאלה.
    """
    return today.year + 1 if month < today.month else today.year


def _weekday_index(args: dict) -> Optional[int]:
    name = _opt_str(args, "weekday")
    if name is None:
        return None
    if name not in WEEKDAY_TO_INDEX:
        raise ToolError(
            f"יום בשבוע לא מוכר: {name}. ערכים אפשריים: {', '.join(WEEKDAY_TO_INDEX)}"
        )
    return WEEKDAY_TO_INDEX[name]


# ---------------------------------------------------------------------------
# מימוש הכלים
# ---------------------------------------------------------------------------

SEARCH_ARGS = {"event_date", "event_time", "weekday", "day_of_month",
               "month", "year", "date_from", "date_to", "title_contains",
               "any_year"}


def search_events(args: dict, today: Optional[date] = None) -> dict:
    """חיפוש אירועים. כל המסננים אופציונליים וניתנים לשילוב."""
    _reject_unknown_args(args, SEARCH_ARGS, "search_events")

    event_date = _opt_str(args, "event_date")
    date_from = _opt_str(args, "date_from")
    date_to = _opt_str(args, "date_to")
    event_time = _opt_str(args, "event_time")

    try:
        for value, label in ((event_date, "תאריך"), (date_from, "תאריך התחלה"),
                             (date_to, "תאריך סיום")):
            if value:
                validate_iso_date(value, label)
        if event_time:
            validate_iso_time(event_time)
    except ParseError as e:
        raise ToolError(str(e))

    month = _opt_int(args, "month", 1, 12)
    year = _opt_int(args, "year", 1970, 2100)
    any_year = _opt_bool(args, "any_year")

    # חודש בלי שנה מתייחס לשנה הרלוונטית, לא לכל השנים השמורות.
    # סריקה על פני כל השנים מתרחשת רק אם המשתמש ביקש זאת במפורש.
    if month and not year and not any_year:
        year = relevant_year_for_month(month, today or date.today())

    events = repository.search(
        event_date=event_date,
        event_time=event_time,
        weekday=_weekday_index(args),
        day_of_month=_opt_int(args, "day_of_month", 1, 31),
        month=month,
        year=year,
        date_from=date_from,
        date_to=date_to,
        title_contains=_opt_str(args, "title_contains"),
        limit=MAX_RESULTS,
    )
    return {
        "count": len(events),
        "events": [e.to_api_dict() for e in events],
    }


LIST_MONTH_ARGS = {"month", "year"}


def list_month_events(args: dict, today: Optional[date] = None) -> dict:
    """
    כל האירועים בחודש. זה הכלי לשאלות 'החודש' / 'בספטמבר' /
    'איזה אירועים יש לי בחודש X' — לא יום בודד.
    """
    _reject_unknown_args(args, LIST_MONTH_ARGS, "list_month_events")
    if today is None:
        today = date.today()

    month = _opt_int(args, "month", 1, 12)
    if month is None:
        raise ToolError("חסר מספר חודש (1-12)")

    year = _opt_int(args, "year", 1970, 2100)
    if year is None:
        year = relevant_year_for_month(month, today)

    events = repository.list_for_month(year, month, limit=MAX_RESULTS)
    return {
        "count": len(events),
        "year": year,
        "month": month,
        "events": [e.to_api_dict() for e in events],
    }


CREATE_ARGS = {"title", "event_date", "event_time", "end_date", "description"}


def create_event(args: dict, today: Optional[date] = None) -> dict:
    """
    יצירת אירוע. title ו-event_date הם חובה - אם הם חסרים מוחזרת שגיאה
    שמנחה את המודל לשאול את המשתמש, במקום להשלים ערך מדומיין.
    """
    _reject_unknown_args(args, CREATE_ARGS, "create_event")
    if today is None:
        today = date.today()

    title = _opt_str(args, "title")
    if not title:
        raise ToolError("חסרה כותרת לאירוע - יש לשאול את המשתמש במה מדובר")

    event_date = _opt_str(args, "event_date")
    if not event_date:
        raise ToolError("חסר תאריך לאירוע - יש לשאול את המשתמש לאיזה תאריך לקבוע")

    try:
        start = validate_iso_date(event_date, "תאריך")
        event_time = _opt_str(args, "event_time")
        if event_time:
            event_time = validate_iso_time(event_time)
        end_date = _opt_str(args, "end_date")
        if end_date:
            end = validate_iso_date(end_date, "תאריך סיום")
            if end < start:
                raise ToolError("תאריך הסיום מוקדם מתאריך ההתחלה")
    except ParseError as e:
        raise ToolError(str(e))

    event = repository.create(
        title=title,
        event_date=event_date,
        event_time=event_time,
        end_date=end_date,
        description=_opt_str(args, "description"),
    )
    return {"created": True, "event": event.to_api_dict()}


def get_event_details(args: dict, today: Optional[date] = None) -> dict:
    """פרטי אירוע בודד לפי מזהה."""
    _reject_unknown_args(args, {"event_id"}, "get_event_details")
    event_id = _opt_str(args, "event_id")
    if not event_id:
        raise ToolError("חסר מזהה אירוע")
    event = repository.get_by_id(event_id)
    if event is None:
        raise ToolError(f"לא נמצא אירוע עם המזהה {event_id}")
    return {
        "event": event.to_api_dict(),
        "created_at": event.created_at,
        "updated_at": event.updated_at,
    }


UPDATE_ARGS = {"event_id", "title", "event_date", "event_time", "end_date", "description"}


def update_event(args: dict, today: Optional[date] = None) -> dict:
    """
    עדכון אירוע *בודד* לפי מזהה בלבד.
    אין כאן עדכון לפי מסננים - כדי שלא ניתן יהיה לשנות בטעות כמה
    אירועים בבת אחת על סמך חיפוש עמום.
    """
    _reject_unknown_args(args, UPDATE_ARGS, "update_event")
    if today is None:
        today = date.today()

    event_id = _opt_str(args, "event_id")
    if not event_id:
        raise ToolError("חסר מזהה אירוע - יש לחפש קודם ולוודא על איזה אירוע מדובר")

    existing = repository.get_by_id(event_id)
    if existing is None:
        raise ToolError(f"לא נמצא אירוע עם המזהה {event_id}")

    updates = {}
    try:
        if (title := _opt_str(args, "title")):
            updates["title"] = title
        if (new_date := _opt_str(args, "event_date")):
            validate_iso_date(new_date, "תאריך")
            updates["event_date"] = new_date
        if (new_time := _opt_str(args, "event_time")):
            updates["event_time"] = validate_iso_time(new_time)
        if (new_end := _opt_str(args, "end_date")):
            validate_iso_date(new_end, "תאריך סיום")
            updates["end_date"] = new_end
        if (desc := _opt_str(args, "description")):
            updates["description"] = desc
    except ParseError as e:
        raise ToolError(str(e))

    if not updates:
        raise ToolError("לא צוין שום שדה לעדכון")

    start = updates.get("event_date", existing.event_date)
    end = updates.get("end_date", existing.end_date)
    if end and end < start:
        raise ToolError("תאריך הסיום מוקדם מתאריך ההתחלה")

    event = repository.update(event_id, **updates)
    return {"updated": True, "event": event.to_api_dict()}


def delete_event(args: dict, today: Optional[date] = None) -> dict:
    """מחיקת אירוע בודד לפי מזהה בלבד."""
    _reject_unknown_args(args, {"event_id"}, "delete_event")
    event_id = _opt_str(args, "event_id")
    if not event_id:
        raise ToolError("חסר מזהה אירוע - יש לחפש קודם ולוודא איזה אירוע למחוק")
    event = repository.get_by_id(event_id)
    if event is None:
        raise ToolError(f"לא נמצא אירוע עם המזהה {event_id}")
    repository.delete(event_id)
    return {"deleted": True, "event": event.to_api_dict()}


# ---------------------------------------------------------------------------
# רישום הכלים + הסכימות שנשלחות ל-OpenAI
# ---------------------------------------------------------------------------

TOOL_REGISTRY = {
    "search_events": search_events,
    "list_month_events": list_month_events,
    "create_event": create_event,
    "get_event_details": get_event_details,
    "update_event": update_event,
    "delete_event": delete_event,
}

_WEEKDAY_ENUM = list(WEEKDAY_TO_INDEX.keys())


def _schema(name: str, description: str, properties: dict, required: list) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "strict": True,
            "parameters": {
                "type": "object",
                "properties": properties,
                # strict mode של OpenAI מחייב שכל המפתחות יופיעו ב-required;
                # שדה "אופציונלי" מיוצג כ-type שמאפשר null.
                "required": required,
                "additionalProperties": False,
            },
        },
    }


def _nullable(base_type: str, description: str) -> dict:
    return {"type": [base_type, "null"], "description": description}


TOOL_SCHEMAS = [
    _schema(
        "search_events",
        "חיפוש אירועים ביומן לפי כותרת, יום בודד, יום חוזר או שילוב מסננים. "
        "לשאלות על *כל* אירועי חודש ('החודש', 'בספטמבר', 'איזה אירועים יש לי בחודש') "
        "השתמש ב-list_month_events, לא כאן. "
        "העבר null בכל שדה שלא רלוונטי לשאלה.",
        {
            "event_date": _nullable(
                "string",
                "תאריך מדויק בפורמט YYYY-MM-DD. זה השדה הנכון לכל אזכור של יום "
                "בודד, כולל 'ביום חמישי' (יחיד) שמשמעותו יום חמישי הקרוב - "
                "חשב את התאריך בעצמך לפי תאריך היום והעבר אותו כאן."),
            "event_time": _nullable("string", "שעה מדויקת בפורמט HH:MM"),
            "weekday": {
                "type": ["string", "null"], "enum": _WEEKDAY_ENUM + [None],
                "description":
                    "יום בשבוע בעברית, לחיפוש *חוזר* בלבד: 'בימי חמישי', "
                    "'כל יום שני'. אל תשתמש בשדה הזה עבור יום בודד כמו "
                    "'ביום חמישי' - שם יש להעביר event_date מדויק."},
            "day_of_month": _nullable("integer", "יום בחודש, 1-31, ללא תלות בחודש"),
            "month": _nullable("integer", "מספר החודש, 1-12"),
            "year": _nullable(
                "integer",
                "שנה בת 4 ספרות. אם המשתמש ציין חודש בלי שנה, אפשר להשאיר null - "
                "השרת ישלים את השנה הרלוונטית לבד."),
            "any_year": _nullable(
                "boolean",
                "true רק אם המשתמש ביקש במפורש את החודש הזה בכל השנים "
                "(למשל 'בכל הספטמברים'). ברירת מחדל false."),
            "date_from": _nullable("string", "תחילת טווח, YYYY-MM-DD"),
            "date_to": _nullable("string", "סוף טווח, YYYY-MM-DD"),
            "title_contains": _nullable(
                "string",
                "טקסט חלקי לחיפוש בכותרת — לא משפט השאלה המלא. "
                "'חתונה' מוצא גם 'חתונה להדר' וגם 'חתונה של דני'. "
                "'מתי יש לי חתונה' → חתונה. 'תראה לי אירועים עם דני' → דני. "
                "לשאלות שם-אירוע בלי תאריך השתמש בשדה הזה בלבד, בלי מסנני תאריך."),
        },
        list(SEARCH_ARGS),
    ),
    _schema(
        "list_month_events",
        "מחזיר את כל האירועים בחודש נתון, כולל אירוע באמצע החודש. "
        "זה הכלי לשאלות: 'איזה אירועים יש לי החודש', 'מה יש לי בספטמבר', "
        "'מה מתוכנן בחודש מרץ'. 'החודש' = כל החודש הנוכחי, לא היום. "
        "אל תעביר event_date.",
        {
            "month": {
                "type": "integer",
                "description": "מספר החודש, 1-12. לחודש הנוכחי השתמש בחודש של תאריך היום.",
            },
            "year": _nullable(
                "integer",
                "שנה בת 4 ספרות. null = השנה הרלוונטית (החודש הנוכחי או הקרוב).",
            ),
        },
        list(LIST_MONTH_ARGS),
    ),
    _schema(
        "create_event",
        "יצירת אירוע חדש ביומן. יש לספק תאריך מדויק בפורמט YYYY-MM-DD - "
        "אם המשתמש לא ציין תאריך או כותרת, אל תמציא אותם אלא שאל אותו. "
        "אפשר לקבוע אירוע בכל תאריך עתידי, ללא הגבלת מרחק.",
        {
            "title": {"type": "string", "description": "כותרת האירוע"},
            "event_date": {
                "type": "string",
                "description":
                    "תאריך האירוע בפורמט YYYY-MM-DD. כל ביטוי יחסי ('מחר', "
                    "'ביום חמישי', 'בעוד שבועיים ביום חמישי') חייב להיות מחושב "
                    "על ידך לתאריך מדויק לפי תאריך היום."},
            "event_time": _nullable("string", "שעת האירוע, HH:MM"),
            "end_date": _nullable("string", "תאריך סיום לאירוע רב-ימים, YYYY-MM-DD"),
            "description": _nullable("string", "תיאור נוסף"),
        },
        list(CREATE_ARGS),
    ),
    _schema(
        "get_event_details",
        "שליפת כל הפרטים של אירוע בודד לפי המזהה שלו.",
        {"event_id": {"type": "string", "description": "מזהה האירוע"}},
        ["event_id"],
    ),
    _schema(
        "update_event",
        "עדכון אירוע קיים לפי מזהה. חובה לדעת את מזהה האירוע - "
        "אם לא ידוע, קרא קודם ל-search_events ובקש מהמשתמש לבחור.",
        {
            "event_id": {"type": "string", "description": "מזהה האירוע לעדכון"},
            "title": _nullable("string", "כותרת חדשה"),
            "event_date": _nullable("string", "תאריך חדש, YYYY-MM-DD"),
            "event_time": _nullable("string", "שעה חדשה, HH:MM"),
            "end_date": _nullable("string", "תאריך סיום חדש, YYYY-MM-DD"),
            "description": _nullable("string", "תיאור חדש"),
        },
        list(UPDATE_ARGS),
    ),
    _schema(
        "delete_event",
        "מחיקת אירוע בודד לפי מזהה. חובה לדעת את מזהה האירוע - "
        "אם לא ידוע, קרא קודם ל-search_events ובקש מהמשתמש לאשר איזה אירוע למחוק.",
        {"event_id": {"type": "string", "description": "מזהה האירוע למחיקה"}},
        ["event_id"],
    ),
]

# כלים שמשנים את המסד - משמש את שכבת ה-API כדי לדעת מתי לרענן את הלוח.
MUTATING_TOOLS = {"create_event", "update_event", "delete_event"}


def execute(tool_name: str, args: dict, today: Optional[date] = None) -> dict:
    """
    נקודת הכניסה היחידה להרצת כלי. שם כלי שאינו ברשימה נדחה - כך
    "הזיה" של המודל על שם פונקציה לא הופכת לקריאה אמיתית לקוד.
    """
    if tool_name not in TOOL_REGISTRY:
        raise UnknownToolError(f"כלי לא מוכר: {tool_name}")
    if not isinstance(args, dict):
        raise ToolError("ארגומנטים של כלי חייבים להיות אובייקט JSON")
    # strict mode מחזיר null לשדות לא רלוונטיים - מסננים אותם כאן,
    # כך שהמימושים מקבלים רק את מה שבאמת הוזן.
    clean = {k: v for k, v in args.items() if v is not None}
    return TOOL_REGISTRY[tool_name](clean, today=today)

# -*- coding: utf-8 -*-
"""
פרשנות שפה טבעית בעברית לתאריך/שעה/כותרת אירוע.

עיקרון מנחה (מה-CLAUDE.md): אסור "להמציא" תאריך. אם לא נמצא בטקסט
ביטוי שמצביע על תאריך ברור, מועלה ParseError במקום לנחש.
"""
import re
from dataclasses import dataclass
from datetime import date, time, timedelta
from typing import Optional


class ParseError(Exception):
    pass


HEBREW_MONTHS = {
    "ינואר": 1, "פברואר": 2, "מרץ": 3, "מרס": 3, "אפריל": 4,
    "מאי": 5, "יוני": 6, "יולי": 7, "אוגוסט": 8,
    "ספטמבר": 9, "אוקטובר": 10, "נובמבר": 11, "דצמבר": 12,
}

MONTH_NAMES = [
    "ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני",
    "יולי", "אוגוסט", "ספטמבר", "אוקטובר", "נובמבר", "דצמבר",
]

# Python weekday(): Monday=0 ... Sunday=6
HEBREW_WEEKDAYS = {
    "ראשון": 6, "שני": 0, "שלישי": 1, "רביעי": 2,
    "חמישי": 3, "שישי": 4, "שבת": 5,
}

HOUR_WORDS = {
    "חצות": (0, 0),
    "צהריים": (12, 0),
    "צהרים": (12, 0),
}


@dataclass
class ParsedEvent:
    event_date: date
    event_time: Optional[time]
    title: str
    end_date: Optional[date] = None


def _strip_span(text: str, start: int, end: int) -> str:
    return (text[:start] + " " + text[end:]).strip()


def _extract_time(text: str):
    """מחזיר (time|None, text_without_time)"""
    m = re.search(r"בשעה\s+(\d{1,2})(?::(\d{2}))?", text)
    if m:
        h = int(m.group(1))
        mi = int(m.group(2)) if m.group(2) else 0
        if 0 <= h <= 23 and 0 <= mi <= 59:
            return time(h, mi), _strip_span(text, m.start(), m.end())

    for word, (h, mi) in HOUR_WORDS.items():
        m2 = re.search(rf"ב{word}\b", text)
        if m2:
            return time(h, mi), _strip_span(text, m2.start(), m2.end())

    return None, text


def _extract_explicit_date(text: str, today: date):
    """תאריך מפורש: 2026-09-03, 15/9, 15.9.2026, 15-9-2026, 15 בספטמבר 2026"""
    # פורמט ISO נבדק *ראשון*, לפני התבנית של יום-חודש. אחרת "2026-09-03"
    # היה נקרא כ-"09-03" (9 במרץ) בגלל גבול המילה שאחרי המקף.
    m = re.search(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b", text)
    if m:
        year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        try:
            d = date(year, month, day)
        except ValueError:
            raise ParseError(f"התאריך {m.group(0)} לא תקין")
        return d, _strip_span(text, m.start(), m.end())

    m = re.search(r"\b(\d{1,2})[./\-](\d{1,2})(?:[./\-](\d{2,4}))?\b", text)
    if m:
        day = int(m.group(1))
        month = int(m.group(2))
        year = int(m.group(3)) if m.group(3) else today.year
        if year < 100:
            year += 2000
        try:
            d = date(year, month, day)
        except ValueError:
            raise ParseError(f"התאריך {m.group(0)} לא תקין")
        if not m.group(3) and d < today:
            d = date(year + 1, month, day)
        return d, _strip_span(text, m.start(), m.end())

    month_pattern = "|".join(HEBREW_MONTHS.keys())
    m = re.search(rf"\b(\d{{1,2}})\s+ב?({month_pattern})(?:\s+(\d{{4}}))?\b", text)
    if m:
        day = int(m.group(1))
        month = HEBREW_MONTHS[m.group(2)]
        year = int(m.group(3)) if m.group(3) else today.year
        try:
            d = date(year, month, day)
        except ValueError:
            raise ParseError(f"התאריך {m.group(0)} לא תקין")
        if not m.group(3) and d < today:
            d = date(year + 1, month, day)
        return d, _strip_span(text, m.start(), m.end())

    return None, text


# "בעוד שבועיים" / "בעוד 3 ימים" / "בעוד חודש"
IN_N_UNITS_RE = re.compile(
    r"בעוד\s+(?:(\d{1,2})\s+)?(ימים|יום|שבועות|שבועיים|שבוע|חודשים|חודשיים|חודש)"
)

# ביטויים יחסיים פשוטים, בסדר בדיקה מהארוך לקצר כדי ש"מחרתיים" לא
# ייבלע על ידי "מחר".
SIMPLE_RELATIVE = [
    ("מחרתיים", 2),
    ("מחר", 1),
    ("היום", 0),
]


def _add_months(d: date, months: int) -> date:
    """מוסיף חודשים בלי להמציא תאריך לא קיים (31 בינואר + חודש -> 28/29 בפברואר)."""
    total = (d.year * 12 + d.month - 1) + months
    year, month = divmod(total, 12)
    month += 1
    last_day = _days_in_month(year, month)
    return date(year, month, min(d.day, last_day))


def _days_in_month(year: int, month: int) -> int:
    next_first = date(year + 1, 1, 1) if month == 12 else date(year, month + 1, 1)
    return (next_first - timedelta(days=1)).day


def _extract_relative_date(text: str, today: date):
    """היום / מחר / מחרתיים / השבוע / שבוע הבא / בעוד שבועיים / חודש הבא"""
    m = IN_N_UNITS_RE.search(text)
    if m:
        unit = m.group(2)
        if unit in ("שבועיים", "חודשיים"):
            count = 2
        else:
            count = int(m.group(1)) if m.group(1) else 1
        if unit in ("ימים", "יום"):
            d = today + timedelta(days=count)
        elif unit in ("שבועות", "שבועיים", "שבוע"):
            d = today + timedelta(weeks=count)
        else:
            d = _add_months(today, count)
        return d, _strip_span(text, m.start(), m.end())

    for phrase in ("החודש הבא", "חודש הבא"):
        idx = text.find(phrase)
        if idx != -1:
            return _add_months(today, 1), _strip_span(text, idx, idx + len(phrase))

    for phrase in ("השבוע הבא", "שבוע הבא"):
        idx = text.find(phrase)
        if idx != -1:
            return today + timedelta(weeks=1), _strip_span(text, idx, idx + len(phrase))

    for word, offset in SIMPLE_RELATIVE:
        idx = text.find(word)
        if idx != -1:
            return today + timedelta(days=offset), _strip_span(text, idx, idx + len(word))

    return None, text


def _extract_weekday_date(text: str, today: date):
    """יום ראשון / ביום שלישי / ליום שישי / מיום שני / יום שישי הבא"""
    day_pattern = "|".join(HEBREW_WEEKDAYS.keys())
    m = re.search(rf"[בלמ]?יום\s+({day_pattern})(\s+הבא)?", text)
    if not m:
        return None, text

    target_wd = HEBREW_WEEKDAYS[m.group(1)]
    next_week = bool(m.group(2))
    days_ahead = (target_wd - today.weekday()) % 7
    if days_ahead == 0 and not next_week:
        days_ahead = 0
    elif days_ahead == 0 and next_week:
        days_ahead = 7
    elif next_week:
        days_ahead += 7
    d = today + timedelta(days=days_ahead)
    return d, _strip_span(text, m.start(), m.end())


def _extract_any_date(text: str, today: date):
    """מנסה לפי סדר: תאריך מפורש, תאריך יחסי, יום בשבוע."""
    d, remaining = _extract_explicit_date(text, today)
    if d is None:
        d, remaining = _extract_relative_date(text, today)
    if d is None:
        d, remaining = _extract_weekday_date(text, today)
    return d, remaining


# מפריד טווח: "עד", או מקף *מוקף ברווחים* ("10.02.2027 - 13.02.2027").
# הדרישה לרווחים משני הצדדים היא מה שמונע התנגשות עם המקף שמשמש כמפריד
# בתוך תאריך עצמו ("04-03-2027") או בתחילית ("ב-15/9").
RANGE_SPLIT_RE = re.compile(r"עד\b|\s+[-–—]\s+")

# אין תקרה לאורך טווח. כשתאריך הסיום נכתב בלי שנה, הוא נפתר לתאריך
# הקרוב ביותר שאינו לפני תאריך ההתחלה - וזו כבר הפרשנות המינימלית
# האפשרית, בלי צורך בסף שרירותי. הבדיקה היחידה שנשארת היא שהסיום
# אינו מוקדם מההתחלה, מקרה שיכול לקרות רק כששתי השנים נכתבו במפורש.


def _extract_date_range(text: str, today: date):
    """
    טווח תאריכים: "מ-1/9 עד 5/9", "מתאריך 1/9 עד תאריך 5/9",
    "מיום ראשון עד יום חמישי". מחזיר (start, end, טקסט_שנותר) או
    (None, None, text) אם לא זוהה טווח.
    """
    m = RANGE_SPLIT_RE.search(text)
    if not m:
        return None, None, text

    before, after = text[:m.start()], text[m.end():]

    start_date, before_remaining = _extract_any_date(before, today)
    if start_date is None:
        return None, None, text

    # תאריך הסיום נפתר ביחס לתאריך ההתחלה (ולא ל-today), כדי שטווח
    # כמו "מיום ראשון עד יום חמישי" ייפול בתוך אותו שבוע, וכדי
    # שטווח שחוצה שנה קלנדרית ("מ-31/12 עד 2/1") ייפתר נכון.
    end_date, after_remaining = _extract_any_date(after, start_date)
    if end_date is None:
        return None, None, text

    if end_date < start_date:
        raise ParseError("תאריך הסיום מוקדם מתאריך ההתחלה")

    return start_date, end_date, f"{before_remaining} {after_remaining}"


CONNECTOR_WORDS = {
    "ב-", "ב", "את", "עם", "ל", "לי", "בשעה", "בתאריך", "ביום",
    "מ-", "מ", "מתאריך", "מיום", "תאריך", "עד",
}

# ביטויי פתיחה מהצורה "תקבע לי פגישה..." / "קבע..." שאינם חלק מכותרת האירוע
COMMAND_PREFIX_RE = re.compile(
    r"^(תקבע\s+לי\s+|תקבע\s+|קבע\s+לי\s+|קבע\s+|"
    r"תוסיף\s+|הוסף\s+|תרשום\s+|רשום\s+|תזכיר\s+לי\s+)"
)


def _strip_command_prefix(text: str) -> str:
    return COMMAND_PREFIX_RE.sub("", text.strip())


def _clean_title(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip(" ,.-")
    words = text.split(" ")
    while words and words[0] in CONNECTOR_WORDS:
        words.pop(0)
    while words and words[-1] in CONNECTOR_WORDS:
        words.pop()
    return " ".join(words).strip(" ,.-")


def parse_event_text(text: str, today: Optional[date] = None) -> ParsedEvent:
    if today is None:
        today = date.today()

    original = text.strip()
    if not original:
        raise ParseError("לא הוזן טקסט")
    original = _strip_command_prefix(original)
    if not original:
        raise ParseError("לא הוזן טקסט")

    event_time, remaining = _extract_time(original)

    start_date, end_date, remaining_after_range = _extract_date_range(remaining, today)
    if start_date is not None:
        event_date = start_date
        remaining = remaining_after_range
    else:
        end_date = None
        event_date, remaining = _extract_any_date(remaining, today)

    if event_date is None:
        raise ParseError(
            "לא זוהה תאריך בטקסט. נסה למשל: 'מחר', 'יום שלישי', '15/9', "
            "או טווח כמו 'מ-1/9 עד 5/9'."
        )

    title = _clean_title(remaining)
    if not title:
        title = "אירוע"

    return ParsedEvent(event_date=event_date, event_time=event_time, title=title, end_date=end_date)


def parse_date_query(text: str, today: Optional[date] = None) -> date:
    """
    פרשנות שאלת חיפוש בשפה טבעית לתאריך בלבד, לדוגמא
    "מה יש לי בתאריך 15/9" או "מה יש לי מחר".
    """
    if today is None:
        today = date.today()

    original = text.strip()
    if not original:
        raise ParseError("לא הוזן טקסט")

    _, remaining = _extract_time(original)
    event_date, remaining = _extract_any_date(remaining, today)

    if event_date is None:
        raise ParseError(
            "לא זוהה תאריך בשאלה. נסה למשל: 'מה יש לי מחר' או 'מה יש לי ב-15/9'."
        )

    return event_date


_SEARCH_SCAFFOLD_PHRASES = (
    "מה יש לי", "מה יש", "מתי", "תראי לי", "תראה לי",
    "הראי לי", "הראה לי", "חפשי", "חפש",
    "בתאריך", "יש לי",
)


def leftover_after_date(text: str, today: Optional[date] = None) -> str:
    """
    מה שנשאר אחרי שחולץ תאריך משאלת חיפוש, בלי מילות שאלה.
    'מה יש לי מחר' → ריק (חיפוש לפי יום).
    'מתי היום הולדת של' → 'הולדת' (חיפוש לפי כותרת).
    """
    if today is None:
        today = date.today()
    original = (text or "").strip()
    if not original:
        return ""
    _, remaining = _extract_time(original)
    event_date, remaining = _extract_any_date(remaining, today)
    if event_date is None:
        return original
    t = remaining
    for phrase in sorted(_SEARCH_SCAFFOLD_PHRASES, key=len, reverse=True):
        t = t.replace(phrase, " ")
    t = re.sub(r"[?؟\-–—]", " ", t)
    t = re.sub(r"(?<![א-ת])של(?![א-ת])", " ", t)
    return re.sub(r"\s+", " ", t).strip(" ,.")


def is_pure_date_search(text: str, today: Optional[date] = None) -> bool:
    """True רק כשהשאלה היא על תאריך, בלי שם אירוע לידו."""
    try:
        parse_date_query(text, today=today)
    except ParseError:
        return False
    return leftover_after_date(text, today=today) == ""


def parse_month_query(text: str, today: Optional[date] = None):
    """
    פרשנות שאלת חיפוש לפי חודש/שנה, לדוגמא
    "מה יש לי בחודש מרץ 2027" או "מה יש לי החודש". מחזיר (year, month).
    """
    if today is None:
        today = date.today()

    original = text.strip()
    if not original:
        raise ParseError("לא הוזן טקסט")

    if "החודש הבא" in original:
        year, month = today.year, today.month + 1
        if month > 12:
            year, month = year + 1, 1
        return year, month

    if "החודש" in original:
        return today.year, today.month

    month_pattern = "|".join(HEBREW_MONTHS.keys())
    m = re.search(rf"(?:בחודש\s+)?({month_pattern})(?:\s+(\d{{4}}))?\b", original)
    if m:
        month = HEBREW_MONTHS[m.group(1)]
        if m.group(2):
            year = int(m.group(2))
        else:
            year = today.year
            if month < today.month:
                year += 1
        return year, month

    m = re.search(r"\bבחודש\s+(\d{1,2})[./\-](\d{4})\b", original)
    if m:
        month = int(m.group(1))
        year = int(m.group(2))
        if not (1 <= month <= 12):
            raise ParseError(f"החודש {month} לא תקין")
        return year, month

    raise ParseError(
        "לא זוהה חודש/שנה בשאלה. נסה למשל: 'מה יש לי בחודש מרץ 2027' או 'מה יש לי החודש'."
    )


# שאלות "מתי X" / "יש לי X?" / "תראה לי …" — חיפוש לפי כותרת, בלי תאריך.
_TITLE_QUERY_PREFIX = re.compile(
    r"^(?:"
    r"מתי\s+יש\s+לי\s+"
    r"|מתי\s+יש\s+"
    r"|מתי\s+"
    r"|יש\s+לי\s+"
    r"|מה\s+יש\s+לי\s+(?:עם|על)\s+"
    r"|תרא[הי]\s+לי\s+"
    r"|הרא[הי]\s+לי\s+"
    r"|חפש(?:י)?\s+(?:לי\s+)?"
    r")(.+)$"
)

_TITLE_FILLER = re.compile(
    r"^(?:את\s+)?(?:האירועים|אירועים)\s+(?:עם\s+|של\s+)?"
)


def parse_title_query(text: str) -> str:
    """
    מחלץ ביטוי לחיפוש חלקי בכותרת. מחזיר את שם האירוע בלבד,
    לא את משפט השאלה המלא.
    """
    original = (text or "").strip().rstrip("?؟")
    if not original:
        raise ParseError("לא הוזן טקסט")
    match = _TITLE_QUERY_PREFIX.match(original)
    if not match:
        raise ParseError("לא זוהה נושא לחיפוש בכותרת")
    query = re.sub(r"\s+", " ", match.group(1).strip().rstrip("?؟"))
    query = _TITLE_FILLER.sub("", query).strip()
    query = re.sub(r"[\s\-–—]+$", "", query).strip()
    query = re.sub(r"\s+של$", "", query)
    query = re.sub(r"^היום הולדת(?![א-ת])", "יום הולדת", query)
    if not query or query == original:
        raise ParseError("לא זוהה נושא לחיפוש בכותרת")
    return query


# ---------------------------------------------------------------------------
# ולידציה של ערכים שמגיעים מה-LLM.
#
# העיקרון: המודל הוא מתרגם, לא מקור אמת. כל תאריך/שעה שהוא מחזיר עובר
# כאן לפני שהוא נוגע במסד. אם המודל "המציא" ערך - הוא נדחה בשגיאה.
#
# אין מגבלה על כמה רחוק בעתיד אפשר לקבוע אירוע. מה שנבדק הוא שהתאריך
# קיים בלוח השנה, ושתאריך סיום אינו מוקדם מתאריך ההתחלה.
# ---------------------------------------------------------------------------

def validate_iso_date(value: str, field_name: str = "תאריך") -> date:
    """מאמת מחרוזת בפורמט YYYY-MM-DD ומחזיר אובייקט date."""
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ParseError(f"{field_name} לא תקין - נדרש פורמט YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ParseError(f"{field_name} לא תקין - {value} אינו תאריך קיים בלוח השנה")


def validate_iso_time(value: str, field_name: str = "שעה") -> str:
    """מאמת מחרוזת בפורמט HH:MM ומחזיר אותה כפי שהיא."""
    if not isinstance(value, str) or not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", value):
        raise ParseError(f"{field_name} לא תקין - נדרש פורמט HH:MM")
    return value



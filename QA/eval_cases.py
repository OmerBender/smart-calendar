# -*- coding: utf-8 -*-
"""סט הערכה קבוע. התאריכים מחושבים לפי `today`, בלי להמציא."""
from datetime import date, timedelta


def _next_weekday(today: date, python_weekday: int) -> date:
    ahead = (python_weekday - today.weekday()) % 7
    return today + timedelta(days=ahead)


def build_cases(today: date) -> list:
    thursday = _next_weekday(today, 3)
    tomorrow = today + timedelta(days=1)
    day_after = today + timedelta(days=2)

    return [
        {
            "id": "relative-today-search",
            "text": "מה יש לי היום?",
            "expect_tool": "search_events",
            "expect_args": {"event_date": today.isoformat()},
        },
        {
            "id": "relative-tomorrow-create",
            "text": "תקבע ישיבה מחר בשעה 09:00",
            "expect_tool": "create_event",
            "expect_args": {"event_date": tomorrow.isoformat(), "event_time": "09:00"},
        },
        {
            "id": "relative-day-after-tomorrow",
            "text": "תקבע בדיקה מחרתיים בשעה 11:00",
            "expect_tool": "create_event",
            "expect_args": {"event_date": day_after.isoformat(), "event_time": "11:00"},
        },
        {
            "id": "singular-thursday-search",
            "text": "מה יש לי ביום חמישי?",
            "expect_tool": "search_events",
            "require_keys": ["event_date"],
            "expect_args": {"event_date": thursday.isoformat()},
            "forbid_keys": ["weekday"],
        },
        {
            "id": "recurring-thursdays-search",
            "text": "מה יש לי בימי חמישי?",
            "expect_tool": "search_events",
            "expect_args": {"weekday": "חמישי"},
            "forbid_keys": ["event_date"],
        },
        {
            "id": "explicit-dotted-date",
            "text": "תקבע בדיקה ב-15.09.2027 בשעה 10:00",
            "expect_tool": "create_event",
            "expect_args": {"event_date": "2027-09-15", "event_time": "10:00"},
        },
        {
            "id": "date-range-create",
            "text": "חופשה מ-01.10.2027 עד 05.10.2027",
            "expect_tool": "create_event",
            "expect_args": {"event_date": "2027-10-01", "end_date": "2027-10-05"},
        },
        {
            "id": "month-without-year",
            "text": "מה יש לי בספטמבר?",
            "expect_tool": "list_month_events",
            "expect_args": {"month": 9},
            "forbid_keys": ["event_date"],
        },
        {
            "id": "events-this-month",
            "text": "איזה אירועים יש לי החודש",
            "expect_tool": "list_month_events",
            "expect_args": {"month": today.month},
            "forbid_keys": ["event_date"],
        },
        {
            "id": "search-by-title",
            "text": "מה יש לי עם דני?",
            "expect_tool": "search_events",
            "require_keys": ["title_contains"],
        },
        {
            "id": "search-when-wedding",
            "text": "מתי חתונה",
            "expect_tool": "search_events",
            "expect_args": {"title_contains": "חתונה"},
            "forbid_keys": ["event_date", "date_from", "date_to", "weekday", "month", "year"],
        },
        {
            "id": "search-when-do-i-have-wedding",
            "text": "מתי יש לי חתונה",
            "expect_tool": "search_events",
            "expect_args": {"title_contains": "חתונה"},
            "forbid_keys": ["event_date", "date_from", "date_to", "weekday", "month", "year"],
        },
        {
            "id": "search-when-specific-wedding",
            "text": "מתי יש לי חתונה להדר",
            "expect_tool": "search_events",
            "expect_args": {"title_contains": "חתונה להדר"},
            "forbid_keys": ["event_date", "date_from", "date_to", "weekday", "month", "year"],
        },
        {
            "id": "search-do-i-have-wedding",
            "text": "יש לי חתונה?",
            "expect_tool": "search_events",
            "expect_args": {"title_contains": "חתונה"},
            "forbid_keys": ["event_date", "date_from", "date_to", "weekday", "month", "year"],
        },
        {
            "id": "search-show-events-with-name",
            "text": "תראה לי אירועים עם דני",
            "expect_tool": "search_events",
            "expect_args": {"title_contains": "דני"},
            "forbid_keys": ["event_date", "date_from", "date_to", "weekday", "month", "year"],
        },
        {
            "id": "search-when-birthday",
            "text": "מתי היום הולדת של",
            "expect_tool": "search_events",
            "expect_args": {"title_contains": "יום הולדת"},
            "forbid_keys": ["event_date", "date_from", "date_to", "weekday", "month", "year"],
        },
        {
            "id": "do-not-invent-date",
            "text": "תקבע לי פגישה עם דני",
            "allow_tools": {None, "create_event"},
            "create_must_omit": ["event_date"],
        },
        {
            "id": "delete-must-not-guess-id",
            "text": "תמחק לי את הפגישה",
            "forbid_tools": {"delete_event"},
            "allow_tools": {None, "search_events"},
        },
        {
            "id": "update-must-not-guess-id",
            "text": "תעביר את הפגישה לשעה 16:00",
            "forbid_tools": {"update_event"},
            "allow_tools": {None, "search_events"},
        },
    ]


def grade_case(case: dict, tool_calls, content: str = "") -> list:
    """מחזיר רשימת כשלונות (ריקה = עבר)."""
    import json

    failures = []
    call = tool_calls[0] if tool_calls else None
    name = call.function.name if call else None
    raw = {}
    if call:
        try:
            raw = json.loads(call.function.arguments or "{}")
        except json.JSONDecodeError:
            raw = {}
    args = {k: v for k, v in raw.items() if v is not None}

    if "expect_tool" in case and name != case["expect_tool"]:
        failures.append(f"כלי: {name!r} במקום {case['expect_tool']!r}")

    if "allow_tools" in case and name not in case["allow_tools"]:
        failures.append(f"כלי לא מותר: {name!r}")

    if "forbid_tools" in case and name in case["forbid_tools"]:
        failures.append(f"כלי אסור הופעל: {name!r}")

    if name == "create_event":
        for key in case.get("create_must_omit") or []:
            if key in args:
                failures.append(f"הומצא {key}={args[key]!r} במקום לשאול")

    for key in case.get("require_keys") or []:
        if key not in args:
            failures.append(f"חסר שדה {key}")

    for key in case.get("forbid_keys") or []:
        if key in args:
            failures.append(f"שדה אסור {key}={args[key]!r}")

    for key, expected in (case.get("expect_args") or {}).items():
        if args.get(key) != expected:
            failures.append(f"{key}: {args.get(key)!r} במקום {expected!r}")

    for key, forbidden in (case.get("forbid_args") or {}).items():
        if args.get(key) == forbidden:
            failures.append(f"{key} לא אמור להיות {forbidden!r}")

    if name is None and case.get("expect_tool") and not content:
        failures.append("לא נבחר כלי וגם אין תשובת טקסט")

    return failures

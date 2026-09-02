# -*- coding: utf-8 -*-
"""
בדיקות לשכבת הכלים - הגבול שבין מה שה-LLM מבקש לבין מה שנכתב למסד.

כאן נבדק שהמודל *לא* יכול לעקוף ולידציה: שם כלי לא מוכר, שדה לא מוכר,
ערך לא תקין, או תאריך רחוק מדי - כולם נדחים לפני שהם נוגעים במסד.
"""
from datetime import date

import calendar_tools
import pytest
import repository
from calendar_tools import ToolError, UnknownToolError

TODAY = date(2026, 9, 1)   # יום שלישי


# --- חיפוש ------------------------------------------------------------------

def test_search_with_empty_args_returns_all(db):
    repository.create("א", "2026-09-10")
    repository.create("ב", "2026-09-11")
    result = calendar_tools.execute("search_events", {}, today=TODAY)
    assert result["count"] == 2


def test_search_strips_null_values_from_model(db):
    """strict mode מחזיר null בשדות לא רלוונטיים - הם לא אמורים לסנן כלום."""
    repository.create("א", "2026-09-10")
    result = calendar_tools.execute(
        "search_events",
        {"event_date": None, "month": None, "weekday": None, "year": None,
         "event_time": None, "day_of_month": None, "date_from": None,
         "date_to": None, "title_contains": None},
        today=TODAY,
    )
    assert result["count"] == 1


def test_search_by_hebrew_weekday_name(db):
    repository.create("ישיבה", "2026-09-03")   # חמישי
    repository.create("אחר", "2026-09-07")     # שני
    result = calendar_tools.execute("search_events", {"weekday": "חמישי"}, today=TODAY)
    assert result["count"] == 1
    assert result["events"][0]["title"] == "ישיבה"


def test_search_with_invalid_weekday_name_is_rejected(db):
    with pytest.raises(ToolError, match="יום בשבוע לא מוכר"):
        calendar_tools.execute("search_events", {"weekday": "יום כיף"}, today=TODAY)


def test_search_with_malformed_date_is_rejected(db):
    with pytest.raises(ToolError, match="YYYY-MM-DD"):
        calendar_tools.execute("search_events", {"event_date": "15/09/2026"}, today=TODAY)


def test_search_with_out_of_range_month_is_rejected(db):
    with pytest.raises(ToolError, match="בין 1 ל-12"):
        calendar_tools.execute("search_events", {"month": 13}, today=TODAY)


def test_search_with_unknown_field_is_rejected(db):
    with pytest.raises(ToolError, match="שדות לא מוכרים"):
        calendar_tools.execute("search_events", {"sql": "DROP TABLE events"}, today=TODAY)


def test_search_title_contains_is_a_partial_match(db):
    repository.create("חתונה להדר", "2027-03-04")
    repository.create("חתונה", "2027-06-10")
    repository.create("יום הולדת", "2027-01-01")
    result = calendar_tools.execute(
        "search_events", {"title_contains": "חתונה"}, today=TODAY
    )
    assert {e["title"] for e in result["events"]} == {"חתונה", "חתונה להדר"}


def test_search_title_contains_without_dates_ignores_null_filters(db):
    """הארגומנטים שהמודל אמור לשלוח לשאלת 'מתי חתונה'."""
    repository.create("חתונה להדר", "2027-03-04")
    repository.create("חתונה", "2027-06-10")
    result = calendar_tools.execute(
        "search_events",
        {
            "event_date": None, "event_time": None, "weekday": None,
            "day_of_month": None, "month": None, "year": None,
            "any_year": None, "date_from": None, "date_to": None,
            "title_contains": "חתונה",
        },
        today=TODAY,
    )
    assert result["count"] == 2


def test_search_title_plus_unrelated_date_returns_empty(db):
    """מסנן תאריך מיותר (הבאג של 'מתי חתונה') מחביא את האירוע."""
    repository.create("חתונה", "2027-06-10")
    result = calendar_tools.execute(
        "search_events",
        {"title_contains": "חתונה", "event_date": "2026-09-02"},
        today=TODAY,
    )
    assert result["count"] == 0


# --- יצירה ------------------------------------------------------------------

def test_create_with_exact_date(db):
    result = calendar_tools.execute(
        "create_event",
        {"title": "תור לרופא", "event_date": "2026-09-10", "event_time": "17:30"},
        today=TODAY,
    )
    assert result["created"] is True
    assert result["event"]["date"] == "2026-09-10"
    assert result["event"]["time"] == "17:30"
    assert len(repository.list_all()) == 1


def test_create_without_title_asks_instead_of_inventing(db):
    with pytest.raises(ToolError, match="חסרה כותרת"):
        calendar_tools.execute("create_event", {"event_date": "2026-09-10"}, today=TODAY)
    assert repository.list_all() == []


def test_create_without_date_asks_instead_of_inventing(db):
    """'תקבע לי פגישה עם דני' - בלי תאריך אין יצירה, אלא בקשת הבהרה."""
    with pytest.raises(ToolError, match="חסר תאריך"):
        calendar_tools.execute("create_event", {"title": "פגישה עם דני"}, today=TODAY)
    assert repository.list_all() == []


@pytest.mark.parametrize("event_date", ["2027-12-01", "2030-06-15", "2050-01-01"])
def test_create_any_future_date_is_allowed(db, event_date):
    """אין מגבלת מרחק בעתיד - כל תאריך עתידי תקין מתקבל."""
    result = calendar_tools.execute(
        "create_event", {"title": "אירוע רחוק", "event_date": event_date}, today=TODAY
    )
    assert result["created"] is True
    assert result["event"]["date"] == event_date


def test_create_far_future_range_is_allowed(db):
    result = calendar_tools.execute(
        "create_event",
        {"title": "טיול", "event_date": "2040-02-10", "end_date": "2040-02-13"},
        today=TODAY,
    )
    assert result["event"]["date"] == "2040-02-10"
    assert result["event"]["end_date"] == "2040-02-13"


def test_update_to_a_far_future_date_is_allowed(db):
    event = repository.create("פגישה", "2026-09-15")
    result = calendar_tools.execute(
        "update_event", {"event_id": event.id, "event_date": "2041-03-03"}, today=TODAY
    )
    assert result["event"]["date"] == "2041-03-03"


def test_create_with_nonexistent_calendar_date_is_rejected(db):
    with pytest.raises(ToolError, match="אינו תאריך קיים"):
        calendar_tools.execute(
            "create_event", {"title": "פברואר 30", "event_date": "2027-02-30"}, today=TODAY
        )


def test_create_with_malformed_time_is_rejected(db):
    with pytest.raises(ToolError, match="HH:MM"):
        calendar_tools.execute(
            "create_event",
            {"title": "פגישה", "event_date": "2026-09-10", "event_time": "5 בערב"},
            today=TODAY,
        )


def test_create_range_with_end_before_start_is_rejected(db):
    with pytest.raises(ToolError, match="מוקדם מתאריך ההתחלה"):
        calendar_tools.execute(
            "create_event",
            {"title": "חופשה", "event_date": "2026-09-10", "end_date": "2026-09-05"},
            today=TODAY,
        )


# --- פרטים / עדכון / מחיקה --------------------------------------------------

def test_get_event_details(db):
    event = repository.create("פגישה", "2026-09-10")
    result = calendar_tools.execute("get_event_details", {"event_id": event.id}, today=TODAY)
    assert result["event"]["title"] == "פגישה"
    assert result["created_at"]


def test_get_event_details_for_missing_id(db):
    with pytest.raises(ToolError, match="לא נמצא אירוע"):
        calendar_tools.execute("get_event_details", {"event_id": "nope"}, today=TODAY)


def test_update_requires_a_known_event_id(db):
    with pytest.raises(ToolError, match="לא נמצא אירוע"):
        calendar_tools.execute(
            "update_event", {"event_id": "nope", "event_time": "10:00"}, today=TODAY
        )


def test_update_without_event_id_is_rejected(db):
    """הגנה: אין עדכון "לפי מה שמצאת" - חייב מזהה יחיד ומפורש."""
    with pytest.raises(ToolError, match="חסר מזהה אירוע"):
        calendar_tools.execute("update_event", {"event_time": "10:00"}, today=TODAY)


def test_delete_requires_a_known_event_id(db):
    repository.create("פגישה", "2026-09-10")
    with pytest.raises(ToolError, match="לא נמצא אירוע"):
        calendar_tools.execute("delete_event", {"event_id": "nope"}, today=TODAY)
    assert len(repository.list_all()) == 1     # שום דבר לא נמחק


def test_delete_removes_exactly_one_event(db):
    a = repository.create("א", "2026-09-10")
    repository.create("ב", "2026-09-10")
    result = calendar_tools.execute("delete_event", {"event_id": a.id}, today=TODAY)
    assert result["deleted"] is True
    assert len(repository.list_all()) == 1


# --- הדיספאצ'ר --------------------------------------------------------------

def test_unknown_tool_name_is_rejected(db):
    with pytest.raises(UnknownToolError, match="כלי לא מוכר"):
        calendar_tools.execute("drop_database", {}, today=TODAY)


def test_non_dict_arguments_are_rejected(db):
    with pytest.raises(ToolError, match="אובייקט JSON"):
        calendar_tools.execute("search_events", ["not", "a", "dict"], today=TODAY)


def test_every_registered_tool_has_a_schema():
    schema_names = {s["function"]["name"] for s in calendar_tools.TOOL_SCHEMAS}
    assert schema_names == set(calendar_tools.TOOL_REGISTRY)


def test_all_schemas_are_strict_and_closed():
    """כל סכימה חייבת strict:true ו-additionalProperties:false."""
    for schema in calendar_tools.TOOL_SCHEMAS:
        fn = schema["function"]
        assert fn["strict"] is True, fn["name"]
        assert fn["parameters"]["additionalProperties"] is False, fn["name"]
        # ב-strict mode של OpenAI כל מפתח חייב להופיע ב-required
        assert set(fn["parameters"]["required"]) == set(fn["parameters"]["properties"])


# ---------------------------------------------------------------------------
# סמנטיקה: חודש בלי שנה = השנה הרלוונטית, לא כל השנים
# ---------------------------------------------------------------------------

@pytest.fixture
def events_across_years(db):
    repository.create("ספטמבר ישן", "2024-09-10")
    repository.create("ספטמבר נוכחי", "2026-09-10")
    repository.create("ספטמבר עתידי", "2029-09-10")


def test_month_without_year_uses_the_relevant_year_only(events_across_years):
    """'מה יש לי בספטמבר?' בספטמבר 2026 - לא כל הספטמברים ההיסטוריים."""
    result = calendar_tools.execute("search_events", {"month": 9}, today=TODAY)
    assert result["count"] == 1
    assert result["events"][0]["date"] == "2026-09-10"


def test_list_month_events_returns_every_event_in_that_month(db):
    repository.create("חתונה להדר", "2026-09-17")
    repository.create("ישיבה", "2026-09-02")
    repository.create("חתונה", "2027-03-04")
    result = calendar_tools.execute(
        "list_month_events", {"month": 9, "year": None}, today=TODAY
    )
    assert result["year"] == 2026
    assert result["month"] == 9
    assert {e["title"] for e in result["events"]} == {"חתונה להדר", "ישיבה"}


def test_list_month_events_requires_month(db):
    with pytest.raises(ToolError, match="חסר מספר חודש"):
        calendar_tools.execute("list_month_events", {"year": 2026}, today=TODAY)


def test_month_already_passed_this_year_rolls_to_next_year(db):
    """במרץ ב-1 בספטמבר 2026 הכוונה למרץ 2027, בעקבות אותה מוסכמה של date_parser."""
    repository.create("מרץ הקרוב", "2027-03-05")
    repository.create("מרץ שעבר", "2026-03-05")
    result = calendar_tools.execute("search_events", {"month": 3}, today=TODAY)
    assert result["count"] == 1
    assert result["events"][0]["date"] == "2027-03-05"


def test_explicit_year_overrides_the_default(events_across_years):
    result = calendar_tools.execute(
        "search_events", {"month": 9, "year": 2024}, today=TODAY
    )
    assert result["count"] == 1
    assert result["events"][0]["date"] == "2024-09-10"


def test_any_year_searches_every_stored_year(events_across_years):
    """רק בקשה מפורשת סורקת את כל השנים."""
    result = calendar_tools.execute(
        "search_events", {"month": 9, "any_year": True}, today=TODAY
    )
    assert result["count"] == 3


def test_any_year_false_behaves_like_the_default(events_across_years):
    result = calendar_tools.execute(
        "search_events", {"month": 9, "any_year": False}, today=TODAY
    )
    assert result["count"] == 1


def test_any_year_must_be_a_boolean(db):
    with pytest.raises(ToolError, match="true או false"):
        calendar_tools.execute("search_events", {"any_year": "yes"}, today=TODAY)


def test_year_alone_is_not_affected_by_the_month_default(events_across_years):
    result = calendar_tools.execute("search_events", {"year": 2024}, today=TODAY)
    assert result["count"] == 1


def test_relevant_year_helper():
    from datetime import date as _date
    today = _date(2026, 9, 1)
    assert calendar_tools.relevant_year_for_month(9, today) == 2026   # החודש הנוכחי
    assert calendar_tools.relevant_year_for_month(12, today) == 2026  # מאוחר יותר השנה
    assert calendar_tools.relevant_year_for_month(3, today) == 2027   # כבר עבר


# ---------------------------------------------------------------------------
# סמנטיקה: יום בודד מול יום חוזר
# ---------------------------------------------------------------------------

def test_singular_weekday_is_expressed_as_an_exact_date(db):
    """'ביום חמישי' -> event_date מדויק. הכלי אמור לסנן ליום אחד בלבד."""
    repository.create("חמישי הקרוב", "2026-09-03")
    repository.create("חמישי שאחריו", "2026-09-10")
    result = calendar_tools.execute(
        "search_events", {"event_date": "2026-09-03"}, today=TODAY
    )
    assert result["count"] == 1


def test_recurring_weekday_matches_every_matching_day(db):
    """'בימי חמישי' -> weekday, שמחזיר את כל ימי חמישי."""
    repository.create("חמישי הקרוב", "2026-09-03")
    repository.create("חמישי שאחריו", "2026-09-10")
    repository.create("שני", "2026-09-07")
    result = calendar_tools.execute("search_events", {"weekday": "חמישי"}, today=TODAY)
    assert result["count"] == 2


def test_month_plus_recurring_weekday(db):
    """'בספטמבר בימי שני' - שילוב חודש (עם שנה מושלמת) ויום חוזר."""
    repository.create("שני א", "2026-09-07")
    repository.create("שני ב", "2026-09-14")
    repository.create("שני באוקטובר", "2026-10-05")
    repository.create("שני בספטמבר אחר", "2025-09-01")
    result = calendar_tools.execute(
        "search_events", {"month": 9, "weekday": "שני"}, today=TODAY
    )
    assert result["count"] == 2
    assert {e["date"] for e in result["events"]} == {"2026-09-07", "2026-09-14"}

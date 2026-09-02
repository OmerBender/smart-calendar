# -*- coding: utf-8 -*-
"""בדיקות QA לפרשן השפה הטבעית (date_parser.py)."""
from datetime import date

import pytest
from date_parser import (
    ParseError,
    is_pure_date_search,
    parse_date_query,
    parse_event_text,
    parse_month_query,
    parse_title_query,
)

TODAY = date(2026, 8, 31)  # יום שני


@pytest.mark.parametrize(
    "text, expected_title, expected_date, expected_time",
    [
        # התאריכים היחסיים
        ("פגישה עם רופא מחר בשעה 15:00", "פגישה עם רופא", date(2026, 9, 1), "15:00"),
        ("חופש מחרתיים", "חופש", date(2026, 9, 2), None),
        ("ארוחת ערב היום", "ארוחת ערב", date(2026, 8, 31), None),

        # ימים בשבוע
        ("ישיבת צוות ביום שלישי בשעה 10", "ישיבת צוות", date(2026, 9, 1), "10:00"),
        ("יום הולדת ביום שני הבא", "יום הולדת", date(2026, 9, 7), None),

        # תאריכים מפורשים - כל המפרידים האפשריים
        ("יום הולדת של דנה ב-15/9", "יום הולדת של דנה", date(2026, 9, 15), None),
        ("פגישה ב-15.9.2026", "פגישה", date(2026, 9, 15), None),
        ("בתאריך 04-03-2027 חתונה", "חתונה", date(2027, 3, 4), None),  # הבאג שדווח
        ("חתונה בתאריך 4-3-2027", "חתונה", date(2027, 3, 4), None),

        # שם חודש בעברית
        ("כנס ב-15 בספטמבר", "כנס", date(2026, 9, 15), None),
        ("כנס ב-15 בספטמבר 2027", "כנס", date(2027, 9, 15), None),

        # שעות מיוחדות
        ("מסיבה מחר בחצות", "מסיבה", date(2026, 9, 1), "00:00"),
        ("פגישה מחר בצהריים", "פגישה", date(2026, 9, 1), "12:00"),

        # פנייה בציווי + "ליום" (במקום "ביום") + שם אחרי "עם"
        ("תקבע לי פגישה ליום שלישי בשעה 10 עם דנה", "פגישה עם דנה", date(2026, 9, 1), "10:00"),
        ("קבע פגישה עם רופא ליום חמישי", "פגישה עם רופא", date(2026, 9, 3), None),
        ("תוסיף ארוחת צהריים מחר", "ארוחת צהריים", date(2026, 9, 1), None),
    ],
)
def test_parse_valid_events(text, expected_title, expected_date, expected_time):
    result = parse_event_text(text, today=TODAY)
    assert result.title == expected_title
    assert result.event_date == expected_date
    expected_time_str = result.event_time.strftime("%H:%M") if result.event_time else None
    assert expected_time_str == expected_time


def test_explicit_date_without_year_rolls_to_next_year_if_passed():
    result = parse_event_text("פגישה ב-1/1", today=TODAY)
    assert result.event_date == date(2027, 1, 1)


def test_explicit_date_without_year_keeps_current_year_if_future():
    result = parse_event_text("פגישה ב-31/12", today=TODAY)
    assert result.event_date == date(2026, 12, 31)


@pytest.mark.parametrize(
    "text",
    [
        "פגישה חשובה בלי שום תאריך",
        "משהו כללי",
        "",
        "   ",
    ],
)
def test_missing_date_raises_parse_error(text):
    with pytest.raises(ParseError):
        parse_event_text(text, today=TODAY)


@pytest.mark.parametrize(
    "text",
    [
        "פגישה ב-31/2",  # פברואר אין לו 31
        "פגישה ב-32/1",  # אין יום 32
        "פגישה ב-15/13",  # אין חודש 13
    ],
)
def test_invalid_calendar_date_raises_parse_error(text):
    with pytest.raises(ParseError):
        parse_event_text(text, today=TODAY)


def test_title_has_no_leftover_connector_words():
    result = parse_event_text("בתאריך 04-03-2027 חתונה", today=TODAY)
    assert result.title == "חתונה"
    assert "בתאריך" not in result.title


def test_title_defaults_when_only_date_given():
    result = parse_event_text("מחר", today=TODAY)
    assert result.title == "אירוע"


def test_bare_time_word_inside_a_title_is_not_treated_as_a_time():
    result = parse_event_text("תוסיף ארוחת צהריים מחר", today=TODAY)
    assert result.title == "ארוחת צהריים"
    assert result.event_time is None


@pytest.mark.parametrize(
    "text, expected_date",
    [
        ("מה יש לי בתאריך 15/9", date(2026, 9, 15)),
        ("מה יש לי מחר", date(2026, 9, 1)),
        ("מה יש לי ביום שלישי", date(2026, 9, 1)),
        ("מה יש לי היום", date(2026, 8, 31)),
    ],
)
def test_parse_date_query_valid(text, expected_date):
    assert parse_date_query(text, today=TODAY) == expected_date


def test_parse_date_query_without_date_raises_parse_error():
    with pytest.raises(ParseError):
        parse_date_query("מה יש לי", today=TODAY)


@pytest.mark.parametrize("text", [
    "מה יש לי מחר",
    "מה יש לי היום",
    "מתי היום",
    "מתי היום?",
    "מה יש לי ביום שלישי",
])
def test_pure_date_search_accepts_date_only_questions(text):
    assert is_pure_date_search(text, today=TODAY) is True


@pytest.mark.parametrize("text", [
    "מתי חתונה",
    "מתי היום הולדת של",
    "מתי יום הולדת של דני",
    "מתי היום הולדת של -",
])
def test_pure_date_search_rejects_title_questions_even_if_they_contain_היום(text):
    assert is_pure_date_search(text, today=TODAY) is False


# תרחיש חדש: הכנסת אירוע מתאריך עד תאריך (טווח ימים)

@pytest.mark.parametrize(
    "text, expected_title, expected_start, expected_end",
    [
        ("חופשה מ-1/9 עד 5/9", "חופשה", date(2026, 9, 1), date(2026, 9, 5)),
        ("חופשה מתאריך 1/9 עד תאריך 5/9", "חופשה", date(2026, 9, 1), date(2026, 9, 5)),
        ("טיול מ-1 בספטמבר עד 10 בספטמבר", "טיול", date(2026, 9, 1), date(2026, 9, 10)),
        ("כנס מ-31/12 עד 2/1", "כנס", date(2026, 12, 31), date(2027, 1, 2)),
        # יום ראשון הקרוב נופל בשבוע הבא, יום חמישי הקרוב נופל השבוע הזה -
        # הסיום נפתר ביחס להתחלה כדי שהטווח ייפול בתוך אותו שבוע
        ("חופשה מיום ראשון עד יום חמישי", "חופשה", date(2026, 9, 6), date(2026, 9, 10)),
    ],
)
def test_parse_date_range_valid(text, expected_title, expected_start, expected_end):
    result = parse_event_text(text, today=TODAY)
    assert result.title == expected_title
    assert result.event_date == expected_start
    assert result.end_date == expected_end


def test_yearless_range_rolls_forward_when_start_is_already_past():
    """
    בלי שנה — קדימה מהיום, לא אחורה.
    ב-2 בספטמבר 2026, 'מ-1/9' כבר עבר, לכן הטווח הוא ספטמבר 2027.
    הסיום נפתר ביחס להתחלה, לא ל-today, ולכן נשאר באותה שנה.
    """
    result = parse_event_text("חופשה מ-1/9 עד 5/9", today=date(2026, 9, 2))
    assert result.event_date == date(2027, 9, 1)
    assert result.end_date == date(2027, 9, 5)


def test_yearless_range_stays_this_year_when_start_is_today():
    result = parse_event_text("חופשה מ-1/9 עד 5/9", today=date(2026, 9, 1))
    assert result.event_date == date(2026, 9, 1)
    assert result.end_date == date(2026, 9, 5)


def test_explicit_year_range_does_not_roll_even_if_start_is_past():
    result = parse_event_text("חופשה מ-1/9/2026 עד 5/9/2026", today=date(2026, 9, 2))
    assert result.event_date == date(2026, 9, 1)
    assert result.end_date == date(2026, 9, 5)


def test_yearless_query_date_after_today_does_not_roll():
    """'3/9' ב-2 בספטמבר 2026 נשאר 2026-09-03 — ולכן לא חופף לטווח שגלגל ל-2027."""
    assert parse_date_query("מה יש לי בתאריך 3/9", today=date(2026, 9, 2)) == date(2026, 9, 3)


def test_date_range_end_before_start_raises_parse_error():
    """כששתי השנים מפורשות, סיום לפני התחלה הוא שגיאה חד-משמעית."""
    with pytest.raises(ParseError, match="מוקדם מתאריך ההתחלה"):
        parse_event_text("טעות מ-5/9/2026 עד 1/9/2026", today=TODAY)


def test_range_end_without_a_year_resolves_forward():
    """
    כשתאריך הסיום נכתב בלי שנה הוא נפתר לתאריך הקרוב ביותר שאינו לפני
    ההתחלה - גם אם התוצאה ארוכה. אין דרך להבדיל בין "5/9 עד 1/9" (היפוך
    בטעות) לבין "31/12 עד 2/1" (מעבר שנה לגיטימי) אלא לפי אורך התוצאה,
    וסף אורך שרירותי הוא בדיוק מה שהוסר. ההתנהגות מתועדת כאן במפורש.
    """
    reversed_range = parse_event_text("מ-5/9 עד 1/9", today=TODAY)
    assert reversed_range.event_date == date(2026, 9, 5)
    assert reversed_range.end_date == date(2027, 9, 1)

    year_crossing = parse_event_text("חופשה מ-31/12 עד 2/1", today=TODAY)
    assert year_crossing.event_date == date(2026, 12, 31)
    assert year_crossing.end_date == date(2027, 1, 2)


def test_single_date_event_has_no_end_date():
    result = parse_event_text("פגישה מחר", today=TODAY)
    assert result.end_date is None


def test_date_range_with_full_written_year_on_both_sides():
    result = parse_event_text("חופשה מתאריך 01-09-2026 עד 15-09-2026", today=TODAY)
    assert result.title == "חופשה"
    assert result.event_date == date(2026, 9, 1)
    assert result.end_date == date(2026, 9, 15)


# תרחיש חדש: חיפוש לפי חודש/שנה

@pytest.mark.parametrize(
    "text, expected_year, expected_month",
    [
        ("מה יש לי בחודש מרץ 2027", 2027, 3),
        ("מה יש לי במרץ 2027", 2027, 3),
        ("מה יש לי בחודש ספטמבר", 2026, 9),  # עוד לא הגיע השנה -> נשארת השנה הזו
        ("מה יש לי בחודש ינואר", 2027, 1),  # כבר עבר -> גולש לשנה הבאה
        ("מה יש לי החודש", 2026, 8),
        ("מה יש לי החודש הבא", 2026, 9),
        ("מה יש לי בחודש 3/2027", 2027, 3),
    ],
)
def test_parse_month_query_valid(text, expected_year, expected_month):
    assert parse_month_query(text, today=TODAY) == (expected_year, expected_month)


def test_parse_month_query_without_month_raises_parse_error():
    with pytest.raises(ParseError):
        parse_month_query("שטויות בלי חודש", today=TODAY)


# תאריך בפורמט ISO בתוך טקסט חופשי.
# באג שנתפס בבדיקה: "מה יש לי בתאריך 2026-09-03" התפרש כ-9 במרץ 2027,
# כי התבנית של יום-חודש תפסה את "09-03" שאחרי המקף.

def test_iso_date_inside_free_text_is_parsed_correctly():
    assert parse_date_query("מה יש לי בתאריך 2026-09-03", today=TODAY) == date(2026, 9, 3)


def test_iso_date_in_event_text():
    result = parse_event_text("ישיבת צוות ב-2026-09-03 בשעה 10:00", today=TODAY)
    assert result.event_date == date(2026, 9, 3)
    assert result.title == "ישיבת צוות"


def test_iso_date_does_not_roll_to_next_year():
    """שנה מפורשת בפורמט ISO נשמרת גם אם התאריך כבר עבר."""
    assert parse_date_query("מה היה לי ב-2026-01-05", today=TODAY) == date(2026, 1, 5)


def test_invalid_iso_date_raises():
    with pytest.raises(ParseError):
        parse_date_query("מה יש לי ב-2026-02-30", today=TODAY)


def test_slash_format_still_works_after_iso_support():
    assert parse_date_query("מה יש לי ב-15/9", today=TODAY) == date(2026, 9, 15)


# ---------------------------------------------------------------------------
# פורמט DD.MM.YYYY וטווחים עם מקף
#
# הפער שנתפס: "10.02.2027 - 13.02.2027" לא זוהה כטווח כלל, כי המפריד
# היחיד שנתמך היה המילה "עד", ותאריך הסיום פשוט אבד.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("בוקרשט ב-10.02.2027", date(2027, 2, 10)),
    ("בוקרשט ב-13.02.2027", date(2027, 2, 13)),
    ("אירוע ב-01.12.2027", date(2027, 12, 1)),      # DD.MM ולא MM.DD
    ("אירוע ב-1.2.2027", date(2027, 2, 1)),          # ספרה בודדת
])
def test_dd_mm_yyyy_parsing(text, expected):
    assert parse_event_text(text, today=TODAY).event_date == expected


@pytest.mark.parametrize("separator", ["-", "–", "—", "עד"])
def test_date_range_separators(separator):
    """מקף מוקף ברווחים, מקפים טיפוגרפיים, והמילה 'עד' - כולם מפרידי טווח."""
    result = parse_event_text(f"בוקרשט 10.02.2027 {separator} 13.02.2027", today=TODAY)
    assert result.event_date == date(2027, 2, 10)
    assert result.end_date == date(2027, 2, 13)
    assert result.title == "בוקרשט"


def test_hyphen_inside_a_date_is_not_a_range_separator():
    """'04-03-2027' הוא תאריך אחד, לא טווח - המקף בלי רווחים."""
    result = parse_event_text("בתאריך 04-03-2027 חתונה", today=TODAY)
    assert result.event_date == date(2027, 3, 4)
    assert result.end_date is None


def test_hyphen_prefix_is_not_a_range_separator():
    """'ב-15/9' - המקף הוא חלק מהתחילית."""
    result = parse_event_text("יום הולדת ב-15/9", today=TODAY)
    assert result.event_date == date(2026, 9, 15)
    assert result.end_date is None


def test_hyphen_in_a_title_without_dates_is_harmless():
    """טווח נקבע רק אם *שני* הצדדים מניבים תאריך."""
    result = parse_event_text("פגישה - חשוב מאוד מחר", today=TODAY)
    assert result.event_date == date(2026, 9, 1)
    assert result.end_date is None


# ---------------------------------------------------------------------------
# אין מגבלת מרחק בעתיד
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, expected", [
    ("חתונה ב-15.06.2035", date(2035, 6, 15)),
    ("אירוע ב-01.01.2050", date(2050, 1, 1)),
    ("כנס ב-20 בספטמבר 2099", date(2099, 9, 20)),
])
def test_far_future_dates_are_parsed(text, expected):
    assert parse_event_text(text, today=TODAY).event_date == expected


def test_calendar_validation_still_applies_to_far_future():
    """הסרת מגבלת המרחק לא מבטלת בדיקת תקינות התאריך."""
    with pytest.raises(ParseError):
        parse_event_text("אירוע ב-30.02.2040", today=TODAY)


def test_validate_iso_date_has_no_distance_limit():
    from date_parser import validate_iso_date
    assert validate_iso_date("2099-12-31") == date(2099, 12, 31)


def test_the_one_year_validator_no_longer_exists():
    """הפונקציה והקבוע של מגבלת השנה הוסרו לגמרי."""
    import date_parser
    assert not hasattr(date_parser, "validate_creation_date")
    assert not hasattr(date_parser, "MAX_FUTURE_DAYS")


# ---------------------------------------------------------------------------
# טווחים ארוכים - אין תקרת אורך
#
# רגרסיה: קודם היה סף MAX_RANGE_DAYS=120 שדחה טווחים לגיטימיים ארוכים,
# והתוצאה הייתה שמסלול הטקסט ומסלול הטופס ענו תשובות שונות על אותו טווח.
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("text, start, end, days", [
    ("שליחות 01.01.2030 - 01.07.2030", date(2030, 1, 1), date(2030, 7, 1), 181),
    ("שליחות 01.01.2030 - 01.01.2035", date(2030, 1, 1), date(2035, 1, 1), 1826),
    ("חופשה מ-01.01.2030 עד 01.07.2030", date(2030, 1, 1), date(2030, 7, 1), 181),
    ("פרויקט 01.03.2027 - 01.09.2027", date(2027, 3, 1), date(2027, 9, 1), 184),
])
def test_long_ranges_are_accepted(text, start, end, days):
    result = parse_event_text(text, today=TODAY)
    assert result.event_date == start
    assert result.end_date == end
    assert (result.end_date - result.event_date).days == days


def test_a_decade_long_range_is_accepted():
    """אין שום תקרה - גם טווח של עשור נשמר כפי שנכתב."""
    result = parse_event_text("עידן 01.01.2030 - 01.01.2040", today=TODAY)
    assert result.event_date == date(2030, 1, 1)
    assert result.end_date == date(2040, 1, 1)


def test_the_range_length_limit_no_longer_exists():
    import date_parser
    assert not hasattr(date_parser, "MAX_RANGE_DAYS")


def test_equal_start_and_end_is_a_valid_range():
    result = parse_event_text("יום עיון 01.01.2030 - 01.01.2030", today=TODAY)
    assert result.event_date == result.end_date == date(2030, 1, 1)


@pytest.mark.parametrize("text, expected", [
    ("מתי חתונה", "חתונה"),
    ("מתי יש לי חתונה", "חתונה"),
    ("מתי יש לי חתונה להדר", "חתונה להדר"),
    ("מתי חתונה?", "חתונה"),
    ("יש לי חתונה?", "חתונה"),
    ("מה יש לי עם דני", "דני"),
    ("תראה לי אירועים עם דני", "דני"),
    ("תראי לי אירועים עם דני", "דני"),
    ("מתי יום הולדת", "יום הולדת"),
    ("מתי יום הולדת של", "יום הולדת"),
    ("מתי היום הולדת של", "יום הולדת"),
    ("מתי היום הולדת של -", "יום הולדת"),
])
def test_parse_title_query_extracts_the_event_name(text, expected):
    assert parse_title_query(text) == expected


def test_parse_title_query_never_returns_the_full_sentence():
    text = "מתי יש לי חתונה"
    assert parse_title_query(text) != text


def test_parse_title_query_rejects_empty_and_dateless_noise():
    with pytest.raises(ParseError):
        parse_title_query("מתי")
    with pytest.raises(ParseError):
        parse_title_query("שטויות בלי שום דבר")

# -*- coding: utf-8 -*-
"""בדיקות לשכבת ה-SQL (repository.py) - עם דגש על שילובי מסננים בחיפוש."""
import pytest
import repository


@pytest.fixture
def sample_events(db):
    """
    מערך נתונים קבוע לכל בדיקות החיפוש:
    ספטמבר 2026 - שני ה-7 וה-14, חמישי ה-3, ה-10 וה-17.
    """
    repository.create("ישיבת צוות", "2026-09-03", event_time="10:00")   # חמישי
    repository.create("רופא שיניים", "2026-09-03", event_time="17:00")  # חמישי
    repository.create("שיעור ספורט", "2026-09-07", event_time="17:00")  # שני
    repository.create("סטטוס שבועי", "2026-09-14", event_time="09:00")  # שני
    repository.create("כנס", "2026-09-10")                              # חמישי, בלי שעה
    repository.create("חופשה", "2026-09-20", end_date="2026-09-25")     # טווח
    repository.create("יום הולדת", "2026-10-05", event_time="17:00")    # אוקטובר
    return None


# --- מסננים בודדים ---------------------------------------------------------

def test_search_with_no_filters_returns_everything(sample_events):
    assert len(repository.search()) == 7


def test_search_by_exact_date(sample_events):
    results = repository.search(event_date="2026-09-03")
    assert {e.title for e in results} == {"ישיבת צוות", "רופא שיניים"}


def test_search_by_month(sample_events):
    results = repository.search(month=9, year=2026)
    assert len(results) == 6
    assert all(e.event_date.startswith("2026-09") for e in results)


def test_list_for_month_includes_a_mid_month_event(db):
    repository.create("חתונה להדר", "2026-09-17")
    repository.create("ישיבה", "2026-09-02")
    repository.create("חתונה", "2027-03-04")
    titles = {e.title for e in repository.list_for_month(2026, 9)}
    assert titles == {"חתונה להדר", "ישיבה"}


def test_search_by_weekday_thursday(sample_events):
    """חמישי = 4 במוסכמת strftime('%w') של SQLite."""
    results = repository.search(weekday=4)
    assert {e.event_date for e in results} == {"2026-09-03", "2026-09-10"}


def test_search_by_time(sample_events):
    results = repository.search(event_time="17:00")
    assert {e.title for e in results} == {"רופא שיניים", "שיעור ספורט", "יום הולדת"}


def test_search_by_day_of_month(sample_events):
    results = repository.search(day_of_month=3)
    assert len(results) == 2


def test_search_by_title_contains(sample_events):
    results = repository.search(title_contains="רופא")
    assert len(results) == 1 and results[0].title == "רופא שיניים"


def test_search_by_title_partial_match_finds_longer_titles(db):
    """לפי chat-search-behavior: חתונה / רופא הם התאמה חלקית."""
    repository.create("חתונה להדר", "2027-03-04")
    repository.create("חתונה", "2027-06-10")
    repository.create("חתונה של דני", "2027-08-01")
    repository.create("יום הולדת", "2027-01-01")
    repository.create("רופא שיניים", "2027-02-01")
    repository.create("תור לרופא", "2027-02-02")
    titles = {e.title for e in repository.search(title_contains="חתונה")}
    assert titles == {"חתונה", "חתונה להדר", "חתונה של דני"}
    doctor = {e.title for e in repository.search(title_contains="רופא")}
    assert doctor == {"רופא שיניים", "תור לרופא"}
    specific = {e.title for e in repository.search(title_contains="חתונה להדר")}
    assert specific == {"חתונה להדר"}


# --- שילובי מסננים ---------------------------------------------------------

def test_search_month_and_weekday(sample_events):
    """'מה יש לי בספטמבר בימי שני?'"""
    results = repository.search(year=2026, month=9, weekday=1)
    assert {e.event_date for e in results} == {"2026-09-07", "2026-09-14"}


def test_search_weekday_and_time(sample_events):
    """'מה יש לי ביום חמישי בשעה 17:00?'"""
    results = repository.search(weekday=4, event_time="17:00")
    assert len(results) == 1 and results[0].title == "רופא שיניים"


def test_search_date_and_time(sample_events):
    results = repository.search(event_date="2026-09-03", event_time="10:00")
    assert len(results) == 1 and results[0].title == "ישיבת צוות"


def test_search_month_day_and_time(sample_events):
    """'מה יש לי ב-14 לחודש בשעה 9?'"""
    results = repository.search(month=9, day_of_month=14, event_time="09:00")
    assert len(results) == 1 and results[0].title == "סטטוס שבועי"


def test_search_combination_with_no_matches_returns_empty(sample_events):
    assert repository.search(weekday=1, event_time="10:00") == []


def test_search_by_date_range(sample_events):
    results = repository.search(date_from="2026-09-07", date_to="2026-09-10")
    assert {e.title for e in results} == {"שיעור ספורט", "כנס"}


# --- אירועי טווח -----------------------------------------------------------

def test_search_matches_date_inside_a_range_event(sample_events):
    """תאריך באמצע חופשה נחשב התאמה, גם אם אינו תאריך ההתחלה."""
    results = repository.search(event_date="2026-09-22")
    assert len(results) == 1 and results[0].title == "חופשה"


def test_search_does_not_match_date_outside_range(sample_events):
    assert repository.search(event_date="2026-09-26") == []


def test_month_search_includes_overlapping_range_event(db):
    repository.create("חופשה ארוכה", "2026-08-28", end_date="2026-09-04")
    results = repository.search(year=2026, month=9)
    assert len(results) == 1


# --- כתיבה ------------------------------------------------------------------

def test_create_sets_timestamps_and_defaults(db):
    event = repository.create("בדיקה", "2026-09-15")
    assert event.created_at and event.updated_at
    assert event.event_time is None and event.end_date is None
    assert event.description is None


def test_update_changes_only_given_fields(db):
    event = repository.create("פגישה", "2026-09-15", event_time="10:00")
    updated = repository.update(event.id, event_time="16:00")
    assert updated.event_time == "16:00"
    assert updated.title == "פגישה"          # לא נגענו
    assert updated.event_date == "2026-09-15"


def test_update_ignores_unknown_column_names(db):
    """הגנה מהזרקת שם עמודה שרירותי דרך ארגומנטים של כלי."""
    event = repository.create("פגישה", "2026-09-15")
    updated = repository.update(event.id, id="hacked", created_at="1970-01-01")
    assert updated.id == event.id
    assert updated.created_at == event.created_at


def test_update_missing_event_returns_none(db):
    assert repository.update("no-such-id", title="חדש") is None


def test_delete_returns_false_when_nothing_deleted(db):
    assert repository.delete("no-such-id") is False


def test_delete_removes_only_the_requested_event(db):
    a = repository.create("א", "2026-09-15")
    repository.create("ב", "2026-09-15")
    assert repository.delete(a.id) is True
    assert len(repository.search(event_date="2026-09-15")) == 1

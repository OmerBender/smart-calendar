# -*- coding: utf-8 -*-
"""בדיקות QA לשרת ה-API (backend/app.py)."""
import pytest
import app as app_module
import database


@pytest.fixture
def client(tmp_path, monkeypatch):
    """
    כל בדיקה מקבלת מסד SQLite נקי משלה בתיקייה זמנית.

    בנוסף מוסר OPENAI_API_KEY מהסביבה - הבדיקות בקובץ הזה בודקות את
    מסלול הגיבוי הדטרמיניסטי של /api/chat, ואסור להן לצאת לרשת.
    בדיקות מסלול ה-LLM נמצאות ב-test_llm.py, שם הלקוח ממוקק.
    """
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test_calendar.db")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("CALENDAR_PASSWORD", raising=False)
    database.init_db()
    app_module.app.config.update(TESTING=True)
    with app_module.app.test_client() as c:
        yield c


def test_get_events_empty_list(client):
    res = client.get("/api/events")
    assert res.status_code == 200
    assert res.get_json() == []


def test_parse_preview_does_not_persist(client):
    res = client.post("/api/parse", json={"text": "פגישה מחר בשעה 9:00"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["title"] == "פגישה"
    assert body["time"] == "09:00"

    assert client.get("/api/events").get_json() == []


def test_parse_preview_no_date_returns_422(client):
    res = client.post("/api/parse", json={"text": "משהו בלי תאריך"})
    assert res.status_code == 422
    assert "error" in res.get_json()


def test_create_event_persists_and_returns_it(client):
    res = client.post("/api/events", json={"text": "חתונה בתאריך 04-03-2027"})
    assert res.status_code == 201
    created = res.get_json()
    assert created["title"] == "חתונה"
    assert created["date"] == "2027-03-04"
    assert "id" in created

    listed = client.get("/api/events").get_json()
    assert len(listed) == 1
    assert listed[0]["id"] == created["id"]


def test_create_event_without_date_fails_and_does_not_persist(client):
    res = client.post("/api/events", json={"text": "אין כאן תאריך"})
    assert res.status_code == 422
    assert client.get("/api/events").get_json() == []


def test_delete_event(client):
    created = client.post("/api/events", json={"text": "יום הולדת מחר"}).get_json()
    res = client.delete(f"/api/events/{created['id']}")
    assert res.status_code == 204
    assert client.get("/api/events").get_json() == []


def test_delete_missing_event_returns_404(client):
    res = client.delete("/api/events/does-not-exist")
    assert res.status_code == 404


def test_query_events_by_date_returns_matches(client):
    created = client.post("/api/events", json={"text": "חתונה בתאריך 04-03-2027"}).get_json()

    res = client.post("/api/query", json={"text": "מה יש לי בתאריך 4-3-2027"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["date"] == "2027-03-04"
    assert len(body["events"]) == 1
    assert body["events"][0]["id"] == created["id"]


def test_query_events_by_date_no_matches_returns_empty_list(client):
    client.post("/api/events", json={"text": "חתונה בתאריך 04-03-2027"})

    res = client.post("/api/query", json={"text": "מה יש לי מחר"})
    assert res.status_code == 200
    assert res.get_json()["events"] == []


def test_query_without_date_returns_422(client):
    res = client.post("/api/query", json={"text": "מה יש לי"})
    assert res.status_code == 422
    assert "error" in res.get_json()


def test_create_range_event_persists_start_and_end(client):
    """טווח עם שנה מפורשת — לא תלוי ב-date.today()."""
    res = client.post("/api/events", json={"text": "חופשה מ-1/9/2026 עד 5/9/2026"})
    assert res.status_code == 201
    created = res.get_json()
    assert created["title"] == "חופשה"
    assert created["date"] == "2026-09-01"
    assert created["end_date"] == "2026-09-05"


def test_create_range_event_with_end_before_start_returns_422(client):
    res = client.post("/api/events", json={"text": "טעות מ-5/9/2026 עד 1/9/2026"})
    assert res.status_code == 422
    assert client.get("/api/events").get_json() == []


def test_query_matches_a_date_inside_a_range_event(client):
    created = client.post(
        "/api/events", json={"text": "חופשה מ-1/9/2026 עד 5/9/2026"}
    ).get_json()

    res = client.post("/api/query", json={"text": "מה יש לי בתאריך 3/9/2026"})
    assert res.status_code == 200
    body = res.get_json()
    assert len(body["events"]) == 1
    assert body["events"][0]["id"] == created["id"]


def test_query_does_not_match_a_date_outside_a_range_event(client):
    client.post("/api/events", json={"text": "חופשה מ-1/9/2026 עד 5/9/2026"})

    res = client.post("/api/query", json={"text": "מה יש לי בתאריך 6/9/2026"})
    assert res.status_code == 200
    assert res.get_json()["events"] == []


def test_single_day_event_has_null_end_date(client):
    created = client.post("/api/events", json={"text": "פגישה מחר"}).get_json()
    assert created["end_date"] is None


def test_query_by_month_returns_matching_events(client):
    created = client.post("/api/events", json={"text": "חתונה בתאריך 04-03-2027"}).get_json()

    res = client.post("/api/query", json={"text": "מה יש לי בחודש מרץ 2027"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["type"] == "month"
    assert body["year"] == 2027
    assert body["month"] == 3
    assert len(body["events"]) == 1
    assert body["events"][0]["id"] == created["id"]


def test_query_by_month_includes_range_event_overlapping_month(client):
    created = client.post(
        "/api/events", json={"text": "חופשה מ-30/8/2026 עד 2/9/2026"}
    ).get_json()

    res = client.post("/api/query", json={"text": "מה יש לי בחודש ספטמבר 2026"})
    assert res.status_code == 200
    body = res.get_json()
    assert len(body["events"]) == 1
    assert body["events"][0]["id"] == created["id"]


def test_query_by_month_no_matches_returns_empty_list(client):
    client.post("/api/events", json={"text": "חתונה בתאריך 04-03-2027"})

    res = client.post("/api/query", json={"text": "מה יש לי בחודש אפריל 2027"})
    assert res.status_code == 200
    assert res.get_json()["events"] == []


def test_query_without_day_or_month_returns_422(client):
    res = client.post("/api/query", json={"text": "שטויות"})
    assert res.status_code == 422
    assert "error" in res.get_json()


def test_query_day_response_has_day_type(client):
    client.post("/api/events", json={"text": "חתונה בתאריך 04-03-2027"})
    res = client.post("/api/query", json={"text": "מה יש לי בתאריך 4-3-2027"})
    assert res.get_json()["type"] == "day"


def test_today_endpoint_returns_iso_date(client):
    res = client.get("/api/today")
    assert res.status_code == 200
    body = res.get_json()
    assert len(body["date"]) == 10
    assert body["date"].count("-") == 2


# תרחיש חדש: צ'אט בשפה טבעית שמזהה כוונה (הוספה / חיפוש) לבד

def test_chat_creates_event_with_date_and_time(client):
    res = client.post("/api/chat", json={"text": "פגישה עם רופא מחר בשעה 15:00"})
    assert res.status_code == 201
    body = res.get_json()
    assert body["action"] == "create"
    assert body["event"]["title"] == "פגישה עם רופא"
    assert body["event"]["time"] == "15:00"
    assert "הוספתי" in body["reply"]

    assert len(client.get("/api/events").get_json()) == 1


def test_chat_creates_range_event(client):
    res = client.post("/api/chat", json={"text": "חופשה מתאריך 01-09-2026 עד 15-09-2026"})
    assert res.status_code == 201
    body = res.get_json()
    assert body["action"] == "create"
    assert body["event"]["date"] == "2026-09-01"
    assert body["event"]["end_date"] == "2026-09-15"


def test_chat_search_by_exact_date(client):
    client.post("/api/chat", json={"text": "חתונה בתאריך 04-03-2027"})

    res = client.post("/api/chat", json={"text": "מה יש לי בתאריך 4-3-2027"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_day"
    assert len(body["events"]) == 1
    assert "חתונה" in body["reply"]

    # שאילתת חיפוש לא אמורה ליצור אירוע חדש
    assert len(client.get("/api/events").get_json()) == 1


def test_chat_search_by_month(client):
    client.post("/api/chat", json={"text": "חתונה בתאריך 04-03-2027"})

    res = client.post("/api/chat", json={"text": "מה יש לי בחודש מרץ 2027"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_month"
    assert body["year"] == 2027
    assert body["month"] == 3
    assert len(body["events"]) == 1


def test_chat_this_month_lists_all_events_including_mid_month(client, monkeypatch):
    """איזה אירועים יש לי החודש — כל ספטמבר, לא רק היום."""
    import date_parser
    from datetime import date as date_cls

    class FrozenDate(date_cls):
        @classmethod
        def today(cls):
            return date_cls(2026, 9, 2)

    monkeypatch.setattr(date_parser, "date", FrozenDate)
    client.post("/api/events/manual", json={"title": "חתונה להדר", "date": "2026-09-17"})
    client.post("/api/events/manual", json={"title": "ישיבה", "date": "2026-09-02"})
    client.post("/api/events/manual", json={"title": "חתונה", "date": "2027-03-04"})

    res = client.post("/api/chat", json={"text": "איזה אירועים יש לי החודש"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_month"
    assert body["year"] == 2026
    assert body["month"] == 9
    assert {e["title"] for e in body["events"]} == {"חתונה להדר", "ישיבה"}


def test_chat_search_with_no_matches_still_succeeds(client):
    res = client.post("/api/chat", json={"text": "מה יש לי בתאריך 1/1/2030"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["events"] == []
    assert "אין אירועים" in body["reply"]


def test_chat_unrecognizable_text_returns_error_action(client):
    res = client.post("/api/chat", json={"text": "שטויות בלי שום דבר"})
    assert res.status_code == 422
    assert res.get_json()["action"] == "error"


def _seed_wedding_events(client):
    client.post("/api/events/manual", json={"title": "חתונה להדר", "date": "2027-03-04"})
    client.post("/api/events/manual", json={"title": "חתונה", "date": "2027-06-10"})


def test_chat_title_search_when_is_wedding(client):
    _seed_wedding_events(client)
    res = client.post("/api/chat", json={"text": "מתי חתונה"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_title"
    assert body["query"] == "חתונה"
    assert {e["title"] for e in body["events"]} == {"חתונה", "חתונה להדר"}
    assert "חתונה להדר" in body["reply"]


def test_chat_title_search_birthday_despite_word_today(client):
    """'מתי היום הולדת של' הוא חיפוש כותרת, לא האירועים של היום."""
    client.post(
        "/api/events/manual",
        json={"title": "יום הולדת של דני", "date": "2027-04-12"},
    )
    client.post(
        "/api/events/manual",
        json={"title": "ישיבה", "date": "2026-09-02"},
    )
    res = client.post("/api/chat", json={"text": "מתי היום הולדת של -"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_title"
    assert body["query"] == "יום הולדת"
    assert [e["title"] for e in body["events"]] == ["יום הולדת של דני"]


def test_chat_today_without_event_name_still_searches_by_date(client):
    client.post(
        "/api/events/manual",
        json={"title": "יום הולדת של דני", "date": "2027-04-12"},
    )
    res = client.post("/api/chat", json={"text": "מה יש לי היום"})
    assert res.status_code == 200
    assert res.get_json()["action"] == "search_day"


def test_chat_title_search_when_do_i_have_a_wedding(client):
    _seed_wedding_events(client)
    res = client.post("/api/chat", json={"text": "מתי יש לי חתונה"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_title"
    assert body["query"] == "חתונה"
    assert {e["title"] for e in body["events"]} == {"חתונה", "חתונה להדר"}


def test_chat_title_search_specific_wedding_name(client):
    _seed_wedding_events(client)
    res = client.post("/api/chat", json={"text": "מתי יש לי חתונה להדר"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_title"
    assert body["query"] == "חתונה להדר"
    assert [e["title"] for e in body["events"]] == ["חתונה להדר"]


def test_chat_title_search_do_i_have_a_wedding_question(client):
    _seed_wedding_events(client)
    res = client.post("/api/chat", json={"text": "יש לי חתונה?"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_title"
    assert body["query"] == "חתונה"
    assert {e["title"] for e in body["events"]} == {"חתונה", "חתונה להדר"}


def test_chat_title_search_show_me_events_with_name(client):
    client.post("/api/events/manual", json={"title": "חתונה של דני", "date": "2027-08-01"})
    client.post("/api/events/manual", json={"title": "יום הולדת", "date": "2027-01-01"})
    res = client.post("/api/chat", json={"text": "תראה לי אירועים עם דני"})
    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_title"
    assert body["query"] == "דני"
    assert [e["title"] for e in body["events"]] == ["חתונה של דני"]


def test_chat_create_with_date_is_not_treated_as_search(client):
    """«יש לי פגישה מחר» בלי סימן שאלה נשארת יצירה, לא חיפוש."""
    res = client.post("/api/chat", json={"text": "יש לי פגישה מחר"})
    assert res.status_code == 201
    body = res.get_json()
    assert body["action"] == "create"
    assert "פגישה" in body["event"]["title"]


def test_chat_empty_text_returns_error(client):
    res = client.post("/api/chat", json={"text": "   "})
    assert res.status_code == 422
    assert res.get_json()["action"] == "error"


# תרחיש חדש: יצירת אירוע מטופס מובנה (לחיצה על יום בלוח), בלי שפה טבעית

def test_manual_create_with_title_and_date(client):
    res = client.post("/api/events/manual", json={"title": "פגישה", "date": "2026-09-15"})
    assert res.status_code == 201
    body = res.get_json()
    assert body["title"] == "פגישה"
    assert body["date"] == "2026-09-15"
    assert body["end_date"] is None
    assert body["time"] is None

    assert len(client.get("/api/events").get_json()) == 1


def test_manual_create_with_time(client):
    res = client.post(
        "/api/events/manual",
        json={"title": "שיחת ועידה", "date": "2026-09-15", "time": "14:30"},
    )
    assert res.status_code == 201
    assert res.get_json()["time"] == "14:30"


def test_manual_create_with_range(client):
    res = client.post(
        "/api/events/manual",
        json={"title": "חופשה", "date": "2026-09-01", "end_date": "2026-09-05"},
    )
    assert res.status_code == 201
    body = res.get_json()
    assert body["date"] == "2026-09-01"
    assert body["end_date"] == "2026-09-05"


def test_manual_create_without_title_defaults_to_generic(client):
    res = client.post("/api/events/manual", json={"date": "2026-09-15"})
    assert res.status_code == 201
    assert res.get_json()["title"] == "אירוע"


def test_manual_create_without_date_returns_422(client):
    res = client.post("/api/events/manual", json={"title": "פגישה"})
    assert res.status_code == 422
    assert "error" in res.get_json()


def test_manual_create_with_malformed_date_returns_422(client):
    res = client.post("/api/events/manual", json={"title": "פגישה", "date": "15/9/2026"})
    assert res.status_code == 422


def test_manual_create_with_end_before_start_returns_422(client):
    res = client.post(
        "/api/events/manual",
        json={"title": "טעות", "date": "2026-09-05", "end_date": "2026-09-01"},
    )
    assert res.status_code == 422
    assert len(client.get("/api/events").get_json()) == 0


def test_manual_create_with_malformed_time_returns_422(client):
    res = client.post(
        "/api/events/manual",
        json={"title": "פגישה", "date": "2026-09-15", "time": "25:99"},
    )
    assert res.status_code == 422


# תרחיש שנצפה בפועל: המכסה של OpenAI נגמרה (429 insufficient_quota).
# הדרישה: היומן נשאר שמיש, ושום טקסט שגיאה גולמי לא מגיע למשתמש.

def test_chat_falls_back_when_the_ai_service_is_unavailable(client, monkeypatch):
    import llm

    def unavailable(*a, **kw):
        raise llm.LLMUnavailable("מכסת השימוש ב-AI נגמרה")

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "run_agent", unavailable)

    client.post("/api/events/manual", json={"title": "ישיבה", "date": "2026-09-03"})
    res = client.post("/api/chat", json={"text": "מה יש לי בתאריך 2026-09-03"})

    assert res.status_code == 200
    body = res.get_json()
    assert body["action"] == "search_day"          # נענה במסלול הדטרמיניסטי
    assert "ישיבה" in body["reply"]


def test_chat_error_reply_never_leaks_raw_api_text(client, monkeypatch):
    import llm

    def boom(*a, **kw):
        raise RuntimeError("Error code: 429 - credit_balance_exhausted "
                           "https://platform.openai.com/settings/billing")

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr(llm, "run_agent", boom)

    res = client.post("/api/chat", json={"text": "תקבע לי משהו מחר"})
    assert res.status_code == 502
    text = res.get_data(as_text=True)
    assert "platform.openai.com" not in text
    assert "credit_balance_exhausted" not in text
    assert "429" not in text


# עקביות בין מסלולי היצירה: טקסט חופשי וטופס מובנה חייבים לקבל או לדחות
# את אותו טווח באותה צורה. קודם הם נחלקו - הטקסט נחסם ב-120 יום.

LONG_RANGES = [
    ("2030-01-01", "2030-07-01", "01.01.2030 - 01.07.2030"),
    ("2030-01-01", "2035-01-01", "01.01.2030 - 01.01.2035"),
]


@pytest.mark.parametrize("start, end, text", LONG_RANGES)
def test_long_range_accepted_via_free_text(client, start, end, text):
    res = client.post("/api/events", json={"text": f"שליחות {text}"})
    assert res.status_code == 201
    body = res.get_json()
    assert body["date"] == start
    assert body["end_date"] == end


@pytest.mark.parametrize("start, end, text", LONG_RANGES)
def test_long_range_accepted_via_manual_form(client, start, end, text):
    res = client.post("/api/events/manual",
                      json={"title": "שליחות", "date": start, "end_date": end})
    assert res.status_code == 201
    body = res.get_json()
    assert body["date"] == start
    assert body["end_date"] == end


@pytest.mark.parametrize("start, end, text", LONG_RANGES)
def test_both_creation_paths_agree_on_long_ranges(client, start, end, text):
    """אותו טווח, שני מסלולים, אותה תוצאה."""
    from_text = client.post("/api/events", json={"text": f"שליחות {text}"}).get_json()
    from_form = client.post("/api/events/manual",
                            json={"title": "שליחות", "date": start,
                                  "end_date": end}).get_json()
    assert (from_text["date"], from_text["end_date"]) == \
           (from_form["date"], from_form["end_date"])


def test_both_creation_paths_agree_on_reversed_ranges(client):
    """גם הדחייה עקבית: סיום לפני התחלה נדחה בשני המסלולים."""
    from_text = client.post("/api/events", json={"text": "מ-01.07.2030 עד 01.01.2030"})
    from_form = client.post("/api/events/manual",
                            json={"title": "טעות", "date": "2030-07-01",
                                  "end_date": "2030-01-01"})
    assert from_text.status_code == 422
    assert from_form.status_code == 422
    assert client.get("/api/events").get_json() == []


def test_update_event_changes_time_and_title(client):
    created = client.post(
        "/api/events/manual",
        json={"title": "פגישה", "date": "2026-09-15", "time": "10:00"},
    ).get_json()
    res = client.put(
        f"/api/events/{created['id']}",
        json={"title": "פגישה עם דני", "date": "2026-09-15", "time": "16:00"},
    )
    assert res.status_code == 200
    body = res.get_json()
    assert body["title"] == "פגישה עם דני"
    assert body["time"] == "16:00"


def test_update_missing_event_returns_404(client):
    res = client.put("/api/events/does-not-exist", json={"title": "x", "date": "2026-09-15"})
    assert res.status_code == 404


def test_update_end_before_start_returns_422(client):
    created = client.post(
        "/api/events/manual",
        json={"title": "חופשה", "date": "2026-09-01"},
    ).get_json()
    res = client.put(
        f"/api/events/{created['id']}",
        json={"title": "חופשה", "date": "2026-09-05", "end_date": "2026-09-01"},
    )
    assert res.status_code == 422
    listed = client.get("/api/events").get_json()
    assert listed[0]["date"] == "2026-09-01"

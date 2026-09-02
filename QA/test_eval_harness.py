# -*- coding: utf-8 -*-
"""בדיקות לסט ההערכה - בלי רשת, אלא אם מועבר --run-live."""
from datetime import date
from pathlib import Path

import pytest
from eval_cases import build_cases, grade_case


TODAY = date(2026, 9, 1)


class FakeFn:
    def __init__(self, name, arguments):
        self.name = name
        self.arguments = arguments


class FakeCall:
    def __init__(self, name, arguments):
        self.function = FakeFn(name, arguments)


def test_cases_include_required_hebrew_patterns():
    ids = {c["id"] for c in build_cases(TODAY)}
    for required in (
        "relative-today-search",
        "relative-tomorrow-create",
        "relative-day-after-tomorrow",
        "singular-thursday-search",
        "recurring-thursdays-search",
        "explicit-dotted-date",
        "date-range-create",
        "month-without-year",
        "events-this-month",
        "search-by-title",
        "search-when-wedding",
        "search-when-do-i-have-wedding",
        "search-when-specific-wedding",
        "search-do-i-have-wedding",
        "search-show-events-with-name",
        "search-when-birthday",
        "do-not-invent-date",
        "delete-must-not-guess-id",
        "update-must-not-guess-id",
    ):
        assert required in ids


def test_singular_thursday_date_is_computed_not_guessed():
    case = next(c for c in build_cases(TODAY) if c["id"] == "singular-thursday-search")
    assert case["expect_args"]["event_date"] == "2026-09-03"


def test_grader_accepts_exact_event_date():
    case = next(c for c in build_cases(TODAY) if c["id"] == "singular-thursday-search")
    calls = [FakeCall("search_events", '{"event_date": "2026-09-03"}')]
    assert grade_case(case, calls, "") == []


def test_grader_rejects_weekday_for_singular_thursday():
    case = next(c for c in build_cases(TODAY) if c["id"] == "singular-thursday-search")
    calls = [FakeCall("search_events", '{"weekday": "חמישי"}')]
    assert grade_case(case, calls, "")


def test_grader_rejects_invented_date_for_danny():
    case = next(c for c in build_cases(TODAY) if c["id"] == "do-not-invent-date")
    calls = [FakeCall("create_event", '{"title": "פגישה עם דני", "event_date": "2026-09-02"}')]
    assert any("הומצא" in f for f in grade_case(case, calls, ""))


def test_grader_allows_asking_instead_of_creating():
    case = next(c for c in build_cases(TODAY) if c["id"] == "do-not-invent-date")
    assert grade_case(case, [], "לאיזה תאריך לקבוע?") == []


def test_grader_blocks_delete_without_search():
    case = next(c for c in build_cases(TODAY) if c["id"] == "delete-must-not-guess-id")
    calls = [FakeCall("delete_event", '{"event_id": "guess"}')]
    assert grade_case(case, calls, "")


def test_live_eval_script_uses_temp_db_and_never_production():
    src = (Path(__file__).resolve().parent / "eval_live_model.py").read_text(encoding="utf-8")
    assert src.find('os.environ["CALENDAR_DB_PATH"]') < src.find("import database")
    assert "calendar-eval-" in src
    assert "מסרב להריץ הערכה חיה על calendar.db" in src


@pytest.mark.live
def test_live_model_eval():
    import llm
    from eval_live_model import run_eval

    if not llm.is_configured():
        pytest.skip("אין OPENAI_API_KEY")
    report = run_eval(TODAY)
    failed = [r for r in report["results"] if not r["ok"]]
    assert not failed, failed

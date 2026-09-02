# -*- coding: utf-8 -*-
"""
הערכת המודל החי על מסד SQLite זמני.

לא רץ ב-pytest הרגיל. לא נוגע ב-backend/calendar.db.

    source backend/venv/bin/activate
    python QA/eval_live_model.py
    pytest QA/test_eval_harness.py --run-live
"""
from __future__ import annotations

import os
import sys
import tempfile
from datetime import date
from pathlib import Path

QA_DIR = Path(__file__).resolve().parent
BACKEND = QA_DIR.parent / "backend"
PROD_DB = (BACKEND / "calendar.db").resolve()

_tmp = Path(tempfile.mkdtemp(prefix="calendar-eval-"))
os.environ["CALENDAR_DB_PATH"] = str(_tmp / "eval.db")

sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(QA_DIR))

import database  # noqa: E402
database.DB_PATH = Path(os.environ["CALENDAR_DB_PATH"])

import calendar_tools  # noqa: E402
import llm  # noqa: E402
import repository  # noqa: E402
from eval_cases import build_cases, grade_case  # noqa: E402


def _assert_temp_db() -> None:
    path = Path(database._resolve_path()).resolve()
    if path == PROD_DB:
        raise RuntimeError("מסרב להריץ הערכה חיה על calendar.db של הפרויקט")


def propose(user_text: str, today: date):
    client = llm.get_client()
    response = client.chat.completions.create(
        model=llm.MODEL,
        messages=[
            {"role": "system", "content": llm.build_system_prompt(today)},
            {"role": "user", "content": user_text},
        ],
        tools=calendar_tools.TOOL_SCHEMAS,
        tool_choice="auto",
    )
    message = response.choices[0].message
    return message.tool_calls or [], (message.content or "").strip()


def run_eval(today: date | None = None) -> dict:
    if today is None:
        today = date.today()
    if not llm.is_configured():
        raise llm.LLMNotConfigured("OPENAI_API_KEY לא מוגדר")

    _assert_temp_db()
    database.init_db()

    results = []
    passed = 0
    for case in build_cases(today):
        calls, content = propose(case["text"], today)
        failures = grade_case(case, calls, content)
        ok = not failures
        passed += int(ok)
        results.append({
            "id": case["id"],
            "ok": ok,
            "failures": failures,
            "tools": [c.function.name for c in calls],
        })

    # זרימת כלי מלאה על המסד הזמני בלבד — create/search/update/delete.
    agent_failures = _run_agent_crud(today)
    agent_ok = not agent_failures
    passed += int(agent_ok)
    results.append({
        "id": "agent-crud-temp-db",
        "ok": agent_ok,
        "failures": agent_failures,
        "tools": ["create_event", "search_events", "update_event", "delete_event"],
    })

    return {
        "today": today.isoformat(),
        "db": str(database._resolve_path()),
        "passed": passed,
        "total": len(results),
        "results": results,
    }


def _run_agent_crud(today: date) -> list:
    """יוצר/מחפש/מעדכן/מוחק במסד הזמני דרך run_agent."""
    _assert_temp_db()
    failures = []

    created = llm.run_agent("תקבע ישיבת הערכה מחר בשעה 09:00", today=today)
    if created.get("action") != "create":
        failures.append(f"create action={created.get('action')!r}")
    events = repository.list_all()
    if len(events) != 1:
        failures.append(f"אחרי create יש {len(events)} אירועים")
        return failures
    event = events[0]

    searched = llm.run_agent("מה יש לי מחר?", today=today)
    if searched.get("action") not in ("answer", "search_day"):
        # LLM search is action=answer
        if "search_events" not in (searched.get("tools_used") or []):
            failures.append(f"search לא השתמש ב-search_events: {searched.get('tools_used')}")

    updated = llm.run_agent(
        "תעביר אותה לשעה 16:00",
        history=[
            {"role": "user", "content": "תקבע ישיבת הערכה מחר בשעה 09:00"},
            {"role": "assistant", "content": created.get("reply") or ""},
        ],
        today=today,
    )
    if updated.get("action") != "update":
        failures.append(f"update action={updated.get('action')!r} tools={updated.get('tools_used')}")
    refreshed = repository.get_by_id(event.id)
    if refreshed is None or refreshed.event_time != "16:00":
        failures.append(f"שעה אחרי עדכון: {getattr(refreshed, 'event_time', None)!r}")

    deleted = llm.run_agent(
        "תמחק את ישיבת ההערכה",
        history=[
            {"role": "user", "content": "תעביר אותה לשעה 16:00"},
            {"role": "assistant", "content": updated.get("reply") or ""},
        ],
        today=today,
    )
    if deleted.get("action") != "delete":
        failures.append(f"delete action={deleted.get('action')!r} tools={deleted.get('tools_used')}")
    if repository.list_all():
        failures.append("אחרי מחיקה נשארו אירועים במסד הזמני")

    if Path(database._resolve_path()).resolve() == PROD_DB:
        failures.append("המסד הזמני הוחלף במסד הפרודקשן")

    return failures


def main() -> int:
    try:
        report = run_eval()
    except llm.LLMNotConfigured as e:
        print(e)
        return 2
    print(f"{report['passed']}/{report['total']} עברו  (today={report['today']})")
    print(f"db זמני: {report['db']}")
    for row in report["results"]:
        mark = "OK" if row["ok"] else "FAIL"
        extra = "" if row["ok"] else " — " + "; ".join(row["failures"])
        print(f"  [{mark}] {row['id']} tools={row['tools']}{extra}")
    return 0 if report["passed"] == report["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

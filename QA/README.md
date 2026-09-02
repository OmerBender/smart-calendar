# סיכום QA — כל אירועי החודש

## מה נבדק בסבב הזה

- הבאג: `מתי יש חתונה` מצא «חתונה להדר» ב-17.9.2026, אבל `איזה אירועים יש לי החודש` אמר שאין כלום בספטמבר
- שורש: הפרומפט לימד ש«החודש» הוא תאריך מדויק (היום), לא כל החודש
- כלי חדש `list_month_events` + `repository.list_for_month` מחזירים את כל האירועים בחודש, כולל אמצע החודש
- גיבוי דטרמיניסטי: `איזה אירועים יש לי החודש`

```
QA/test_date_parser.py     106
QA/test_api.py              57
QA/test_calendar_tools.py   44
QA/test_llm.py              32
QA/test_repository.py       24
QA/test_eval_harness.py      9   (8 + 1 live ב-skip)
QA/test_migration.py         8
QA/test_mcp.py               7
QA/test_security.py          7
QA/test_day_view_flow.py     6
QA/test_deploy_safety.py     4
```

**303 עברו, 1 דולגה** (`live`).

## איך להריץ

```bash
cd first_mission && source backend/venv/bin/activate && pytest
```

לא רצים `live` אלא אם ביקשו. לא נוגעים ב-`backend/calendar.db`. לא deploy.

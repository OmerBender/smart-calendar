---
name: calendar-tool-contract
description: Enforces the closed calendar_tools contract and OpenAI strict schemas. Use when adding or changing search_events, create_event, get_event_details, update_event, delete_event, MCP wrappers, or TOOL_SCHEMAS.
---

# חוזה הכלים

המודל בוחר שם כלי + ארגומנטים. הוא לא כותב SQL ולא נוגע במסד.

נקודת כניסה יחידה: `calendar_tools.execute`. שם לא מוכר נדחה.

SQL רק ב-`repository.py`, שאילתות פרמטריות.

אין חיבור לגוגל.

## הכלים

`search_events` · `list_month_events` · `create_event` · `get_event_details` · `update_event` · `delete_event`

- יצירה: `title` + `event_date` חובה. חסר → שגיאה למודל, לא המצאה.
- עדכון/מחיקה: רק לפי `event_id` בודד. בלי מזהה — קודם `search_events`. יותר מתוצאה אחת — לא למחוק.
- `search_events`: «ביום חמישי» = `event_date`. «בימי חמישי» = `weekday`. חיפוש לפי שם = `title_contains`.
- `list_month_events`: «החודש» / «בספטמבר» / «איזה אירועים יש לי בחודש X» = כל האירועים בחודש. לא `event_date` של היום. חודש בלי שנה = `relevant_year_for_month`.

## הוספת כלי

1. פונקציה + `_reject_unknown_args`.
2. `TOOL_REGISTRY` + `TOOL_SCHEMAS` (strict: כל מפתח ב-`required`, אופציונלי = `[type, "null"]`).
3. משנה מסד → `MUTATING_TOOLS`.
4. עטיפה דקה ב-`mcp_server.py` — בלי לוגיקה כפולה.
5. בדיקות ממוקקות ב-`QA/test_calendar_tools.py` ו-`QA/test_llm.py`.

ולידציה: `YYYY-MM-DD` קיים בלוח, `HH:MM` בלבד, טווח לא הפוך. אין מגבלת מרחק.

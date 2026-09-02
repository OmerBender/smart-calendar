---
name: calendar-qa
description: Runs the calendar app QA loop — pytest, README update, and optional live OpenAI eval. Use when changing backend logic, date parsing, calendar tools, after a feature, or when the user asks to test, run QA, or evaluate the live model.
---

# QA ליומן

## ברירת מחדל (תמיד)

מתיקיית הפרויקט:

```bash
source backend/venv/bin/activate && pytest
```

אל תריץ בדיקות `live` אלא אם המשתמש ביקש במפורש. הן עולות כסף ויוצאות ל-OpenAI.

אחרי הרצה — עדכן את `QA/README.md` בעברית: מה נבדק, מה נכשל, מה אפשר לשפר.

## כשהמשתמש מבקש הערכה מול המודל החי

```bash
source backend/venv/bin/activate && python QA/eval_live_model.py
# או
pytest QA/test_eval_harness.py --run-live
```

הסקריפט כותב **רק** למסד SQLite זמני (`calendar-eval-*`), לא ל-`backend/calendar.db`.
חלק מהמקרים בודקים בחירת כלי בלבד; `agent-crud-temp-db` מריץ create/search/update/delete.
סט המקרים: `QA/eval_cases.py`.

## מה חייב להישאר נכון

- מסד בדיקות = tmp, לא `backend/calendar.db`
- `test_api.py` בלי `OPENAI_API_KEY` (מסלול דטרמיניסטי)
- `test_llm.py` עם לקוח ממוקק, בלי רשת
- כלי לא מוכר לא מריץ SQL
- שני מסלולי היצירה (טקסט / טופס / כלי) מסכימים על טווחים

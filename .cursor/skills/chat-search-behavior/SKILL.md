# Chat Search Behavior Skill

## Goal

Keep natural-language calendar search behavior accurate, predictable, and consistent across the LLM path and deterministic fallback.

The assistant must distinguish clearly between:
- search
- create
- update
- delete

Do not treat a search request as a creation request.

## Search intent

Examples of search requests:

- "מתי חתונה"
- "מתי יש לי חתונה"
- "יש לי חתונה?"
- "מה יש לי ביום חמישי?"
- "מה יש לי בספטמבר?"
- "תראה לי אירועים עם דני"

These requests must search existing events only.

## Title search

When the user searches by event name, use partial title matching.

Examples:

- query: "חתונה"
  - must match "חתונה"
  - must match "חתונה להדר"
  - must match "חתונה של דני"

- query: "רופא"
  - must match "רופא שיניים"
  - must match "תור לרופא"

Do not send the full user sentence as `title_contains`.

Bad:
```text
title_contains = "מתי יש לי חתונה"
```

Good:
```text
title_contains = "חתונה"
```

| User text | `title_contains` |
|---|---|
| מתי חתונה | חתונה |
| מתי יש לי חתונה | חתונה |
| מתי יש לי חתונה להדר | חתונה להדר |
| יש לי חתונה? | חתונה |
| תראה לי אירועים עם דני | דני |
| מתי יום הולדת | יום הולדת |
| מתי היום הולדת של | יום הולדת |

"מתי היום?" / "מה יש לי היום" are **date** search for today.
"מתי היום הולדת של …" is **title** search: do not treat the word היום inside יום הולדת as today's date.

Name-only questions must not add date filters. "מתי" is not a date.

Bad: `title_contains="חתונה"` plus `event_date` / `date_from` of today.
Good: `search_events` with `title_contains` only; all date fields `null`.

## Date search vs title search

- A stated day ("מחר", "ביום חמישי", "15/9") → `event_date` (or weekday only for recurring "בימי…").
- A stated month ("בספטמבר", "החודש", "איזה אירועים יש לי החודש") → `list_month_events` with `month`. This returns **all** events in that month, including mid-month. Not today's `event_date`.
- An event name with no date → `title_contains` only.

## Both paths

LLM (`run_agent` + `search_events`) and deterministic fallback (`_chat_fallback`) must agree on the same question.

Fallback must not parse a search as `create_event`.

SQL only in `repository.py`. Partial match is `title LIKE %query%`.

## Do not

- Invent a date
- Connect to Google Calendar or Gmail
- Change `calendar.db` or `.env`
- Deploy unless the user explicitly asks

## Tests

Cover the search examples above in `QA/` (parser, repository, tools, `/api/chat` fallback, mocked LLM). Do not run live OpenAI unless asked.

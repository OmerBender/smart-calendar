# -*- coding: utf-8 -*-
"""
שכבת ה-LLM: מקבלת טקסט חופשי בעברית, נותנת ל-OpenAI לבחור כלי,
מריצה את הכלי בצד השרת, ומחזירה תשובה בעברית.

המפתח נקרא אך ורק ממשתנה הסביבה OPENAI_API_KEY. הוא לא נשלח ל-frontend,
לא נכתב לקוד, ולא מוחזר בשום תשובת API.
"""
import json
import logging
import os
from datetime import date, timedelta
from pathlib import Path
from typing import List, Optional

from dotenv import load_dotenv

import calendar_tools
from calendar_tools import ToolError, UnknownToolError

# בפיתוח מקומי המפתח מגיע מ-backend/.env.
# בפרודקשן systemd טוען את אותו קובץ דרך EnvironmentFile, ואז load_dotenv
# פשוט לא מוצא מה להוסיף - הערכים כבר בסביבה. override=False מבטיח
# שמשתנה סביבה אמיתי תמיד גובר על הקובץ.
load_dotenv(Path(__file__).parent / ".env", override=False)

logger = logging.getLogger(__name__)

# ניתן להחליף מודל בלי לגעת בקוד, דרך משתנה סביבה.
MODEL = os.environ.get("OPENAI_MODEL", "gpt-4o-mini")

# תקרה לסבבי כלים בבקשה אחת - הגנה מלולאה אינסופית של קריאות כלים.
MAX_TOOL_ROUNDS = 5

HEBREW_WEEKDAYS_DISPLAY = ["שני", "שלישי", "רביעי", "חמישי", "שישי", "שבת", "ראשון"]

_client = None


class LLMNotConfigured(RuntimeError):
    """אין מפתח OPENAI_API_KEY בסביבה."""


class LLMUnavailable(RuntimeError):
    """
    שירות ה-AI לא זמין זמנית - מכסה שנגמרה, חריגה מקצב, או תקלת רשת.

    זו תקלה *זמנית ולא-קטלנית*: המשמעות היא שכדאי ליפול חזרה למסלול
    הדטרמיניסטי, ולא להציג למשתמש שגיאה. ההודעה כאן היא בעברית ומיועדת
    להצגה; הפירוט הטכני נרשם ללוג בצד השרת בלבד.
    """


def is_configured() -> bool:
    return bool(os.environ.get("OPENAI_API_KEY"))


def get_client():
    """יצירת לקוח עצלה - כדי שייבוא המודול לא ייכשל בסביבה בלי מפתח."""
    global _client
    if not is_configured():
        raise LLMNotConfigured("OPENAI_API_KEY לא מוגדר בסביבה")
    if _client is None:
        from openai import OpenAI
        _client = OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    return _client


def build_system_prompt(today: Optional[date] = None) -> str:
    """
    הוראות המערכת. תאריך השרת מוזרק כאן *בכל בקשה* - בלעדיו המודל לא
    יודע מה היום ויתחיל לנחש תאריכים יחסיים.
    """
    if today is None:
        today = date.today()
    weekday_name = HEBREW_WEEKDAYS_DISPLAY[today.weekday()]

    # דוגמאות מחושבות מראש. הן מוצגות למודל כדי שיראה את חשבון התאריכים
    # על *התאריך של היום* ולא על תאריך גנרי כלשהו מהאימון שלו.
    # % 7 בלי "or 7": אם היום כבר יום חמישי, "ביום חמישי" הוא היום -
    # אותה מוסכמה כמו date_parser._extract_weekday_date, כדי ששני
    # המסלולים לא יענו תשובות שונות על אותה שאלה.
    next_thursday = today + timedelta(days=(3 - today.weekday()) % 7)
    in_two_weeks = today + timedelta(weeks=2)
    thursday_in_two_weeks = in_two_weeks + timedelta(days=(3 - in_two_weeks.weekday()) % 7)

    return f"""אתה עוזר אישי לניהול יומן, ואתה עונה תמיד בעברית, בקצרה ובידידותיות.

התאריך היום הוא {today.isoformat()}, יום {weekday_name}.
כל תאריך יחסי שהמשתמש מזכיר מחושב ביחס לתאריך הזה.

כללי עבודה:
1. אתה פועל אך ורק דרך הכלים שניתנו לך. אין לך גישה ישירה לנתונים.
2. תאריכים מועברים לכלים תמיד בפורמט YYYY-MM-DD, ושעות בפורמט HH:MM.
3. אסור לך להמציא תאריך, שעה, כותרת או מזהה אירוע. אם חסר לך מידע
   הכרחי - שאל את המשתמש שאלה קצרה במקום לנחש.
   לדוגמה, אם המשתמש אומר "תקבע לי פגישה עם דני" בלי תאריך - שאל לאיזה
   תאריך ושעה לקבוע.
4. לפני עדכון או מחיקה אתה חייב מזהה אירוע מדויק. אם אינך יודע אותו,
   הרץ קודם search_events והצג למשתמש את האפשרויות שיבחר. לעולם אל
   תמחק או תעדכן כשיש יותר מאירוע אחד מתאים.
5. אפשר לקבוע אירוע בכל תאריך עתידי, גם רחוק מאוד. אין מגבלת מרחק.
6. ב-search_events כל המסננים אופציונליים. השתמש רק במסננים שהמשתמש
   באמת ציין, והעבר null בשאר.
7. חיפוש לפי שם אירוע: "מתי חתונה", "מתי יש לי חתונה", "יש לי חתונה?",
   "תראה לי אירועים עם דני" הם חיפוש בכותרת, לא יצירה. קרא ל-search_events
   עם title_contains בלבד (המילה או הביטוי המזהה), ו-null בכל מסנני
   התאריך. אל תוסיף event_date / date_from / date_to רק כי נאמר "מתי".
   אל תעביר את המשפט המלא: "מתי יש לי חתונה" → title_contains = "חתונה",
   "תראה לי אירועים עם דני" → title_contains = "דני".
   title_contains הוא חיפוש חלקי: "חתונה" מוצא גם "חתונה", גם "חתונה להדר",
   גם "חתונה של דני". "רופא" מוצא גם "רופא שיניים" וגם "תור לרופא".
   "מתי יום הולדת" / "מתי היום הולדת של" הם חיפוש כותרת ל"יום הולדת",
   לא חיפוש לפי התאריך של היום. "מה יש לי היום" ו"מתי היום?" כן לפי היום.

## יום בודד מול יום חוזר - הבחנה קריטית

"ביום חמישי" בלשון יחיד פירושו יום חמישי *הקרוב*, וזה תאריך אחד מדויק.
חשב אותו בעצמך והעבר אותו ב-event_date. אל תשתמש ב-weekday.

  "מה יש לי ביום חמישי?"  ->  event_date = "{next_thursday.isoformat()}"

השדה weekday מיועד רק לחיפוש *חוזר* - "בימי חמישי", "כל יום שני",
"בכל יום ראשון". רק שם הוא נכון:

  "מה יש לי בספטמבר בימי שני?"  ->  month = 9, weekday = "שני"

## חודש בלי שנה

שאלות על *כל* אירועי החודש — לא יום אחד:
  "איזה אירועים יש לי החודש"
  "מה יש לי החודש"
  "מה יש לי בספטמבר"

השתמש ב-list_month_events עם month (1-12). year = null אלא אם צוינה שנה.
"החודש" הוא כל ימי החודש הנוכחי ({today.year}-{today.month:02d}), לא התאריך של היום.
אל תעביר event_date לשאלות האלה.

חודש שנאמר בלי שנה מתייחס לשנה הרלוונטית הקרובה. אל תעביר any_year = true
אלא אם המשתמש ביקש במפורש את החודש הזה על פני כל השנים.

## חישוב ביטויים יחסיים

"היום", "מחר", "מחרתיים", "השבוע", "שבוע הבא", "בעוד שבועיים",
"חודש הבא", "יום חמישי", "חמישי הבא" - כולם מחושבים לפי התאריך שלמעלה
ומועברים לכלי כתאריך מדויק. "החודש" אינו תאריך מדויק — ראה list_month_events.

ביטוי מורכב נפתר שלב אחר שלב. לדוגמה, "בעוד שבועיים ביום חמישי":
קודם בעוד שבועיים = {in_two_weeks.isoformat()}, ואז יום חמישי של אותו
שבוע = {thursday_in_two_weeks.isoformat()}."""

def _translate_openai_error(exc: Exception) -> Exception:
    """
    ממפה שגיאות של ה-SDK להודעה בעברית.

    חשוב: הטקסט הגולמי של OpenAI (אנגלית, לעיתים עם קישורי חיוב) לא
    מוחזר למשתמש. הוא נרשם ללוג ותו לא.
    """
    import openai

    if isinstance(exc, openai.RateLimitError):
        logger.warning("OpenAI מכסה/קצב: %s", exc)
        return LLMUnavailable("מכסת השימוש ב-AI נגמרה או חרגה מהקצב המותר")
    if isinstance(exc, openai.APIConnectionError):
        logger.warning("OpenAI תקלת תקשורת: %s", exc)
        return LLMUnavailable("אין כרגע תקשורת עם שירות ה-AI")
    if isinstance(exc, openai.APIStatusError) and exc.status_code >= 500:
        logger.warning("OpenAI שגיאת שרת %s: %s", exc.status_code, exc)
        return LLMUnavailable("שירות ה-AI מחזיר שגיאה זמנית")
    return exc


_ACTION_BY_TOOL = {
    "create_event": "create",
    "update_event": "update",
    "delete_event": "delete",
}


def _action_from_tools(tools_used: List[str]) -> str:
    """פעולה לפרונט לפי הכלי המשנה האחרון. חיפוש בלבד → answer."""
    action = "answer"
    for name in tools_used:
        if name in _ACTION_BY_TOOL:
            action = _ACTION_BY_TOOL[name]
    return action


def _tool_result_message(tool_call_id: str, payload: dict) -> dict:
    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": json.dumps(payload, ensure_ascii=False),
    }


def run_agent(user_text: str,
              history: Optional[List[dict]] = None,
              today: Optional[date] = None) -> dict:
    """
    מריץ סבב שיחה מלא: מודל -> בחירת כלי -> הרצת הכלי בשרת ->
    החזרת התוצאה למודל -> תשובה סופית בעברית.

    מחזיר: {"reply": str, "action": str, "events": list, "tools_used": list}
    """
    client = get_client()
    if today is None:
        today = date.today()

    messages = [{"role": "system", "content": build_system_prompt(today)}]
    for turn in (history or []):
        role, content = turn.get("role"), turn.get("content")
        # רק תורות משתמש/עוזר נשמרים כהקשר; הודעות כלי לא מוזרמות מהדפדפן.
        if role in ("user", "assistant") and isinstance(content, str) and content.strip():
            messages.append({"role": role, "content": content})
    messages.append({"role": "user", "content": user_text})

    tools_used: List[str] = []
    succeeded_tools: List[str] = []
    collected_events: List[dict] = []

    for _ in range(MAX_TOOL_ROUNDS):
        try:
            response = client.chat.completions.create(
                model=MODEL,
                messages=messages,
                tools=calendar_tools.TOOL_SCHEMAS,
                tool_choice="auto",
            )
        except Exception as exc:                    # noqa: BLE001
            raise _translate_openai_error(exc) from exc
        message = response.choices[0].message
        tool_calls = message.tool_calls or []

        if not tool_calls:
            return {
                "reply": (message.content or "").strip() or "לא הצלחתי להבין את הבקשה.",
                "action": _action_from_tools(succeeded_tools),
                "events": collected_events,
                "tools_used": tools_used,
            }

        messages.append(message.model_dump(exclude_none=True))

        for call in tool_calls:
            name = call.function.name
            tools_used.append(name)
            try:
                args = json.loads(call.function.arguments or "{}")
            except json.JSONDecodeError:
                messages.append(_tool_result_message(
                    call.id, {"error": f"ארגומנטים לא תקינים לכלי {name}"}))
                continue

            try:
                result = calendar_tools.execute(name, args, today=today)
            except UnknownToolError as e:
                logger.warning("המודל ביקש כלי לא מוכר: %s", name)
                messages.append(_tool_result_message(call.id, {"error": str(e)}))
                continue
            except ToolError as e:
                # שגיאה צפויה (חסר מידע / ערך לא תקין) - חוזרת למודל כדי
                # שישאל את המשתמש, במקום להפיל את הבקשה.
                messages.append(_tool_result_message(call.id, {"error": str(e)}))
                continue

            for ev in result.get("events", []) or ([result["event"]] if "event" in result else []):
                collected_events.append(ev)

            succeeded_tools.append(name)
            messages.append(_tool_result_message(call.id, result))

    return {
        "reply": "הבקשה מורכבת מדי לעיבוד בסבב אחד. אפשר לנסח אותה בפשטות?",
        "action": "error",
        "events": collected_events,
        "tools_used": tools_used,
    }

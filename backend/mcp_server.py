# -*- coding: utf-8 -*-
"""
שרת MCP דק מעל calendar_tools (stdio, JSON-RPC).

אין כאן לוגיקה חדשה: כל קריאה עוברת ל-calendar_tools.execute.
מיועד לשימוש מקומי ב-Cursor, על אותו מסד SQLite של האפליקציה.
"""
import json
import sys
from datetime import date

import calendar_tools
from database import init_db

SERVER_NAME = "calendar"
PROTOCOL_VERSION = "2024-11-05"


def _run(name: str, args: dict) -> dict:
    init_db()
    clean = {k: v for k, v in (args or {}).items() if v is not None}
    try:
        return calendar_tools.execute(name, clean, today=date.today())
    except calendar_tools.ToolError as e:
        return {"error": str(e)}


def _mcp_tools():
    tools = []
    for schema in calendar_tools.TOOL_SCHEMAS:
        fn = schema["function"]
        tools.append({
            "name": fn["name"],
            "description": fn.get("description") or "",
            "inputSchema": fn.get("parameters") or {"type": "object", "properties": {}},
        })
    return tools


def _result(msg_id, payload) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "result": payload}


def _error(msg_id, code, message) -> dict:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def handle_message(msg: dict):
    method = msg.get("method")
    msg_id = msg.get("id")
    params = msg.get("params") or {}

    if method == "initialize":
        return _result(msg_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": SERVER_NAME, "version": "1.0.0"},
            "instructions": (
                "יומן אישי בעברית. השתמש בכלים האלה בלבד. "
                "אל תמציא תאריך. יום בודד ('ביום חמישי') = event_date מדויק; "
                "יום חוזר ('בימי חמישי') = weekday. "
                "כל אירועי החודש ('החודש', 'בספטמבר') = list_month_events. "
                "אין להתחבר ליומן או למייל של גוגל."
            ),
        })

    if method == "notifications/initialized":
        return None

    if method == "ping":
        return _result(msg_id, {})

    if method == "tools/list":
        return _result(msg_id, {"tools": _mcp_tools()})

    if method == "tools/call":
        name = params.get("name")
        arguments = params.get("arguments") or {}
        payload = _run(name, arguments)
        text = json.dumps(payload, ensure_ascii=False)
        is_error = "error" in payload
        return _result(msg_id, {
            "content": [{"type": "text", "text": text}],
            "isError": is_error,
        })

    if msg_id is None:
        return None
    return _error(msg_id, -32601, f"Method not found: {method}")


def main() -> None:
    init_db()
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle_message(msg)
        if response is not None:
            sys.stdout.write(json.dumps(response, ensure_ascii=False) + "\n")
            sys.stdout.flush()


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""ה-MCP רק עוטף את calendar_tools.execute - בלי לוגיקה משלו."""
import json
from pathlib import Path

import mcp_server
import repository


def test_mcp_create_and_search_use_the_same_store(db):
    created = mcp_server._run("create_event", {
        "title": "פגישת MCP",
        "event_date": "2026-09-10",
        "event_time": "11:00",
    })
    assert created.get("created") is True
    found = mcp_server._run("search_events", {"event_date": "2026-09-10"})
    assert found["count"] == 1
    assert found["events"][0]["title"] == "פגישת MCP"
    assert repository.list_all()[0].title == "פגישת MCP"


def test_mcp_unknown_tool_is_an_error(db):
    result = mcp_server._run("execute_sql", {"query": "DROP TABLE events"})
    assert "error" in result
    assert "כלי לא מוכר" in result["error"]


def test_mcp_missing_date_does_not_invent(db):
    result = mcp_server._run("create_event", {"title": "פגישה עם דני"})
    assert "error" in result
    assert "חסר תאריך" in result["error"]
    assert repository.list_all() == []


def test_mcp_source_has_no_openai_and_only_execute():
    src = Path(__file__).resolve().parent.parent.joinpath("backend/mcp_server.py").read_text(encoding="utf-8")
    assert "openai" not in src
    assert "import llm" not in src
    assert "calendar_tools.execute" in src
    assert "repository." not in src


def test_mcp_exposes_the_registered_tools():
    names = {t["name"] for t in mcp_server._mcp_tools()}
    assert names == {
        "search_events", "list_month_events", "create_event", "get_event_details",
        "update_event", "delete_event",
    }


def test_mcp_initialize_handshake():
    reply = mcp_server.handle_message({
        "jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {},
    })
    assert reply["result"]["protocolVersion"] == mcp_server.PROTOCOL_VERSION
    assert reply["result"]["serverInfo"]["name"] == "calendar"


def test_mcp_tools_call_roundtrip(db):
    created = mcp_server.handle_message({
        "jsonrpc": "2.0",
        "id": 2,
        "method": "tools/call",
        "params": {
            "name": "create_event",
            "arguments": {"title": "דרך MCP", "event_date": "2026-09-20"},
        },
    })
    payload = json.loads(created["result"]["content"][0]["text"])
    assert payload["created"] is True
    assert created["result"]["isError"] is False

#!/usr/bin/env bash
# מפעיל את שרת ה-MCP המקומי (stdio) מתוך ה-venv של הבקאנד.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
if [[ -x "$ROOT/venv/bin/python" ]]; then
  exec "$ROOT/venv/bin/python" "$ROOT/mcp_server.py"
fi
exec python3 "$ROOT/mcp_server.py"

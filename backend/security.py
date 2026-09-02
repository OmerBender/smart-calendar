# -*- coding: utf-8 -*-
"""
הגנה בסיסית על ה-API: סיסמה אופציונלית, הגבלת קצב, אורך טקסט, כותרות אבטחה.

CALENDAR_PASSWORD ריק/חסר = האפליקציה פתוחה כמו קודם (נוח לפיתוח מקומי).
כשהוא מוגדר, כל /api/* חוץ מ-health/login דורש התחברות.
"""
import hmac
import os
import time
from collections import defaultdict, deque

from flask import jsonify, request, session

CHAT_MAX_CHARS = 2000
MAX_CONTENT_LENGTH = 16 * 1024

# הגבלת קצב בזיכרון התהליך. מאחורי nginx עדיף גם limit_req.
CHAT_RATE = (20, 60)      # 20 בקשות לדקה לכתובת
LOGIN_RATE = (5, 60)


class _SlidingWindow:
    def __init__(self, max_calls: int, window_seconds: int):
        self.max_calls = max_calls
        self.window = window_seconds
        self._hits = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        q = self._hits[key]
        while q and now - q[0] > self.window:
            q.popleft()
        if len(q) >= self.max_calls:
            return False
        q.append(now)
        return True


_chat_limiter = _SlidingWindow(*CHAT_RATE)
_login_limiter = _SlidingWindow(*LOGIN_RATE)


def _client_ip() -> str:
    forwarded = request.headers.get("X-Real-IP") or request.headers.get("X-Forwarded-For", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.remote_addr or "unknown"


def password_configured() -> bool:
    return bool(os.environ.get("CALENDAR_PASSWORD"))


def is_authenticated() -> bool:
    if not password_configured():
        return True
    return bool(session.get("auth"))


def configure_app(app) -> None:
    password = os.environ.get("CALENDAR_PASSWORD") or ""
    secret = os.environ.get("FLASK_SECRET_KEY") or password or "dev-calendar-secret"
    app.secret_key = secret
    app.config["MAX_CONTENT_LENGTH"] = MAX_CONTENT_LENGTH
    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    secure = os.environ.get("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes")
    app.config["SESSION_COOKIE_SECURE"] = secure

    @app.before_request
    def _protect_api():
        path = request.path

        if path == "/api/chat" and request.method == "POST":
            if not app.config.get("TESTING") and not _chat_limiter.allow(_client_ip()):
                return jsonify({
                    "reply": "יותר מדי בקשות. נסו שוב בעוד רגע.",
                    "action": "error",
                }), 429

        if path in ("/api/health", "/api/login", "/api/logout"):
            return None
        if not path.startswith("/api/"):
            return None
        if not password_configured():
            return None
        if not session.get("auth"):
            return jsonify({"error": "נדרשת הזדהות"}), 401
        return None

    @app.after_request
    def _security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["X-XSS-Protection"] = "0"
        return response


def try_login(password: str) -> tuple:
    """מחזיר (response, status)."""
    if not password_configured():
        session["auth"] = True
        return jsonify({"ok": True, "auth_required": False}), 200

    if not _login_limiter.allow(_client_ip()):
        return jsonify({"error": "יותר מדי ניסיונות התחברות"}), 429

    expected = os.environ.get("CALENDAR_PASSWORD") or ""
    if not hmac.compare_digest(password or "", expected):
        return jsonify({"error": "סיסמה שגויה"}), 401

    session["auth"] = True
    return jsonify({"ok": True}), 200


def logout() -> tuple:
    session.clear()
    return jsonify({"ok": True}), 200


def health_auth_fields() -> dict:
    return {
        "auth_required": password_configured(),
        "authenticated": is_authenticated(),
    }

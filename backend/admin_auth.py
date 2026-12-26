"""
backend/admin_auth.py
Administrator authentication helpers.

Security design
---------------
* No credentials live in the code. Set ADMIN_USERNAME and ADMIN_PASSWORD_HASH in .env
  (generate the hash with: python -m backend.admin_auth). Without a hash, admin login is off.
* A successful login creates a random, server-side session token (kept in memory) and stores only
  that token in the signed session cookie. Forging a cookie is therefore not enough to become admin,
  even though the Flask SECRET_KEY has a development default. Restarting the server logs admins out.
* Failed logins are rate limited per client address, and error messages never reveal which field was wrong.
"""

import hmac
import os
import secrets
import time
from functools import wraps
from typing import Dict, List, Optional

from flask import redirect, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from backend.utils.responses import error_response

DEFAULT_ADMIN_USERNAME = "admin"

SESSION_KEY = "admin_token"
TOKEN_TTL_SECONDS = 8 * 60 * 60
MAX_FAILURES = 5
FAILURE_WINDOW_SECONDS = 10 * 60

_tokens: Dict[str, float] = {}
_failures: Dict[str, List[float]] = {}


def _credentials():
    """Read credentials at call time so environment overrides (and tests) take effect."""
    return (
        os.environ.get("ADMIN_USERNAME") or DEFAULT_ADMIN_USERNAME,
        os.environ.get("ADMIN_PASSWORD_HASH") or "",
    )


def verify_credentials(username: str, password: str) -> bool:
    """Constant-time style check: the hash is always verified, whatever the username."""
    expected_user, expected_hash = _credentials()
    if not expected_hash:
        return False
    user_ok = hmac.compare_digest(str(username or "").encode("utf-8"), expected_user.encode("utf-8"))
    pass_ok = check_password_hash(expected_hash, str(password or ""))
    return bool(user_ok and pass_ok)


# ---- rate limiting -------------------------------------------------------
def _client_key() -> str:
    return request.remote_addr or "unknown"


def retry_after_seconds() -> int:
    """Seconds the client must wait, or 0 if it may try."""
    now = time.time()
    recent = [t for t in _failures.get(_client_key(), []) if now - t < FAILURE_WINDOW_SECONDS]
    _failures[_client_key()] = recent
    if len(recent) >= MAX_FAILURES:
        return int(FAILURE_WINDOW_SECONDS - (now - recent[0])) + 1
    return 0


def record_failure() -> None:
    _failures.setdefault(_client_key(), []).append(time.time())


def clear_failures() -> None:
    _failures.pop(_client_key(), None)


# ---- sessions ------------------------------------------------------------
def start_session() -> None:
    now = time.time()
    for tok in [t for t, exp in _tokens.items() if exp < now]:
        _tokens.pop(tok, None)
    token = secrets.token_urlsafe(32)
    _tokens[token] = now + TOKEN_TTL_SECONDS
    session.clear()
    session[SESSION_KEY] = token


def end_session() -> None:
    _tokens.pop(session.get(SESSION_KEY, ""), None)
    session.clear()


def is_admin() -> bool:
    token = session.get(SESSION_KEY)
    exp = _tokens.get(token) if token else None
    if exp is None:
        return False
    if exp < time.time():
        _tokens.pop(token, None)
        return False
    return True


def admin_required(view):
    """Protects JSON API routes: 401 when not signed in as admin."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return error_response("Administrator sign-in required.", code="UNAUTHORIZED", status_code=401)
        return view(*args, **kwargs)
    return wrapper


def admin_page_required(view):
    """Protects HTML pages: redirects to the login page when not signed in."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not is_admin():
            return redirect("/admin/login")
        return view(*args, **kwargs)
    return wrapper


if __name__ == "__main__":
    import getpass
    pw = getpass.getpass("New admin password: ")
    print("Add this line to your .env file:\n")
    print("ADMIN_PASSWORD_HASH=" + generate_password_hash(pw, method="pbkdf2:sha256:600000"))

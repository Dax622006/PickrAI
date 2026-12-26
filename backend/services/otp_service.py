"""
backend/services/otp_service.py
One-time verification codes, held in server memory (restarting the app cancels them).

Each request gets a random pending_id. Only a hash of the 6-digit code is kept.
Limits: codes expire, allow a few wrong tries, and sending is rate limited.
"""

import hashlib
import hmac
import secrets
import threading
import time
from typing import Any, Dict, List, Tuple

from backend.services import email_service

CODE_TTL_SECONDS = 10 * 60
MAX_ATTEMPTS = 5
RESEND_COOLDOWN_SECONDS = 60
SEND_WINDOW_SECONDS = 10 * 60
MAX_SENDS_PER_EMAIL = 5
MAX_SENDS_PER_CLIENT = 10

_pending: Dict[str, Dict[str, Any]] = {}
_sends: Dict[str, List[float]] = {}
_lock = threading.Lock()


class OtpError(Exception):
    def __init__(self, message: str, code: str, status: int = 400):
        super().__init__(message)
        self.message, self.code, self.status = message, code, status


def reset() -> None:
    """Forget everything (used by tests)."""
    _pending.clear()
    _sends.clear()


def _hash(pending_id: str, code: str) -> str:
    return hashlib.sha256(f"{pending_id}:{code}".encode("utf-8")).hexdigest()


def _reserve_send(email: str, client: str) -> None:
    now = time.time()
    keys = ((f"e:{email}", MAX_SENDS_PER_EMAIL), (f"c:{client}", MAX_SENDS_PER_CLIENT))
    for key, limit in keys:
        _sends[key] = [t for t in _sends.get(key, []) if now - t < SEND_WINDOW_SECONDS]
        if len(_sends[key]) >= limit:
            raise OtpError("Too many codes requested. Please try again in a few minutes.", "RATE_LIMITED", 429)
    for key, _ in keys:
        _sends[key].append(now)


def _deliver(email: str, code: str) -> None:
    try:
        email_service.send_code(email, code, CODE_TTL_SECONDS // 60)
    except Exception as e:  # log the reason for the developer, keep the reply generic
        print(f"[email] could not send verification code: {type(e).__name__}: {e}")
        raise OtpError("We could not send the email. Check the address and try again.", "EMAIL_FAILED", 502)


def create(email: str, client: str, payload: Dict[str, Any]) -> str:
    """Emails a new code and returns the pending_id that must accompany it."""
    with _lock:
        now = time.time()
        for key in [k for k, v in _pending.items() if v["expires"] < now]:
            _pending.pop(key, None)
        _reserve_send(email, client)
    pending_id, code = secrets.token_urlsafe(24), f"{secrets.randbelow(10**6):06d}"
    _deliver(email, code)
    _pending[pending_id] = {
        "email": email, "hash": _hash(pending_id, code), "payload": payload,
        "expires": time.time() + CODE_TTL_SECONDS, "sent_at": time.time(), "attempts": 0,
    }
    return pending_id


def resend(pending_id: str, client: str) -> str:
    """Sends a fresh code (the old one stops working) and returns the address."""
    with _lock:
        item = _get(pending_id)
        wait = int(RESEND_COOLDOWN_SECONDS - (time.time() - item["sent_at"]))
        if wait > 0:
            raise OtpError(f"Please wait {wait} seconds before asking for another code.", "RESEND_TOO_SOON", 429)
        _reserve_send(item["email"], client)
        item["sent_at"] = time.time()
    code = f"{secrets.randbelow(10**6):06d}"
    _deliver(item["email"], code)
    item.update(hash=_hash(pending_id, code), expires=time.time() + CODE_TTL_SECONDS, attempts=0)
    return item["email"]


def _get(pending_id: str) -> Dict[str, Any]:
    item = _pending.get(pending_id)
    if not item or item["expires"] < time.time():
        _pending.pop(pending_id, None)
        raise OtpError("That code has expired. Please start again.", "CODE_EXPIRED", 410)
    return item


def verify(pending_id: str, code: str) -> Tuple[str, Dict[str, Any]]:
    """Returns (email, payload) for a correct code. A code works only once."""
    with _lock:
        item = _get(pending_id)
        if not hmac.compare_digest(item["hash"], _hash(pending_id, code)):
            item["attempts"] += 1
            if item["attempts"] >= MAX_ATTEMPTS:
                _pending.pop(pending_id, None)
                raise OtpError("Too many wrong codes. Please start again.", "CODE_EXPIRED", 410)
            raise OtpError("That code is not correct.", "WRONG_CODE", 400)
        _pending.pop(pending_id, None)
        return item["email"], item["payload"]

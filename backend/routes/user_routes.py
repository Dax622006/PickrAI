"""
backend/routes/user_routes.py
API endpoints for user management and personalized preferences.
"""

import time
from typing import Dict, List

from flask import Blueprint, request, session
from backend import admin_auth
from backend.utils.auth import owner_error
from backend.services import email_service, otp_service
from backend.services.user_service import UserService, UsernameTakenError, EmailTakenError, RESERVED_USERNAMES
from werkzeug.security import generate_password_hash
from backend.utils.validation import validate_user_preferences
from backend.utils.responses import success_response, error_response

user_bp = Blueprint("users", __name__)


USER_SESSION_KEY = "user_id"
_MAX_FAILURES, _WINDOW = 8, 10 * 60
_failures: Dict[str, List[float]] = {}


def _rate_wait() -> int:
    """Seconds the caller must wait after too many failed logins (0 = may try)."""
    key, now = request.remote_addr or "unknown", time.time()
    recent = [t for t in _failures.get(key, []) if now - t < _WINDOW]
    _failures[key] = recent
    return int(_WINDOW - (now - recent[0])) + 1 if len(recent) >= _MAX_FAILURES else 0


def _json_body():
    if not request.is_json:
        return None, error_response("Request content-type must be application/json.", code="INVALID_CONTENT_TYPE", status_code=400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, error_response("Valid JSON payload required.", code="INVALID_JSON", status_code=400)
    return data, None


def _start_user_session(user):
    admin_auth.end_session()          # a browser is either an admin or a user, never both
    session[USER_SESSION_KEY] = user["user_id"]
    session.permanent = True


def _client():
    return request.remote_addr or "unknown"


def _username_taken():
    return error_response("Username already exists. Please choose a different one.", code="USERNAME_TAKEN", status_code=409)


def _email_taken():
    return error_response("That email is already used by another account.", code="EMAIL_TAKEN", status_code=409)


def _otp_failed(e):
    return error_response(e.message, code=e.code, status_code=e.status)


def _mask(email):
    name, _, domain = email.partition("@")
    return f"{name[:2]}{'*' * max(len(name) - 2, 1)}@{domain}"


def _send_code(email, payload):
    """Emails a code. Nobody is signed in until it comes back to /users/verify."""
    try:
        pending_id = otp_service.create(email, _client(), payload)
    except otp_service.OtpError as e:
        return _otp_failed(e)
    return success_response(verification_required=True, pending_id=pending_id, email=_mask(email), status_code=202)


@user_bp.route("/users/register", methods=["POST"])
def register():
    """
    POST /api/users/register
    Body: {"username": "alice", "password": "secret1", "email": "a@b.com"}
    With email verification on: emails a code (202) and creates the account after /users/verify.
    With it off: creates the account (password stored hashed) and signs the user in (201).
    409 CONFLICT "Username already exists" when taken (case-insensitive).
    """
    data, err = _json_body()
    if err:
        return err
    username, password = data.get("username"), data.get("password")
    msg = UserService.validate_credentials(username, password)
    if msg:
        return error_response(msg, code="VALIDATION_ERROR", status_code=400)
    if email_service.is_enabled():
        email = UserService.normalize_email(data.get("email"))
        if not email:
            return error_response("Enter a valid email address.", code="VALIDATION_ERROR", status_code=400)
        clean = username.strip()
        if clean.lower() in RESERVED_USERNAMES or UserService.username_exists(clean):
            return _username_taken()
        if UserService.email_exists(email):
            return _email_taken()
        return _send_code(email, {"purpose": "register", "username": clean, "password_hash": generate_password_hash(password)})
    try:
        user = UserService.register(username, password)
    except UsernameTakenError:
        return _username_taken()
    except Exception as e:
        return error_response(f"Failed to create account: {e}", code="DATABASE_ERROR", status_code=500)
    _start_user_session(user)
    return success_response(user=user, role="user", status_code=201)


@user_bp.route("/users/login", methods=["POST"])
def login():
    """
    POST /api/users/login   Body: {"username": "...", "password": "..."}
    * Administrator credentials start an admin session  -> {"role": "admin", "redirect": "/admin"}
    * Registered users get a user session               -> {"role": "user", "user": {...}}
    """
    data, err = _json_body()
    if err:
        return err
    wait = _rate_wait()
    if wait:
        resp, status = error_response("Too many failed attempts. Please try again later.", code="RATE_LIMITED", status_code=429)
        resp.headers["Retry-After"] = str(wait)
        return resp, status
    username, password = data.get("username"), data.get("password")
    if not isinstance(username, str) or not isinstance(password, str) or not username.strip() or not password:
        return error_response("Enter your username and password.", code="VALIDATION_ERROR", status_code=400)

    # Administrator signs in from the same form.
    if admin_auth.verify_credentials(username.strip(), password):
        admin_auth.clear_failures()
        _failures.pop(request.remote_addr or "unknown", None)
        admin_auth.start_session()
        return success_response(role="admin", redirect="/admin")

    user = UserService.authenticate(username, password)
    if not user:
        _failures.setdefault(request.remote_addr or "unknown", []).append(time.time())
        return error_response("Invalid username or password.", code="INVALID_CREDENTIALS", status_code=401)
    _failures.pop(request.remote_addr or "unknown", None)
    if email_service.is_enabled():
        payload = {"purpose": "login", "user_id": user["user_id"]}
        email = user.get("email")
        if not email:   # account made before verification: add and verify an address first
            if not data.get("email"):
                return success_response(email_required=True)
            email = UserService.normalize_email(data.get("email"))
            if not email:
                return error_response("Enter a valid email address.", code="VALIDATION_ERROR", status_code=400)
            if UserService.email_exists(email):
                return _email_taken()
            payload["purpose"] = "add_email"
        return _send_code(email, payload)
    _start_user_session(user)
    return success_response(user=user, role="user")


@user_bp.route("/users/verify", methods=["POST"])
def verify_code():
    """POST /api/users/verify  Body: {"pending_id": "...", "code": "123456"}"""
    data, err = _json_body()
    if err:
        return err
    pending_id, code = data.get("pending_id"), data.get("code")
    if not isinstance(pending_id, str) or not isinstance(code, str) or not code.strip():
        return error_response("Enter the 6-digit code.", code="VALIDATION_ERROR", status_code=400)
    try:
        email, payload = otp_service.verify(pending_id, code.strip())
        if payload["purpose"] == "register":
            user = UserService.register_hashed(payload["username"], payload["password_hash"], email)
        else:
            if payload["purpose"] == "add_email":
                UserService.set_email(payload["user_id"], email)
            user = UserService.get_user(payload["user_id"])
    except otp_service.OtpError as e:
        return _otp_failed(e)
    except UsernameTakenError:
        return _username_taken()
    except EmailTakenError:
        return _email_taken()
    if not user:
        return error_response("That account no longer exists.", code="NOT_FOUND", status_code=404)
    _start_user_session(user)
    created = payload["purpose"] == "register"
    return success_response(user=user, role="user", status_code=201 if created else 200)


@user_bp.route("/users/resend", methods=["POST"])
def resend_code():
    """POST /api/users/resend  Body: {"pending_id": "..."}"""
    data, err = _json_body()
    if err:
        return err
    try:
        email = otp_service.resend(str(data.get("pending_id") or ""), _client())
    except otp_service.OtpError as e:
        return _otp_failed(e)
    return success_response(email=_mask(email))


@user_bp.route("/users/logout", methods=["POST"])
def logout():
    session.pop(USER_SESSION_KEY, None)
    return success_response(authenticated=False)


@user_bp.route("/users/me", methods=["GET"])
def me():
    """Returns the signed-in user (401 when the session is missing or the account was deleted)."""
    uid = session.get(USER_SESSION_KEY)
    user = UserService.get_user(uid) if uid else None
    if not user:
        session.pop(USER_SESSION_KEY, None)
        return error_response("Not signed in.", code="UNAUTHORIZED", status_code=401)
    return success_response(user=user)


@user_bp.route("/users/username-available", methods=["GET"])
def username_available():
    """GET /api/users/username-available?username=alice -> {"available": bool}"""
    name = (request.args.get("username") or "").strip()
    if UserService.validate_credentials(name, "x" * 6):
        return success_response(available=False, valid=False)
    taken = name.lower() in RESERVED_USERNAMES or UserService.username_exists(name)
    return success_response(available=not taken, valid=True)


@user_bp.route("/users/<int:user_id>", methods=["GET"])
def get_user(user_id: int):
    """
    GET /api/users/<user_id>
    Retrieves user profile.
    """
    try:
        user = UserService.get_user(user_id)
        if not user:
            return error_response(
                message=f"User with ID {user_id} not found.",
                code="NOT_FOUND",
                status_code=404
            )
        if session.get(USER_SESSION_KEY) != user_id:
            user.pop("email", None)          # an address is visible only to its owner
        return success_response(user=user)
    except Exception as e:
        return error_response(
            message=f"Failed to retrieve user: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@user_bp.route("/users/<int:user_id>/preferences", methods=["GET"])
def get_preferences(user_id: int):
    """
    GET /api/users/<user_id>/preferences
    Retrieves stored preferences for a user.
    """
    denied = owner_error(user_id)
    if denied:
        return denied

    try:
        user = UserService.get_user(user_id)
        if not user:
            return error_response(
                message=f"User with ID {user_id} not found.",
                code="NOT_FOUND",
                status_code=404
            )

        prefs = UserService.get_preferences(user_id)
        return success_response(preferences=prefs or {})
    except Exception as e:
        return error_response(
            message=f"Failed to retrieve preferences: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@user_bp.route("/users/<int:user_id>/preferences", methods=["PUT"])
def update_preferences(user_id: int):
    """
    PUT /api/users/<user_id>/preferences
    Updates preferences for a user.
    """
    denied = owner_error(user_id)
    if denied:
        return denied

    if not request.is_json:
        return error_response(
            message="Request content-type must be application/json.",
            code="INVALID_CONTENT_TYPE",
            status_code=400
        )

    user = UserService.get_user(user_id)
    if not user:
        return error_response(
            message=f"User with ID {user_id} not found.",
            code="NOT_FOUND",
            status_code=404
        )

    data = request.get_json(silent=True)
    if not data or not isinstance(data, dict):
        return error_response(
            message="Valid JSON payload required.",
            code="INVALID_JSON",
            status_code=400
        )

    is_valid, err_msg, cleaned_data = validate_user_preferences(data)
    if not is_valid:
        return error_response(
            message=err_msg or "Invalid preferences payload.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    try:
        UserService.update_preferences(user_id, cleaned_data)
        updated = UserService.get_preferences(user_id)
        return success_response(
            message="Preferences successfully updated.",
            preferences=updated
        )
    except Exception as e:
        return error_response(
            message=f"Failed to update preferences: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )

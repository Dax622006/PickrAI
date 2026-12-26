"""
backend/services/user_service.py
Service layer handling user profiles, preferences, saved bookmarks,
and feedback submissions.
"""

import re
import sqlite3
from typing import Any, Dict, List, Optional
from werkzeug.security import check_password_hash, generate_password_hash
from database.database import execute_insert, execute_one, execute_query
from database.queries import (
    get_user_preferences,
    save_user_preferences,
    save_tool,
    remove_saved_tool,
    get_saved_tools,
    save_feedback,
    get_feedback_for_tool,
    get_tool_by_id
)


_DUMMY_HASH = generate_password_hash("not-a-real-password")
USERNAME_RE = re.compile(r"^[A-Za-z0-9_.-]{3,30}$")
MIN_PASSWORD_LEN = 6
MAX_PASSWORD_LEN = 128
PUBLIC_COLUMNS = "user_id, name, email, username, created_at"   # never includes password_hash
RESERVED_USERNAMES = {"admin", "administrator", "root"}
EMAIL_RE = re.compile(r"^[^@\s<>,;:\"]+@[^@\s<>,;:\"]+\.[A-Za-z]{2,}$")


class EmailTakenError(Exception):
    """Raised when an email address already belongs to another account."""


class UsernameTakenError(Exception):
    """Raised when a username is already registered."""


class UserService:
    """Service layer for user operations, preferences, saved tools, and feedback."""

    @staticmethod
    def validate_credentials(username: Any, password: Any) -> Optional[str]:
        """Returns an error message, or None when the username/password are acceptable."""
        if not isinstance(username, str) or not USERNAME_RE.match(username.strip()):
            return "Username must be 3-30 characters: letters, numbers, dot, dash or underscore."
        if not isinstance(password, str) or len(password) < MIN_PASSWORD_LEN:
            return f"Password must be at least {MIN_PASSWORD_LEN} characters."
        if len(password) > MAX_PASSWORD_LEN:
            return f"Password must be at most {MAX_PASSWORD_LEN} characters."
        return None

    @staticmethod
    def register(username: str, password: str) -> Dict[str, Any]:
        """
        Creates an account. The password is stored only as a salted hash.
        Raises UsernameTakenError if the username exists (case-insensitive);
        the UNIQUE index in the database is the final guard against races.
        """
        return UserService.register_hashed(username.strip(), generate_password_hash(password))

    @staticmethod
    def register_hashed(username: str, password_hash: str, email: Optional[str] = None) -> Dict[str, Any]:
        """Creates an account from an already hashed password (and a verified email, if any)."""
        if username.lower() in RESERVED_USERNAMES or UserService.username_exists(username):
            raise UsernameTakenError(username)
        if email and UserService.email_exists(email):
            raise EmailTakenError(email)
        try:
            user_id = execute_insert(
                "INSERT INTO users (name, username, password_hash, email) VALUES (?, ?, ?, ?)",
                (username, username, password_hash, email),
            )
        except sqlite3.IntegrityError as e:
            if "username" in str(e).lower():
                raise UsernameTakenError(username)
            if "email" in str(e).lower():
                raise EmailTakenError(email)
            raise
        return UserService.get_user(user_id)

    @staticmethod
    def normalize_email(email: Any) -> Optional[str]:
        """Returns the cleaned lower-case address, or None when it is not acceptable."""
        if not isinstance(email, str):
            return None
        clean = email.strip().lower()
        return clean if len(clean) <= 254 and EMAIL_RE.match(clean) else None

    @staticmethod
    def email_exists(email: str) -> bool:
        return execute_one("SELECT 1 AS x FROM users WHERE lower(email) = ?", (email.lower(),)) is not None

    @staticmethod
    def set_email(user_id: int, email: str) -> None:
        if UserService.email_exists(email):
            raise EmailTakenError(email)
        try:
            execute_query("UPDATE users SET email = ?, updated_at = CURRENT_TIMESTAMP WHERE user_id = ?", (email, user_id))
        except sqlite3.IntegrityError:
            raise EmailTakenError(email)

    @staticmethod
    def username_exists(username: str) -> bool:
        row = execute_one("SELECT 1 AS x FROM users WHERE username = ?", (username.strip(),))
        return row is not None

    @staticmethod
    def authenticate(username: str, password: str) -> Optional[Dict[str, Any]]:
        """Returns the public user record when the credentials are right, else None."""
        row = execute_one("SELECT user_id, password_hash FROM users WHERE username = ?", (username.strip(),))
        # Always run one hash check so response time doesn't reveal whether the username exists.
        stored = row["password_hash"] if row and row["password_hash"] else _DUMMY_HASH
        ok = check_password_hash(stored, password)
        if row and row["password_hash"] and ok:
            return UserService.get_user(row["user_id"])
        return None

    @staticmethod
    def create_user(name: str, email: Optional[str] = None) -> Dict[str, Any]:
        """Creates a new user record."""
        clean_name = name.strip()
        clean_email = email.strip() if email else None

        sql = "INSERT INTO users (name, email) VALUES (?, ?)"
        user_id = execute_insert(sql, (clean_name, clean_email))
        return {
            "user_id": user_id,
            "name": clean_name,
            "email": clean_email
        }

    @staticmethod
    def get_user(user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieves a user by user_id."""
        return execute_one(f"SELECT {PUBLIC_COLUMNS} FROM users WHERE user_id = ?", (user_id,))

    @staticmethod
    def get_preferences(user_id: int) -> Optional[Dict[str, Any]]:
        """Retrieves user preferences."""
        return get_user_preferences(user_id)

    @staticmethod
    def update_preferences(user_id: int, pref_data: Dict[str, Any]) -> int:
        """Saves or updates user preferences."""
        return save_user_preferences(
            user_id=user_id,
            preferred_pricing=pref_data.get("preferred_pricing"),
            preferred_difficulty=pref_data.get("preferred_difficulty"),
            preferred_platform=pref_data.get("preferred_platform"),
            preferred_categories=pref_data.get("preferred_categories"),
            preferred_input_types=pref_data.get("preferred_input_types"),
            preferred_output_types=pref_data.get("preferred_output_types")
        )

    @staticmethod
    def bookmark_tool(user_id: int, tool_id: int) -> Dict[str, Any]:
        """
        Saves/bookmarks a tool for a user.
        Returns status indicating if saved or already existed.
        """
        tool = get_tool_by_id(tool_id)
        if not tool:
            return {"status": "not_found", "message": f"Tool with ID {tool_id} not found."}

        user = UserService.get_user(user_id)
        if not user:
            return {"status": "user_not_found", "message": f"User with ID {user_id} not found."}

        added = save_tool(user_id, tool_id)
        if added:
            return {"status": "success", "message": "Tool successfully saved."}
        else:
            return {"status": "duplicate", "message": "Tool is already saved in bookmarks."}

    @staticmethod
    def unbookmark_tool(user_id: int, tool_id: int) -> bool:
        """Removes a saved tool bookmark."""
        return remove_saved_tool(user_id, tool_id)

    @staticmethod
    def list_saved_tools(user_id: int) -> List[Dict[str, Any]]:
        """Retrieves all bookmarked tools for a user."""
        return get_saved_tools(user_id)

    @staticmethod
    def record_feedback(
        tool_id: int,
        rating: Optional[int] = None,
        helpful: Optional[int] = None,
        comment: Optional[str] = None,
        user_id: Optional[int] = None,
        session_id: Optional[int] = None
    ) -> Optional[int]:
        """
        Records user feedback for a tool/recommendation session.
        """
        tool = get_tool_by_id(tool_id)
        if not tool:
            return None

        return save_feedback(
            tool_id=tool_id,
            rating=rating,
            helpful=helpful,
            comment=comment,
            user_id=user_id,
            session_id=session_id
        )

    @staticmethod
    def get_tool_feedback(tool_id: int) -> Optional[List[Dict[str, Any]]]:
        """Retrieves feedback entries for a tool."""
        tool = get_tool_by_id(tool_id)
        if not tool:
            return None
        return get_feedback_for_tool(tool_id)

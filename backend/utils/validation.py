"""
backend/utils/validation.py
Input validation helpers for request parameters and JSON payloads.
Prevents bad data from reaching the service, ML, and database layers.
"""

from typing import Any, Dict, List, Optional, Tuple

VALID_PRICING_TYPES = {"Free", "Freemium", "Paid", "Free Trial"}
VALID_DIFFICULTIES = {"Easy", "Medium", "Hard"}


def parse_int(value: Any, default: Optional[int] = None) -> Optional[int]:
    """Safely parses a value to an integer, returning default if invalid."""
    if value is None:
        return default
    try:
        return int(value)
    except (ValueError, TypeError):
        return default


def validate_recommendation_request(data: Any) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """
    Validates payload for POST /api/recommend.
    Returns: (is_valid, error_message, cleaned_data)
    """
    if not isinstance(data, dict):
        return False, "Request body must be a valid JSON object.", None

    task = data.get("task")
    if task is None:
        return False, "Task description is required.", None
    if not isinstance(task, str) or not task.strip():
        return False, "Task description must be a non-empty string.", None
    if len(task.strip()) > 3000:
        return False, "Task description is too long (maximum 3000 characters).", None

    # top_k validation
    top_k_raw = data.get("top_k", 3)
    try:
        top_k = int(top_k_raw)
        if top_k < 1 or top_k > 50:
            return False, "top_k must be an integer between 1 and 50.", None
    except (ValueError, TypeError):
        return False, "top_k must be a valid integer.", None

    # user_id validation
    user_id = None
    if "user_id" in data and data["user_id"] is not None:
        try:
            user_id = int(data["user_id"])
            if user_id <= 0:
                return False, "user_id must be a positive integer.", None
        except (ValueError, TypeError):
            return False, "user_id must be a valid integer.", None

    # filters validation
    raw_filters = data.get("filters")
    filters = {}
    if raw_filters is not None:
        if not isinstance(raw_filters, dict):
            return False, "filters must be a JSON object/dictionary.", None

        # free_only
        if "free_only" in raw_filters and raw_filters["free_only"] is not None:
            filters["free_only"] = bool(raw_filters["free_only"])

        # difficulty
        diff = raw_filters.get("difficulty")
        if diff is not None and str(diff).strip():
            diff_title = str(diff).strip().capitalize()
            if diff_title not in VALID_DIFFICULTIES:
                return False, f"difficulty must be one of: {', '.join(sorted(VALID_DIFFICULTIES))}", None
            filters["difficulty"] = diff_title

        # pricing
        pricing = raw_filters.get("pricing")
        if pricing is not None and str(pricing).strip():
            pricing_title = str(pricing).strip().title()
            if pricing_title not in VALID_PRICING_TYPES:
                return False, f"pricing must be one of: {', '.join(sorted(VALID_PRICING_TYPES))}", None
            filters["pricing"] = pricing_title

        # category
        cat = raw_filters.get("category")
        if cat is not None and str(cat).strip():
            filters["category"] = str(cat).strip()

        # platform
        platform = raw_filters.get("platform")
        if platform is not None and str(platform).strip():
            filters["platform"] = str(platform).strip()

    cleaned = {
        "task": task.strip(),
        "filters": filters if filters else None,
        "top_k": top_k,
        "user_id": user_id
    }
    return True, None, cleaned


def validate_feedback_request(data: Any) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """
    Validates payload for POST /api/feedback.
    """
    if not isinstance(data, dict):
        return False, "Request body must be a valid JSON object.", None

    tool_id = data.get("tool_id")
    if tool_id is None:
        return False, "tool_id is required.", None
    try:
        tool_id = int(tool_id)
        if tool_id <= 0:
            return False, "tool_id must be a positive integer.", None
    except (ValueError, TypeError):
        return False, "tool_id must be a valid integer.", None

    # rating validation
    rating = data.get("rating")
    if rating is not None:
        try:
            rating = int(rating)
            if rating < 1 or rating > 5:
                return False, "rating must be an integer between 1 and 5.", None
        except (ValueError, TypeError):
            return False, "rating must be an integer between 1 and 5.", None

    # helpful validation
    helpful = data.get("helpful")
    if helpful is not None:
        try:
            helpful = int(helpful)
            if helpful not in (0, 1):
                return False, "helpful must be 0 or 1.", None
        except (ValueError, TypeError):
            return False, "helpful must be 0 or 1.", None

    # comment validation
    comment = data.get("comment")
    if comment is not None:
        if not isinstance(comment, str):
            return False, "comment must be a string.", None
        comment = comment.strip()
        if len(comment) > 2000:
            return False, "comment is too long (maximum 2000 characters).", None

    user_id = parse_int(data.get("user_id"))
    session_id = parse_int(data.get("session_id"))

    if rating is None and helpful is None and not comment:
        return False, "At least one of rating (1-5), helpful (0/1), or comment must be provided.", None

    cleaned = {
        "tool_id": tool_id,
        "rating": rating,
        "helpful": helpful,
        "comment": comment,
        "user_id": user_id,
        "session_id": session_id
    }
    return True, None, cleaned


def validate_saved_tool_request(data: Any) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """
    Validates payload for POST /api/saved-tools.
    """
    if not isinstance(data, dict):
        return False, "Request body must be a valid JSON object.", None

    user_id = data.get("user_id")
    tool_id = data.get("tool_id")

    if user_id is None:
        return False, "user_id is required.", None
    if tool_id is None:
        return False, "tool_id is required.", None

    try:
        user_id = int(user_id)
        if user_id <= 0:
            return False, "user_id must be a positive integer.", None
    except (ValueError, TypeError):
        return False, "user_id must be a valid integer.", None

    try:
        tool_id = int(tool_id)
        if tool_id <= 0:
            return False, "tool_id must be a positive integer.", None
    except (ValueError, TypeError):
        return False, "tool_id must be a valid integer.", None

    return True, None, {"user_id": user_id, "tool_id": tool_id}


def validate_user_preferences(data: Any) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
    """
    Validates payload for PUT /api/users/<user_id>/preferences.
    """
    if not isinstance(data, dict):
        return False, "Request body must be a valid JSON object.", None

    diff = data.get("preferred_difficulty")
    if diff is not None and str(diff).strip():
        diff_title = str(diff).strip().capitalize()
        if diff_title not in VALID_DIFFICULTIES:
            return False, f"preferred_difficulty must be one of: {', '.join(sorted(VALID_DIFFICULTIES))}", None
        data["preferred_difficulty"] = diff_title

    pricing = data.get("preferred_pricing")
    if pricing is not None and str(pricing).strip():
        pricing_title = str(pricing).strip().title()
        if pricing_title not in VALID_PRICING_TYPES:
            return False, f"preferred_pricing must be one of: {', '.join(sorted(VALID_PRICING_TYPES))}", None
        data["preferred_pricing"] = pricing_title

    return True, None, data

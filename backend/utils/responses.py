"""
backend/utils/responses.py
Standardized JSON responses for all backend API endpoints.
Ensures consistency across success and error formats.
"""

from typing import Any, Dict, Optional, Tuple
from flask import jsonify, Response


def success_response(
    data: Optional[Any] = None,
    status_code: int = 200,
    **kwargs: Any
) -> Tuple[Response, int]:
    """
    Constructs a uniform JSON success response.
    
    Format:
    {
        "success": true,
        "data": <data>,
        ...extra_fields
    }
    """
    payload: Dict[str, Any] = {"success": True}
    if data is not None:
        payload["data"] = data
    for k, v in kwargs.items():
        payload[k] = v
    return jsonify(payload), status_code


def error_response(
    message: str,
    code: str = "ERROR",
    status_code: int = 400,
    details: Optional[Any] = None
) -> Tuple[Response, int]:
    """
    Constructs a uniform JSON error response.
    
    Format:
    {
        "success": false,
        "error": {
            "code": "<code>",
            "message": "<message>",
            "details": <details>
        }
    }
    """
    payload = {
        "success": False,
        "error": {
            "code": code,
            "message": message
        }
    }
    if details is not None:
        payload["error"]["details"] = details
    return jsonify(payload), status_code

"""
backend/routes/saved_tool_routes.py
API endpoints for bookmarking and managing saved AI tools.
"""

from flask import Blueprint, request
from backend.services.user_service import UserService
from backend.utils.auth import owner_error
from backend.utils.validation import validate_saved_tool_request, parse_int
from backend.utils.responses import success_response, error_response

saved_tool_bp = Blueprint("saved_tools", __name__)


@saved_tool_bp.route("/saved-tools", methods=["POST"])
def save_tool():
    """
    POST /api/saved-tools
    Bookmarks a tool for a user.
    Body: {"user_id": 1, "tool_id": 5}
    """
    if not request.is_json:
        return error_response(
            message="Request content-type must be application/json.",
            code="INVALID_CONTENT_TYPE",
            status_code=400
        )

    json_data = request.get_json(silent=True)
    if json_data is None:
        return error_response(
            message="Valid JSON payload required.",
            code="INVALID_JSON",
            status_code=400
        )

    is_valid, err_msg, cleaned_data = validate_saved_tool_request(json_data)
    if not is_valid:
        return error_response(
            message=err_msg or "Invalid saved tool request.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    user_id = cleaned_data["user_id"]
    tool_id = cleaned_data["tool_id"]

    denied = owner_error(user_id)
    if denied:
        return denied

    try:
        result = UserService.bookmark_tool(user_id=user_id, tool_id=tool_id)
        if result["status"] == "not_found":
            return error_response(
                message=result["message"],
                code="NOT_FOUND",
                status_code=404
            )
        if result["status"] == "user_not_found":
            return error_response(
                message=result["message"],
                code="NOT_FOUND",
                status_code=404
            )
        if result["status"] == "duplicate":
            return error_response(
                message=result["message"],
                code="CONFLICT",
                status_code=409
            )

        return success_response(
            message="Tool successfully saved.",
            user_id=user_id,
            tool_id=tool_id,
            status_code=201
        )
    except Exception as e:
        return error_response(
            message=f"Failed to save tool: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@saved_tool_bp.route("/saved-tools/<int:tool_id>", methods=["DELETE"])
def remove_saved_tool(tool_id: int):
    """
    DELETE /api/saved-tools/<tool_id>?user_id=1
    Removes a bookmarked tool.
    """
    user_id = parse_int(request.args.get("user_id"))
    if not user_id:
        # Check json body as fallback
        if request.is_json and request.get_json(silent=True):
            user_id = parse_int(request.get_json(silent=True).get("user_id"))

    if not user_id or user_id <= 0:
        return error_response(
            message="Query parameter 'user_id' is required and must be a positive integer.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    denied = owner_error(user_id)
    if denied:
        return denied

    try:
        removed = UserService.unbookmark_tool(user_id=user_id, tool_id=tool_id)
        if not removed:
            return error_response(
                message=f"Saved tool bookmark not found for user {user_id} and tool {tool_id}.",
                code="NOT_FOUND",
                status_code=404
            )

        return success_response(
            message="Tool successfully removed from saved bookmarks.",
            user_id=user_id,
            tool_id=tool_id
        )
    except Exception as e:
        return error_response(
            message=f"Failed to remove saved tool: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@saved_tool_bp.route("/saved-tools", methods=["GET"])
def get_saved_tools():
    """
    GET /api/saved-tools?user_id=1
    Retrieves all bookmarked tools for a user.
    """
    user_id = parse_int(request.args.get("user_id"))
    if not user_id or user_id <= 0:
        return error_response(
            message="Query parameter 'user_id' is required and must be a positive integer.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    denied = owner_error(user_id)
    if denied:
        return denied

    # Verify user exists
    user = UserService.get_user(user_id)
    if not user:
        return error_response(
            message=f"User with ID {user_id} not found.",
            code="NOT_FOUND",
            status_code=404
        )

    try:
        saved = UserService.list_saved_tools(user_id=user_id)
        return success_response(
            user_id=user_id,
            saved_tools=saved,
            count=len(saved)
        )
    except Exception as e:
        return error_response(
            message=f"Failed to retrieve saved tools: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )

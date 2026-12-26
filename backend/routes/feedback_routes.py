"""
backend/routes/feedback_routes.py
API endpoints for user feedback on AI recommendations and tools.
"""

from flask import Blueprint, request
from backend.services.user_service import UserService
from backend.utils.auth import owner_error
from backend.services.tool_service import ToolService
from backend.utils.validation import validate_feedback_request
from backend.utils.responses import success_response, error_response

feedback_bp = Blueprint("feedback", __name__)


@feedback_bp.route("/feedback", methods=["POST"])
def submit_feedback():
    """
    POST /api/feedback
    Records user feedback for a recommended tool.
    Body:
    {
        "user_id": 1,
        "session_id": 12,
        "tool_id": 5,
        "rating": 5,
        "helpful": 1,
        "comment": "Very useful recommendation"
    }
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

    is_valid, err_msg, cleaned_data = validate_feedback_request(json_data)
    if not is_valid:
        return error_response(
            message=err_msg or "Invalid feedback request.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    # Anonymous feedback is fine; signing it as somebody else is not.
    if cleaned_data["user_id"]:
        denied = owner_error(cleaned_data["user_id"])
        if denied:
            return denied

    # Check that tool exists
    tool = ToolService.get_tool_details(cleaned_data["tool_id"])
    if not tool:
        return error_response(
            message=f"Tool with ID {cleaned_data['tool_id']} not found.",
            code="NOT_FOUND",
            status_code=404
        )

    try:
        feedback_id = UserService.record_feedback(
            tool_id=cleaned_data["tool_id"],
            rating=cleaned_data["rating"],
            helpful=cleaned_data["helpful"],
            comment=cleaned_data["comment"],
            user_id=cleaned_data["user_id"],
            session_id=cleaned_data["session_id"]
        )
        return success_response(
            message="Feedback successfully submitted.",
            feedback_id=feedback_id,
            status_code=201
        )
    except Exception as e:
        return error_response(
            message=f"Failed to record feedback: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@feedback_bp.route("/tools/<int:tool_id>/feedback", methods=["GET"])
def tool_feedback(tool_id: int):
    """
    GET /api/tools/<tool_id>/feedback
    Retrieves feedback entries for a tool.
    """
    try:
        entries = UserService.get_tool_feedback(tool_id)
        if entries is None:
            return error_response(
                message=f"Tool with ID {tool_id} not found.",
                code="NOT_FOUND",
                status_code=404
            )
        return success_response(tool_id=tool_id, feedback=entries, count=len(entries))
    except Exception as e:
        return error_response(
            message=f"Failed to retrieve feedback: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )

"""
backend/routes/recommendation_routes.py
API endpoints for AI tool recommendations and recommendation history.
"""

from flask import Blueprint, request, session
from backend.services.recommendation_service import RecommendationService
from backend.utils.validation import validate_recommendation_request, parse_int
from backend.utils.responses import success_response, error_response

recommendation_bp = Blueprint("recommendation", __name__)


@recommendation_bp.route("/recommend", methods=["POST"])
def recommend():
    """
    POST /api/recommend
    Accepts natural-language task requirements, filters, and optional user profile.
    Returns explainable AI tool recommendations ranked by multi-factor score.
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
            message="Malformed JSON in request body.",
            code="INVALID_JSON",
            status_code=400
        )

    is_valid, err_msg, cleaned_data = validate_recommendation_request(json_data)
    if not is_valid:
        return error_response(
            message=err_msg or "Invalid recommendation request.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    try:
        results = RecommendationService.get_recommendations(
            task=cleaned_data["task"],
            filters=cleaned_data["filters"],
            top_k=cleaned_data["top_k"],
            # record it against an account only when that account is signed in
            user_id=cleaned_data["user_id"] if session.get("user_id") == cleaned_data["user_id"] else None
        )
        return success_response(
            query=results["query"],
            session_id=results["session_id"],
            recommendations=results["recommendations"]
        )
    except Exception as e:
        return error_response(
            message=f"Recommendation engine error: {str(e)}",
            code="RECOMMENDATION_FAILURE",
            status_code=500
        )


@recommendation_bp.route("/history", methods=["GET"])
def history():
    """
    GET /api/history?user_id=1&limit=20
    Retrieves previous recommendation sessions with item counts.
    """
    user_id = parse_int(request.args.get("user_id"))
    limit = parse_int(request.args.get("limit"), default=20)
    if limit is not None and (limit < 1 or limit > 100):
        limit = 20

    try:
        sessions = RecommendationService.get_history(user_id=user_id, limit=limit)
        return success_response(history=sessions)
    except Exception as e:
        return error_response(
            message=f"Failed to retrieve history: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@recommendation_bp.route("/history/<int:session_id>", methods=["GET"])
def history_session_details(session_id: int):
    """
    GET /api/history/<session_id>
    Retrieves detailed breakdown of a recommendation session and its items.
    """
    try:
        session = RecommendationService.get_session_details(session_id)
        if not session:
            return error_response(
                message=f"Recommendation session {session_id} not found.",
                code="NOT_FOUND",
                status_code=404
            )
        return success_response(data=session)
    except Exception as e:
        return error_response(
            message=f"Failed to retrieve session details: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )

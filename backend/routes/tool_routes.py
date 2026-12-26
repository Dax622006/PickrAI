"""
backend/routes/tool_routes.py
API endpoints for tool listing, filtering, search, individual tool details,
alternatives/similar tools, and tool comparison.
"""

from typing import List
from flask import Blueprint, request
from backend.services.tool_service import ToolService
from backend.services.recommendation_service import RecommendationService
from backend.utils.validation import parse_int
from backend.utils.responses import success_response, error_response

tool_bp = Blueprint("tools", __name__)


@tool_bp.route("/tools", methods=["GET"])
def list_tools():
    """
    GET /api/tools
    Query parameters:
    - category: Filter by primary category
    - subcategory: Filter by subcategory
    - pricing: Filter by pricing type (Free, Freemium, Paid, Free Trial)
    - difficulty: Filter by difficulty (Easy, Medium, Hard)
    - platform: Filter by platform (e.g. Web, Windows)
    - capability: Filter by capability flag (e.g. file_analysis, web_search)
    - search / q: Multi-attribute keyword search
    - limit: Pagination limit
    - offset: Pagination offset
    """
    category = request.args.get("category")
    subcategory = request.args.get("subcategory")
    pricing = request.args.get("pricing")
    difficulty = request.args.get("difficulty")
    platform = request.args.get("platform")
    capability = request.args.get("capability")
    search_query = request.args.get("search") or request.args.get("q")

    limit = parse_int(request.args.get("limit"))
    offset = parse_int(request.args.get("offset"), default=0) or 0

    try:
        tools = ToolService.list_tools(
            category=category,
            subcategory=subcategory,
            pricing=pricing,
            difficulty=difficulty,
            platform=platform,
            capability=capability,
            search=search_query,
            limit=limit,
            offset=offset
        )
        return success_response(tools=tools, count=len(tools))
    except Exception as e:
        return error_response(
            message=f"Failed to retrieve tools: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@tool_bp.route("/tools/search", methods=["GET"])
def search():
    """
    GET /api/tools/search?q=<query>
    Searches AI tools across all textual attributes.
    """
    query = request.args.get("q") or request.args.get("query")
    if not query or not query.strip():
        return error_response(
            message="Search query parameter 'q' is required and must not be empty.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    try:
        results = ToolService.search(query.strip())
        return success_response(query=query.strip(), tools=results, count=len(results))
    except Exception as e:
        return error_response(
            message=f"Search failed: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@tool_bp.route("/tools/<int:tool_id>", methods=["GET"])
def tool_details(tool_id: int):
    """
    GET /api/tools/<tool_id>
    Retrieves complete metadata for a specific tool.
    """
    try:
        tool = ToolService.get_tool_details(tool_id)
        if not tool:
            return error_response(
                message=f"Tool with ID {tool_id} not found.",
                code="NOT_FOUND",
                status_code=404
            )
        return success_response(tool=tool)
    except Exception as e:
        return error_response(
            message=f"Failed to retrieve tool details: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )


@tool_bp.route("/tools/<int:tool_id>/alternatives", methods=["GET"])
def tool_alternatives(tool_id: int):
    """
    GET /api/tools/<tool_id>/alternatives?limit=3
    Returns alternative tools computed using Member 2's similarity engine.
    """
    limit = parse_int(request.args.get("limit"), default=3)
    if limit is not None and (limit < 1 or limit > 20):
        limit = 3

    try:
        alternatives = RecommendationService.get_alternatives(tool_id, limit=limit)
        if alternatives is None:
            return error_response(
                message=f"Tool with ID {tool_id} not found.",
                code="NOT_FOUND",
                status_code=404
            )
        return success_response(tool_id=tool_id, alternatives=alternatives)
    except Exception as e:
        return error_response(
            message=f"Failed to find alternatives: {str(e)}",
            code="SIMILARITY_ERROR",
            status_code=500
        )


@tool_bp.route("/compare", methods=["GET"])
def compare():
    """
    GET /api/compare?ids=1,2,3
    Compares selected tools side-by-side using database specifications.
    """
    ids_param = request.args.get("ids")
    if not ids_param or not ids_param.strip():
        return error_response(
            message="Query parameter 'ids' is required (comma-separated list of tool IDs, e.g. ids=1,2,3).",
            code="VALIDATION_ERROR",
            status_code=400
        )

    raw_ids = ids_param.split(",")
    tool_ids: List[int] = []
    for raw in raw_ids:
        tid = parse_int(raw.strip())
        if tid is None or tid <= 0:
            return error_response(
                message=f"Invalid tool ID '{raw.strip()}'. All IDs must be positive integers.",
                code="VALIDATION_ERROR",
                status_code=400
            )
        if tid not in tool_ids:
            tool_ids.append(tid)

    if len(tool_ids) < 2:
        return error_response(
            message="Comparison requires at least 2 distinct tool IDs.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    if len(tool_ids) > 10:
        return error_response(
            message="Cannot compare more than 10 tools simultaneously.",
            code="VALIDATION_ERROR",
            status_code=400
        )

    try:
        compared = ToolService.compare_tools(tool_ids)
        return success_response(tools=compared, count=len(compared))
    except Exception as e:
        return error_response(
            message=f"Failed to compare tools: {str(e)}",
            code="DATABASE_ERROR",
            status_code=500
        )

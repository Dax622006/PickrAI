"""
backend/routes/analytics_routes.py
API endpoints for project analytics, dashboard KPIs, and usage insights.
Directly interfaces with Member 1's database/analytics.py module.
"""

from flask import Blueprint
from database.analytics import (
    get_dashboard_summary,
    get_total_tools,
    get_tools_by_category_breakdown,
    get_pricing_distribution,
    get_average_tool_rating,
    get_capability_distribution,
    get_most_recommended_tools,
    get_most_saved_tools,
    get_most_common_task_categories,
    get_average_recommendation_score,
    get_feedback_distribution,
    get_recommendation_count_over_time
)
from backend.utils.responses import success_response, error_response

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/analytics", methods=["GET"])
def get_analytics():
    """
    GET /api/analytics
    Returns project KPIs and metric distributions for administrative dashboard.
    """
    try:
        dashboard = get_dashboard_summary()
        pricing = get_pricing_distribution()
        feedback = get_feedback_distribution()

        analytics_data = {
            "summary": dashboard.get("kpis", {}),
            "category_distribution": get_tools_by_category_breakdown(),
            "pricing_distribution": pricing,
            "capability_distribution": get_capability_distribution(),
            "most_recommended_tools": get_most_recommended_tools(5),
            "most_saved_tools": get_most_saved_tools(5),
            "most_common_task_categories": get_most_common_task_categories(5),
            "average_recommendation_score": get_average_recommendation_score(),
            "feedback_metrics": feedback,
            "recommendation_trend": get_recommendation_count_over_time()
        }

        return success_response(analytics=analytics_data)
    except Exception as e:
        return error_response(
            message=f"Failed to compile analytics: {str(e)}",
            code="ANALYTICS_ERROR",
            status_code=500
        )

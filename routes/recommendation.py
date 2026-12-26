"""
routes/recommendation.py
Legacy wrapper delegating to backend.routes.recommendation_routes.
"""

from backend.routes.recommendation_routes import (
    recommendation_bp,
    recommend,
    history,
    history_session_details
)

__all__ = ["recommendation_bp", "recommend", "history", "history_session_details"]

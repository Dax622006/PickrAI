"""
routes/feedback.py
Legacy wrapper delegating to backend.routes.feedback_routes.
"""

from backend.routes.feedback_routes import (
    feedback_bp,
    submit_feedback,
    tool_feedback
)

__all__ = ["feedback_bp", "submit_feedback", "tool_feedback"]

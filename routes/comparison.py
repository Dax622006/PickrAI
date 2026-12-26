"""
routes/comparison.py
Legacy wrapper delegating to backend.routes.tool_routes.
"""

from backend.routes.tool_routes import (
    tool_bp,
    compare,
    tool_alternatives
)

__all__ = ["tool_bp", "compare", "tool_alternatives"]

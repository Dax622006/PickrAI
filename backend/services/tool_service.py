"""
backend/services/tool_service.py
Service layer handling AI tool retrieval, multi-attribute filtering,
search, detailed metadata extraction, and tool comparison.
"""

from typing import Any, Dict, List, Optional
from database.database import execute_query
from database.queries import (
    get_all_tools,
    get_tool_by_id,
    search_tools,
    get_tool_features,
    get_top_rated_tools
)


class ToolService:
    """Service layer for tool management and queries."""

    @staticmethod
    def list_tools(
        category: Optional[str] = None,
        subcategory: Optional[str] = None,
        pricing: Optional[str] = None,
        difficulty: Optional[str] = None,
        platform: Optional[str] = None,
        capability: Optional[str] = None,
        search: Optional[str] = None,
        limit: Optional[int] = None,
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        Retrieves tools with flexible, parameterized multi-attribute filtering.
        """
        conditions: List[str] = []
        params: List[Any] = []

        if category:
            conditions.append("LOWER(category) = LOWER(?)")
            params.append(category.strip())

        if subcategory:
            conditions.append("LOWER(subcategory) = LOWER(?)")
            params.append(subcategory.strip())

        if pricing:
            if pricing.lower() == "free":
                conditions.append("(pricing_type = 'Free' OR free_plan = 1)")
            else:
                conditions.append("LOWER(pricing_type) = LOWER(?)")
                params.append(pricing.strip())

        if difficulty:
            conditions.append("LOWER(difficulty) = LOWER(?)")
            params.append(difficulty.strip())

        if platform:
            conditions.append("platform LIKE ?")
            params.append(f"%{platform.strip()}%")

        if capability:
            conditions.append("""
                tool_id IN (
                    SELECT tool_id FROM tool_features 
                    WHERE LOWER(feature_name) = LOWER(?) AND feature_score = 1
                )
            """)
            params.append(capability.strip())

        if search:
            clean_search = f"%{search.strip()}%"
            conditions.append("""
                (tool_name LIKE ? OR category LIKE ? OR subcategory LIKE ? 
                 OR description LIKE ? OR best_for LIKE ? OR search_text LIKE ?)
            """)
            params.extend([clean_search] * 6)

        if conditions:
            where_clause = " WHERE " + " AND ".join(conditions)
            sql = f"SELECT * FROM ai_tools {where_clause} ORDER BY rating DESC, tool_name ASC"
            if limit is not None:
                sql += " LIMIT ? OFFSET ?"
                params.extend([limit, offset])
            return execute_query(sql, params)

        return get_all_tools(limit=limit, offset=offset)

    @staticmethod
    def get_tool_details(tool_id: int) -> Optional[Dict[str, Any]]:
        """
        Retrieves complete information for a specific tool, including
        normalized capability features, parsed strengths, and limitations.
        """
        tool = get_tool_by_id(tool_id)
        if not tool:
            return None

        # Retrieve normalized capabilities from tool_features
        features = get_tool_features(tool_id)
        tool["capabilities"] = {
            f["feature_name"]: f["feature_score"] for f in features
        }
        tool["active_capabilities"] = [
            f["feature_name"] for f in features if f.get("feature_score") == 1
        ]

        # Parse comma-separated or string lists safely
        if isinstance(tool.get("strengths"), str) and tool["strengths"]:
            tool["strengths_list"] = [s.strip() for s in tool["strengths"].split(",") if s.strip()]
        else:
            tool["strengths_list"] = []

        if isinstance(tool.get("limitations"), str) and tool["limitations"]:
            tool["limitations_list"] = [l.strip() for l in tool["limitations"].split(",") if l.strip()]
        else:
            tool["limitations_list"] = []

        return tool

    @staticmethod
    def search(keyword: str) -> List[Dict[str, Any]]:
        """Performs multi-attribute keyword search across tools."""
        if not keyword or not keyword.strip():
            return []
        return search_tools(keyword.strip())

    @staticmethod
    def compare_tools(tool_ids: List[int]) -> List[Dict[str, Any]]:
        """
        Gathers comparable specifications and capabilities for the specified tool IDs.
        """
        comparison_results: List[Dict[str, Any]] = []
        for tid in tool_ids:
            tool_data = ToolService.get_tool_details(tid)
            if tool_data:
                comparison_results.append({
                    "tool_id": tool_data["tool_id"],
                    "tool_name": tool_data["tool_name"],
                    "category": tool_data.get("category"),
                    "subcategory": tool_data.get("subcategory"),
                    "rating": tool_data.get("rating"),
                    "pricing_type": tool_data.get("pricing_type"),
                    "free_plan": bool(tool_data.get("free_plan")),
                    "difficulty": tool_data.get("difficulty"),
                    "platform": tool_data.get("platform"),
                    "website": tool_data.get("website"),
                    "input_types": tool_data.get("input_types"),
                    "output_types": tool_data.get("output_types"),
                    "best_for": tool_data.get("best_for"),
                    "capabilities": tool_data.get("capabilities", {}),
                    "active_capabilities": tool_data.get("active_capabilities", []),
                    "strengths": tool_data.get("strengths_list", []),
                    "limitations": tool_data.get("limitations_list", [])
                })
        return comparison_results

    @staticmethod
    def get_top_rated(limit: int = 10) -> List[Dict[str, Any]]:
        """Returns highest rated tools."""
        return get_top_rated_tools(limit=limit)

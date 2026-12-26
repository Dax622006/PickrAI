"""
backend/services/recommendation_service.py
Integration service connecting Flask routes to Member 2's ML engine
and Member 1's database persistence layer.
"""

from typing import Any, Dict, List, Optional
from ml.recommender import recommend_tools, get_similar_tools, get_recommender
from database.queries import (
    save_recommendation,
    get_recommendation_history,
    get_recommendation_session_details,
    get_tool_by_id
)


class RecommendationService:
    """Service layer handling recommendations, session persistence, and ML integration."""

    @staticmethod
    def get_recommendations(
        task: str,
        filters: Optional[Dict[str, Any]] = None,
        top_k: int = 3,
        user_id: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Executes ML recommendation pipeline, saves recommendation session
        in the database, and returns formatted explainable results.
        """
        # Call Member 2's ML recommendation engine
        raw_results = recommend_tools(
            task_description=task,
            filters=filters,
            top_k=top_k,
            user_id=user_id
        )

        # Extract detected metadata from the recommender for session persistence
        detected_metadata = {}
        try:
            recommender = get_recommender()
            if recommender.extractor:
                extracted = recommender.extractor.extract(task)
                detected_metadata = {
                    "detected_category": extracted.get("primary_category"),
                    "detected_keywords": extracted.get("task_keywords", []),
                    "detected_input_type": extracted.get("detected_inputs", []),
                    "detected_output_type": extracted.get("detected_outputs", [])
                }
        except Exception:
            pass

        # Format recommendations with official website and multi-factor score breakdown
        formatted_recommendations: List[Dict[str, Any]] = []
        for idx, item in enumerate(raw_results, start=1):
            formatted_item = {
                "rank": item.get("rank", idx),
                "tool_id": item.get("tool_id"),
                "tool_name": item.get("tool_name"),
                "match_score": item.get("match_score", 0.0),
                "website": item.get("website", ""),
                "rating": item.get("rating", 0.0),
                "pricing_type": item.get("pricing_type", ""),
                "category": item.get("category", ""),
                "subcategory": item.get("subcategory", ""),
                "description": item.get("description", ""),
                "difficulty": item.get("difficulty", ""),
                "platform": item.get("platform", ""),
                "reasons": item.get("reasons", []),
                "score_breakdown": {
                    "nlp_score": item.get("nlp_score", 0.0),
                    "capability_score": item.get("capability_score", 0.0),
                    "task_fit_score": item.get("task_fit_score", 0.0),
                    "preference_score": item.get("preference_score", 0.0),
                    "rating_score": item.get("rating_score", 0.0),
                    "input_output_score": item.get("input_output_score", 0.0)
                }
            }
            formatted_recommendations.append(formatted_item)

        # Persist session to Member 1's database
        session_id = None
        try:
            free_only_flag = 1 if (filters and filters.get("free_only")) else 0
            session_id = save_recommendation(
                task_description=task,
                recommendations=raw_results,
                user_id=user_id,
                detected_metadata=detected_metadata,
                free_only=free_only_flag
            )
        except Exception as e:
            # Non-blocking log if DB session persistence encounters an issue
            print(f"[Warning] Failed to persist recommendation session: {e}")

        return {
            "query": task,
            "session_id": session_id,
            "recommendations": formatted_recommendations
        }

    @staticmethod
    def get_alternatives(tool_id: int, limit: int = 3) -> Optional[List[Dict[str, Any]]]:
        """
        Retrieves similar / alternative tools for a tool_id using Member 2's similarity engine.
        Returns None if target tool is not found.
        """
        # Validate that tool exists in database
        tool = get_tool_by_id(tool_id)
        if not tool:
            return None

        # Call Member 2's ML similarity function
        alternatives = get_similar_tools(tool_id=tool_id, limit=limit)
        return alternatives

    @staticmethod
    def get_history(user_id: Optional[int] = None, limit: int = 20) -> List[Dict[str, Any]]:
        """Retrieves recommendation session history from database."""
        return get_recommendation_history(user_id=user_id, limit=limit)

    @staticmethod
    def get_session_details(session_id: int) -> Optional[Dict[str, Any]]:
        """Retrieves session details and recommended items from database."""
        return get_recommendation_session_details(session_id=session_id)

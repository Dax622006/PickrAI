"""
database/analytics.py
---------------------
Member 1: Data Engineering + Database + Recommendation Data Layer
Provides comprehensive analytical queries, metric aggregations, and dashboard KPIs.

Analytics provided:
- Total AI tools and category/subcategory breakdown
- Free vs Freemium vs Paid pricing distribution
- Tool rating distribution and system average
- Most recommended tools and rank performance
- Most saved / bookmarked tools
- Most helpful recommendations and feedback ratings
- Most common requested task categories
- Average recommendation scores and score distributions
- Recommendation session volume over time
- Composite tool popularity index
- Comprehensive executive dashboard summary
"""

from typing import Dict, Any, List, Optional
from database.database import (
    execute_query,
    execute_one
)


def get_total_tools(db_path: Optional[str] = None) -> int:
    """Returns the total number of AI tools in the database."""
    row = execute_one("SELECT COUNT(*) AS total FROM ai_tools", db_path=db_path)
    return row["total"] if row else 0


def get_tools_by_category_breakdown(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Returns tool distribution grouped by primary category."""
    sql = """
    SELECT 
        category,
        COUNT(*) AS tool_count,
        ROUND(AVG(rating), 2) AS avg_rating,
        SUM(free_plan) AS free_options_count
    FROM ai_tools
    GROUP BY category
    ORDER BY tool_count DESC, category ASC
    """
    return execute_query(sql, db_path=db_path)


def get_tools_by_subcategory_breakdown(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Returns tool distribution grouped by subcategory."""
    sql = """
    SELECT 
        COALESCE(NULLIF(subcategory, ''), 'General') AS subcategory,
        COUNT(*) AS tool_count,
        ROUND(AVG(rating), 2) AS avg_rating
    FROM ai_tools
    GROUP BY subcategory
    ORDER BY tool_count DESC
    """
    return execute_query(sql, db_path=db_path)


def get_pricing_distribution(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Returns pricing model breakdown and free tool proportion."""
    sql = """
    SELECT 
        pricing_type,
        COUNT(*) AS count
    FROM ai_tools
    GROUP BY pricing_type
    ORDER BY count DESC
    """
    breakdown = execute_query(sql, db_path=db_path)

    free_plan_row = execute_one(
        "SELECT COUNT(*) AS count FROM ai_tools WHERE free_plan = 1",
        db_path=db_path
    )
    total = get_total_tools(db_path)
    free_plan_count = free_plan_row["count"] if free_plan_row else 0

    return {
        "pricing_breakdown": breakdown,
        "total_tools": total,
        "tools_with_free_plan": free_plan_count,
        "free_plan_percentage": round((free_plan_count / total * 100), 1) if total > 0 else 0.0
    }


def get_average_tool_rating(db_path: Optional[str] = None) -> float:
    """Calculates overall average rating across all AI tools."""
    row = execute_one("SELECT ROUND(AVG(rating), 2) AS avg_rating FROM ai_tools", db_path=db_path)
    return float(row["avg_rating"]) if row and row["avg_rating"] is not None else 0.0


def get_capability_distribution(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Returns the frequency count of tools supporting each capability."""
    sql = """
    SELECT 
        feature_name,
        SUM(feature_score) AS supported_tools_count,
        ROUND(AVG(feature_score) * 100, 1) AS penetration_percentage
    FROM tool_features
    GROUP BY feature_name
    ORDER BY supported_tools_count DESC
    """
    return execute_query(sql, db_path=db_path)


def get_most_recommended_tools(limit: int = 5, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Identifies the most frequently recommended tools from recommendation sessions."""
    sql = """
    SELECT 
        t.tool_id,
        t.tool_name,
        t.category,
        COUNT(i.recommendation_id) AS times_recommended,
        ROUND(AVG(i.rank), 2) AS avg_rank,
        ROUND(AVG(i.match_score), 2) AS avg_match_score
    FROM recommendation_items i
    JOIN ai_tools t ON i.tool_id = t.tool_id
    GROUP BY t.tool_id, t.tool_name, t.category
    ORDER BY times_recommended DESC, avg_match_score DESC
    LIMIT ?
    """
    return execute_query(sql, (limit,), db_path=db_path)


def get_most_saved_tools(limit: int = 5, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Returns the most bookmarked tools saved by users."""
    sql = """
    SELECT 
        t.tool_id,
        t.tool_name,
        t.category,
        t.website,
        COUNT(s.saved_id) AS total_saves
    FROM saved_tools s
    JOIN ai_tools t ON s.tool_id = t.tool_id
    GROUP BY t.tool_id, t.tool_name, t.category, t.website
    ORDER BY total_saves DESC, t.tool_name ASC
    LIMIT ?
    """
    return execute_query(sql, (limit,), db_path=db_path)


def get_most_helpful_recommendations(limit: int = 5, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Identifies tools with the highest user satisfaction based on helpful feedback flags."""
    sql = """
    SELECT 
        t.tool_id,
        t.tool_name,
        t.category,
        COUNT(f.feedback_id) AS total_feedback_count,
        SUM(CASE WHEN f.helpful = 1 THEN 1 ELSE 0 END) AS helpful_votes,
        ROUND(AVG(f.rating), 2) AS avg_user_rating
    FROM feedback f
    JOIN ai_tools t ON f.tool_id = t.tool_id
    GROUP BY t.tool_id, t.tool_name, t.category
    ORDER BY helpful_votes DESC, avg_user_rating DESC
    LIMIT ?
    """
    return execute_query(sql, (limit,), db_path=db_path)


def get_most_common_task_categories(limit: int = 5, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Determines the most frequently requested user task categories from sessions."""
    sql = """
    SELECT 
        COALESCE(NULLIF(detected_category, ''), 'Unspecified') AS category,
        COUNT(*) AS request_count
    FROM recommendation_sessions
    GROUP BY category
    ORDER BY request_count DESC
    LIMIT ?
    """
    return execute_query(sql, (limit,), db_path=db_path)


def get_average_recommendation_score(db_path: Optional[str] = None) -> float:
    """Computes the overall average match score of generated recommendations."""
    row = execute_one(
        "SELECT ROUND(AVG(match_score), 2) AS avg_score FROM recommendation_items",
        db_path=db_path
    )
    return float(row["avg_score"]) if row and row["avg_score"] is not None else 0.0


def get_feedback_distribution(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Returns rating star breakdown (1-5) and helpfulness sentiment."""
    ratings_sql = """
    SELECT 
        rating,
        COUNT(*) AS count
    FROM feedback
    WHERE rating IS NOT NULL
    GROUP BY rating
    ORDER BY rating ASC
    """
    ratings = execute_query(ratings_sql, db_path=db_path)

    helpful_sql = """
    SELECT 
        COUNT(*) AS total_feedback,
        SUM(CASE WHEN helpful = 1 THEN 1 ELSE 0 END) AS helpful_count,
        SUM(CASE WHEN helpful = 0 THEN 1 ELSE 0 END) AS unhelpful_count,
        ROUND(AVG(rating), 2) AS avg_feedback_rating
    FROM feedback
    """
    sentiment = execute_one(helpful_sql, db_path=db_path) or {}

    return {
        "rating_breakdown": ratings,
        "sentiment": sentiment
    }


def get_average_feedback_rating(db_path: Optional[str] = None) -> float:
    """Calculates the average star rating across user feedback."""
    row = execute_one("SELECT ROUND(AVG(rating), 2) AS avg_rating FROM feedback WHERE rating IS NOT NULL", db_path=db_path)
    return float(row["avg_rating"]) if row and row["avg_rating"] is not None else 0.0


def get_recommendation_count_over_time(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Groups recommendation sessions by date for time-series trend analysis."""
    sql = """
    SELECT 
        DATE(created_at) AS session_date,
        COUNT(*) AS session_count
    FROM recommendation_sessions
    GROUP BY DATE(created_at)
    ORDER BY session_date DESC
    """
    return execute_query(sql, db_path=db_path)


def get_tool_popularity_metrics(limit: int = 10, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Composite popularity metric joining recommendations, bookmarks, and user ratings.
    Popularity score = (recs * 3) + (saves * 5) + (helpful_votes * 4).
    """
    sql = """
    SELECT 
        t.tool_id,
        t.tool_name,
        t.category,
        t.rating AS baseline_rating,
        COALESCE(rec.rec_count, 0) AS times_recommended,
        COALESCE(save.save_count, 0) AS times_saved,
        COALESCE(fb.helpful_count, 0) AS helpful_feedback_count,
        (COALESCE(rec.rec_count, 0) * 3 + COALESCE(save.save_count, 0) * 5 + COALESCE(fb.helpful_count, 0) * 4) AS popularity_index
    FROM ai_tools t
    LEFT JOIN (
        SELECT tool_id, COUNT(*) AS rec_count FROM recommendation_items GROUP BY tool_id
    ) rec ON t.tool_id = rec.tool_id
    LEFT JOIN (
        SELECT tool_id, COUNT(*) AS save_count FROM saved_tools GROUP BY tool_id
    ) save ON t.tool_id = save.tool_id
    LEFT JOIN (
        SELECT tool_id, SUM(CASE WHEN helpful = 1 THEN 1 ELSE 0 END) AS helpful_count FROM feedback GROUP BY tool_id
    ) fb ON t.tool_id = fb.tool_id
    ORDER BY popularity_index DESC, t.rating DESC
    LIMIT ?
    """
    return execute_query(sql, (limit,), db_path=db_path)


def get_dashboard_summary(db_path: Optional[str] = None) -> Dict[str, Any]:
    """
    Aggregates high-level KPIs into a single payload for the admin dashboard.
    """
    total_tools = get_total_tools(db_path)
    avg_rating = get_average_tool_rating(db_path)
    pricing = get_pricing_distribution(db_path)
    categories = get_tools_by_category_breakdown(db_path)

    sessions_row = execute_one("SELECT COUNT(*) AS count FROM recommendation_sessions", db_path=db_path)
    total_sessions = sessions_row["count"] if sessions_row else 0

    saves_row = execute_one("SELECT COUNT(*) AS count FROM saved_tools", db_path=db_path)
    total_saves = saves_row["count"] if saves_row else 0

    feedback_row = execute_one("SELECT COUNT(*) AS count FROM feedback", db_path=db_path)
    total_feedback = feedback_row["count"] if feedback_row else 0

    return {
        "kpis": {
            "total_tools": total_tools,
            "average_tool_rating": avg_rating,
            "total_recommendation_sessions": total_sessions,
            "total_saved_bookmarks": total_saves,
            "total_feedback_submissions": total_feedback,
            "free_plan_tools_count": pricing["tools_with_free_plan"],
            "free_plan_percentage": pricing["free_plan_percentage"]
        },
        "category_distribution": categories,
        "pricing_distribution": pricing["pricing_breakdown"],
        "top_recommended": get_most_recommended_tools(5, db_path=db_path),
        "top_saved": get_most_saved_tools(5, db_path=db_path),
        "top_popular": get_tool_popularity_metrics(5, db_path=db_path)
    }

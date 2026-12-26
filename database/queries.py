"""
database/queries.py
-------------------
Member 1: Data Engineering + Database + Recommendation Data Layer
Provides reusable, injection-safe SQL query functions for the backend data layer.

Features:
- Parameterized SQL throughout (prevents SQL injection)
- Multi-field and text search capabilities
- Capability, category, pricing, difficulty, and task fit queries
- Session & explainable recommendation item persistence
- Feedback collection and bookmarking (saved tools)
"""

from typing import Dict, Any, List, Optional, Union
from database.database import (
    get_db,
    execute_query,
    execute_one,
    execute_insert,
    get_db_path
)


# ====================================================================
# TOOL RETRIEVAL QUERIES
# ====================================================================

def get_all_tools(
    limit: Optional[int] = None,
    offset: int = 0,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Retrieves all AI tools ordered by tool_id, with optional pagination."""
    sql = "SELECT * FROM ai_tools ORDER BY tool_id ASC"
    params: List[Any] = []
    if limit is not None:
        sql += " LIMIT ? OFFSET ?"
        params.extend([limit, offset])
    return execute_query(sql, params, db_path=db_path)


def get_tool_by_id(tool_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieves a single AI tool by tool_id."""
    sql = "SELECT * FROM ai_tools WHERE tool_id = ?"
    return execute_one(sql, (tool_id,), db_path=db_path)


def get_tool_by_name(tool_name: str, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieves a single AI tool by name (case-insensitive)."""
    sql = "SELECT * FROM ai_tools WHERE LOWER(tool_name) = LOWER(?)"
    return execute_one(sql, (tool_name.strip(),), db_path=db_path)


def get_top_rated_tools(limit: int = 10, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves the highest-rated AI tools."""
    sql = "SELECT * FROM ai_tools ORDER BY rating DESC, tool_name ASC LIMIT ?"
    return execute_query(sql, (limit,), db_path=db_path)


# ====================================================================
# SEARCH QUERIES
# ====================================================================

def search_tools(keyword: str, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Performs multi-attribute search across tool_name, category, subcategory,
    description, best_for, keywords, strengths, input_types, output_types.
    Uses parameterized SQL LIKE expressions.
    """
    clean_keyword = f"%{keyword.strip()}%"
    sql = """
    SELECT * FROM ai_tools
    WHERE tool_name LIKE ?
       OR category LIKE ?
       OR subcategory LIKE ?
       OR description LIKE ?
       OR best_for LIKE ?
       OR keywords LIKE ?
       OR strengths LIKE ?
       OR input_types LIKE ?
       OR output_types LIKE ?
       OR search_text LIKE ?
    ORDER BY rating DESC, tool_name ASC
    """
    params = [clean_keyword] * 10
    return execute_query(sql, params, db_path=db_path)


def search_tools_by_text(keyword: str, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Searches AI tools specifically against the consolidated search_text field.
    """
    clean_keyword = f"%{keyword.strip()}%"
    sql = """
    SELECT * FROM ai_tools
    WHERE search_text LIKE ?
    ORDER BY rating DESC, tool_name ASC
    """
    return execute_query(sql, (clean_keyword,), db_path=db_path)


# ====================================================================
# FILTERING QUERIES
# ====================================================================

def get_tools_by_category(category: str, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Filters tools by primary category (case-insensitive)."""
    sql = "SELECT * FROM ai_tools WHERE LOWER(category) = LOWER(?) ORDER BY rating DESC"
    return execute_query(sql, (category.strip(),), db_path=db_path)


def get_tools_by_subcategory(subcategory: str, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Filters tools by subcategory (case-insensitive)."""
    sql = "SELECT * FROM ai_tools WHERE LOWER(subcategory) = LOWER(?) ORDER BY rating DESC"
    return execute_query(sql, (subcategory.strip(),), db_path=db_path)


def get_free_tools(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Retrieves all tools accessible without upfront payment
    (either pricing_type = 'Free' or free_plan = 1).
    """
    sql = """
    SELECT * FROM ai_tools
    WHERE pricing_type = 'Free' OR free_plan = 1
    ORDER BY rating DESC
    """
    return execute_query(sql, db_path=db_path)


def get_tools_by_difficulty(difficulty: str, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Filters tools by user difficulty requirement (e.g., Easy, Medium, Hard)."""
    sql = "SELECT * FROM ai_tools WHERE LOWER(difficulty) = LOWER(?) ORDER BY rating DESC"
    return execute_query(sql, (difficulty.strip(),), db_path=db_path)


def get_tools_by_platform(platform: str, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Filters tools supporting a specific platform (e.g. Web, Windows, macOS, Android, iOS)."""
    search_pattern = f"%{platform.strip()}%"
    sql = "SELECT * FROM ai_tools WHERE platform LIKE ? ORDER BY rating DESC"
    return execute_query(sql, (search_pattern,), db_path=db_path)


# ====================================================================
# CAPABILITIES & NORMALIZED FEATURES
# ====================================================================

def get_tool_features(tool_id: int, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Returns all normalized capability features for a given tool.
    Each item contains feature_name and feature_score (0 or 1).
    """
    sql = """
    SELECT feature_name, feature_score
    FROM tool_features
    WHERE tool_id = ?
    ORDER BY feature_name ASC
    """
    return execute_query(sql, (tool_id,), db_path=db_path)


def get_tools_by_capability(feature_name: str, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Queries tools possessing a verified capability (feature_score = 1)
    via the normalized tool_features table.
    """
    sql = """
    SELECT t.*
    FROM ai_tools t
    JOIN tool_features f ON t.tool_id = f.tool_id
    WHERE LOWER(f.feature_name) = LOWER(?) AND f.feature_score = 1
    ORDER BY t.rating DESC
    """
    return execute_query(sql, (feature_name.strip(),), db_path=db_path)


# ====================================================================
# TASK CATEGORIES & TOOL-TASK FIT
# ====================================================================

def get_task_categories(db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Returns all available work task classification categories."""
    sql = "SELECT * FROM task_categories ORDER BY task_id ASC"
    return execute_query(sql, db_path=db_path)


def get_task_category_by_id(task_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Returns a specific task category taxonomy entry."""
    sql = "SELECT * FROM task_categories WHERE task_id = ?"
    return execute_one(sql, (task_id,), db_path=db_path)


def get_tools_for_task(task_id: int, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Returns tools mapped to a task category with their prior fit_score,
    sorted by fit_score descending.
    """
    sql = """
    SELECT t.*, f.fit_score
    FROM ai_tools t
    JOIN tool_task_fit f ON t.tool_id = f.tool_id
    WHERE f.task_id = ?
    ORDER BY f.fit_score DESC, t.rating DESC
    """
    return execute_query(sql, (task_id,), db_path=db_path)


# ====================================================================
# USER PREFERENCES
# ====================================================================

def get_user_preferences(user_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieves stored preferences for a user."""
    sql = "SELECT * FROM user_preferences WHERE user_id = ?"
    return execute_one(sql, (user_id,), db_path=db_path)


def save_user_preferences(
    user_id: int,
    preferred_pricing: Optional[str] = None,
    preferred_difficulty: Optional[str] = None,
    preferred_platform: Optional[str] = None,
    preferred_categories: Optional[str] = None,
    preferred_input_types: Optional[str] = None,
    preferred_output_types: Optional[str] = None,
    db_path: Optional[str] = None
) -> int:
    """Creates or updates user preferences (upsert)."""
    sql = """
    INSERT INTO user_preferences (
        user_id, preferred_pricing, preferred_difficulty, preferred_platform,
        preferred_categories, preferred_input_types, preferred_output_types
    ) VALUES (?, ?, ?, ?, ?, ?, ?)
    ON CONFLICT(user_id) DO UPDATE SET
        preferred_pricing = excluded.preferred_pricing,
        preferred_difficulty = excluded.preferred_difficulty,
        preferred_platform = excluded.preferred_platform,
        preferred_categories = excluded.preferred_categories,
        preferred_input_types = excluded.preferred_input_types,
        preferred_output_types = excluded.preferred_output_types,
        updated_at = CURRENT_TIMESTAMP
    """
    params = (
        user_id, preferred_pricing, preferred_difficulty, preferred_platform,
        preferred_categories, preferred_input_types, preferred_output_types
    )
    with get_db(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        return cursor.lastrowid


# ====================================================================
# RECOMMENDATION SESSIONS & EXPLAINABLE ITEMS
# ====================================================================

def save_recommendation(
    task_description: str,
    recommendations: List[Dict[str, Any]],
    user_id: Optional[int] = None,
    detected_metadata: Optional[Dict[str, Any]] = None,
    free_only: int = 0,
    db_path: Optional[str] = None
) -> int:
    """
    Persists a recommendation session and all ranked recommendation items.
    Stores multi-factor score breakdown (NLP, capability, task fit, preference,
    rating, IO) and explainable narrative per item.
    Returns the generated session_id.
    """
    meta = detected_metadata or {}
    detected_cat = meta.get("detected_category") or meta.get("primary_category")
    detected_kws = meta.get("detected_keywords")
    if isinstance(detected_kws, (list, set)):
        detected_kws = ", ".join(detected_kws)
    detected_inp = meta.get("detected_input_type")
    if isinstance(detected_inp, list):
        detected_inp = ", ".join(detected_inp)
    detected_out = meta.get("detected_output_type")
    if isinstance(detected_out, list):
        detected_out = ", ".join(detected_out)

    session_sql = """
    INSERT INTO recommendation_sessions (
        user_id, task_description, detected_category, detected_keywords,
        detected_input_type, detected_output_type, free_only
    ) VALUES (?, ?, ?, ?, ?, ?, ?)
    """

    item_sql = """
    INSERT INTO recommendation_items (
        session_id, tool_id, rank, match_score, nlp_score, capability_score,
        task_fit_score, preference_score, rating_score, input_output_score,
        final_score, explanation
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    with get_db(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(
            session_sql,
            (user_id, task_description, detected_cat, detected_kws, detected_inp, detected_out, free_only)
        )
        session_id = cursor.lastrowid

        for idx, item in enumerate(recommendations, start=1):
            tool_id = item.get("tool_id")
            # If tool_id wasn't in dict, lookup by tool_name
            if not tool_id and "tool_name" in item:
                lookup = cursor.execute("SELECT tool_id FROM ai_tools WHERE tool_name = ?", (item["tool_name"],)).fetchone()
                if lookup:
                    tool_id = lookup[0]

            if not tool_id:
                continue

            rank = item.get("rank", idx)
            match_score = float(item.get("match_score", 0.0))
            nlp_score = float(item.get("nlp_score", item.get("text_similarity", 0.0)))
            cap_score = float(item.get("capability_score", item.get("capability_match", 0.0)))
            fit_score = float(item.get("task_fit_score", 0.0))
            pref_score = float(item.get("preference_score", item.get("budget_match", 0.0)))
            rating_sc = float(item.get("rating_score", 0.0))
            io_sc = float(item.get("input_output_score", item.get("io_match", 0.0)))
            final_sc = float(item.get("final_score", match_score))

            explanation = item.get("explanation")
            if not explanation and "reasons" in item:
                explanation = "; ".join(item["reasons"]) if isinstance(item["reasons"], list) else str(item["reasons"])

            cursor.execute(
                item_sql,
                (
                    session_id, tool_id, rank, match_score, nlp_score,
                    cap_score, fit_score, pref_score, rating_sc, io_sc,
                    final_sc, explanation
                )
            )

    return session_id


def get_recommendation_history(
    user_id: Optional[int] = None,
    limit: int = 20,
    db_path: Optional[str] = None
) -> List[Dict[str, Any]]:
    """Retrieves past recommendation sessions with summary metadata."""
    if user_id is not None:
        sql = """
        SELECT s.*, COUNT(i.recommendation_id) AS items_count
        FROM recommendation_sessions s
        LEFT JOIN recommendation_items i ON s.session_id = i.session_id
        WHERE s.user_id = ?
        GROUP BY s.session_id
        ORDER BY s.created_at DESC
        LIMIT ?
        """
        params = (user_id, limit)
    else:
        sql = """
        SELECT s.*, COUNT(i.recommendation_id) AS items_count
        FROM recommendation_sessions s
        LEFT JOIN recommendation_items i ON s.session_id = i.session_id
        GROUP BY s.session_id
        ORDER BY s.created_at DESC
        LIMIT ?
        """
        params = (limit,)
    return execute_query(sql, params, db_path=db_path)


def get_recommendation_session_details(session_id: int, db_path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Retrieves session metadata and full breakdown of recommended items."""
    session = execute_one("SELECT * FROM recommendation_sessions WHERE session_id = ?", (session_id,), db_path=db_path)
    if not session:
        return None

    items_sql = """
    SELECT i.*, t.tool_name, t.category, t.pricing_type, t.difficulty, t.website, t.rating AS tool_rating
    FROM recommendation_items i
    JOIN ai_tools t ON i.tool_id = t.tool_id
    WHERE i.session_id = ?
    ORDER BY i.rank ASC
    """
    items = execute_query(items_sql, (session_id,), db_path=db_path)
    session["items"] = items
    return session


# ====================================================================
# USER FEEDBACK
# ====================================================================

def save_feedback(
    tool_id: int,
    rating: Optional[int] = None,
    helpful: Optional[int] = None,
    comment: Optional[str] = None,
    user_id: Optional[int] = None,
    session_id: Optional[int] = None,
    db_path: Optional[str] = None
) -> int:
    """Records user feedback for a recommendation/tool."""
    sql = """
    INSERT INTO feedback (user_id, session_id, tool_id, rating, helpful, comment)
    VALUES (?, ?, ?, ?, ?, ?)
    """
    return execute_insert(sql, (user_id, session_id, tool_id, rating, helpful, comment), db_path=db_path)


def get_feedback_for_tool(tool_id: int, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves all feedback rows submitted for a tool."""
    sql = "SELECT * FROM feedback WHERE tool_id = ? ORDER BY created_at DESC"
    return execute_query(sql, (tool_id,), db_path=db_path)


# ====================================================================
# SAVED TOOLS (BOOKMARKS)
# ====================================================================

def save_tool(user_id: int, tool_id: int, db_path: Optional[str] = None) -> bool:
    """Bookmarks a tool for a user (prevents duplicates via INSERT OR IGNORE)."""
    sql = "INSERT OR IGNORE INTO saved_tools (user_id, tool_id) VALUES (?, ?)"
    with get_db(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(sql, (user_id, tool_id))
        return cursor.rowcount > 0


def remove_saved_tool(user_id: int, tool_id: int, db_path: Optional[str] = None) -> bool:
    """Removes a bookmarked tool for a user."""
    sql = "DELETE FROM saved_tools WHERE user_id = ? AND tool_id = ?"
    with get_db(db_path) as conn:
        cursor = conn.cursor()
        cursor.execute(sql, (user_id, tool_id))
        return cursor.rowcount > 0


def get_saved_tools(user_id: int, db_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Retrieves all bookmarked tools for a user."""
    sql = """
    SELECT t.*, s.saved_id, s.created_at AS saved_at
    FROM saved_tools s
    JOIN ai_tools t ON s.tool_id = t.tool_id
    WHERE s.user_id = ?
    ORDER BY s.created_at DESC
    """
    return execute_query(sql, (user_id,), db_path=db_path)

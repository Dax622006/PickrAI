"""
backend/routes/admin_routes.py
Administrator API (mounted under /api/admin).

  POST /api/admin/login     { username, password }   -> sets an admin session
  POST /api/admin/logout
  GET  /api/admin/session                            -> { authenticated: bool }
  GET  /api/admin/overview                           -> users, recent feedback, recent sessions, KPIs  (admin only)
"""

from flask import Blueprint, request
from database.analytics import get_dashboard_summary
from database.database import execute_query, execute_one
from backend import admin_auth
from backend.utils.responses import success_response, error_response

admin_bp = Blueprint("admin", __name__)


@admin_bp.after_request
def no_store(resp):
    resp.headers["Cache-Control"] = "no-store"
    return resp


@admin_bp.route("/login", methods=["POST"])
def login():
    if not request.is_json:
        return error_response("Request content-type must be application/json.", code="INVALID_CONTENT_TYPE", status_code=400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response("Valid JSON payload required.", code="INVALID_JSON", status_code=400)

    wait = admin_auth.retry_after_seconds()
    if wait:
        resp, status = error_response("Too many failed attempts. Please try again later.", code="RATE_LIMITED", status_code=429)
        resp.headers["Retry-After"] = str(wait)
        return resp, status

    username, password = data.get("username"), data.get("password")
    if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
        return error_response("Enter your username and password.", code="VALIDATION_ERROR", status_code=400)

    if not admin_auth.verify_credentials(username, password):
        admin_auth.record_failure()
        return error_response("Invalid username or password.", code="INVALID_CREDENTIALS", status_code=401)

    admin_auth.clear_failures()
    admin_auth.start_session()
    return success_response(authenticated=True)


@admin_bp.route("/logout", methods=["POST"])
def logout():
    admin_auth.end_session()
    return success_response(authenticated=False)


@admin_bp.route("/session", methods=["GET"])
def session_status():
    return success_response(authenticated=admin_auth.is_admin())


@admin_bp.route("/overview", methods=["GET"])
@admin_auth.admin_required
def overview():
    try:
        base = get_dashboard_summary().get("kpis", {})
        row = execute_one("SELECT COUNT(*) AS n FROM users")
        kpis = {
            "total_users": row["n"] if row else 0,
            "total_recommendation_sessions": base.get("total_recommendation_sessions", 0),
            "total_feedback_submissions": base.get("total_feedback_submissions", 0),
        }

        users = execute_query("""
            SELECT u.user_id, COALESCE(u.username, u.name) AS username, u.created_at,
                   (SELECT COUNT(*) FROM recommendation_sessions s WHERE s.user_id = u.user_id) AS sessions,
                   (SELECT COUNT(*) FROM saved_tools st WHERE st.user_id = u.user_id) AS saved,
                   (SELECT COUNT(*) FROM feedback f WHERE f.user_id = u.user_id) AS feedback
            FROM users u ORDER BY u.created_at DESC, u.user_id DESC LIMIT 200
        """)
        feedback = execute_query("""
            SELECT f.feedback_id, f.rating, f.helpful, f.comment, f.created_at,
                   t.tool_name, COALESCE(u.username, u.name) AS user_name
            FROM feedback f
            JOIN ai_tools t ON t.tool_id = f.tool_id
            LEFT JOIN users u ON u.user_id = f.user_id
            ORDER BY f.created_at DESC, f.feedback_id DESC LIMIT 50
        """)
        sessions = execute_query("""
            SELECT s.session_id, s.task_description, s.detected_category, s.created_at, COALESCE(u.username, u.name) AS user_name,
                   (SELECT COUNT(*) FROM recommendation_items i WHERE i.session_id = s.session_id) AS items_count
            FROM recommendation_sessions s LEFT JOIN users u ON u.user_id = s.user_id
            ORDER BY s.created_at DESC, s.session_id DESC LIMIT 25
        """)
        return success_response(overview={"kpis": kpis, "users": users, "feedback": feedback, "sessions": sessions})
    except Exception as e:
        return error_response(f"Failed to load admin overview: {e}", code="DATABASE_ERROR", status_code=500)

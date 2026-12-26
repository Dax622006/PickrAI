"""
app.py
Main entry point for the AI Recommendation System backend.
Provides application startup, blueprint mounting, and development server execution.
"""

import os
from flask import render_template, jsonify, redirect
from backend import create_app
from config import Config

app = create_app(Config)

from backend.services import email_service

# Behind a host's load balancer (e.g. PythonAnywhere) every visitor shares one address.
# TRUST_REAL_IP=1 reads the address the host passes in X-Real-IP, so rate limits are per visitor.
if os.environ.get("TRUST_REAL_IP") == "1":
    _inner_wsgi = app.wsgi_app

    def _real_ip(environ, start_response):
        environ["REMOTE_ADDR"] = environ.get("HTTP_X_REAL_IP") or environ.get("REMOTE_ADDR", "")
        return _inner_wsgi(environ, start_response)

    app.wsgi_app = _real_ip
if not email_service.is_enabled():
    print("[email] Verification is OFF: set MAIL_USERNAME and MAIL_PASSWORD in .env to turn it on.")

# Make sure the database (including the users table's login columns) exists and is up to date.
from datetime import timedelta
from database.database import init_db
init_db()
app.permanent_session_lifetime = timedelta(days=30)

# Administrator area (credentials are stored only as a hash: see backend/admin_auth.py)
from backend import admin_auth
from backend.routes.admin_routes import admin_bp

app.config.setdefault("SESSION_COOKIE_SAMESITE", "Lax")
app.config.setdefault("SESSION_COOKIE_HTTPONLY", True)
app.register_blueprint(admin_bp, url_prefix="/api/admin")


@app.route("/")
def home():
    """Renders the frontend homepage if templates exist, else API status."""
    try:
        return render_template("index.html")
    except Exception:
        return jsonify({
            "status": "online",
            "project": "AI Recommendation System for Work-Based AI Tool Selection",
            "message": "Backend API is running. Access endpoints via /api/..."
        })


# ---------------------------------------------------------------------
# Frontend page routes (server-rendered shells; data is loaded via /api/*)
# URL -> (template, nav key, page title)
# ---------------------------------------------------------------------
FRONTEND_PAGES = {
    "/recommend": ("recommend.html", "recommend", "Recommendation Studio"),
    "/result": ("result.html", "recommend", "Recommendation Results"),
    "/tools": ("tools.html", "tools", "AI Tools Catalog"),
    "/compare": ("compare.html", "compare", "Compare Tools"),
    "/history": ("history.html", "history", "Recommendation History"),
    "/saved": ("saved.html", "saved", "Saved Tools"),
    "/feedback": ("feedback.html", "feedback", "Feedback"),
    "/analytics": ("analytics.html", "analytics", "Analytics"),
    "/about": ("about.html", "about", "About"),
}


def _register_page(url, template, nav, title):
    def view():
        return render_template(template, active=nav, page_title=title)
    view.__name__ = f"page_{nav}_{template.split('.')[0]}"
    app.add_url_rule(url, endpoint=view.__name__, view_func=view, methods=["GET"])


for _url, (_tpl, _nav, _title) in FRONTEND_PAGES.items():
    _register_page(_url, _tpl, _nav, _title)


@app.route("/admin/login", methods=["GET"])
def admin_login_page():
    if admin_auth.is_admin():
        return redirect("/admin")
    resp = app.make_response(render_template("admin_login.html", active="", page_title="Sign in", admin_mode=True))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/admin", methods=["GET"])
@admin_auth.admin_page_required
def admin_page():
    resp = app.make_response(render_template("admin.html", active="", page_title="Admin", admin_mode=True))
    resp.headers["Cache-Control"] = "no-store"
    return resp


@app.route("/api/health", methods=["GET"])
def health_check():
    """Health check endpoint to verify backend status and connectivity."""
    return jsonify({
        "status": "healthy",
        "service": "AI Recommendation System Backend API",
        "version": "1.0.0"
    }), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=Config.DEBUG)

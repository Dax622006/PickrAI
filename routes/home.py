"""
routes/home.py
Home and root routes.
"""

from flask import Blueprint, render_template, jsonify

home_bp = Blueprint("home", __name__)


@home_bp.route("/", methods=["GET"])
def index():
    """Renders the homepage or status."""
    try:
        return render_template("index.html")
    except Exception:
        return jsonify({
            "status": "online",
            "message": "AI Recommendation System Backend"
        })

"""
backend package initialization.
Provides the application factory `create_app`.
"""

import os
from flask import Flask, jsonify
from flask_cors import CORS
from config import Config


def create_app(config_class=Config) -> Flask:
    """
    Creates and configures the Flask application.
    Registers blueprints, CORS, and centralized error handlers.
    """
    app = Flask(
        __name__,
        template_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates"),
        static_folder=os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
    )
    app.config.from_object(config_class)

    # Enable Cross-Origin Resource Sharing (CORS)
    CORS(
        app,
        resources={r"/api/*": {"origins": app.config.get("CORS_ORIGINS", "*")}},
        supports_credentials=True
    )

    # Register blueprints
    from backend.routes.recommendation_routes import recommendation_bp
    from backend.routes.tool_routes import tool_bp
    from backend.routes.user_routes import user_bp
    from backend.routes.feedback_routes import feedback_bp
    from backend.routes.saved_tool_routes import saved_tool_bp
    from backend.routes.analytics_routes import analytics_bp

    app.register_blueprint(recommendation_bp, url_prefix="/api")
    app.register_blueprint(tool_bp, url_prefix="/api")
    app.register_blueprint(user_bp, url_prefix="/api")
    app.register_blueprint(feedback_bp, url_prefix="/api")
    app.register_blueprint(saved_tool_bp, url_prefix="/api")
    app.register_blueprint(analytics_bp, url_prefix="/api")

    # Error Handlers
    @app.errorhandler(400)
    def handle_bad_request(err):
        return jsonify({
            "success": False,
            "error": {
                "code": "BAD_REQUEST",
                "message": getattr(err, "description", "Bad Request")
            }
        }), 400

    @app.errorhandler(404)
    def handle_not_found(err):
        return jsonify({
            "success": False,
            "error": {
                "code": "NOT_FOUND",
                "message": getattr(err, "description", "Resource not found")
            }
        }), 404

    @app.errorhandler(405)
    def handle_method_not_allowed(err):
        return jsonify({
            "success": False,
            "error": {
                "code": "METHOD_NOT_ALLOWED",
                "message": "The HTTP method is not allowed for this endpoint."
            }
        }), 405

    @app.errorhandler(409)
    def handle_conflict(err):
        return jsonify({
            "success": False,
            "error": {
                "code": "CONFLICT",
                "message": getattr(err, "description", "Resource conflict")
            }
        }), 409

    @app.errorhandler(422)
    def handle_unprocessable_entity(err):
        return jsonify({
            "success": False,
            "error": {
                "code": "UNPROCESSABLE_ENTITY",
                "message": getattr(err, "description", "Validation error")
            }
        }), 422

    @app.errorhandler(500)
    def handle_server_error(err):
        return jsonify({
            "success": False,
            "error": {
                "code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected server error occurred."
            }
        }), 500

    return app

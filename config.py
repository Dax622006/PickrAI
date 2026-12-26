"""
config.py
Configuration settings for the Flask application.
Supports environment variables with sensible development defaults.
"""

import os
import secrets

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


def _load_env_file(path):
    """Reads KEY=VALUE lines from a local .env file. Real environment variables win."""
    if not os.path.isfile(path):
        return
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            key, sep, value = line.strip().partition("=")
            if sep and not key.startswith("#") and value.strip():
                os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_env_file(os.path.join(BASE_DIR, ".env"))


class Config:
    """Base application configuration."""
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)   # never a public default
    DEBUG = os.environ.get("FLASK_DEBUG", "False").lower() in ("true", "1", "t")
    TESTING = False

    # Database Path
    DATABASE_PATH = os.environ.get(
        "DATABASE_PATH",
        os.path.join(BASE_DIR, "database", "project.db")
    )

    # CORS configuration (allows frontend on different ports/domains)
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")

    # JSON Formatting
    JSON_SORT_KEYS = False
    JSONIFY_PRETTYPRINT_REGULAR = True


class TestingConfig(Config):
    """Testing configuration."""
    TESTING = True
    DEBUG = True

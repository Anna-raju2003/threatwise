"""
app/__init__.py
---------------
Flask application factory for ThreatWise.

Using `create_app()` makes the backend clean, modular, and easy to test
with different configurations (Config vs TestConfig).
"""

import logging
import os

from flask import Flask
from flask_limiter.errors import RateLimitExceeded
from werkzeug.exceptions import RequestEntityTooLarge

from app.config import Config
from app.db import check_db_health
from app.extensions import bcrypt, cors, jwt, limiter
from app.models import token_blocklist
from app.routes.auth_routes import auth_bp
from app.routes.detector_routes import detector_bp
from app.routes.game_routes import game_bp
from app.routes.history_routes import history_bp
from app.routes.level_routes import level_bp
from app.routes.lives_routes import lives_bp
from app.routes.points_routes import points_bp
from app.routes.profile_routes import profile_bp
from app.utils.responses import error_response, success_response

logger = logging.getLogger(__name__)


def create_app(config_class=Config) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)
    app.config.from_object(config_class)

    # Ensure uploads folder exists (used only if future features need temp files)
    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Initialize Flask extensions
    bcrypt.init_app(app)
    jwt.init_app(app)
    limiter.init_app(app)
    cors.init_app(
        app,
        resources={
            r"/api/*": {
                "origins": app.config["CORS_ORIGINS"],
                "methods": ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                "allow_headers": ["Content-Type", "Authorization", "X-Internal-API-Key"],
            }
        },
        supports_credentials=True,
    )

    # Register JWT callbacks (revocation check + clean JSON error responses)
    _register_jwt_handlers(jwt)

    # Register API blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(profile_bp)
    app.register_blueprint(game_bp)
    app.register_blueprint(level_bp)
    app.register_blueprint(points_bp)
    app.register_blueprint(lives_bp)
    app.register_blueprint(history_bp)
    app.register_blueprint(detector_bp)

    # Register security headers and global error handlers
    _register_security_headers(app)
    _register_error_handlers(app)

    # Simple health-check route for verifying Flask + MySQL connectivity
    @app.route("/api/health", methods=["GET"])
    def health():
        db_ok = check_db_health()
        if db_ok:
            return success_response(
                data={
                    "service": "ThreatWise Backend API",
                    "status": "healthy",
                    "database": "connected",
                },
                message="Service is running.",
                status_code=200,
            )
        return error_response(
            message="Database connection failed.",
            status_code=503,
            error="Database unavailable",
            details={
                "service": "ThreatWise Backend API",
                "status": "degraded",
                "database": "disconnected",
            },
        )

    @app.route("/", methods=["GET"])
    def root():
        return success_response(
            data={"service": "ThreatWise Backend API", "health_check": "/api/health"},
            message="Welcome to the ThreatWise REST API.",
        )

    return app


def _register_jwt_handlers(jwt_manager) -> None:
    """Configure JWT token blocklist and beginner-friendly JSON error messages."""

    @jwt_manager.token_in_blocklist_loader
    def check_if_token_revoked(_jwt_header, jwt_payload):
        jti = jwt_payload.get("jti")
        if not jti:
            return True
        return token_blocklist.is_token_revoked(jti)

    @jwt_manager.unauthorized_loader
    def missing_token_callback(_reason):
        return error_response(
            "Authentication required. Please log in and provide a valid Bearer token.",
            401,
            "Unauthorized",
        )

    @jwt_manager.invalid_token_loader
    def invalid_token_callback(_reason):
        return error_response("Invalid authentication token.", 401, "Invalid token")

    @jwt_manager.expired_token_loader
    def expired_token_callback(_jwt_header, _jwt_payload):
        return error_response("Your session has expired. Please log in again.", 401, "Token expired")

    @jwt_manager.revoked_token_loader
    def revoked_token_callback(_jwt_header, _jwt_payload):
        return error_response("This token has been logged out. Please log in again.", 401, "Token revoked")


def _register_security_headers(app: Flask) -> None:
    """Add safe HTTP response headers to every API response."""

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        return response


def _register_error_handlers(app: Flask) -> None:
    """Return consistent JSON errors without exposing stack traces or secrets."""

    @app.errorhandler(404)
    def handle_404(_error):
        return error_response("The requested API endpoint was not found.", 404, "Not found")

    @app.errorhandler(405)
    def handle_405(_error):
        return error_response("HTTP method not allowed for this endpoint.", 405, "Method not allowed")

    @app.errorhandler(RequestEntityTooLarge)
    def handle_413(_error):
        max_mb = app.config.get("MAX_UPLOAD_SIZE_MB", 5)
        return error_response(
            f"Uploaded file is too large. Maximum size is {max_mb} MB.",
            413,
            "Payload too large",
        )

    @app.errorhandler(RateLimitExceeded)
    def handle_429(_error):
        return error_response(
            "Too many requests. Please wait a moment and try again.",
            429,
            "Rate limit exceeded",
        )

    @app.errorhandler(500)
    def handle_500(error):
        logger.exception("Unhandled server error: %s", error)
        return error_response(
            "An internal server error occurred. Please try again later.",
            500,
            "Server error",
        )

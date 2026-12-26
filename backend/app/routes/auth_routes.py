"""
app/routes/auth_routes.py
-------------------------
Authentication REST API endpoints:
- POST /api/auth/register
- POST /api/auth/login
- GET  /api/auth/me
- POST /api/auth/logout
"""

from flask import Blueprint, request
from flask_jwt_extended import (
    create_access_token,
    get_jwt,
    get_jwt_identity,
    jwt_required,
)

from app.extensions import limiter
from app.services import auth_service
from app.utils.responses import error_response, success_response

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


@auth_bp.route("/register", methods=["POST"])
@limiter.limit("10 per minute")
def register():
    """Register a new ThreatWise user account."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Request body must be valid JSON.", 400, "Invalid JSON")

    user_data, err, status = auth_service.register_user(payload)
    if err:
        return error_response(err, status, "Registration failed")

    # Auto-issue a JWT so React can sign the user in immediately after registration
    access_token = create_access_token(identity=str(user_data["id"]))
    return success_response(
        data={"access_token": access_token, "user": user_data},
        message="User registered successfully.",
        status_code=201,
    )


@auth_bp.route("/login", methods=["POST"])
@limiter.limit("10 per minute")
def login():
    """Authenticate with email and password and receive a JWT access token."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Request body must be valid JSON.", 400, "Invalid JSON")

    user_data, err, status = auth_service.authenticate_user(payload)
    if err:
        return error_response(err, status, "Authentication failed")

    access_token = create_access_token(identity=str(user_data["id"]))
    return success_response(
        data={"access_token": access_token, "user": user_data},
        message="Login successful.",
        status_code=200,
    )


@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def me():
    """Return details for the currently authenticated user."""
    user_id = int(get_jwt_identity())
    user_data = auth_service.get_current_user_details(user_id, include_progress=False)
    if not user_data:
        return error_response("User account not found.", 404, "Not found")

    return success_response(data={"user": user_data}, message="User details retrieved.")


@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    """Revoke the current JWT access token by adding its jti to revoked_tokens."""
    jwt_payload = get_jwt()
    user_id = int(get_jwt_identity())
    auth_service.revoke_jwt_payload(jwt_payload, user_id)
    return success_response(data={}, message="Logged out successfully.")

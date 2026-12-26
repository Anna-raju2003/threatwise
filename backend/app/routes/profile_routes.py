"""
app/routes/profile_routes.py
----------------------------
User profile REST API endpoints:
- GET /api/profile
- PUT /api/profile
- PUT /api/profile/password
"""

from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import limiter
from app.services import auth_service
from app.utils.responses import error_response, success_response

profile_bp = Blueprint("profile", __name__, url_prefix="/api/profile")


@profile_bp.route("", methods=["GET"])
@jwt_required()
def get_profile():
    """Return user profile, total points, daily lives, and game progress."""
    user_id = int(get_jwt_identity())
    profile = auth_service.get_current_user_details(user_id, include_progress=True)
    if not profile:
        return error_response("User profile not found.", 404, "Not found")

    return success_response(data={"profile": profile}, message="Profile retrieved successfully.")


@profile_bp.route("", methods=["PUT"])
@jwt_required()
def update_profile():
    """Update permitted profile fields (username, email, age or date_of_birth)."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Request body must be valid JSON.", 400, "Invalid JSON")

    user_id = int(get_jwt_identity())
    updated, err, status = auth_service.update_user_profile(user_id, payload)
    if err:
        return error_response(err, status, "Profile update failed")

    return success_response(data={"profile": updated}, message="Profile updated successfully.")


@profile_bp.route("/password", methods=["PUT"])
@jwt_required()
@limiter.limit("5 per minute")
def change_password():
    """Change password after verifying the user's current password."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Request body must be valid JSON.", 400, "Invalid JSON")

    user_id = int(get_jwt_identity())
    ok, err, status = auth_service.change_user_password(user_id, payload)
    if not ok:
        return error_response(err, status, "Password change failed")

    return success_response(data={}, message="Password changed successfully.")

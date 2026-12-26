"""
app/routes/lives_routes.py
--------------------------
Daily lives REST API endpoints:
- GET  /api/lives
- POST /api/lives/reset  (INTERNAL ONLY - protected by X-Internal-API-Key header)
"""

import hmac

from flask import Blueprint, current_app, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.services import lives_service
from app.utils.responses import error_response, success_response
from app.utils.validators import parse_positive_int

lives_bp = Blueprint("lives", __name__, url_prefix="/api/lives")


@lives_bp.route("", methods=["GET"])
@jwt_required()
def get_lives():
    """
    Return the logged-in user's remaining daily lives and next reset time.
    Automatically applies the configured daily reset if the reset time passed.
    """
    user_id = int(get_jwt_identity())
    game_id = parse_positive_int(request.args.get("game_id"))
    lives_data = lives_service.get_user_lives(user_id, game_id=game_id)
    return success_response(data={"lives": lives_data}, message="Daily lives retrieved.")


@lives_bp.route("/reset", methods=["POST"])
def reset_lives_internal_route():
    """
    Protected internal endpoint (e.g., for scheduled cron job or maintenance).
    Ordinary users CANNOT call this endpoint to reset their own lives.
    Requires the X-Internal-API-Key header matching INTERNAL_API_KEY in .env.
    """
    expected_key = current_app.config.get("INTERNAL_API_KEY", "")
    if not expected_key:
        return error_response(
            "Internal lives reset endpoint is disabled.",
            403,
            "Forbidden",
        )

    provided_key = request.headers.get("X-Internal-API-Key", "")
    # Use constant-time comparison to prevent timing attacks
    if not provided_key or not hmac.compare_digest(provided_key, expected_key):
        return error_response(
            "Unauthorized. Ordinary users cannot reset their own lives.",
            403,
            "Forbidden",
        )

    payload = request.get_json(silent=True) or {}
    target_user_id = parse_positive_int(payload.get("user_id"))
    result = lives_service.reset_lives_internal(user_id=target_user_id)
    return success_response(data=result, message="Daily lives reset completed.")

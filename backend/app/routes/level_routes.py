"""
app/routes/level_routes.py
--------------------------
Levels REST API endpoints:
- GET  /api/levels/<level_id>
- POST /api/levels/<level_id>/submit
- GET  /api/levels/<level_id>/progress
"""

from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.services import game_service
from app.utils.responses import error_response, success_response

level_bp = Blueprint("levels", __name__, url_prefix="/api/levels")


@level_bp.route("/<int:level_id>", methods=["GET"])
@jwt_required()
def get_level(level_id: int):
    """
    Retrieve playable level content (questions/options WITHOUT correct answers).
    Returns 403 if the level is locked for this user.
    """
    user_id = int(get_jwt_identity())
    data, err, status = game_service.get_level_for_play(user_id, level_id)
    if err:
        return error_response(err, status, "Level access denied" if status == 403 else "Not found")

    return success_response(data=data, message="Level retrieved successfully.")


@level_bp.route("/<int:level_id>/submit", methods=["POST"])
@jwt_required()
def submit_level(level_id: int):
    """
    Submit answers for backend grading.
    Never trusts scores, points, or completion flags sent by the client.
    """
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Request body must be valid JSON.", 400, "Invalid JSON")

    user_id = int(get_jwt_identity())
    data, err, status = game_service.submit_level_attempt(user_id, level_id, payload)
    if err:
        return error_response(err, status, "Submission rejected")

    msg = (
        "Duplicate submission ignored; returning original result."
        if data.get("duplicate_submission")
        else ("Level completed!" if data.get("passed") else "Level not passed. Review the explanations and try again.")
    )
    return success_response(data=data, message=msg, status_code=200)


@level_bp.route("/<int:level_id>/progress", methods=["GET"])
@jwt_required()
def get_level_progress(level_id: int):
    """Retrieve the logged-in user's progress on a specific level."""
    user_id = int(get_jwt_identity())
    data, err, status = game_service.get_level_progress(user_id, level_id)
    if err:
        return error_response(err, status, "Not found")

    return success_response(data={"progress": data}, message="Level progress retrieved.")

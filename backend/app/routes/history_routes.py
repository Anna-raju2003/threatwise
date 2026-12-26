"""
app/routes/history_routes.py
----------------------------
Game history REST API endpoint:
- GET /api/history
"""

from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.models import attempt as attempt_model
from app.utils.responses import success_response
from app.utils.validators import parse_positive_int

history_bp = Blueprint("history", __name__, url_prefix="/api/history")


@history_bp.route("", methods=["GET"])
@jwt_required()
def get_game_history():
    """
    Return the logged-in user's game attempt history (newest first).
    Optional query params: ?game_id=1&limit=50&offset=0
    """
    user_id = int(get_jwt_identity())
    game_id = parse_positive_int(request.args.get("game_id"))
    limit = min(parse_positive_int(request.args.get("limit"), 50) or 50, 100)
    offset = max(int(request.args.get("offset", 0)) if str(request.args.get("offset", "0")).isdigit() else 0, 0)

    attempts = attempt_model.list_history_for_user(
        user_id=user_id,
        game_id=game_id,
        limit=limit,
        offset=offset,
    )
    return success_response(
        data={"history": attempts, "limit": limit, "offset": offset},
        message="Game history retrieved successfully.",
    )

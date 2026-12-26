"""
app/routes/game_routes.py
-------------------------
Games REST API endpoints:
- GET /api/games
- GET /api/games/<game_id>
- GET /api/games/<game_id>/levels
"""

from flask import Blueprint
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.services import game_service
from app.utils.responses import error_response, success_response

game_bp = Blueprint("games", __name__, url_prefix="/api/games")


@game_bp.route("", methods=["GET"])
@jwt_required()
def list_games():
    """List games appropriate to the logged-in user's age group."""
    user_id = int(get_jwt_identity())
    data, err, status = game_service.list_games_for_user(user_id)
    if err:
        return error_response(err, status, "Could not retrieve games")

    return success_response(data=data, message="Games retrieved successfully.")


@game_bp.route("/<int:game_id>", methods=["GET"])
@jwt_required()
def get_game(game_id: int):
    """Get details and progress summary for a single game."""
    user_id = int(get_jwt_identity())
    data, err, status = game_service.get_game_details(user_id, game_id)
    if err:
        return error_response(err, status, "Could not retrieve game")

    return success_response(data={"game": data}, message="Game retrieved successfully.")


@game_bp.route("/<int:game_id>/levels", methods=["GET"])
@jwt_required()
def get_game_levels(game_id: int):
    """List all levels for a game with lock/completion status."""
    user_id = int(get_jwt_identity())
    data, err, status = game_service.list_levels_for_game(user_id, game_id)
    if err:
        return error_response(err, status, "Could not retrieve levels")

    return success_response(data=data, message="Levels retrieved successfully.")

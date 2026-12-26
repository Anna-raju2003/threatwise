"""
app/routes/points_routes.py
---------------------------
Points REST API endpoints:
- GET /api/points
- GET /api/points/history
"""

from flask import Blueprint, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.models import points as points_model
from app.models import user as user_model
from app.utils.responses import error_response, success_response
from app.utils.validators import parse_positive_int

points_bp = Blueprint("points", __name__, url_prefix="/api/points")


@points_bp.route("", methods=["GET"])
@jwt_required()
def get_points():
    """Return total points earned through games for the logged-in user."""
    user_id = int(get_jwt_identity())
    user_row = user_model.find_by_id(user_id)
    if not user_row:
        return error_response("User not found.", 404, "Not found")

    summary = points_model.get_points_summary(user_id)
    return success_response(
        data={
            "total_points": int(user_row["total_points"]),
            "ledger_total": summary["total_points"],
            "total_awards": summary["total_awards"],
        },
        message="Points retrieved successfully.",
    )


@points_bp.route("/history", methods=["GET"])
@jwt_required()
def get_points_history():
    """Return paginated history of points awarded from games."""
    user_id = int(get_jwt_identity())
    limit = min(parse_positive_int(request.args.get("limit"), 50) or 50, 100)
    offset = max(int(request.args.get("offset", 0)) if str(request.args.get("offset", "0")).isdigit() else 0, 0)

    history = points_model.list_points_history(user_id, limit=limit, offset=offset)
    return success_response(
        data={"history": history, "limit": limit, "offset": offset},
        message="Points history retrieved successfully.",
    )

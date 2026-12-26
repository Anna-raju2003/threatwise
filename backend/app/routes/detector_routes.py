"""
app/routes/detector_routes.py
-----------------------------
Threat Detector REST API endpoints (completely separate from games, points, and lives):
- POST /api/detector/message
- POST /api/detector/url
- POST /api/detector/qr

Note: These endpoints require JWT authentication? We allow them with optional or
required auth — let's require NO game/life interaction and make them accessible
for ThreatWise users (using @jwt_required(optional=True) so both logged-in users
and public demo checks work cleanly, while rate limiting protects against abuse).
"""

from flask import Blueprint, current_app, request

from app.extensions import limiter
from app.services import detector_service
from app.utils.responses import error_response, success_response

detector_bp = Blueprint("detector", __name__, url_prefix="/api/detector")


@detector_bp.route("/message", methods=["POST"])
@limiter.limit("20 per minute")
def detect_message():
    """Analyze submitted text for scam/phishing warning signs without storing it."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Request body must be valid JSON.", 400, "Invalid JSON")

    result, err, status = detector_service.analyze_message(payload.get("message", ""))
    if err:
        return error_response(err, status, "Detection error")

    return success_response(data=result, message="Message risk assessment completed.")


@detector_bp.route("/url", methods=["POST"])
@limiter.limit("20 per minute")
def detect_url():
    """Analyze URL format and suspicious indicators WITHOUT visiting the URL."""
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return error_response("Request body must be valid JSON.", 400, "Invalid JSON")

    result, err, status = detector_service.analyze_url(payload.get("url", ""))
    if err:
        return error_response(err, status, "Detection error")

    return success_response(data=result, message="URL risk assessment completed.")


@detector_bp.route("/qr", methods=["POST"])
@limiter.limit("10 per minute")
def detect_qr():
    """Validate and decode an uploaded QR image in memory and inspect its content."""
    uploaded_file = request.files.get("file") or request.files.get("image")
    result, err, status = detector_service.analyze_qr_upload(
        file_storage=uploaded_file,
        allowed_extensions=current_app.config["ALLOWED_IMAGE_EXTENSIONS"],
        max_size_bytes=current_app.config["MAX_CONTENT_LENGTH"],
    )
    if err:
        return error_response(err, status, "QR detection error")

    return success_response(data=result, message="QR code risk assessment completed.")

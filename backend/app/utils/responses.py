"""
app/utils/responses.py
----------------------
Standardized JSON response helpers so every ThreatWise API endpoint returns
a consistent, React-friendly structure.

Success format:
    {
        "success": true,
        "message": "User registered successfully.",
        "data": { ... }
    }

Error format:
    {
        "success": false,
        "error": "Validation error",
        "message": "Email format is invalid.",
        "details": { ... }   # optional
    }
"""

from datetime import date, datetime
from decimal import Decimal
from flask import jsonify


def _serialize_value(value):
    """Convert MySQL/Python types (datetime, date, Decimal) into JSON-safe values."""
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: _serialize_value(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_serialize_value(item) for item in value]
    return value


def success_response(data=None, message: str = "OK", status_code: int = 200):
    """Return a consistent JSON success response."""
    payload = {
        "success": True,
        "message": message,
        "data": _serialize_value(data) if data is not None else {},
    }
    return jsonify(payload), status_code


def error_response(
    message: str,
    status_code: int = 400,
    error: str = "Request error",
    details=None,
):
    """Return a consistent JSON error response."""
    payload = {
        "success": False,
        "error": error,
        "message": message,
    }
    if details is not None:
        payload["details"] = _serialize_value(details)
    return jsonify(payload), status_code

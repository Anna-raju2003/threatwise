"""
app/services/auth_service.py
----------------------------
Business logic for registration, login, logout, profile updates,
and password changes.
"""

from datetime import datetime, timezone

from flask import current_app

from app.db import transaction
from app.extensions import bcrypt
from app.models import progress as progress_model
from app.models import token_blocklist
from app.models import user as user_model
from app.services import lives_service
from app.utils.validators import (
    parse_and_validate_age_or_dob,
    validate_email,
    validate_password,
    validate_username,
)


def _format_user(user_row: dict) -> dict:
    """Return a clean user dict guaranteed to contain NO password hash."""
    return {
        "id": user_row["id"],
        "username": user_row["username"],
        "email": user_row["email"],
        "age": user_row["age"],
        "date_of_birth": user_row["date_of_birth"],
        "age_group": user_row.get("age_group"),
        "age_group_label": user_row.get("age_group_label"),
        "total_points": int(user_row.get("total_points") or 0),
        "created_at": user_row.get("created_at"),
        "updated_at": user_row.get("updated_at"),
    }


def _resolve_db_age_group(age: int, cursor=None) -> dict | None:
    """Look up matching age group row from DB, falling back to config boundaries."""
    group = user_model.get_age_group_for_age(age, cursor=cursor)
    if group:
        return group
    # Fallback: match against AGE_GROUPS_CONFIG code if age is above highest DB max_age
    groups = current_app.config.get("AGE_GROUPS", [])
    if groups:
        highest = max(groups, key=lambda g: g["max_age"])
        if age >= highest["min_age"]:
            return user_model.get_age_group_by_code(highest["code"], cursor=cursor)
    return None


def register_user(payload: dict) -> tuple[dict | None, str | None, int]:
    """
    Validate and register a new user, hash password with bcrypt, and
    initialize their daily lives row inside a single database transaction.
    Returns (data, error_message, status_code).
    """
    username = (payload.get("username") or "").strip()
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""
    age_value = payload.get("age")
    dob_value = payload.get("date_of_birth")

    ok, err = validate_username(username)
    if not ok:
        return None, err, 400

    ok, err = validate_email(email)
    if not ok:
        return None, err, 400

    ok, err = validate_password(password)
    if not ok:
        return None, err, 400

    ok, age_info, err = parse_and_validate_age_or_dob(
        age_value=age_value,
        dob_value=dob_value,
        age_groups=current_app.config.get("AGE_GROUPS"),
    )
    if not ok:
        return None, err, 400

    # Prevent duplicate email / username
    if user_model.find_by_email(email):
        return None, "An account with this email already exists.", 409
    if user_model.find_by_username(username):
        return None, "This username is already taken.", 409

    # Hash password securely (never store plain text)
    password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    with transaction() as (_, cursor):
        age_group_row = _resolve_db_age_group(age_info["age"], cursor=cursor)
        age_group_id = age_group_row["id"] if age_group_row else None

        user_id = user_model.create_user(
            username=username,
            email=email,
            password_hash=password_hash,
            age=age_info["age"],
            date_of_birth=age_info["date_of_birth"],
            age_group_id=age_group_id,
            cursor=cursor,
        )
        # Initialize daily lives row atomically with account creation
        lives_service.ensure_and_sync_lives(user_id=user_id, cursor=cursor)
        created_user = user_model.find_by_id(user_id, cursor=cursor)

    return _format_user(created_user), None, 201


def authenticate_user(payload: dict) -> tuple[dict | None, str | None, int]:
    """Verify email and password, returning safe user info on success."""
    email = (payload.get("email") or "").strip().lower()
    password = payload.get("password") or ""

    if not email or not password:
        return None, "Email and password are required.", 400

    user_row = user_model.find_by_email(email, include_password=True)
    if not user_row or not user_row.get("is_active", True):
        # Generic message prevents revealing whether the email exists
        return None, "Invalid email or password.", 401

    if not bcrypt.check_password_hash(user_row["password_hash"], password):
        return None, "Invalid email or password.", 401

    return _format_user(user_row), None, 200


def revoke_jwt_payload(jwt_payload: dict, user_id: int | None) -> None:
    """Persist a revoked JWT's jti in MySQL so logout invalidates the token."""
    jti = jwt_payload.get("jti")
    exp_ts = jwt_payload.get("exp")
    expires_at = (
        datetime.fromtimestamp(exp_ts, tz=timezone.utc).replace(tzinfo=None)
        if exp_ts
        else None
    )
    if jti:
        token_blocklist.revoke_token(jti=jti, user_id=user_id, expires_at=expires_at)


def get_current_user_details(user_id: int, include_progress: bool = False) -> dict | None:
    """Return current user info (and optionally game progress + daily lives)."""
    user_row = user_model.find_by_id(user_id)
    if not user_row:
        return None
    result = _format_user(user_row)
    if include_progress:
        result["game_progress"] = progress_model.get_game_progress_for_user(user_id)
        result["lives"] = lives_service.get_user_lives(user_id)
    return result


def update_user_profile(user_id: int, payload: dict) -> tuple[dict | None, str | None, int]:
    """Update username, email, and/or age/date_of_birth for the logged-in user."""
    current = user_model.find_by_id(user_id)
    if not current:
        return None, "User not found.", 404

    new_username = (payload.get("username") if "username" in payload else current["username"]).strip()
    new_email = (payload.get("email") if "email" in payload else current["email"]).strip().lower()

    ok, err = validate_username(new_username)
    if not ok:
        return None, err, 400

    ok, err = validate_email(new_email)
    if not ok:
        return None, err, 400

    # Check uniqueness only if changed
    if new_email.lower() != current["email"].lower():
        existing = user_model.find_by_email(new_email)
        if existing and existing["id"] != user_id:
            return None, "That email is already used by another account.", 409

    if new_username.lower() != current["username"].lower():
        existing = user_model.find_by_username(new_username)
        if existing and existing["id"] != user_id:
            return None, "That username is already taken.", 409

    new_age = current["age"]
    new_dob = current["date_of_birth"]
    new_age_group_id = current["age_group_id"]

    if "age" in payload or "date_of_birth" in payload:
        ok, age_info, err = parse_and_validate_age_or_dob(
            age_value=payload.get("age"),
            dob_value=payload.get("date_of_birth"),
            age_groups=current_app.config.get("AGE_GROUPS"),
        )
        if not ok:
            return None, err, 400
        new_age = age_info["age"]
        new_dob = age_info["date_of_birth"]
        ag_row = _resolve_db_age_group(new_age)
        new_age_group_id = ag_row["id"] if ag_row else None

    user_model.update_profile(
        user_id=user_id,
        username=new_username,
        email=new_email,
        age=new_age,
        date_of_birth=new_dob,
        age_group_id=new_age_group_id,
    )
    updated = user_model.find_by_id(user_id)
    return _format_user(updated), None, 200


def change_user_password(user_id: int, payload: dict) -> tuple[bool, str | None, int]:
    """Verify current_password and update to a validated new_password."""
    current_password = payload.get("current_password") or ""
    new_password = payload.get("new_password") or ""

    if not current_password or not new_password:
        return False, "Both current_password and new_password are required.", 400

    ok, err = validate_password(new_password)
    if not ok:
        return False, err, 400

    user_row = user_model.find_by_id(user_id, include_password=True)
    if not user_row:
        return False, "User not found.", 404

    if not bcrypt.check_password_hash(user_row["password_hash"], current_password):
        return False, "Current password is incorrect.", 401

    if current_password == new_password:
        return False, "New password must be different from your current password.", 400

    new_hash = bcrypt.generate_password_hash(new_password).decode("utf-8")
    user_model.update_password(user_id, new_hash)
    return True, None, 200

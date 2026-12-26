"""
app/services/lives_service.py
-----------------------------
Daily lives policy and reset logic.

All policy settings come from config.py / .env:
- DAILY_LIVES_MAX       (default: 5)
- LIVES_SCOPE           ("global" or "per_game")
- LIVES_RESET_HOUR      (0-23, default: 0)
- LIVES_RESET_MINUTE    (0-59, default: 0)
- LIVES_RESET_TIMEZONE  (IANA timezone name, default: "UTC")
- DEDUCT_LIFE_ON_FAILURE (True/False, default: True)
"""

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import current_app

from app.models import lives as lives_model


def resolve_scope_key(game_id: int | None = None) -> str:
    """
    Return 'global' when lives are shared across all games (default),
    or 'game:<id>' when LIVES_SCOPE='per_game'.
    """
    scope = current_app.config.get("LIVES_SCOPE", "global")
    if scope == "per_game" and game_id is not None:
        return f"game:{game_id}"
    return "global"


def _get_reset_timezone():
    """Return configured ZoneInfo, falling back to UTC if invalid."""
    tz_name = current_app.config.get("LIVES_RESET_TIMEZONE", "UTC")
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return timezone.utc


def compute_reset_window(now_utc: datetime | None = None) -> tuple[datetime, datetime]:
    """
    Calculate the most recent scheduled reset time and the next scheduled reset
    time, both returned as naive UTC datetimes (matching MySQL DATETIME columns).
    """
    now_utc = now_utc or datetime.now(timezone.utc)
    if now_utc.tzinfo is None:
        now_utc = now_utc.replace(tzinfo=timezone.utc)

    tz = _get_reset_timezone()
    hour = int(current_app.config.get("LIVES_RESET_HOUR", 0))
    minute = int(current_app.config.get("LIVES_RESET_MINUTE", 0))

    local_now = now_utc.astimezone(tz)
    today_reset_local = local_now.replace(hour=hour, minute=minute, second=0, microsecond=0)

    if local_now >= today_reset_local:
        last_reset_local = today_reset_local
        next_reset_local = today_reset_local + timedelta(days=1)
    else:
        last_reset_local = today_reset_local - timedelta(days=1)
        next_reset_local = today_reset_local

    last_reset_utc = last_reset_local.astimezone(timezone.utc).replace(tzinfo=None)
    next_reset_utc = next_reset_local.astimezone(timezone.utc).replace(tzinfo=None)
    return last_reset_utc, next_reset_utc


def format_lives_payload(row: dict) -> dict:
    """Format a user_lives DB row into a clean React-friendly dictionary."""
    return {
        "lives_remaining": int(row["lives_remaining"]),
        "max_lives": int(row["max_lives"]),
        "scope": current_app.config.get("LIVES_SCOPE", "global"),
        "scope_key": row["scope_key"],
        "last_reset_at": row["last_reset_at"],
        "next_reset_at": row["next_reset_at"],
        "reset_timezone": current_app.config.get("LIVES_RESET_TIMEZONE", "UTC"),
        "reset_time_local": f"{int(current_app.config.get('LIVES_RESET_HOUR', 0)):02d}:{int(current_app.config.get('LIVES_RESET_MINUTE', 0)):02d}",
        "can_play": int(row["lives_remaining"]) > 0,
    }


def ensure_and_sync_lives(
    user_id: int,
    game_id: int | None = None,
    cursor=None,
    for_update: bool = False,
) -> dict:
    """
    Ensure the user has a lives row and automatically reset it if the
    configured daily reset time has passed.
    """
    scope_key = resolve_scope_key(game_id)
    max_lives = int(current_app.config.get("DAILY_LIVES_MAX", 5))
    now_utc_naive = datetime.now(timezone.utc).replace(tzinfo=None)
    last_reset_utc, next_reset_utc = compute_reset_window()

    row = lives_model.get_lives_row(user_id, scope_key, cursor=cursor, for_update=for_update)
    if row is None:
        lives_model.create_lives_row(
            user_id=user_id,
            scope_key=scope_key,
            max_lives=max_lives,
            last_reset_at=last_reset_utc,
            next_reset_at=next_reset_utc,
            cursor=cursor,
        )
        row = lives_model.get_lives_row(user_id, scope_key, cursor=cursor, for_update=for_update)
        return row

    # Check if the daily reset boundary has arrived
    if row["next_reset_at"] <= now_utc_naive:
        lives_model.reset_lives_row(
            user_id=user_id,
            scope_key=scope_key,
            max_lives=max_lives,
            last_reset_at=last_reset_utc,
            next_reset_at=next_reset_utc,
            cursor=cursor,
        )
        row = lives_model.get_lives_row(user_id, scope_key, cursor=cursor, for_update=for_update)

    return row


def get_user_lives(user_id: int, game_id: int | None = None) -> dict:
    """Public helper returning current synced daily lives payload."""
    row = ensure_and_sync_lives(user_id, game_id=game_id)
    return format_lives_payload(row)


def consume_life_if_enabled(user_id: int, game_id: int | None, cursor) -> bool:
    """
    Subtract 1 life inside an active transaction if DEDUCT_LIFE_ON_FAILURE is True.
    Returns True if a life was actually deducted.
    """
    if not current_app.config.get("DEDUCT_LIFE_ON_FAILURE", True):
        return False
    scope_key = resolve_scope_key(game_id)
    affected = lives_model.decrement_life(user_id, scope_key, cursor=cursor)
    return affected > 0


def reset_lives_internal(user_id: int | None = None) -> dict:
    """
    Force-reset lives for one user or all users (ONLY for protected internal route).
    """
    max_lives = int(current_app.config.get("DAILY_LIVES_MAX", 5))
    last_reset_utc, next_reset_utc = compute_reset_window()

    if user_id is not None:
        scope_key = resolve_scope_key(None)
        row = ensure_and_sync_lives(user_id)
        lives_model.reset_lives_row(
            user_id=user_id,
            scope_key=scope_key,
            max_lives=max_lives,
            last_reset_at=last_reset_utc,
            next_reset_at=next_reset_utc,
        )
        updated = lives_model.get_lives_row(user_id, scope_key)
        return {"rows_reset": 1 if row else 0, "lives": format_lives_payload(updated)}

    count = lives_model.reset_all_lives(max_lives, last_reset_utc, next_reset_utc)
    return {
        "rows_reset": count,
        "max_lives": max_lives,
        "last_reset_at": last_reset_utc,
        "next_reset_at": next_reset_utc,
    }

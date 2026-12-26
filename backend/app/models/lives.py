"""
app/models/lives.py
-------------------
Database helper functions for the `user_lives` table.
Uses `scope_key` so lives stay independent of individual games ('global')
or can easily switch to per-game ('game:<id>') via config.
"""

from datetime import datetime

from app.db import db_cursor


def get_lives_row(user_id: int, scope_key: str = "global", cursor=None, for_update: bool = False) -> dict | None:
    """Fetch the user_lives row for the given user and scope_key."""
    lock_clause = " FOR UPDATE" if for_update else ""
    sql = f"""
        SELECT id, user_id, scope_key, lives_remaining, max_lives,
               last_reset_at, next_reset_at, updated_at
        FROM user_lives
        WHERE user_id = %s AND scope_key = %s
        LIMIT 1{lock_clause}
    """
    if cursor is not None:
        cursor.execute(sql, (user_id, scope_key))
        return cursor.fetchone()
    with db_cursor() as (_, cur):
        cur.execute(sql, (user_id, scope_key))
        return cur.fetchone()


def create_lives_row(
    user_id: int,
    scope_key: str,
    max_lives: int,
    last_reset_at: datetime,
    next_reset_at: datetime,
    cursor=None,
) -> int:
    """Create the initial daily lives row for a user."""
    sql = """
        INSERT INTO user_lives (user_id, scope_key, lives_remaining, max_lives, last_reset_at, next_reset_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE id = id
    """
    params = (user_id, scope_key, max_lives, max_lives, last_reset_at, next_reset_at)
    if cursor is not None:
        cursor.execute(sql, params)
        return cursor.lastrowid
    with db_cursor() as (_, cur):
        cur.execute(sql, params)
        return cur.lastrowid


def reset_lives_row(
    user_id: int,
    scope_key: str,
    max_lives: int,
    last_reset_at: datetime,
    next_reset_at: datetime,
    cursor=None,
) -> None:
    """Reset a user's remaining lives back to max_lives and update reset timestamps."""
    sql = """
        UPDATE user_lives
        SET lives_remaining = %s,
            max_lives = %s,
            last_reset_at = %s,
            next_reset_at = %s
        WHERE user_id = %s AND scope_key = %s
    """
    params = (max_lives, max_lives, last_reset_at, next_reset_at, user_id, scope_key)
    if cursor is not None:
        cursor.execute(sql, params)
        return
    with db_cursor() as (_, cur):
        cur.execute(sql, params)


def reset_all_lives(max_lives: int, last_reset_at: datetime, next_reset_at: datetime) -> int:
    """Reset lives for ALL rows (used by protected internal maintenance route)."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            UPDATE user_lives
            SET lives_remaining = %s,
                max_lives = %s,
                last_reset_at = %s,
                next_reset_at = %s
            """,
            (max_lives, max_lives, last_reset_at, next_reset_at),
        )
        return cursor.rowcount


def decrement_life(user_id: int, scope_key: str, cursor) -> int:
    """Safely subtract 1 life (never drops below 0) and return updated row count."""
    cursor.execute(
        """
        UPDATE user_lives
        SET lives_remaining = GREATEST(0, lives_remaining - 1)
        WHERE user_id = %s AND scope_key = %s AND lives_remaining > 0
        """,
        (user_id, scope_key),
    )
    return cursor.rowcount

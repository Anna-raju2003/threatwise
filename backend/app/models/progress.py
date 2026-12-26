"""
app/models/progress.py
----------------------
Database helper functions for `user_game_progress` and `user_level_progress`.
"""

from datetime import datetime, timezone

from app.db import db_cursor


def _now_utc_naive() -> datetime:
    """Return current UTC datetime without tzinfo (matches MySQL DATETIME)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def get_game_progress_for_user(user_id: int) -> list[dict]:
    """Return progress summary across all games the user has started."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT
                ugp.game_id,
                g.title AS game_title,
                g.game_type,
                ugp.levels_completed,
                ugp.total_points,
                ugp.status,
                ugp.last_played_at,
                ugp.completed_at,
                (SELECT COUNT(*) FROM levels l WHERE l.game_id = g.id AND l.is_active = TRUE) AS total_levels
            FROM user_game_progress ugp
            JOIN games g ON ugp.game_id = g.id
            WHERE ugp.user_id = %s
            ORDER BY ugp.updated_at DESC
            """,
            (user_id,),
        )
        return cursor.fetchall()


def get_single_game_progress(user_id: int, game_id: int) -> dict | None:
    """Return one user's progress row for a specific game."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT user_id, game_id, levels_completed, total_points,
                   status, last_played_at, completed_at
            FROM user_game_progress
            WHERE user_id = %s AND game_id = %s
            LIMIT 1
            """,
            (user_id, game_id),
        )
        return cursor.fetchone()


def get_level_progress_map(user_id: int, game_id: int) -> dict[int, dict]:
    """Return {level_id: progress_row} for all levels a user touched in a game."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT level_id, is_unlocked, is_completed, best_score,
                   attempts_count, points_earned, unlocked_at, completed_at
            FROM user_level_progress
            WHERE user_id = %s AND game_id = %s
            """,
            (user_id, game_id),
        )
        rows = cursor.fetchall()
        return {row["level_id"]: row for row in rows}


def get_user_level_progress(user_id: int, level_id: int, cursor=None) -> dict | None:
    """Return a user's progress row for one specific level."""
    sql = """
        SELECT id, user_id, game_id, level_id, is_unlocked, is_completed,
               best_score, attempts_count, points_earned, unlocked_at, completed_at
        FROM user_level_progress
        WHERE user_id = %s AND level_id = %s
        LIMIT 1
    """
    if cursor is not None:
        cursor.execute(sql, (user_id, level_id))
        return cursor.fetchone()
    with db_cursor() as (_, cur):
        cur.execute(sql, (user_id, level_id))
        return cur.fetchone()


def unlock_level(user_id: int, game_id: int, level_id: int, cursor) -> None:
    """Mark a level as unlocked for a user (safe to call repeatedly)."""
    now = _now_utc_naive()
    cursor.execute(
        """
        INSERT INTO user_level_progress
            (user_id, game_id, level_id, is_unlocked, unlocked_at)
        VALUES (%s, %s, %s, TRUE, %s)
        ON DUPLICATE KEY UPDATE
            is_unlocked = TRUE,
            unlocked_at = COALESCE(unlocked_at, VALUES(unlocked_at))
        """,
        (user_id, game_id, level_id, now),
    )


def upsert_level_progress_after_attempt(
    user_id: int,
    game_id: int,
    level_id: int,
    score_percent: int,
    passed: bool,
    points_earned: int,
    cursor,
) -> None:
    """Update user_level_progress atomically after grading an attempt."""
    now = _now_utc_naive()
    completed_at = now if passed else None
    cursor.execute(
        """
        INSERT INTO user_level_progress
            (user_id, game_id, level_id, is_unlocked, is_completed,
             best_score, attempts_count, points_earned, unlocked_at, completed_at)
        VALUES (%s, %s, %s, TRUE, %s, %s, 1, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            is_unlocked = TRUE,
            is_completed = is_completed OR VALUES(is_completed),
            best_score = GREATEST(best_score, VALUES(best_score)),
            attempts_count = attempts_count + 1,
            points_earned = points_earned + VALUES(points_earned),
            completed_at = COALESCE(completed_at, VALUES(completed_at))
        """,
        (user_id, game_id, level_id, passed, score_percent, points_earned, now, completed_at),
    )


def recalculate_game_progress(user_id: int, game_id: int, points_added: int, cursor) -> dict:
    """Recompute levels_completed and status for user_game_progress inside a transaction."""
    now = _now_utc_naive()
    cursor.execute(
        """
        SELECT COUNT(*) AS total_levels
        FROM levels
        WHERE game_id = %s AND is_active = TRUE
        """,
        (game_id,),
    )
    total_levels = cursor.fetchone()["total_levels"]

    cursor.execute(
        """
        SELECT COUNT(*) AS completed_levels
        FROM user_level_progress
        WHERE user_id = %s AND game_id = %s AND is_completed = TRUE
        """,
        (user_id, game_id),
    )
    completed_levels = cursor.fetchone()["completed_levels"]

    is_game_done = total_levels > 0 and completed_levels >= total_levels
    status = "completed" if is_game_done else "in_progress"
    completed_at = now if is_game_done else None

    cursor.execute(
        """
        INSERT INTO user_game_progress
            (user_id, game_id, levels_completed, total_points, status, last_played_at, completed_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON DUPLICATE KEY UPDATE
            levels_completed = VALUES(levels_completed),
            total_points = total_points + VALUES(total_points),
            status = VALUES(status),
            last_played_at = VALUES(last_played_at),
            completed_at = COALESCE(completed_at, VALUES(completed_at))
        """,
        (user_id, game_id, completed_levels, points_added, status, now, completed_at),
    )
    return {
        "levels_completed": completed_levels,
        "total_levels": total_levels,
        "status": status,
    }

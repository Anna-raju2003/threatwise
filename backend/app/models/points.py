"""
app/models/points.py
--------------------
Database helper functions for the `points_ledger` table.
UNIQUE(attempt_id) guarantees the same attempt can never award points twice.
"""

from app.db import db_cursor


def record_points_entry(
    user_id: int,
    game_id: int,
    level_id: int,
    attempt_id: int,
    points: int,
    reason: str,
    cursor,
) -> int:
    """Insert a points award row inside a transaction."""
    cursor.execute(
        """
        INSERT INTO points_ledger (user_id, game_id, level_id, attempt_id, points, reason)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (user_id, game_id, level_id, attempt_id, points, reason),
    )
    return cursor.lastrowid


def get_points_summary(user_id: int) -> dict:
    """Return total points and count of point-earning events for a user."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT
                COALESCE(SUM(points), 0) AS ledger_total,
                COUNT(*) AS total_awards
            FROM points_ledger
            WHERE user_id = %s
            """,
            (user_id,),
        )
        summary = cursor.fetchone()
        return {
            "total_points": int(summary["ledger_total"] or 0),
            "total_awards": int(summary["total_awards"] or 0),
        }


def list_points_history(user_id: int, limit: int = 50, offset: int = 0) -> list[dict]:
    """Return a user's points ledger entries, newest first."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT
                pl.id,
                pl.game_id,
                g.title AS game_title,
                pl.level_id,
                l.level_number,
                l.title AS level_title,
                pl.attempt_id,
                pl.points,
                pl.reason,
                pl.created_at
            FROM points_ledger pl
            JOIN games g ON pl.game_id = g.id
            JOIN levels l ON pl.level_id = l.id
            WHERE pl.user_id = %s
            ORDER BY pl.created_at DESC, pl.id DESC
            LIMIT %s OFFSET %s
            """,
            (user_id, limit, offset),
        )
        return cursor.fetchall()

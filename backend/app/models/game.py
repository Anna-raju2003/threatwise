"""
app/models/game.py
------------------
Database helper functions for the `games` table.
"""

from app.db import db_cursor


def list_games_by_age_group(age_group_id: int) -> list[dict]:
    """Return active games matching the user's age group, along with level counts."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT
                g.id,
                g.slug,
                g.title,
                g.description,
                g.game_type,
                g.difficulty,
                g.icon_name,
                g.display_order,
                ag.code AS age_group,
                ag.label AS age_group_label,
                COUNT(DISTINCT l.id) AS total_levels
            FROM games g
            JOIN age_groups ag ON g.age_group_id = ag.id
            LEFT JOIN levels l ON l.game_id = g.id AND l.is_active = TRUE
            WHERE g.age_group_id = %s AND g.is_active = TRUE
            GROUP BY g.id, g.slug, g.title, g.description, g.game_type,
                     g.difficulty, g.icon_name, g.display_order, ag.code, ag.label
            ORDER BY g.display_order ASC, g.id ASC
            """,
            (age_group_id,),
        )
        return cursor.fetchall()


def list_all_active_games() -> list[dict]:
    """Return all active games (used when filtering or browsing)."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT
                g.id,
                g.slug,
                g.title,
                g.description,
                g.game_type,
                g.difficulty,
                g.icon_name,
                g.display_order,
                g.age_group_id,
                ag.code AS age_group,
                ag.label AS age_group_label,
                COUNT(DISTINCT l.id) AS total_levels
            FROM games g
            JOIN age_groups ag ON g.age_group_id = ag.id
            LEFT JOIN levels l ON l.game_id = g.id AND l.is_active = TRUE
            WHERE g.is_active = TRUE
            GROUP BY g.id, g.slug, g.title, g.description, g.game_type,
                     g.difficulty, g.icon_name, g.display_order, g.age_group_id,
                     ag.code, ag.label
            ORDER BY ag.min_age ASC, g.display_order ASC, g.id ASC
            """
        )
        return cursor.fetchall()


def get_game_by_id(game_id: int) -> dict | None:
    """Return full metadata for a single active game."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT
                g.id,
                g.slug,
                g.title,
                g.description,
                g.game_type,
                g.difficulty,
                g.icon_name,
                g.age_group_id,
                g.is_active,
                ag.code AS age_group,
                ag.label AS age_group_label,
                COUNT(DISTINCT l.id) AS total_levels
            FROM games g
            JOIN age_groups ag ON g.age_group_id = ag.id
            LEFT JOIN levels l ON l.game_id = g.id AND l.is_active = TRUE
            WHERE g.id = %s AND g.is_active = TRUE
            GROUP BY g.id, g.slug, g.title, g.description, g.game_type,
                     g.difficulty, g.icon_name, g.age_group_id, g.is_active,
                     ag.code, ag.label
            LIMIT 1
            """,
            (game_id,),
        )
        return cursor.fetchone()

"""
app/models/attempt.py
---------------------
Database helper functions for the `game_attempts` table (game history).
"""

import json

from app.db import db_cursor


def find_by_submission_key(user_id: int, submission_key: str, cursor=None) -> dict | None:
    """Check if this submission_key was already processed for the user."""
    sql = """
        SELECT id, user_id, game_id, level_id, score_percent, correct_count,
               total_questions, is_completed, points_earned, life_deducted, attempted_at
        FROM game_attempts
        WHERE user_id = %s AND submission_key = %s
        LIMIT 1
    """
    if cursor is not None:
        cursor.execute(sql, (user_id, submission_key))
        return cursor.fetchone()
    with db_cursor() as (_, cur):
        cur.execute(sql, (user_id, submission_key))
        return cur.fetchone()


def create_attempt(
    user_id: int,
    game_id: int,
    level_id: int,
    score_percent: int,
    correct_count: int,
    total_questions: int,
    is_completed: bool,
    points_earned: int,
    life_deducted: bool,
    submission_key: str | None,
    submitted_answers: list | dict,
    cursor,
) -> int:
    """Insert a new game attempt row and return its ID."""
    cursor.execute(
        """
        INSERT INTO game_attempts (
            user_id, game_id, level_id, score_percent, correct_count,
            total_questions, is_completed, points_earned, life_deducted,
            submission_key, submitted_answers
        )
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            game_id,
            level_id,
            score_percent,
            correct_count,
            total_questions,
            is_completed,
            points_earned,
            life_deducted,
            submission_key,
            json.dumps(submitted_answers),
        ),
    )
    return cursor.lastrowid


def list_history_for_user(user_id: int, game_id: int | None = None, limit: int = 50, offset: int = 0) -> list[dict]:
    """Return paginated game history for a user, newest first."""
    params: list = [user_id]
    where_extra = ""
    if game_id is not None:
        where_extra = "AND ga.game_id = %s"
        params.append(game_id)
    params.extend([limit, offset])

    with db_cursor() as (_, cursor):
        cursor.execute(
            f"""
            SELECT
                ga.id AS attempt_id,
                ga.game_id,
                g.title AS game_title,
                g.game_type,
                ga.level_id,
                l.level_number,
                l.title AS level_title,
                ga.score_percent,
                ga.correct_count,
                ga.total_questions,
                ga.is_completed,
                ga.points_earned,
                ga.life_deducted,
                ga.attempted_at
            FROM game_attempts ga
            JOIN games g ON ga.game_id = g.id
            JOIN levels l ON ga.level_id = l.id
            WHERE ga.user_id = %s {where_extra}
            ORDER BY ga.attempted_at DESC, ga.id DESC
            LIMIT %s OFFSET %s
            """,
            tuple(params),
        )
        return cursor.fetchall()

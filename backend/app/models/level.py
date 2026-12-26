"""
app/models/level.py
-------------------
Database helper functions for `levels`, `questions`, and `question_options`.

IMPORTANT SECURITY RULE:
- `get_questions_for_player()` NEVER selects `is_correct`, `correct_text`, or
  `explanation`, so correct answers cannot leak before submission.
- `get_questions_for_grading()` includes correct answers ONLY for backend grading.
"""

import json

from app.db import db_cursor


def _parse_metadata(raw):
    """Ensure MySQL JSON columns are returned as Python dicts/lists."""
    if raw is None:
        return None
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError):
        return None


def list_levels_by_game(game_id: int) -> list[dict]:
    """Return active levels for a game ordered by level_number."""
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT id, game_id, level_number, title, description,
                   game_format, pass_score, max_points
            FROM levels
            WHERE game_id = %s AND is_active = TRUE
            ORDER BY level_number ASC
            """,
            (game_id,),
        )
        return cursor.fetchall()


def get_level_by_id(level_id: int, cursor=None) -> dict | None:
    """Return a single active level along with its parent game's metadata."""
    sql = """
        SELECT
            l.id,
            l.game_id,
            l.level_number,
            l.title,
            l.description,
            l.game_format,
            l.pass_score,
            l.max_points,
            g.title AS game_title,
            g.game_type,
            g.age_group_id,
            ag.code AS age_group
        FROM levels l
        JOIN games g ON l.game_id = g.id
        JOIN age_groups ag ON g.age_group_id = ag.id
        WHERE l.id = %s AND l.is_active = TRUE AND g.is_active = TRUE
        LIMIT 1
    """
    if cursor is not None:
        cursor.execute(sql, (level_id,))
        return cursor.fetchone()
    with db_cursor() as (_, cur):
        cur.execute(sql, (level_id,))
        return cur.fetchone()


def get_next_level(game_id: int, current_level_number: int, cursor=None) -> dict | None:
    """Find the next active level in the same game, if one exists."""
    sql = """
        SELECT id, game_id, level_number, title
        FROM levels
        WHERE game_id = %s AND level_number > %s AND is_active = TRUE
        ORDER BY level_number ASC
        LIMIT 1
    """
    if cursor is not None:
        cursor.execute(sql, (game_id, current_level_number))
        return cursor.fetchone()
    with db_cursor() as (_, cur):
        cur.execute(sql, (game_id, current_level_number))
        return cur.fetchone()


def get_questions_for_player(level_id: int) -> list[dict]:
    """
    Fetch questions and selectable options for display to the player.
    Strictly omits `is_correct`, `correct_text`, and `explanation`.
    """
    with db_cursor() as (_, cursor):
        cursor.execute(
            """
            SELECT id, question_order, question_type, prompt, metadata_json, points
            FROM questions
            WHERE level_id = %s
            ORDER BY question_order ASC
            """,
            (level_id,),
        )
        questions = cursor.fetchall()
        if not questions:
            return []

        q_ids = [q["id"] for q in questions]
        placeholders = ",".join(["%s"] * len(q_ids))
        cursor.execute(
            f"""
            SELECT id, question_id, option_order, option_text
            FROM question_options
            WHERE question_id IN ({placeholders})
            ORDER BY question_id ASC, option_order ASC
            """,
            tuple(q_ids),
        )
        options = cursor.fetchall()

    options_by_q: dict[int, list[dict]] = {}
    for opt in options:
        options_by_q.setdefault(opt["question_id"], []).append(
            {
                "id": opt["id"],
                "option_order": opt["option_order"],
                "option_text": opt["option_text"],
            }
        )

    for q in questions:
        q["metadata"] = _parse_metadata(q.pop("metadata_json", None))
        q["options"] = options_by_q.get(q["id"], [])

    return questions


def get_questions_for_grading(level_id: int, cursor=None) -> list[dict]:
    """
    Fetch questions WITH correct answers and explanations.
    Used ONLY inside the backend scoring service during submission grading.
    """
    def _fetch(cur):
        cur.execute(
            """
            SELECT id, question_order, question_type, prompt,
                   explanation, points, correct_text
            FROM questions
            WHERE level_id = %s
            ORDER BY question_order ASC
            """,
            (level_id,),
        )
        questions = cur.fetchall()
        if not questions:
            return []

        q_ids = [q["id"] for q in questions]
        placeholders = ",".join(["%s"] * len(q_ids))
        cur.execute(
            f"""
            SELECT id, question_id, option_order, option_text, is_correct
            FROM question_options
            WHERE question_id IN ({placeholders})
            ORDER BY question_id ASC, option_order ASC
            """,
            tuple(q_ids),
        )
        options = cur.fetchall()

        options_by_q: dict[int, list[dict]] = {}
        for opt in options:
            options_by_q.setdefault(opt["question_id"], []).append(opt)

        for q in questions:
            q["options"] = options_by_q.get(q["id"], [])
        return questions

    if cursor is not None:
        return _fetch(cursor)
    with db_cursor() as (_, cur):
        return _fetch(cur)

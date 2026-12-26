"""
app/services/game_service.py
----------------------------
Business logic for listing age-appropriate games, enforcing level unlocking,
serving level challenges without revealing answers, and processing attempts
atomically inside a MySQL transaction.
"""

from app.db import transaction
from app.models import attempt as attempt_model
from app.models import game as game_model
from app.models import level as level_model
from app.models import points as points_model
from app.models import progress as progress_model
from app.models import user as user_model
from app.services import lives_service, scoring_service


def list_games_for_user(user_id: int) -> tuple[dict | None, str | None, int]:
    """Return games matching the user's configured age group + their progress."""
    user_row = user_model.find_by_id(user_id)
    if not user_row:
        return None, "User not found.", 404

    age_group_id = user_row.get("age_group_id")
    if not age_group_id:
        return {"age_group": None, "games": []}, None, 200

    games = game_model.list_games_by_age_group(age_group_id)
    progress_list = progress_model.get_game_progress_for_user(user_id)
    progress_map = {p["game_id"]: p for p in progress_list}

    enriched = []
    for g in games:
        prog = progress_map.get(g["id"])
        enriched.append(
            {
                **g,
                "progress": {
                    "levels_completed": int(prog["levels_completed"]) if prog else 0,
                    "total_levels": int(g["total_levels"]),
                    "total_points": int(prog["total_points"]) if prog else 0,
                    "status": prog["status"] if prog else "not_started",
                    "last_played_at": prog["last_played_at"] if prog else None,
                    "completed_at": prog["completed_at"] if prog else None,
                },
            }
        )

    return {
        "age_group": user_row.get("age_group"),
        "age_group_label": user_row.get("age_group_label"),
        "games": enriched,
    }, None, 200


def get_game_details(user_id: int, game_id: int) -> tuple[dict | None, str | None, int]:
    """Return details for a single game (enforcing age group visibility)."""
    user_row = user_model.find_by_id(user_id)
    if not user_row:
        return None, "User not found.", 404

    game = game_model.get_game_by_id(game_id)
    if not game:
        return None, "Game not found.", 404

    if user_row.get("age_group_id") and game["age_group_id"] != user_row["age_group_id"]:
        return None, "This game is not assigned to your age group.", 403

    prog = progress_model.get_single_game_progress(user_id, game_id)
    return {
        **game,
        "progress": {
            "levels_completed": int(prog["levels_completed"]) if prog else 0,
            "total_levels": int(game["total_levels"]),
            "total_points": int(prog["total_points"]) if prog else 0,
            "status": prog["status"] if prog else "not_started",
            "last_played_at": prog["last_played_at"] if prog else None,
            "completed_at": prog["completed_at"] if prog else None,
        },
    }, None, 200


def _is_level_unlocked(level: dict, user_id: int, progress_row: dict | None) -> bool:
    """
    Determine on the backend whether a user is allowed to access a level.
    Rule:
      - The very first level of a game (level_number == 1) is always unlocked.
      - Any subsequent level is unlocked ONLY if user_level_progress says so.
    """
    if int(level["level_number"]) == 1:
        return True
    return bool(progress_row and progress_row.get("is_unlocked"))


def list_levels_for_game(user_id: int, game_id: int) -> tuple[dict | None, str | None, int]:
    """Return all active levels for a game with backend-verified lock/completion status."""
    game_data, err, status = get_game_details(user_id, game_id)
    if err:
        return None, err, status

    levels = level_model.list_levels_by_game(game_id)
    progress_map = progress_model.get_level_progress_map(user_id, game_id)

    result_levels = []
    for lvl in levels:
        prog = progress_map.get(lvl["id"])
        unlocked = _is_level_unlocked(lvl, user_id, prog)
        result_levels.append(
            {
                **lvl,
                "is_unlocked": unlocked,
                "is_completed": bool(prog and prog.get("is_completed")),
                "best_score": int(prog["best_score"]) if prog else 0,
                "attempts_count": int(prog["attempts_count"]) if prog else 0,
                "points_earned": int(prog["points_earned"]) if prog else 0,
            }
        )

    return {
        "game_id": game_id,
        "game_title": game_data["title"],
        "levels": result_levels,
    }, None, 200


def get_level_for_play(user_id: int, level_id: int) -> tuple[dict | None, str | None, int]:
    """
    Return a level's playable questions/options (NO correct answers!).
    Blocks access to:
      - games outside the user's age group (403)
      - locked levels (403)
    """
    user_row = user_model.find_by_id(user_id)
    if not user_row:
        return None, "User not found.", 404

    level = level_model.get_level_by_id(level_id)
    if not level:
        return None, "Level not found.", 404

    if user_row.get("age_group_id") and level["age_group_id"] != user_row["age_group_id"]:
        return None, "This level belongs to a game outside your age group.", 403

    prog = progress_model.get_user_level_progress(user_id, level_id)
    if not _is_level_unlocked(level, user_id, prog):
        return None, "This level is locked. Complete the previous level first.", 403

    questions = level_model.get_questions_for_player(level_id)
    lives_info = lives_service.get_user_lives(user_id, game_id=level["game_id"])

    return {
        "level": level,
        "is_unlocked": True,
        "is_completed": bool(prog and prog.get("is_completed")),
        "best_score": int(prog["best_score"]) if prog else 0,
        "lives": lives_info,
        "questions": questions,
    }, None, 200


def get_level_progress(user_id: int, level_id: int) -> tuple[dict | None, str | None, int]:
    """Return the logged-in user's progress on a specific level."""
    level = level_model.get_level_by_id(level_id)
    if not level:
        return None, "Level not found.", 404

    prog = progress_model.get_user_level_progress(user_id, level_id)
    unlocked = _is_level_unlocked(level, user_id, prog)

    return {
        "level_id": level_id,
        "game_id": level["game_id"],
        "level_number": level["level_number"],
        "title": level["title"],
        "is_unlocked": unlocked,
        "is_completed": bool(prog and prog.get("is_completed")),
        "best_score": int(prog["best_score"]) if prog else 0,
        "attempts_count": int(prog["attempts_count"]) if prog else 0,
        "points_earned": int(prog["points_earned"]) if prog else 0,
        "unlocked_at": prog["unlocked_at"] if prog else None,
        "completed_at": prog["completed_at"] if prog else None,
    }, None, 200


def submit_level_attempt(user_id: int, level_id: int, payload: dict) -> tuple[dict | None, str | None, int]:
    """
    Grade a user's level attempt and update progress, points, next-level unlock,
    and daily lives atomically in a single MySQL transaction.

    Note: Any score, points, or completion fields submitted by the frontend
    are completely ignored. Everything is computed on the backend.
    """
    submitted_answers = payload.get("answers")
    if not isinstance(submitted_answers, list) or len(submitted_answers) == 0:
        return None, "Please provide a non-empty 'answers' list.", 400

    submission_key = payload.get("submission_key")
    if submission_key is not None:
        submission_key = str(submission_key).strip()[:64] or None

    user_row = user_model.find_by_id(user_id)
    if not user_row:
        return None, "User not found.", 404

    level = level_model.get_level_by_id(level_id)
    if not level:
        return None, "Level not found.", 404

    if user_row.get("age_group_id") and level["age_group_id"] != user_row["age_group_id"]:
        return None, "This level belongs to a game outside your age group.", 403

    with transaction() as (_, cursor):
        # 1. Prevent duplicate processing when a client retries with the same submission_key
        if submission_key:
            existing_attempt = attempt_model.find_by_submission_key(
                user_id, submission_key, cursor=cursor
            )
            if existing_attempt:
                lives_row = lives_service.ensure_and_sync_lives(
                    user_id, game_id=level["game_id"], cursor=cursor
                )
                return {
                    "duplicate_submission": True,
                    "attempt_id": existing_attempt["id"],
                    "score_percent": existing_attempt["score_percent"],
                    "correct_count": existing_attempt["correct_count"],
                    "total_questions": existing_attempt["total_questions"],
                    "passed": bool(existing_attempt["is_completed"]),
                    "points_earned": int(existing_attempt["points_earned"]),
                    "life_deducted": bool(existing_attempt["life_deducted"]),
                    "lives": lives_service.format_lives_payload(lives_row),
                }, None, 200

        # 2. Verify the level is unlocked for this user
        prev_level_prog = progress_model.get_user_level_progress(
            user_id, level_id, cursor=cursor
        )
        if not _is_level_unlocked(level, user_id, prev_level_prog):
            return None, "This level is locked. Complete the previous level first.", 403

        # 3. Sync and check remaining daily lives (row-locked with FOR UPDATE)
        lives_row = lives_service.ensure_and_sync_lives(
            user_id, game_id=level["game_id"], cursor=cursor, for_update=True
        )
        if int(lives_row["lives_remaining"]) <= 0:
            return (
                None,
                "You have no lives remaining today. Please wait until your daily lives reset.",
                403,
            )

        # 4. Load grading questions & compute score on the backend
        questions = level_model.get_questions_for_grading(level_id, cursor=cursor)
        grading = scoring_service.grade_level_submission(
            level=level,
            questions=questions,
            submitted_answers=submitted_answers,
            previous_level_progress=prev_level_prog,
        )

        # 5. Deduct 1 life if attempt failed (and policy enables deduction)
        life_deducted = False
        if not grading["passed"]:
            life_deducted = lives_service.consume_life_if_enabled(
                user_id, level["game_id"], cursor=cursor
            )

        # 6. Insert attempt record into game_attempts
        attempt_id = attempt_model.create_attempt(
            user_id=user_id,
            game_id=level["game_id"],
            level_id=level_id,
            score_percent=grading["score_percent"],
            correct_count=grading["correct_count"],
            total_questions=grading["total_questions"],
            is_completed=grading["passed"],
            points_earned=grading["points_earned"],
            life_deducted=life_deducted,
            submission_key=submission_key,
            submitted_answers=submitted_answers,
            cursor=cursor,
        )

        # 7. Record points in ledger & increment user total_points (only if > 0)
        if grading["points_earned"] > 0:
            points_model.record_points_entry(
                user_id=user_id,
                game_id=level["game_id"],
                level_id=level_id,
                attempt_id=attempt_id,
                points=grading["points_earned"],
                reason=f"Completed {level['game_title']} - Level {level['level_number']}: {level['title']}",
                cursor=cursor,
            )
            user_model.add_total_points(user_id, grading["points_earned"], cursor=cursor)

        # 8. Update level progress & unlock the next level if passed
        progress_model.upsert_level_progress_after_attempt(
            user_id=user_id,
            game_id=level["game_id"],
            level_id=level_id,
            score_percent=grading["score_percent"],
            passed=grading["passed"],
            points_earned=grading["points_earned"],
            cursor=cursor,
        )

        next_level_unlocked = None
        if grading["passed"]:
            next_lvl = level_model.get_next_level(
                level["game_id"], level["level_number"], cursor=cursor
            )
            if next_lvl:
                progress_model.unlock_level(
                    user_id, level["game_id"], next_lvl["id"], cursor=cursor
                )
                next_level_unlocked = next_lvl

        # 9. Recalculate overall progress for this game
        game_progress = progress_model.recalculate_game_progress(
            user_id, level["game_id"], grading["points_earned"], cursor=cursor
        )

        updated_lives = lives_service.ensure_and_sync_lives(
            user_id, game_id=level["game_id"], cursor=cursor
        )
        updated_user = user_model.find_by_id(user_id, cursor=cursor)

    return {
        "duplicate_submission": False,
        "attempt_id": attempt_id,
        "game_id": level["game_id"],
        "level_id": level_id,
        "score_percent": grading["score_percent"],
        "pass_score": grading["pass_score"],
        "correct_count": grading["correct_count"],
        "total_questions": grading["total_questions"],
        "passed": grading["passed"],
        "points_earned": grading["points_earned"],
        "total_points": int(updated_user["total_points"]),
        "life_deducted": life_deducted,
        "next_level_unlocked": next_level_unlocked,
        "game_progress": game_progress,
        "lives": lives_service.format_lives_payload(updated_lives),
        "feedback": grading["feedback"],
    }, None, 200

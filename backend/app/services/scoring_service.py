"""
app/services/scoring_service.py
-------------------------------
Backend-only grading and point calculation.
Never trusts scores, points, or completion flags sent by the frontend.
"""

from flask import current_app


def _normalize_selected_ids(answer_entry: dict) -> set[int]:
    """Extract a clean set of integer option IDs from a submitted answer."""
    ids = set()
    if "selected_option_ids" in answer_entry and isinstance(answer_entry["selected_option_ids"], list):
        for raw in answer_entry["selected_option_ids"]:
            try:
                ids.add(int(raw))
            except (TypeError, ValueError):
                continue
    elif "selected_option_id" in answer_entry and answer_entry["selected_option_id"] is not None:
        try:
            ids.add(int(answer_entry["selected_option_id"]))
        except (TypeError, ValueError):
            pass
    return ids


def grade_level_submission(
    level: dict,
    questions: list[dict],
    submitted_answers: list[dict],
    previous_level_progress: dict | None = None,
) -> dict:
    """
    Grade submitted answers against the database's correct answers.

    Expected `submitted_answers` format:
        [
            {"question_id": 1, "selected_option_id": 2},
            {"question_id": 2, "selected_option_ids": [5, 6, 7]},
            {"question_id": 3, "text_answer": "MFA"}
        ]
    """
    if not questions:
        return {
            "score_percent": 0,
            "correct_count": 0,
            "total_questions": 0,
            "passed": False,
            "points_earned": 0,
            "potential_points": 0,
            "feedback": [],
        }

    # Map submitted answers by question_id (last entry wins if duplicated)
    answer_map: dict[int, dict] = {}
    for entry in submitted_answers:
        if not isinstance(entry, dict):
            continue
        try:
            qid = int(entry.get("question_id"))
        except (TypeError, ValueError):
            continue
        answer_map[qid] = entry

    correct_count = 0
    total_possible_points = 0
    earned_raw_points = 0
    feedback = []

    for q in questions:
        q_points = int(q.get("points") or 0)
        total_possible_points += q_points
        entry = answer_map.get(q["id"], {})
        q_type = q.get("question_type", "single_choice")

        is_correct = False
        if q_type == "short_answer":
            expected = (q.get("correct_text") or "").strip().lower()
            provided = str(entry.get("text_answer") or "").strip().lower()
            is_correct = bool(expected) and provided == expected
        else:
            correct_option_ids = {
                int(opt["id"]) for opt in q.get("options", []) if opt.get("is_correct")
            }
            selected_ids = _normalize_selected_ids(entry)
            is_correct = bool(correct_option_ids) and selected_ids == correct_option_ids

        if is_correct:
            correct_count += 1
            earned_raw_points += q_points

        feedback.append(
            {
                "question_id": q["id"],
                "is_correct": is_correct,
                "explanation": q.get("explanation") or "",
                "points_awarded": q_points if is_correct else 0,
            }
        )

    total_questions = len(questions)
    score_percent = round((correct_count / total_questions) * 100) if total_questions else 0
    pass_score = int(level.get("pass_score", 70))
    passed = score_percent >= pass_score

    # Cap potential points by level.max_points if configured
    level_max = int(level.get("max_points") or total_possible_points)
    computed_points = min(earned_raw_points, level_max) if passed else 0

    # Apply configurable repeat-points policy to prevent point farming
    policy = current_app.config.get("POINTS_POLICY", "first_completion_only")
    already_completed = bool(previous_level_progress and previous_level_progress.get("is_completed"))
    previous_points = int(previous_level_progress.get("points_earned") or 0) if previous_level_progress else 0

    if not passed:
        points_earned = 0
    elif already_completed:
        if policy == "allow_repeat_improvement":
            points_earned = max(0, computed_points - previous_points)
        else:
            points_earned = 0
    else:
        points_earned = computed_points

    return {
        "score_percent": score_percent,
        "correct_count": correct_count,
        "total_questions": total_questions,
        "passed": passed,
        "pass_score": pass_score,
        "points_earned": int(points_earned),
        "potential_points": computed_points,
        "already_completed": already_completed,
        "feedback": feedback,
    }

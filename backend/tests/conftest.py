"""
tests/conftest.py
-----------------
Shared pytest fixtures for ThreatWise backend tests.

Why we use an in-memory FakeDatabase here:
- So you can run `pytest` immediately on any computer even before MySQL is running.
- Every route, bcrypt password hash, JWT token, revocation check, level lock,
  point calculation, daily life rule, and Threat Detector check still runs
  through the REAL Flask app and service code!
"""

from contextlib import contextmanager
from datetime import datetime, timezone

import pytest

from app import create_app
from app.config import TestConfig
from app.models import (
    attempt as attempt_model,
    game as game_model,
    level as level_model,
    lives as lives_model,
    points as points_model,
    progress as progress_model,
    token_blocklist,
    user as user_model,
)
import app.services.auth_service as auth_service
import app.services.game_service as game_service


class InMemoryStore:
    """Simple in-memory stand-in for MySQL tables during unit/API tests."""

    def __init__(self):
        self.age_groups = [
            {"id": 1, "code": "children", "label": "Children", "min_age": 6, "max_age": 12, "description": "Kids"},
            {"id": 2, "code": "teens", "label": "Teens", "min_age": 13, "max_age": 17, "description": "Teens"},
            {"id": 3, "code": "adults", "label": "Adults", "min_age": 18, "max_age": 59, "description": "Adults"},
            {"id": 4, "code": "seniors", "label": "Seniors", "min_age": 60, "max_age": 120, "description": "Seniors"},
        ]
        self.users = {}
        self.next_user_id = 1
        self.revoked_jtis = set()

        self.games = [
            {
                "id": 1,
                "slug": "phishing-detective-adults",
                "title": "Phishing Detective",
                "description": "Catch phishing emails.",
                "game_type": "phishing_detective",
                "difficulty": "medium",
                "icon_name": "search",
                "display_order": 1,
                "age_group_id": 3,
                "is_active": True,
                "age_group": "adults",
                "age_group_label": "Adults",
                "total_levels": 2,
            },
            {
                "id": 2,
                "slug": "cyber-safety-kids",
                "title": "Cyber Safety Adventure",
                "description": "Stay safe online.",
                "game_type": "cyber_safety_adventure",
                "difficulty": "easy",
                "icon_name": "shield",
                "display_order": 1,
                "age_group_id": 1,
                "is_active": True,
                "age_group": "children",
                "age_group_label": "Children",
                "total_levels": 1,
            },
        ]
        self.levels = [
            {
                "id": 10,
                "game_id": 1,
                "level_number": 1,
                "title": "Inbox Red Flags",
                "description": "Spot phishing basics.",
                "game_format": "phishing_inspect",
                "pass_score": 100,
                "max_points": 100,
                "game_title": "Phishing Detective",
                "game_type": "phishing_detective",
                "age_group_id": 3,
                "age_group": "adults",
            },
            {
                "id": 11,
                "game_id": 1,
                "level_number": 2,
                "title": "Invoice Trap",
                "description": "Spot fake invoices.",
                "game_format": "phishing_inspect",
                "pass_score": 100,
                "max_points": 150,
                "game_title": "Phishing Detective",
                "game_type": "phishing_detective",
                "age_group_id": 3,
                "age_group": "adults",
            },
        ]
        self.questions_by_level = {
            10: [
                {
                    "id": 100,
                    "question_order": 1,
                    "question_type": "single_choice",
                    "prompt": "Is support@payr0ll-check.xyz legitimate?",
                    "metadata": {"sender_email": "support@payr0ll-check.xyz"},
                    "explanation": "Look-alike domain with a zero is a phishing red flag.",
                    "points": 100,
                    "correct_text": None,
                    "options": [
                        {"id": 1001, "question_id": 100, "option_order": 1, "option_text": "Yes, legitimate", "is_correct": False},
                        {"id": 1002, "question_id": 100, "option_order": 2, "option_text": "No, phishing", "is_correct": True},
                    ],
                }
            ],
            11: [
                {
                    "id": 101,
                    "question_order": 1,
                    "question_type": "single_choice",
                    "prompt": "Should you enable macros on an unexpected invoice?",
                    "metadata": None,
                    "explanation": "Never enable macros from unknown senders.",
                    "points": 150,
                    "correct_text": None,
                    "options": [
                        {"id": 1003, "question_id": 101, "option_order": 1, "option_text": "No, verify independently", "is_correct": True},
                        {"id": 1004, "question_id": 101, "option_order": 2, "option_text": "Yes, enable macros", "is_correct": False},
                    ],
                }
            ],
        }
        self.user_game_progress = {}   # (user_id, game_id) -> dict
        self.user_level_progress = {}  # (user_id, level_id) -> dict
        self.attempts = []
        self.next_attempt_id = 1
        self.points_ledger = []
        self.next_points_id = 1
        self.lives = {}  # (user_id, scope_key) -> dict


@contextmanager
def _fake_transaction():
    yield None, object()


@pytest.fixture
def store():
    return InMemoryStore()


@pytest.fixture
def app(store, monkeypatch):
    """Create a Flask test app wired to the InMemoryStore."""
    flask_app = create_app(TestConfig)

    # Patch transaction helper
    monkeypatch.setattr(auth_service, "transaction", _fake_transaction)
    monkeypatch.setattr(game_service, "transaction", _fake_transaction)

    # Helper to attach age group labels
    def _enrich_user(u, include_password=False):
        if u is None:
            return None
        ag = next((g for g in store.age_groups if g["id"] == u["age_group_id"]), None)
        data = {
            **u,
            "age_group": ag["code"] if ag else None,
            "age_group_label": ag["label"] if ag else None,
            "age_group_min": ag["min_age"] if ag else None,
            "age_group_max": ag["max_age"] if ag else None,
        }
        if not include_password:
            data.pop("password_hash", None)
        return data

    # --- Patch user_model ---
    monkeypatch.setattr(user_model, "get_age_group_for_age",
                        lambda age, cursor=None: next((g for g in store.age_groups if g["min_age"] <= age <= g["max_age"]), None))
    monkeypatch.setattr(user_model, "get_age_group_by_code",
                        lambda code, cursor=None: next((g for g in store.age_groups if g["code"] == code), None))
    monkeypatch.setattr(user_model, "find_by_email",
                        lambda email, include_password=False: next((_enrich_user(u, include_password) for u in store.users.values() if u["email"].lower() == email.lower()), None))
    monkeypatch.setattr(user_model, "find_by_username",
                        lambda username: next((_enrich_user(u, False) for u in store.users.values() if u["username"].lower() == username.lower()), None))
    monkeypatch.setattr(user_model, "find_by_id",
                        lambda uid, include_password=False, cursor=None: _enrich_user(store.users.get(uid), include_password))

    def _create_user(username, email, password_hash, age, date_of_birth, age_group_id, cursor=None):
        uid = store.next_user_id
        store.next_user_id += 1
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        store.users[uid] = {
            "id": uid,
            "username": username,
            "email": email.lower(),
            "password_hash": password_hash,
            "age": age,
            "date_of_birth": date_of_birth,
            "age_group_id": age_group_id,
            "total_points": 0,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }
        return uid

    monkeypatch.setattr(user_model, "create_user", _create_user)
    monkeypatch.setattr(user_model, "update_profile",
                        lambda user_id, username, email, age, date_of_birth, age_group_id: store.users[user_id].update(
                            {"username": username, "email": email.lower(), "age": age, "date_of_birth": date_of_birth, "age_group_id": age_group_id}
                        ))
    monkeypatch.setattr(user_model, "update_password",
                        lambda uid, new_hash: store.users[uid].update({"password_hash": new_hash}))
    monkeypatch.setattr(user_model, "add_total_points",
                        lambda uid, pts, cursor: store.users[uid].update({"total_points": store.users[uid]["total_points"] + pts}))

    # --- Patch token_blocklist ---
    monkeypatch.setattr(token_blocklist, "revoke_token", lambda jti, user_id, expires_at: store.revoked_jtis.add(jti))
    monkeypatch.setattr(token_blocklist, "is_token_revoked", lambda jti: jti in store.revoked_jtis)

    # --- Patch game_model ---
    monkeypatch.setattr(game_model, "list_games_by_age_group",
                        lambda ag_id: [dict(g) for g in store.games if g["age_group_id"] == ag_id and g["is_active"]])
    monkeypatch.setattr(game_model, "get_game_by_id",
                        lambda gid: next((dict(g) for g in store.games if g["id"] == gid and g["is_active"]), None))

    # --- Patch level_model ---
    monkeypatch.setattr(level_model, "list_levels_by_game",
                        lambda gid: [dict(l) for l in store.levels if l["game_id"] == gid])
    monkeypatch.setattr(level_model, "get_level_by_id",
                        lambda lid, cursor=None: next((dict(l) for l in store.levels if l["id"] == lid), None))
    monkeypatch.setattr(level_model, "get_next_level",
                        lambda gid, num, cursor=None: next((dict(l) for l in store.levels if l["game_id"] == gid and l["level_number"] > num), None))

    def _questions_for_player(lid):
        result = []
        for q in store.questions_by_level.get(lid, []):
            result.append({
                "id": q["id"],
                "question_order": q["question_order"],
                "question_type": q["question_type"],
                "prompt": q["prompt"],
                "metadata": q["metadata"],
                "points": q["points"],
                "options": [
                    {"id": o["id"], "option_order": o["option_order"], "option_text": o["option_text"]}
                    for o in q["options"]
                ],
            })
        return result

    monkeypatch.setattr(level_model, "get_questions_for_player", _questions_for_player)
    monkeypatch.setattr(level_model, "get_questions_for_grading",
                        lambda lid, cursor=None: [dict(q) for q in store.questions_by_level.get(lid, [])])

    # --- Patch progress_model ---
    monkeypatch.setattr(progress_model, "get_game_progress_for_user",
                        lambda uid: [dict(v) for (u, _), v in store.user_game_progress.items() if u == uid])
    monkeypatch.setattr(progress_model, "get_single_game_progress",
                        lambda uid, gid: dict(store.user_game_progress[(uid, gid)]) if (uid, gid) in store.user_game_progress else None)
    monkeypatch.setattr(progress_model, "get_level_progress_map",
                        lambda uid, gid: {l: dict(v) for (u, l), v in store.user_level_progress.items() if u == uid and v["game_id"] == gid})
    monkeypatch.setattr(progress_model, "get_user_level_progress",
                        lambda uid, lid, cursor=None: dict(store.user_level_progress[(uid, lid)]) if (uid, lid) in store.user_level_progress else None)

    def _unlock_level(uid, gid, lid, cursor):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        key = (uid, lid)
        if key not in store.user_level_progress:
            store.user_level_progress[key] = {
                "user_id": uid, "game_id": gid, "level_id": lid,
                "is_unlocked": True, "is_completed": False, "best_score": 0,
                "attempts_count": 0, "points_earned": 0,
                "unlocked_at": now, "completed_at": None,
            }
        else:
            store.user_level_progress[key]["is_unlocked"] = True

    def _upsert_level(user_id, game_id, level_id, score_percent, passed, points_earned, cursor):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        key = (user_id, level_id)
        if key not in store.user_level_progress:
            store.user_level_progress[key] = {
                "user_id": user_id, "game_id": game_id, "level_id": level_id,
                "is_unlocked": True, "is_completed": passed, "best_score": score_percent,
                "attempts_count": 1, "points_earned": points_earned,
                "unlocked_at": now, "completed_at": now if passed else None,
            }
        else:
            row = store.user_level_progress[key]
            row["is_unlocked"] = True
            row["is_completed"] = row["is_completed"] or passed
            row["best_score"] = max(row["best_score"], score_percent)
            row["attempts_count"] += 1
            row["points_earned"] += points_earned
            if passed and row["completed_at"] is None:
                row["completed_at"] = now

    def _recalc_game(uid, gid, points_added, cursor):
        now = datetime.now(timezone.utc).replace(tzinfo=None)
        total_levels = sum(1 for l in store.levels if l["game_id"] == gid)
        completed = sum(1 for (u, _), r in store.user_level_progress.items() if u == uid and r["game_id"] == gid and r["is_completed"])
        status = "completed" if total_levels > 0 and completed >= total_levels else "in_progress"
        key = (uid, gid)
        prev_pts = store.user_game_progress[key]["total_points"] if key in store.user_game_progress else 0
        g_title = next((g["title"] for g in store.games if g["id"] == gid), "")
        g_type = next((g["game_type"] for g in store.games if g["id"] == gid), "")
        store.user_game_progress[key] = {
            "game_id": gid, "game_title": g_title, "game_type": g_type,
            "levels_completed": completed, "total_levels": total_levels,
            "total_points": prev_pts + points_added, "status": status,
            "last_played_at": now, "completed_at": now if status == "completed" else None,
        }
        return {"levels_completed": completed, "total_levels": total_levels, "status": status}

    monkeypatch.setattr(progress_model, "unlock_level", _unlock_level)
    monkeypatch.setattr(progress_model, "upsert_level_progress_after_attempt", _upsert_level)
    monkeypatch.setattr(progress_model, "recalculate_game_progress", _recalc_game)

    # --- Patch attempt_model ---
    monkeypatch.setattr(attempt_model, "find_by_submission_key",
                        lambda uid, key, cursor=None: next((a for a in store.attempts if a["user_id"] == uid and a["submission_key"] == key), None))

    def _create_attempt(user_id, game_id, level_id, score_percent, correct_count,
                        total_questions, is_completed, points_earned, life_deducted,
                        submission_key, submitted_answers, cursor):
        aid = store.next_attempt_id
        store.next_attempt_id += 1
        lvl = next(l for l in store.levels if l["id"] == level_id)
        store.attempts.append({
            "id": aid, "attempt_id": aid, "user_id": user_id,
            "game_id": game_id, "game_title": lvl["game_title"], "game_type": lvl["game_type"],
            "level_id": level_id, "level_number": lvl["level_number"], "level_title": lvl["title"],
            "score_percent": score_percent, "correct_count": correct_count,
            "total_questions": total_questions, "is_completed": is_completed,
            "points_earned": points_earned, "life_deducted": life_deducted,
            "submission_key": submission_key,
            "attempted_at": datetime.now(timezone.utc).replace(tzinfo=None),
        })
        return aid

    monkeypatch.setattr(attempt_model, "create_attempt", _create_attempt)
    monkeypatch.setattr(attempt_model, "list_history_for_user",
                        lambda user_id, game_id=None, limit=50, offset=0: [
                            a for a in reversed(store.attempts)
                            if a["user_id"] == user_id and (game_id is None or a["game_id"] == game_id)
                        ][offset:offset + limit])

    # --- Patch points_model ---
    def _record_points(user_id, game_id, level_id, attempt_id, points, reason, cursor):
        pid = store.next_points_id
        store.next_points_id += 1
        lvl = next(l for l in store.levels if l["id"] == level_id)
        store.points_ledger.append({
            "id": pid, "user_id": user_id, "game_id": game_id, "game_title": lvl["game_title"],
            "level_id": level_id, "level_number": lvl["level_number"], "level_title": lvl["title"],
            "attempt_id": attempt_id, "points": points, "reason": reason,
            "created_at": datetime.now(timezone.utc).replace(tzinfo=None),
        })
        return pid

    monkeypatch.setattr(points_model, "record_points_entry", _record_points)
    monkeypatch.setattr(points_model, "get_points_summary",
                        lambda uid: {
                            "total_points": sum(p["points"] for p in store.points_ledger if p["user_id"] == uid),
                            "total_awards": sum(1 for p in store.points_ledger if p["user_id"] == uid),
                        })
    monkeypatch.setattr(points_model, "list_points_history",
                        lambda uid, limit=50, offset=0: [
                            p for p in reversed(store.points_ledger) if p["user_id"] == uid
                        ][offset:offset + limit])

    # --- Patch lives_model ---
    monkeypatch.setattr(lives_model, "get_lives_row",
                        lambda uid, scope_key="global", cursor=None, for_update=False: dict(store.lives[(uid, scope_key)]) if (uid, scope_key) in store.lives else None)

    def _create_lives(user_id, scope_key, max_lives, last_reset_at, next_reset_at, cursor=None):
        store.lives[(user_id, scope_key)] = {
            "id": len(store.lives) + 1, "user_id": user_id, "scope_key": scope_key,
            "lives_remaining": max_lives, "max_lives": max_lives,
            "last_reset_at": last_reset_at, "next_reset_at": next_reset_at,
        }
        return store.lives[(user_id, scope_key)]["id"]

    def _reset_lives(user_id, scope_key, max_lives, last_reset_at, next_reset_at, cursor=None):
        row = store.lives[(user_id, scope_key)]
        row.update({"lives_remaining": max_lives, "max_lives": max_lives, "last_reset_at": last_reset_at, "next_reset_at": next_reset_at})

    def _reset_all(max_lives, last_reset_at, next_reset_at):
        for row in store.lives.values():
            row.update({"lives_remaining": max_lives, "max_lives": max_lives, "last_reset_at": last_reset_at, "next_reset_at": next_reset_at})
        return len(store.lives)

    def _dec_life(uid, scope_key, cursor):
        row = store.lives.get((uid, scope_key))
        if row and row["lives_remaining"] > 0:
            row["lives_remaining"] -= 1
            return 1
        return 0

    monkeypatch.setattr(lives_model, "create_lives_row", _create_lives)
    monkeypatch.setattr(lives_model, "reset_lives_row", _reset_lives)
    monkeypatch.setattr(lives_model, "reset_all_lives", _reset_all)
    monkeypatch.setattr(lives_model, "decrement_life", _dec_life)

    return flask_app


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_headers(client):
    """Register an adult user and return Authorization Bearer headers."""
    resp = client.post(
        "/api/auth/register",
        json={
            "username": "alice_sec",
            "email": "alice@example.com",
            "password": "StrongPassword!123",
            "age": 25,
        },
    )
    assert resp.status_code == 201
    token = resp.get_json()["data"]["access_token"]
    return {"Authorization": f"Bearer {token}"}

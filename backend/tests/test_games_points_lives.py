"""Tests for age-grouped games, locked levels, scoring, duplicate prevention, history, and daily lives."""


def test_game_listing_matches_age_group(client, auth_headers):
    resp = client.get("/api/games", headers=auth_headers)
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["age_group"] == "adults"
    titles = [g["title"] for g in data["games"]]
    assert "Phishing Detective" in titles
    assert "Cyber Safety Adventure" not in titles  # children-only game hidden


def test_locked_level_access_is_blocked(client, auth_headers):
    # Level 11 is level 2 -> locked initially
    resp = client.get("/api/levels/11", headers=auth_headers)
    assert resp.status_code == 403
    assert "locked" in resp.get_json()["message"].lower()

    submit_locked = client.post(
        "/api/levels/11/submit",
        headers=auth_headers,
        json={"answers": [{"question_id": 101, "selected_option_id": 1003}]},
    )
    assert submit_locked.status_code == 403


def test_level_does_not_leak_answers_before_submit(client, auth_headers):
    resp = client.get("/api/levels/10", headers=auth_headers)
    assert resp.status_code == 200
    questions = resp.get_json()["data"]["questions"]
    assert len(questions) == 1
    assert "explanation" not in questions[0]
    for opt in questions[0]["options"]:
        assert "is_correct" not in opt


def test_successful_level_completion_points_and_unlock(client, auth_headers):
    # Try sending fake score/points from frontend — backend MUST ignore them!
    resp = client.post(
        "/api/levels/10/submit",
        headers=auth_headers,
        json={
            "score_percent": 999,
            "points_earned": 99999,
            "passed": True,
            "submission_key": "sub-key-001",
            "answers": [{"question_id": 100, "selected_option_id": 1002}],
        },
    )
    assert resp.status_code == 200
    data = resp.get_json()["data"]
    assert data["passed"] is True
    assert data["score_percent"] == 100
    assert data["points_earned"] == 100  # computed by backend, NOT 99999
    assert data["total_points"] == 100
    assert data["next_level_unlocked"]["id"] == 11

    # Retrying with same submission_key must NOT award duplicate points
    dup = client.post(
        "/api/levels/10/submit",
        headers=auth_headers,
        json={
            "submission_key": "sub-key-001",
            "answers": [{"question_id": 100, "selected_option_id": 1002}],
        },
    )
    assert dup.status_code == 200
    assert dup.get_json()["data"]["duplicate_submission"] is True

    # Re-completing same level also awards 0 extra points under first_completion_only policy
    repeat = client.post(
        "/api/levels/10/submit",
        headers=auth_headers,
        json={"answers": [{"question_id": 100, "selected_option_id": 1002}]},
    )
    assert repeat.status_code == 200
    assert repeat.get_json()["data"]["points_earned"] == 0

    pts = client.get("/api/points", headers=auth_headers)
    assert pts.get_json()["data"]["total_points"] == 100

    # Level 2 is now unlocked!
    lvl2 = client.get("/api/levels/11", headers=auth_headers)
    assert lvl2.status_code == 200

    hist = client.get("/api/history", headers=auth_headers)
    assert hist.status_code == 200
    assert len(hist.get_json()["data"]["history"]) == 2


def test_daily_lives_deduction_block_and_internal_reset(client, auth_headers):
    # Submit 5 wrong answers to exhaust all 5 daily lives
    for i in range(5):
        resp = client.post(
            "/api/levels/10/submit",
            headers=auth_headers,
            json={"answers": [{"question_id": 100, "selected_option_id": 1001}]},
        )
        assert resp.status_code == 200
        assert resp.get_json()["data"]["passed"] is False
        assert resp.get_json()["data"]["life_deducted"] is True
        assert resp.get_json()["data"]["lives"]["lives_remaining"] == 4 - i

    # 6th attempt must be blocked because lives_remaining == 0
    blocked = client.post(
        "/api/levels/10/submit",
        headers=auth_headers,
        json={"answers": [{"question_id": 100, "selected_option_id": 1002}]},
    )
    assert blocked.status_code == 403
    assert "no lives remaining" in blocked.get_json()["message"].lower()

    # Ordinary user cannot reset lives
    forbidden_reset = client.post("/api/lives/reset", headers=auth_headers)
    assert forbidden_reset.status_code == 403

    # Internal key resets lives properly
    internal_reset = client.post(
        "/api/lives/reset",
        headers={"X-Internal-API-Key": "test-internal-key"},
    )
    assert internal_reset.status_code == 200

    lives_after = client.get("/api/lives", headers=auth_headers)
    assert lives_after.get_json()["data"]["lives"]["lives_remaining"] == 5

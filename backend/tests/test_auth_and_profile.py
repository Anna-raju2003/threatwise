"""Tests for registration, login, duplicate checks, JWT protection, logout, and profile."""


def test_register_success_hides_password_hash(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "username": "new_user",
            "email": "new@example.com",
            "password": "StrongPassword!123",
            "age": 22,
        },
    )
    assert resp.status_code == 201
    body = resp.get_json()
    assert body["success"] is True
    assert "access_token" in body["data"]
    assert "password_hash" not in body["data"]["user"]
    assert body["data"]["user"]["age_group"] == "adults"


def test_duplicate_registration_rejected(client):
    payload = {
        "username": "bob_user",
        "email": "bob@example.com",
        "password": "StrongPassword!123",
        "age": 30,
    }
    first = client.post("/api/auth/register", json=payload)
    assert first.status_code == 201

    second = client.post("/api/auth/register", json={**payload, "username": "bob_other"})
    assert second.status_code == 409
    assert second.get_json()["success"] is False


def test_login_valid_and_invalid(client, auth_headers):
    ok_resp = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "StrongPassword!123"},
    )
    assert ok_resp.status_code == 200
    assert "access_token" in ok_resp.get_json()["data"]

    bad_resp = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "WrongPassword!123"},
    )
    assert bad_resp.status_code == 401
    assert bad_resp.get_json()["success"] is False


def test_protected_route_requires_jwt_and_logout_revokes_token(client, auth_headers):
    unauth = client.get("/api/auth/me")
    assert unauth.status_code == 401

    ok = client.get("/api/auth/me", headers=auth_headers)
    assert ok.status_code == 200
    assert ok.get_json()["data"]["user"]["email"] == "alice@example.com"

    logout_resp = client.post("/api/auth/logout", headers=auth_headers)
    assert logout_resp.status_code == 200

    after_logout = client.get("/api/auth/me", headers=auth_headers)
    assert after_logout.status_code == 401


def test_profile_view_update_and_password_change(client, auth_headers):
    prof = client.get("/api/profile", headers=auth_headers)
    assert prof.status_code == 200
    assert prof.get_json()["data"]["profile"]["lives"]["lives_remaining"] == 5

    upd = client.put(
        "/api/profile",
        headers=auth_headers,
        json={"username": "alice_updated", "age": 65},
    )
    assert upd.status_code == 200
    assert upd.get_json()["data"]["profile"]["age_group"] == "seniors"

    pw_bad = client.put(
        "/api/profile/password",
        headers=auth_headers,
        json={"current_password": "WrongPassword!1", "new_password": "NewStrongPassword!99"},
    )
    assert pw_bad.status_code == 401

    pw_ok = client.put(
        "/api/profile/password",
        headers=auth_headers,
        json={"current_password": "StrongPassword!123", "new_password": "NewStrongPassword!99"},
    )
    assert pw_ok.status_code == 200

    login_new = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "NewStrongPassword!99"},
    )
    assert login_new.status_code == 200

from __future__ import annotations


def test_register_login_and_me_flow(test_client):
    reg_res = test_client.post(
        "/api/auth/register",
        json={
            "name": "Ananya Rao",
            "email": "Ananya@Example.edu",
            "password": "secret-password-123",
        },
    )
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert reg_data["user"]["email"] == "ananya@example.edu"
    assert reg_data["user"]["student_id"].startswith("student-")
    token = reg_data["access_token"]

    # Duplicate email rejected
    dup_res = test_client.post(
        "/api/auth/register",
        json={
            "name": "Ananya Duplicate",
            "email": "ananya@example.edu",
            "password": "another-password",
        },
    )
    assert dup_res.status_code == 409

    # Wrong password rejected
    bad_login = test_client.post(
        "/api/auth/login",
        json={"email": "ananya@example.edu", "password": "wrong"},
    )
    assert bad_login.status_code == 401

    # Valid login succeeds
    good_login = test_client.post(
        "/api/auth/login",
        json={"email": "ananya@example.edu", "password": "secret-password-123"},
    )
    assert good_login.status_code == 200
    assert good_login.json()["user"]["id"] == reg_data["user"]["id"]

    # /api/auth/me validates bearer token
    me_res = test_client.get(
        "/api/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["name"] == "Ananya Rao"

    # Invalid token rejected
    bad_me = test_client.get(
        "/api/auth/me",
        headers={"Authorization": "Bearer invalid.token"},
    )
    assert bad_me.status_code == 401

    # Dedicated student profile exists for the registered user
    prof_res = test_client.get(f"/api/profile?student_id={reg_data['user']['student_id']}")
    assert prof_res.status_code == 200
    assert prof_res.json()["name"] == "Ananya Rao"

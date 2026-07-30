"""Integration tests for the admin authentication endpoints (Phase 2)."""


def test_register_success(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Prof. Rao", "email": "prof.rao@rit.edu", "password": "SuperSecret123"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["access_token"]
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["admin"]["email"] == "prof.rao@rit.edu"
    assert body["admin"]["name"] == "Prof. Rao"
    assert "password" not in body["admin"]
    assert "password_hash" not in body["admin"]


def test_register_rejects_short_password(client):
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Prof. Rao", "email": "prof.rao@rit.edu", "password": "short"},
    )
    assert response.status_code == 422


def test_register_duplicate_email_is_rejected(client, registered_admin):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "name": "Someone Else",
            "email": registered_admin["email"],
            "password": "AnotherPassword1",
        },
    )
    assert response.status_code == 409
    assert "already exists" in response.json()["detail"]


def test_login_success(client, registered_admin):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": registered_admin["email"], "password": registered_admin["password"]},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["access_token"]
    assert body["admin"]["email"] == registered_admin["email"]


def test_login_wrong_password_is_rejected(client, registered_admin):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": registered_admin["email"], "password": "WrongPassword1"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_login_nonexistent_email_is_rejected(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@rit.edu", "password": "WhateverPassword1"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password."


def test_me_with_valid_token(client, registered_admin):
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {registered_admin['access_token']}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == registered_admin["email"]


def test_me_without_token_is_rejected(client):
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_me_with_garbage_token_is_rejected(client):
    response = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer not-a-real-token"},
    )
    assert response.status_code == 401


def test_cors_preflight_allows_configured_frontend_origin(client):
    response = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"

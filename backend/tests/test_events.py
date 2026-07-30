"""Integration tests for event CRUD + lifecycle (Phase 3)."""


def test_create_event_generates_code_and_join_url(client, auth_headers):
    response = client.post(
        "/api/v1/events",
        headers=auth_headers,
        json={
            "name": "Tech Fiesta 2026",
            "department": "CSE",
            "event_date": "2026-09-12",
            "start_time": "18:30:00",
            "max_teams": 10,
            "max_team_size": 4,
        },
    )
    assert response.status_code == 201
    body = response.json()
    assert len(body["join_code"]) == 6
    assert body["join_code"].isdigit()
    assert body["join_url"].endswith(f"/join/{body['join_code']}")
    assert body["status"] == "draft"
    assert body["team_count"] == 0
    assert body["quiz_mode"] == "one_by_one"


def test_create_event_requires_auth(client):
    response = client.post(
        "/api/v1/events",
        json={
            "name": "No Auth Event",
            "department": "CSE",
            "event_date": "2026-09-12",
            "start_time": "18:30:00",
        },
    )
    assert response.status_code == 401


def test_list_events_only_returns_own_events(client, auth_headers, draft_event):
    other_admin = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other_admin['access_token']}"}

    response = client.get("/api/v1/events", headers=other_headers)
    assert response.status_code == 200
    assert response.json() == []

    response = client.get("/api/v1/events", headers=auth_headers)
    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["id"] == draft_event["id"]


def test_get_event_not_owned_returns_404(client, draft_event):
    other_admin = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other_admin['access_token']}"}

    response = client.get(f"/api/v1/events/{draft_event['id']}", headers=other_headers)
    assert response.status_code == 404


def test_edit_event(client, auth_headers, draft_event):
    response = client.patch(
        f"/api/v1/events/{draft_event['id']}",
        headers=auth_headers,
        json={"name": "Renamed Event", "max_teams": 5},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Renamed Event"
    assert body["max_teams"] == 5
    assert body["department"] == draft_event["department"]  # untouched fields preserved


def test_delete_event(client, auth_headers, draft_event):
    response = client.delete(f"/api/v1/events/{draft_event['id']}", headers=auth_headers)
    assert response.status_code == 204

    response = client.get(f"/api/v1/events/{draft_event['id']}", headers=auth_headers)
    assert response.status_code == 404


def test_open_then_close_registration(client, auth_headers, draft_event):
    response = client.post(
        f"/api/v1/events/{draft_event['id']}/open-registration", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["status"] == "registration_open"

    # Can't open again from registration_open
    response = client.post(
        f"/api/v1/events/{draft_event['id']}/open-registration", headers=auth_headers
    )
    assert response.status_code == 422

    response = client.post(
        f"/api/v1/events/{draft_event['id']}/close-registration", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["status"] == "draft"


def test_edit_blocked_once_live(client, auth_headers, draft_event):
    # Manually promote straight to "live" the only way currently possible —
    # open registration then flip status directly is not exposed yet
    # (that's Phase 5's job), so this test instead pins the edit-window rule
    # against the one transition Phase 3 *does* expose: draft <-> registration_open.
    client.post(f"/api/v1/events/{draft_event['id']}/open-registration", headers=auth_headers)
    response = client.patch(
        f"/api/v1/events/{draft_event['id']}",
        headers=auth_headers,
        json={"name": "Edit while registration is open"},
    )
    assert response.status_code == 200  # still editable in registration_open


def test_public_lookup_by_code(client, open_event):
    response = client.get(f"/api/v1/events/by-code/{open_event['join_code']}")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "registration_open"
    assert body["registered_team_count"] == 0
    assert "description" not in body  # public schema doesn't leak admin-only fields


def test_public_lookup_unknown_code_404(client):
    response = client.get("/api/v1/events/by-code/000000")
    assert response.status_code == 404

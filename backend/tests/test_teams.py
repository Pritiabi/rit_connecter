"""Integration tests for team registration + waiting lobby (Phase 3)."""


def _register(client, join_code, **overrides):
    payload = {
        "team_name": "Byte Busters",
        "leader_name": "Asha",
        "department": "Computer Science",
        "year": "3",
    }
    payload.update(overrides)
    return client.post(f"/api/v1/events/by-code/{join_code}/teams", json=payload)


def test_register_team_success(client, open_event):
    response = _register(
        client,
        open_event["join_code"],
        member_2="Rahul",
        member_3="Priya",
        college_name="RIT",
    )
    assert response.status_code == 201
    body = response.json()
    assert body["team"]["team_name"] == "Byte Busters"
    assert len(body["team"]["members"]) == 3
    assert body["team"]["members"][0]["is_leader"] is True
    assert body["event"]["join_code"] == open_event["join_code"]
    assert body["team_token"]


def test_register_rejected_when_registration_not_open(client, draft_event):
    response = _register(client, draft_event["join_code"])
    assert response.status_code == 422


def test_register_duplicate_team_name_rejected(client, open_event):
    first = _register(client, open_event["join_code"])
    assert first.status_code == 201

    second = _register(client, open_event["join_code"])
    assert second.status_code == 409


def test_register_duplicate_team_name_case_insensitive(client, open_event):
    _register(client, open_event["join_code"], team_name="Byte Busters")
    response = _register(client, open_event["join_code"], team_name="BYTE BUSTERS")
    assert response.status_code == 409


def test_register_rejects_over_max_team_size(client, auth_headers, open_event):
    # open_event fixture allows up to 4 members total — exactly at the cap succeeds.
    response = _register(
        client,
        open_event["join_code"],
        team_name="Exactly At Cap",
        member_2="A",
        member_3="B",
        member_4="C",
    )
    assert response.status_code == 201

    # A stricter event (max_team_size=2) rejects a 3-member registration.
    strict_event = client.post(
        "/api/v1/events",
        headers=auth_headers,
        json={
            "name": "Duo Challenge",
            "department": "CSE",
            "event_date": "2026-09-12",
            "start_time": "18:30:00",
            "max_team_size": 2,
        },
    ).json()
    client.post(f"/api/v1/events/{strict_event['id']}/open-registration", headers=auth_headers)

    response = _register(client, strict_event["join_code"], member_2="A", member_3="B")
    assert response.status_code == 422
    assert "member" in response.json()["detail"].lower()


def test_register_rejects_when_event_at_team_capacity(client, auth_headers, open_event):
    # open_event fixture (via draft_event) sets max_teams=2
    first = _register(client, open_event["join_code"], team_name="Team One")
    second = _register(client, open_event["join_code"], team_name="Team Two")
    assert first.status_code == 201
    assert second.status_code == 201

    third = _register(client, open_event["join_code"], team_name="Team Three")
    assert third.status_code == 422
    assert "maximum" in third.json()["detail"].lower()


def test_register_unknown_join_code_404(client):
    response = _register(client, "000000")
    assert response.status_code == 404


def test_teams_me_restores_session(client, open_event):
    register_response = _register(client, open_event["join_code"])
    token = register_response.json()["team_token"]

    response = client.get("/api/v1/teams/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["team"]["team_name"] == "Byte Busters"
    assert body["event"]["join_code"] == open_event["join_code"]


def test_teams_me_without_token_rejected(client):
    response = client.get("/api/v1/teams/me")
    assert response.status_code == 401


def test_admin_token_rejected_on_teams_me(client, auth_headers):
    """An admin's access token must not work as a team session token."""
    response = client.get("/api/v1/teams/me", headers=auth_headers)
    assert response.status_code == 401


def test_team_token_rejected_on_admin_routes(client, open_event):
    register_response = _register(client, open_event["join_code"])
    team_token = register_response.json()["team_token"]

    response = client.get(
        "/api/v1/events", headers={"Authorization": f"Bearer {team_token}"}
    )
    assert response.status_code == 401


def test_websocket_admin_receives_team_joined(client, auth_headers, open_event):
    admin_token = auth_headers["Authorization"].split(" ")[1]
    event_id = open_event["id"]

    with client.websocket_connect(f"/ws/events/{event_id}?token={admin_token}") as ws:
        response = _register(client, open_event["join_code"])
        assert response.status_code == 201

        message = ws.receive_json()
        assert message["type"] == "team_joined"
        assert message["payload"]["team"]["team_name"] == "Byte Busters"
        assert message["payload"]["total_teams"] == 1


def test_websocket_rejects_invalid_token(client, open_event):
    event_id = open_event["id"]
    try:
        with client.websocket_connect(f"/ws/events/{event_id}?token=not-a-real-token"):
            pass
        raised = False
    except Exception:
        raised = True
    assert raised


def test_list_event_teams_for_owner(client, auth_headers, open_event):
    _register(client, open_event["join_code"], team_name="Team One")
    _register(client, open_event["join_code"], team_name="Team Two")

    response = client.get(f"/api/v1/events/{open_event['id']}/teams", headers=auth_headers)
    assert response.status_code == 200
    names = {team["team_name"] for team in response.json()}
    assert names == {"Team One", "Team Two"}


def test_list_event_teams_requires_ownership(client, open_event):
    other_admin = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other2@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other_admin['access_token']}"}

    response = client.get(f"/api/v1/events/{open_event['id']}/teams", headers=other_headers)
    assert response.status_code == 404

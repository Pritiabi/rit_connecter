"""Integration tests for live quiz delivery (Phase 6)."""


def test_create_session_unpublished_quiz_rejected(client, auth_headers, open_event, draft_quiz, registered_team):
    response = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": draft_quiz["id"]},
    )
    assert response.status_code == 422
    assert "published" in response.json()["detail"].lower()


def test_create_session_without_teams_rejected(client, auth_headers, open_event, published_quiz):
    response = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"]},
    )
    assert response.status_code == 422
    assert "team" in response.json()["detail"].lower()


def test_create_session_success(client, auth_headers, open_event, published_quiz, registered_team):
    response = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"]},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "waiting"
    assert body["mode"] == "one_by_one"
    assert body["total_questions"] == 2
    assert body["team_count"] == 1


def test_duplicate_active_session_rejected(client, auth_headers, open_event, published_quiz, registered_team):
    first = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"]},
    )
    assert first.status_code == 201

    second = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"]},
    )
    assert second.status_code == 409


def test_start_session_success(client, auth_headers, open_event, published_quiz, registered_team):
    created = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"]},
    ).json()

    response = client.post(f"/api/v1/sessions/{created['id']}/start", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "live"


def test_get_active_session(client, auth_headers, open_event, published_quiz, registered_team):
    created = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"]},
    ).json()

    response = client.get(f"/api/v1/events/{open_event['id']}/active-session", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == created["id"]


def test_get_active_session_none_returns_404(client, auth_headers, open_event):
    response = client.get(f"/api/v1/events/{open_event['id']}/active-session", headers=auth_headers)
    assert response.status_code == 404


def test_open_next_question_one_by_one(client, auth_headers, live_session):
    response = client.post(f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["current_question_index"] == 0
    assert body["current_question"]["state_status"] == "open"
    # Admin's own view legitimately includes the correct answer.
    assert body["current_question"]["correct_option"] in ("A", "B", "C", "D")


def test_multiple_open_question_prevented(client, auth_headers, live_session):
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers)

    response = client.post(f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers)
    assert response.status_code == 422
    assert "close" in response.json()["detail"].lower()


def test_close_question(client, auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["current_question"]["state_status"] == "closed"


def test_close_question_that_is_not_open_rejected(client, auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers
    )
    assert response.status_code == 422


def test_reveal_requires_close_first(client, auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/reveal", headers=auth_headers
    )
    assert response.status_code == 422
    assert "close" in response.json()["detail"].lower()


def test_reveal_answer(client, auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/reveal", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["current_question"]["state_status"] == "revealed"


def test_reopen_question(client, auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/open", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["current_question"]["state_status"] == "open"


def test_reopen_after_reveal_rejected(client, auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/reveal", headers=auth_headers)

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/open", headers=auth_headers
    )
    assert response.status_code == 422


def test_skip_question(client, auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/skip", headers=auth_headers
    )
    assert response.status_code == 200
    assert response.json()["current_question"]["state_status"] == "closed"


def test_pause_and_resume(client, auth_headers, live_session):
    response = client.post(f"/api/v1/sessions/{live_session['id']}/pause", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "paused"

    # Cannot open questions while paused.
    blocked = client.post(f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers)
    assert blocked.status_code == 422

    response = client.post(f"/api/v1/sessions/{live_session['id']}/resume", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "live"


def test_complete_quiz(client, auth_headers, live_session):
    response = client.post(f"/api/v1/sessions/{live_session['id']}/complete", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "completed"

    # Cannot complete twice.
    response = client.post(f"/api/v1/sessions/{live_session['id']}/complete", headers=auth_headers)
    assert response.status_code == 422


def test_show_all_mode(client, auth_headers, open_event, published_quiz, registered_team):
    created = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"], "mode": "show_all"},
    ).json()
    client.post(f"/api/v1/sessions/{created['id']}/start", headers=auth_headers)

    response = client.post(f"/api/v1/sessions/{created['id']}/show-all", headers=auth_headers)
    assert response.status_code == 200


def test_show_all_rejected_in_one_by_one_mode(client, auth_headers, live_session):
    response = client.post(f"/api/v1/sessions/{live_session['id']}/show-all", headers=auth_headers)
    assert response.status_code == 422


def test_session_ownership_enforced(client, auth_headers, live_session):
    other_admin = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other-session@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other_admin['access_token']}"}

    response = client.get(f"/api/v1/sessions/{live_session['id']}", headers=other_headers)
    assert response.status_code == 404
    response = client.post(f"/api/v1/sessions/{live_session['id']}/pause", headers=other_headers)
    assert response.status_code == 404


# --------------------------------------------------------------------------
# Student-facing: answer submission + student-safe payloads + reconnect
# --------------------------------------------------------------------------


def test_answer_submission_success(client, auth_headers, team_auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["accepted"] is True
    assert body["answer_locked"] is True
    assert "is_correct" not in body  # never disclosed at submission time
    assert "correct_option" not in body
    assert "final_score" not in body


def test_duplicate_answer_rejected(client, auth_headers, team_auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]
    client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "B"},
    )
    assert response.status_code == 409


def test_answer_when_question_not_open_rejected(client, auth_headers, team_auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    assert response.status_code == 422


def test_team_from_different_event_cannot_answer(client, auth_headers, live_session):
    # A second event + team, unrelated to live_session's event.
    other_event = client.post(
        "/api/v1/events",
        headers=auth_headers,
        json={"name": "Other Event", "department": "ECE", "event_date": "2026-10-01", "start_time": "10:00:00"},
    ).json()
    client.post(f"/api/v1/events/{other_event['id']}/open-registration", headers=auth_headers)
    other_team = client.post(
        f"/api/v1/events/by-code/{other_event['join_code']}/teams",
        json={"team_name": "Outsiders", "leader_name": "Mr X", "department": "ECE", "year": "1"},
    ).json()
    other_team_headers = {"Authorization": f"Bearer {other_team['team_token']}"}

    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=other_team_headers,
        json={"selected_option": "A"},
    )
    assert response.status_code == 404  # session lookup is scoped to the team's own event


def test_student_safe_payload_never_includes_correct_option(client, auth_headers, team_auth_headers, live_session):
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers)

    response = client.get("/api/v1/teams/me/live-state", headers=team_auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["current_question"]["state_status"] == "open"
    assert "correct_option" not in body["current_question"]
    assert body["current_question"]["revealed_correct_option"] is None
    assert body["current_question"]["revealed_explanation"] is None


def test_student_state_shows_revealed_answer_only_after_reveal(client, auth_headers, team_auth_headers, live_session):
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/reveal", headers=auth_headers)

    response = client.get("/api/v1/teams/me/live-state", headers=team_auth_headers)
    body = response.json()
    assert body["current_question"]["state_status"] == "revealed"
    assert body["current_question"]["revealed_correct_option"] == "A"
    assert body["current_question"]["revealed_explanation"]


def test_websocket_reconnect_state_restoration(client, auth_headers, team_auth_headers, live_session):
    """Simulates a team refreshing mid-question: after the WebSocket drops
    and a new one reconnects, GET /teams/me/live-state must reflect the
    exact current state, and the fresh socket must not replay missed events
    but the REST call restores everything needed."""
    opened = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
    ).json()
    question_id = opened["current_question"]["id"]

    team_token = team_auth_headers["Authorization"].split(" ")[1]
    event_id = live_session["event_id"]

    with client.websocket_connect(f"/ws/events/{event_id}?token={team_token}"):
        pass  # connect once, then "disconnect" (simulating a refresh)

    # Reconnect + restore via REST, exactly as StudentQuiz.jsx does on mount.
    response = client.get("/api/v1/teams/me/live-state", headers=team_auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["session_status"] == "live"
    assert body["current_question"]["id"] == question_id
    assert body["current_question"]["state_status"] == "open"

    with client.websocket_connect(f"/ws/events/{event_id}?token={team_token}") as ws:
        # A second reconnect succeeds cleanly (old connection already dropped).
        client.post(
            f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers
        )
        message = ws.receive_json()
        assert message["type"] == "question_closed"


def test_websocket_broadcasts_are_student_safe(client, auth_headers, team_auth_headers, live_session):
    team_token = team_auth_headers["Authorization"].split(" ")[1]
    event_id = live_session["event_id"]

    with client.websocket_connect(f"/ws/events/{event_id}?token={team_token}") as ws:
        opened = client.post(
            f"/api/v1/sessions/{live_session['id']}/questions/next", headers=auth_headers
        ).json()
        message = ws.receive_json()
        assert message["type"] == "question_opened"
        assert "correct_option" not in message["payload"]["question"]
        assert "explanation" not in message["payload"]["question"]

        question_id = opened["current_question"]["id"]
        client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)
        ws.receive_json()  # question_closed

        client.post(
            f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/reveal", headers=auth_headers
        )
        reveal_message = ws.receive_json()
        assert reveal_message["type"] == "answer_revealed"
        assert reveal_message["payload"]["correct_option"] == "A"

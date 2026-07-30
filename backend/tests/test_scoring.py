"""Integration tests for real-time answers, timer, and scoring (Phase 7)."""
import time


def _make_published_quiz(client, auth_headers, event_id, time_limit_seconds=5):
    quiz = client.post(
        f"/api/v1/events/{event_id}/quiz",
        headers=auth_headers,
        json={"title": "Timed Quiz"},
    ).json()
    client.post(
        f"/api/v1/quiz/{quiz['id']}/questions",
        headers=auth_headers,
        json={
            "question_text": "What is the capital of France?",
            "option_a": "Paris",
            "option_b": "Berlin",
            "option_c": "Madrid",
            "option_d": "Rome",
            "correct_option": "A",
            "explanation": "Paris.",
            "marks": 1000,
            "time_limit_seconds": time_limit_seconds,
        },
    )
    client.post(
        f"/api/v1/quiz/{quiz['id']}/questions",
        headers=auth_headers,
        json={
            "question_text": "What is 2 + 2?",
            "option_a": "3",
            "option_b": "4",
            "correct_option": "B",
            "marks": 500,
            "time_limit_seconds": time_limit_seconds,
        },
    )
    response = client.post(f"/api/v1/quiz/{quiz['id']}/publish", headers=auth_headers)
    assert response.status_code == 200
    return response.json()


def _create_and_start_session(client, auth_headers, event_id, quiz_id, mode=None):
    payload = {"quiz_id": quiz_id}
    if mode:
        payload["mode"] = mode
    created = client.post(f"/api/v1/events/{event_id}/sessions", headers=auth_headers, json=payload).json()
    started = client.post(f"/api/v1/sessions/{created['id']}/start", headers=auth_headers).json()
    return started


def _open_question(client, auth_headers, session_id):
    return client.post(f"/api/v1/sessions/{session_id}/questions/next", headers=auth_headers).json()


# --------------------------------------------------------------------------
# Timer + validation
# --------------------------------------------------------------------------


def test_answer_before_question_opened_rejected(client, auth_headers, team_auth_headers, open_event, published_quiz, registered_team):
    session = _create_and_start_session(client, auth_headers, open_event["id"], published_quiz["id"])
    questions = client.get(f"/api/v1/quiz/{published_quiz['id']}/questions", headers=auth_headers).json()
    unopened_question_id = questions[0]["id"]

    response = client.post(
        f"/api/v1/sessions/{session['id']}/questions/{unopened_question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    assert response.status_code == 422


def test_late_submission_rejected_and_auto_closes(client, auth_headers, team_auth_headers, open_event, registered_team):
    quiz = _make_published_quiz(client, auth_headers, open_event["id"], time_limit_seconds=5)
    session = _create_and_start_session(client, auth_headers, open_event["id"], quiz["id"])
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]

    time.sleep(5.3)

    response = client.post(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    assert response.status_code == 422
    # Because `auto_close_if_expired` runs before the open-check, an already
    # lazily-closed question surfaces as "not open" rather than "time's up"
    # — both are correct rejections of the same late submission.
    detail = response.json()["detail"].lower()
    assert "time" in detail or "open" in detail

    # The lazy auto-close path (triggered by any subsequent read) should
    # have flipped the question to closed without an explicit manual close.
    refreshed = client.get(f"/api/v1/sessions/{session['id']}", headers=auth_headers).json()
    assert refreshed["current_question"]["state_status"] == "closed"


def test_auto_close_broadcasts_question_auto_closed(client, auth_headers, team_auth_headers, open_event, registered_team):
    quiz = _make_published_quiz(client, auth_headers, open_event["id"], time_limit_seconds=5)
    session = _create_and_start_session(client, auth_headers, open_event["id"], quiz["id"])

    team_token = team_auth_headers["Authorization"].split(" ")[1]
    with client.websocket_connect(f"/ws/events/{open_event['id']}?token={team_token}") as ws:
        _open_question(client, auth_headers, session["id"])
        ws.receive_json()  # question_opened

        time.sleep(5.3)
        # Any request touching this session's state triggers the lazy close.
        client.get(f"/api/v1/sessions/{session['id']}", headers=auth_headers)

        message = ws.receive_json()
        assert message["type"] == "question_auto_closed"


def test_paused_quiz_rejects_submission(client, auth_headers, team_auth_headers, live_session):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]
    client.post(f"/api/v1/sessions/{live_session['id']}/pause", headers=auth_headers)

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    assert response.status_code == 422


def test_invalid_option_rejected(client, auth_headers, team_auth_headers, live_session):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "Z"},
    )
    assert response.status_code == 422


def test_closed_question_rejects_submission(client, auth_headers, team_auth_headers, live_session):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------
# Scoring
# --------------------------------------------------------------------------


def test_correct_answer_scoring_and_time_bonus(
    client, auth_headers, team_auth_headers, team_auth_headers_2, open_event, registered_team, registered_team_2
):
    quiz = _make_published_quiz(client, auth_headers, open_event["id"], time_limit_seconds=6)
    session = _create_and_start_session(client, auth_headers, open_event["id"], quiz["id"])
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]

    # Team A answers almost immediately.
    fast = client.post(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    assert fast.status_code == 201

    time.sleep(2)

    # Team B answers correctly, but later.
    slow = client.post(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers_2,
        json={"selected_option": "A"},
    )
    assert slow.status_code == 201

    client.post(f"/api/v1/sessions/{session['id']}/questions/{question_id}/close", headers=auth_headers)

    fast_answer = client.get(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/my-answer", headers=team_auth_headers
    ).json()
    slow_answer = client.get(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/my-answer", headers=team_auth_headers_2
    ).json()

    assert fast_answer["is_correct"] is True
    assert slow_answer["is_correct"] is True
    assert fast_answer["base_score"] == 1000
    assert slow_answer["base_score"] == 1000
    # The faster team must earn a strictly larger time bonus (and thus a
    # strictly larger final score) than the slower one.
    assert fast_answer["time_bonus"] > slow_answer["time_bonus"]
    assert fast_answer["final_score"] > slow_answer["final_score"]
    assert fast_answer["final_score"] == fast_answer["base_score"] + fast_answer["time_bonus"]
    assert 0 <= fast_answer["time_bonus"] <= 500


def test_wrong_answer_scores_zero_by_default(client, auth_headers, team_auth_headers, live_session):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]

    client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "B"},  # correct answer is "A"
    )
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)

    my_answer = client.get(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/my-answer", headers=team_auth_headers
    ).json()
    assert my_answer["is_correct"] is False
    assert my_answer["base_score"] == 0
    assert my_answer["time_bonus"] == 0
    assert my_answer["final_score"] == 0


def test_negative_marking(client, auth_headers, team_auth_headers, open_event, published_quiz, registered_team):
    created = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"]},
    ).json()

    patched = client.patch(
        f"/api/v1/sessions/{created['id']}/score-settings",
        headers=auth_headers,
        json={"negative_marking_enabled": True, "negative_score": 250},
    )
    assert patched.status_code == 200
    assert patched.json()["negative_marking_enabled"] is True

    session = client.post(f"/api/v1/sessions/{created['id']}/start", headers=auth_headers).json()
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]

    client.post(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "B"},  # wrong
    )
    client.post(f"/api/v1/sessions/{session['id']}/questions/{question_id}/close", headers=auth_headers)

    my_answer = client.get(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/my-answer", headers=team_auth_headers
    ).json()
    assert my_answer["final_score"] == -250


def test_score_settings_locked_once_started(client, auth_headers, live_session):
    response = client.patch(
        f"/api/v1/sessions/{live_session['id']}/score-settings",
        headers=auth_headers,
        json={"base_score": 2000},
    )
    assert response.status_code == 422


# --------------------------------------------------------------------------
# Reveal policy + no leaks
# --------------------------------------------------------------------------


def test_no_score_leak_before_close(client, auth_headers, team_auth_headers, live_session):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]
    client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )

    my_answer = client.get(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/my-answer", headers=team_auth_headers
    ).json()
    assert my_answer["answered"] is True
    assert my_answer["answer_locked"] is True
    assert my_answer["is_correct"] is None
    assert my_answer["final_score"] is None


def test_answer_submit_response_never_leaks_correctness(client, auth_headers, team_auth_headers, live_session):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    body = response.json()
    assert set(body.keys()) == {"accepted", "submitted_at", "response_time_ms", "answer_locked"}


def test_refresh_restores_locked_answer(client, auth_headers, team_auth_headers, live_session):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]
    client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )

    # Simulates a page refresh: a fresh GET, no prior client-side state.
    live_state = client.get("/api/v1/teams/me/live-state", headers=team_auth_headers).json()
    assert live_state["current_question"]["already_answered"] is True
    assert live_state["current_question"]["my_selected_option"] == "A"


def test_cross_team_answer_not_leaked(
    client, auth_headers, team_auth_headers, team_auth_headers_2, open_event, registered_team, registered_team_2, published_quiz
):
    session = _create_and_start_session(client, auth_headers, open_event["id"], published_quiz["id"])
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]

    client.post(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )

    # Team 2 never answered — their own view must show unanswered, not
    # team 1's answer.
    team2_answer = client.get(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/my-answer", headers=team_auth_headers_2
    ).json()
    assert team2_answer["answered"] is False
    assert team2_answer["selected_option"] is None


def test_answer_summary_hides_distribution_until_closed(
    client, auth_headers, team_auth_headers, team_auth_headers_2, open_event, registered_team, registered_team_2, published_quiz
):
    session = _create_and_start_session(client, auth_headers, open_event["id"], published_quiz["id"])
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]

    client.post(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )

    while_open = client.get(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answer-summary", headers=auth_headers
    ).json()
    assert while_open["submitted_count"] == 1
    assert while_open["remaining_count"] == 1
    assert while_open["distribution"] is None

    client.post(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers_2,
        json={"selected_option": "B"},
    )
    client.post(f"/api/v1/sessions/{session['id']}/questions/{question_id}/close", headers=auth_headers)

    after_close = client.get(
        f"/api/v1/sessions/{session['id']}/questions/{question_id}/answer-summary", headers=auth_headers
    ).json()
    assert after_close["submitted_count"] == 2
    assert after_close["remaining_count"] == 0
    assert after_close["distribution"] == {"A": 1, "B": 1, "C": 0, "D": 0}


def test_answer_count_updated_is_admin_only(client, auth_headers, team_auth_headers, live_session):
    admin_token = auth_headers["Authorization"].split(" ")[1]
    team_token = team_auth_headers["Authorization"].split(" ")[1]

    with client.websocket_connect(f"/ws/events/{live_session['event_id']}?token={admin_token}") as admin_ws:
        with client.websocket_connect(f"/ws/events/{live_session['event_id']}?token={team_token}") as team_ws:
            opened = _open_question(client, auth_headers, live_session["id"])
            question_id = opened["current_question"]["id"]
            admin_ws.receive_json()  # question_opened (broadcast to all roles)
            team_ws.receive_json()  # question_opened

            client.post(
                f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
                headers=team_auth_headers,
                json={"selected_option": "A"},
            )

            message = admin_ws.receive_json()
            assert message["type"] == "answer_count_updated"
            assert message["payload"]["submitted_count"] == 1
            assert message["payload"]["total_teams"] == 1
            assert "team_id" not in message["payload"]
            assert "selected_option" not in message["payload"]

            team_ws.close()


# --------------------------------------------------------------------------
# Show All mode + progress
# --------------------------------------------------------------------------


def test_my_progress_show_all_mode(client, auth_headers, team_auth_headers, open_event, published_quiz, registered_team):
    session = _create_and_start_session(client, auth_headers, open_event["id"], published_quiz["id"], mode="show_all")
    client.post(f"/api/v1/sessions/{session['id']}/show-all", headers=auth_headers)

    questions = client.get(f"/api/v1/quiz/{published_quiz['id']}/questions", headers=auth_headers).json()
    first_question_id = questions[0]["id"]

    before = client.get(f"/api/v1/sessions/{session['id']}/my-progress", headers=team_auth_headers).json()
    assert before["total_questions"] == 2
    assert before["answered_count"] == 0
    assert before["unanswered_count"] == 2

    client.post(
        f"/api/v1/sessions/{session['id']}/questions/{first_question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )

    after = client.get(f"/api/v1/sessions/{session['id']}/my-progress", headers=team_auth_headers).json()
    assert after["answered_count"] == 1
    assert after["unanswered_count"] == 1


def test_answers_persist_in_database(client, auth_headers, team_auth_headers, live_session):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]
    client.post(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/answers",
        headers=team_auth_headers,
        json={"selected_option": "A"},
    )
    client.post(f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/close", headers=auth_headers)

    my_answer = client.get(
        f"/api/v1/sessions/{live_session['id']}/questions/{question_id}/my-answer", headers=team_auth_headers
    ).json()
    assert my_answer["answered"] is True
    assert my_answer["selected_option"] == "A"
    assert my_answer["response_time_ms"] is not None
    assert my_answer["submitted_at"] is not None

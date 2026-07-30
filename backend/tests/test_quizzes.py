"""Integration tests for quiz CRUD + publish lifecycle (Phase 4)."""


def test_create_quiz(client, auth_headers, draft_event):
    response = client.post(
        f"/api/v1/events/{draft_event['id']}/quiz",
        headers=auth_headers,
        json={"title": "Round 1", "description": "Warm-up"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Round 1"
    assert body["status"] == "draft"
    assert body["question_count"] == 0
    assert body["event_id"] == draft_event["id"]


def test_create_quiz_requires_auth(client, draft_event):
    response = client.post(
        f"/api/v1/events/{draft_event['id']}/quiz",
        json={"title": "Round 1"},
    )
    assert response.status_code == 401


def test_create_quiz_on_unowned_event_404(client, draft_event):
    other_admin = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other_admin['access_token']}"}

    response = client.post(
        f"/api/v1/events/{draft_event['id']}/quiz",
        headers=other_headers,
        json={"title": "Round 1"},
    )
    assert response.status_code == 404


def test_list_event_quizzes(client, auth_headers, draft_event, draft_quiz):
    response = client.get(f"/api/v1/events/{draft_event['id']}/quiz", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body) == 1
    assert body[0]["id"] == draft_quiz["id"]


def test_get_single_quiz(client, auth_headers, draft_quiz):
    response = client.get(f"/api/v1/quiz/{draft_quiz['id']}", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["id"] == draft_quiz["id"]


def test_get_single_quiz_not_owned_404(client, draft_quiz):
    other_admin = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other4@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other_admin['access_token']}"}

    response = client.get(f"/api/v1/quiz/{draft_quiz['id']}", headers=other_headers)
    assert response.status_code == 404


def test_update_quiz(client, auth_headers, draft_quiz):
    response = client.put(
        f"/api/v1/quiz/{draft_quiz['id']}",
        headers=auth_headers,
        json={"title": "Renamed Round"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Renamed Round"
    assert body["description"] == draft_quiz["description"]  # untouched field preserved


def test_delete_quiz(client, auth_headers, draft_quiz):
    response = client.delete(f"/api/v1/quiz/{draft_quiz['id']}", headers=auth_headers)
    assert response.status_code == 204

    response = client.put(
        f"/api/v1/quiz/{draft_quiz['id']}", headers=auth_headers, json={"title": "Should not exist"}
    )
    assert response.status_code == 404


def test_publish_requires_at_least_one_question(client, auth_headers, draft_quiz):
    response = client.post(f"/api/v1/quiz/{draft_quiz['id']}/publish", headers=auth_headers)
    assert response.status_code == 422
    assert "question" in response.json()["detail"].lower()


def test_publish_then_unpublish(client, auth_headers, draft_quiz):
    client.post(
        f"/api/v1/quiz/{draft_quiz['id']}/questions",
        headers=auth_headers,
        json={
            "question_text": "What is the capital of France?",
            "option_a": "Paris",
            "option_b": "Berlin",
            "correct_option": "A",
        },
    )

    response = client.post(f"/api/v1/quiz/{draft_quiz['id']}/publish", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "published"

    # Can't publish again from published
    response = client.post(f"/api/v1/quiz/{draft_quiz['id']}/publish", headers=auth_headers)
    assert response.status_code == 422

    # Can't edit while published
    response = client.put(
        f"/api/v1/quiz/{draft_quiz['id']}", headers=auth_headers, json={"title": "nope"}
    )
    assert response.status_code == 422

    response = client.post(f"/api/v1/quiz/{draft_quiz['id']}/unpublish", headers=auth_headers)
    assert response.status_code == 200
    assert response.json()["status"] == "draft"

    # Editable again after unpublishing
    response = client.put(
        f"/api/v1/quiz/{draft_quiz['id']}", headers=auth_headers, json={"title": "Now editable"}
    )
    assert response.status_code == 200


def test_unpublish_requires_published_status(client, auth_headers, draft_quiz):
    response = client.post(f"/api/v1/quiz/{draft_quiz['id']}/unpublish", headers=auth_headers)
    assert response.status_code == 422

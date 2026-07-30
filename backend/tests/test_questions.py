"""Integration tests for question authoring (Phase 4)."""


def _create_question(client, auth_headers, quiz_id, **overrides):
    payload = {
        "question_text": "What is the capital of France?",
        "option_a": "Paris",
        "option_b": "Berlin",
        "option_c": "Madrid",
        "option_d": "Rome",
        "correct_option": "A",
        "explanation": "Paris has been the capital since the 12th century.",
        "marks": 1000,
        "time_limit_seconds": 30,
    }
    payload.update(overrides)
    return client.post(f"/api/v1/quiz/{quiz_id}/questions", headers=auth_headers, json=payload)


def test_list_quiz_questions_ordered(client, auth_headers, draft_quiz):
    q1 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q1").json()
    q2 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q2").json()

    response = client.get(f"/api/v1/quiz/{draft_quiz['id']}/questions", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert [q["id"] for q in body] == [q1["id"], q2["id"]]


def test_list_quiz_questions_not_owned_404(client, auth_headers, draft_quiz):
    _create_question(client, auth_headers, draft_quiz["id"])
    other_admin = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other5@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other_admin['access_token']}"}

    response = client.get(f"/api/v1/quiz/{draft_quiz['id']}/questions", headers=other_headers)
    assert response.status_code == 404


def test_create_question_success(client, auth_headers, draft_quiz):
    response = _create_question(client, auth_headers, draft_quiz["id"])
    assert response.status_code == 201
    body = response.json()
    assert body["question_text"] == "What is the capital of France?"
    assert body["order_index"] == 0
    assert body["option_c"] == "Madrid"


def test_create_question_with_only_two_options(client, auth_headers, draft_quiz):
    response = _create_question(
        client, auth_headers, draft_quiz["id"], option_c=None, option_d=None, correct_option="B"
    )
    assert response.status_code == 201
    body = response.json()
    assert body["option_c"] is None
    assert body["option_d"] is None


def test_create_question_empty_text_rejected(client, auth_headers, draft_quiz):
    response = _create_question(client, auth_headers, draft_quiz["id"], question_text="")
    assert response.status_code == 422


def test_create_question_correct_option_must_reference_filled_option(client, auth_headers, draft_quiz):
    response = _create_question(
        client, auth_headers, draft_quiz["id"], option_c=None, option_d=None, correct_option="C"
    )
    assert response.status_code == 422


def test_create_question_rejects_zero_or_negative_marks(client, auth_headers, draft_quiz):
    assert _create_question(client, auth_headers, draft_quiz["id"], marks=0).status_code == 422
    assert _create_question(client, auth_headers, draft_quiz["id"], marks=-5).status_code == 422


def test_create_question_rejects_non_positive_time_limit(client, auth_headers, draft_quiz):
    assert (
        _create_question(client, auth_headers, draft_quiz["id"], time_limit_seconds=0).status_code
        == 422
    )
    assert (
        _create_question(client, auth_headers, draft_quiz["id"], time_limit_seconds=-10).status_code
        == 422
    )


def test_update_question_rejects_zero_marks(client, auth_headers, draft_quiz):
    question = _create_question(client, auth_headers, draft_quiz["id"]).json()
    response = client.put(
        f"/api/v1/questions/{question['id']}", headers=auth_headers, json={"marks": 0}
    )
    assert response.status_code == 422


def test_create_question_blocked_when_quiz_published(client, auth_headers, draft_quiz):
    _create_question(client, auth_headers, draft_quiz["id"])
    client.post(f"/api/v1/quiz/{draft_quiz['id']}/publish", headers=auth_headers)

    response = _create_question(client, auth_headers, draft_quiz["id"], question_text="Another one?")
    assert response.status_code == 422
    assert "unpublish" in response.json()["detail"].lower()


def test_order_index_increments_across_questions(client, auth_headers, draft_quiz):
    first = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q1").json()
    second = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q2").json()
    assert first["order_index"] == 0
    assert second["order_index"] == 1


def test_update_question(client, auth_headers, draft_quiz):
    question = _create_question(client, auth_headers, draft_quiz["id"]).json()

    response = client.put(
        f"/api/v1/questions/{question['id']}",
        headers=auth_headers,
        json={"marks": 500, "time_limit_seconds": 15, "explanation": "Updated explanation."},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["marks"] == 500
    assert body["time_limit_seconds"] == 15
    assert body["question_text"] == "What is the capital of France?"  # untouched


def test_update_question_rejects_dangling_correct_option(client, auth_headers, draft_quiz):
    question = _create_question(client, auth_headers, draft_quiz["id"]).json()

    # Clearing option_c while correct_option still points at it must fail.
    response = client.put(
        f"/api/v1/questions/{question['id']}",
        headers=auth_headers,
        json={"correct_option": "C", "option_c": ""},
    )
    assert response.status_code == 422


def test_delete_question(client, auth_headers, draft_quiz):
    question = _create_question(client, auth_headers, draft_quiz["id"]).json()

    response = client.delete(f"/api/v1/questions/{question['id']}", headers=auth_headers)
    assert response.status_code == 204

    response = client.put(
        f"/api/v1/questions/{question['id']}", headers=auth_headers, json={"marks": 1}
    )
    assert response.status_code == 404


def test_delete_question_compacts_order_index(client, auth_headers, draft_quiz):
    q1 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q1").json()
    q2 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q2").json()
    q3 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q3").json()
    assert [q1["order_index"], q2["order_index"], q3["order_index"]] == [0, 1, 2]

    client.delete(f"/api/v1/questions/{q1['id']}", headers=auth_headers)

    response = client.get(f"/api/v1/quiz/{draft_quiz['id']}/questions", headers=auth_headers)
    remaining = response.json()
    assert [q["id"] for q in remaining] == [q2["id"], q3["id"]]
    assert [q["order_index"] for q in remaining] == [0, 1]


def test_duplicate_question(client, auth_headers, draft_quiz):
    question = _create_question(client, auth_headers, draft_quiz["id"]).json()

    response = client.post(
        f"/api/v1/questions/{question['id']}/duplicate", headers=auth_headers
    )
    assert response.status_code == 201
    copy = response.json()
    assert copy["id"] != question["id"]
    assert copy["question_text"] == f"{question['question_text']} (Copy)"
    assert copy["order_index"] == 1


def test_reorder_questions(client, auth_headers, draft_quiz):
    q1 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q1").json()
    q2 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q2").json()
    q3 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q3").json()

    response = client.patch(
        "/api/v1/questions/reorder",
        headers=auth_headers,
        json={"quiz_id": draft_quiz["id"], "question_ids": [q3["id"], q1["id"], q2["id"]]},
    )
    assert response.status_code == 200
    ordered = response.json()
    assert [q["id"] for q in ordered] == [q3["id"], q1["id"], q2["id"]]
    assert [q["order_index"] for q in ordered] == [0, 1, 2]


def test_reorder_rejects_mismatched_id_set(client, auth_headers, draft_quiz):
    q1 = _create_question(client, auth_headers, draft_quiz["id"], question_text="Q1").json()

    response = client.patch(
        "/api/v1/questions/reorder",
        headers=auth_headers,
        json={"quiz_id": draft_quiz["id"], "question_ids": [q1["id"], "00000000-0000-0000-0000-000000000000"]},
    )
    assert response.status_code == 422


def test_question_ownership_enforced(client, auth_headers, draft_quiz):
    question = _create_question(client, auth_headers, draft_quiz["id"]).json()

    other_admin = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other3@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other_admin['access_token']}"}

    response = client.put(
        f"/api/v1/questions/{question['id']}", headers=other_headers, json={"marks": 1}
    )
    assert response.status_code == 404

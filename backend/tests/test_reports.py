"""Integration tests for post-quiz reporting, analytics, and export
(Phase 9)."""
import csv
import io
import uuid

from app.models.answer import Answer
from app.models.enums import OptionLetter
from app.models.quiz_session import QuizSession
from datetime import datetime, timezone


def _create_open_event(client, auth_headers, max_teams=50):
    response = client.post(
        "/api/v1/events",
        headers=auth_headers,
        json={
            "name": f"Reporting Night {uuid.uuid4()}",
            "department": "Computer Science",
            "event_date": "2026-09-12",
            "start_time": "18:30:00",
            "max_teams": max_teams,
            "max_team_size": 4,
            "quiz_mode": "one_by_one",
        },
    )
    assert response.status_code == 201
    event = response.json()
    response = client.post(f"/api/v1/events/{event['id']}/open-registration", headers=auth_headers)
    assert response.status_code == 200
    return response.json()


def _register_team(client, event, name):
    response = client.post(
        f"/api/v1/events/by-code/{event['join_code']}/teams",
        json={"team_name": name, "leader_name": "Lead " + name, "department": "CSE", "year": "2"},
    )
    assert response.status_code == 201
    body = response.json()
    return {**body["team"], "team_token": body["team_token"]}


def _make_published_quiz(client, auth_headers, event_id, time_limit_seconds=30):
    quiz = client.post(f"/api/v1/events/{event_id}/quiz", headers=auth_headers, json={"title": "Reporting Quiz"}).json()
    client.post(
        f"/api/v1/quiz/{quiz['id']}/questions",
        headers=auth_headers,
        json={
            "question_text": "Capital of France?",
            "option_a": "Paris",
            "option_b": "Berlin",
            "correct_option": "A",
            "marks": 1000,
            "time_limit_seconds": time_limit_seconds,
        },
    )
    client.post(
        f"/api/v1/quiz/{quiz['id']}/questions",
        headers=auth_headers,
        json={
            "question_text": "9 x 9?",
            "option_a": "81",
            "option_b": "72",
            "correct_option": "A",
            "marks": 1000,
            "time_limit_seconds": time_limit_seconds,
        },
    )
    response = client.post(f"/api/v1/quiz/{quiz['id']}/publish", headers=auth_headers)
    assert response.status_code == 200
    return response.json()


def _start_session(client, auth_headers, event_id, quiz_id):
    created = client.post(f"/api/v1/events/{event_id}/sessions", headers=auth_headers, json={"quiz_id": quiz_id}).json()
    return client.post(f"/api/v1/sessions/{created['id']}/start", headers=auth_headers).json()


def _open_question(client, auth_headers, session_id):
    return client.post(f"/api/v1/sessions/{session_id}/questions/next", headers=auth_headers).json()


def _answer(client, session_id, question_id, team_token, option):
    return client.post(
        f"/api/v1/sessions/{session_id}/questions/{question_id}/answers",
        headers={"Authorization": f"Bearer {team_token}"},
        json={"selected_option": option},
    )


def _close(client, auth_headers, session_id, question_id):
    return client.post(f"/api/v1/sessions/{session_id}/questions/{question_id}/close", headers=auth_headers)


def _complete(client, auth_headers, session_id):
    return client.post(f"/api/v1/sessions/{session_id}/complete", headers=auth_headers)


def _insert_answer(db_session, *, session_id, question_id, team_id, final_score, is_correct, response_time_ms, option="A"):
    answer = Answer(
        session_id=session_id,
        question_id=question_id,
        team_id=team_id,
        selected_option=OptionLetter(option),
        is_correct=is_correct,
        response_time_ms=response_time_ms,
        base_score=final_score if is_correct else 0,
        time_bonus=0,
        final_score=final_score,
        submitted_at=datetime.now(timezone.utc),
    )
    db_session.add(answer)
    db_session.commit()
    return answer


def _full_scenario(client, auth_headers):
    """Event + 2 teams + 2-question quiz + a completed session, with team A
    fully correct+fast and team B fully wrong. Returns (event, session, teamA, teamB, questions)."""
    event = _create_open_event(client, auth_headers)
    quiz = _make_published_quiz(client, auth_headers, event["id"])
    team_a = _register_team(client, event, "Team A")
    team_b = _register_team(client, event, "Team B")
    session = _start_session(client, auth_headers, event["id"], quiz["id"])
    questions = client.get(f"/api/v1/quiz/{quiz['id']}/questions", headers=auth_headers).json()

    for q in questions:
        opened = client.post(f"/api/v1/sessions/{session['id']}/questions/next", headers=auth_headers).json()
        question_id = opened["current_question"]["id"]
        _answer(client, session["id"], question_id, team_a["team_token"], "A")  # always correct
        _answer(client, session["id"], question_id, team_b["team_token"], "B")  # always wrong
        _close(client, auth_headers, session["id"], question_id)

    _complete(client, auth_headers, session["id"])
    return event, session, team_a, team_b, questions


# --------------------------------------------------------------------------
# Event history
# --------------------------------------------------------------------------


def test_event_history_lists_only_completed_events(client, auth_headers, draft_event):
    event, *_ = _full_scenario(client, auth_headers)

    response = client.get("/api/v1/events/history", headers=auth_headers)
    assert response.status_code == 200
    history_ids = {e["id"] for e in response.json()}
    assert event["id"] in history_ids
    assert draft_event["id"] not in history_ids  # never completed


def test_event_history_scoped_to_owning_admin(client, auth_headers):
    event, *_ = _full_scenario(client, auth_headers)

    other = client.post(
        "/api/v1/auth/register",
        json={"name": "Other Admin", "email": "other-reports@rit.edu", "password": "OtherPass123"},
    ).json()
    other_headers = {"Authorization": f"Bearer {other['access_token']}"}

    response = client.get("/api/v1/events/history", headers=other_headers)
    assert response.status_code == 200
    assert event["id"] not in {e["id"] for e in response.json()}


def test_event_history_includes_summary_fields(client, auth_headers):
    event, session, *_ = _full_scenario(client, auth_headers)

    response = client.get("/api/v1/events/history", headers=auth_headers)
    entry = next(e for e in response.json() if e["id"] == event["id"])
    assert entry["team_count"] == 2
    assert entry["session_id"] == session["id"]
    assert entry["completed_at"] is not None
    assert entry["quiz_title"]


# --------------------------------------------------------------------------
# Session analytics
# --------------------------------------------------------------------------


def test_analytics_requires_a_session(client, auth_headers, open_event):
    response = client.get(f"/api/v1/events/{open_event['id']}/analytics", headers=auth_headers)
    assert response.status_code == 404


def test_analytics_percentages_and_totals(client, auth_headers):
    event, session, team_a, team_b, questions = _full_scenario(client, auth_headers)

    response = client.get(f"/api/v1/events/{event['id']}/analytics", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()

    assert body["total_teams"] == 2
    assert body["total_questions"] == 2
    # team A got both right, team B got both wrong -> 50% correct, 50% wrong, 0% unanswered.
    assert body["correct_percentage"] == 50.0
    assert body["wrong_percentage"] == 50.0
    assert body["unanswered_percentage"] == 0.0
    assert body["average_response_time_ms"] > 0


def test_analytics_fastest_and_slowest_team(client, auth_headers, db_session):
    event = _create_open_event(client, auth_headers)
    quiz = _make_published_quiz(client, auth_headers, event["id"])
    team_fast = _register_team(client, event, "Fast Team")
    team_slow = _register_team(client, event, "Slow Team")
    session = _start_session(client, auth_headers, event["id"], quiz["id"])
    session_row = db_session.get(QuizSession, uuid.UUID(session["id"]))
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]

    _insert_answer(db_session, session_id=session_row.id, question_id=question_id, team_id=uuid.UUID(team_fast["id"]), final_score=1000, is_correct=True, response_time_ms=200)
    _insert_answer(db_session, session_id=session_row.id, question_id=question_id, team_id=uuid.UUID(team_slow["id"]), final_score=1000, is_correct=True, response_time_ms=9000)
    _close(client, auth_headers, session["id"], question_id)
    _complete(client, auth_headers, session["id"])

    response = client.get(f"/api/v1/events/{event['id']}/analytics", headers=auth_headers)
    body = response.json()
    assert body["fastest_team"]["team_name"] == "Fast Team"
    assert body["slowest_team"]["team_name"] == "Slow Team"


def test_analytics_highest_and_lowest_scoring_question(client, auth_headers, db_session):
    event = _create_open_event(client, auth_headers)
    quiz = _make_published_quiz(client, auth_headers, event["id"])
    team = _register_team(client, event, "Solo Team")
    session = _start_session(client, auth_headers, event["id"], quiz["id"])
    session_row = db_session.get(QuizSession, uuid.UUID(session["id"]))

    q1 = _open_question(client, auth_headers, session["id"])["current_question"]
    _insert_answer(db_session, session_id=session_row.id, question_id=q1["id"], team_id=uuid.UUID(team["id"]), final_score=1500, is_correct=True, response_time_ms=100)
    _close(client, auth_headers, session["id"], q1["id"])

    q2 = _open_question(client, auth_headers, session["id"])["current_question"]
    _insert_answer(db_session, session_id=session_row.id, question_id=q2["id"], team_id=uuid.UUID(team["id"]), final_score=0, is_correct=False, response_time_ms=100)
    _close(client, auth_headers, session["id"], q2["id"])
    _complete(client, auth_headers, session["id"])

    response = client.get(f"/api/v1/events/{event['id']}/analytics", headers=auth_headers)
    body = response.json()
    assert body["highest_scoring_question"]["question_id"] == q1["id"]
    assert body["lowest_scoring_question"]["question_id"] == q2["id"]


# --------------------------------------------------------------------------
# Team report
# --------------------------------------------------------------------------


def test_team_report_full_detail(client, auth_headers):
    event, session, team_a, team_b, questions = _full_scenario(client, auth_headers)

    response = client.get(f"/api/v1/events/{event['id']}/teams/{team_a['id']}", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["team_name"] == "Team A"
    assert body["final_rank"] == 1
    assert body["correct_answers"] == 2
    assert body["wrong_answers"] == 0
    assert body["unanswered_questions"] == 0
    assert len(body["questions"]) == 2
    for q in body["questions"]:
        assert q["is_correct"] is True
        assert q["selected_option"] == "A"
        assert "correct_option" in q  # admin-only report may show the correct answer


def test_team_report_unanswered_question_shows_null_is_correct(client, auth_headers):
    event = _create_open_event(client, auth_headers)
    quiz = _make_published_quiz(client, auth_headers, event["id"])
    team = _register_team(client, event, "Partial Team")
    session = _start_session(client, auth_headers, event["id"], quiz["id"])

    q1 = _open_question(client, auth_headers, session["id"])["current_question"]
    _answer(client, session["id"], q1["id"], team["team_token"], "A")
    _close(client, auth_headers, session["id"], q1["id"])
    q2 = _open_question(client, auth_headers, session["id"])["current_question"]
    _close(client, auth_headers, session["id"], q2["id"])  # closed without an answer -> unanswered
    _complete(client, auth_headers, session["id"])

    response = client.get(f"/api/v1/events/{event['id']}/teams/{team['id']}", headers=auth_headers)
    body = response.json()
    assert body["unanswered_questions"] == 1
    unanswered_entry = next(q for q in body["questions"] if q["question_id"] == q2["id"])
    assert unanswered_entry["is_correct"] is None
    assert unanswered_entry["selected_option"] is None


def test_team_report_team_from_different_event_404(client, auth_headers):
    event, _session, team_a, _team_b, _q = _full_scenario(client, auth_headers)
    other_event = _create_open_event(client, auth_headers)

    response = client.get(f"/api/v1/events/{other_event['id']}/teams/{team_a['id']}", headers=auth_headers)
    assert response.status_code == 404


# --------------------------------------------------------------------------
# Question report
# --------------------------------------------------------------------------


def test_question_report_distribution_and_difficulty(client, auth_headers):
    event, session, team_a, team_b, questions = _full_scenario(client, auth_headers)
    q1_id = questions[0]["id"]

    response = client.get(f"/api/v1/events/{event['id']}/questions/{q1_id}", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["correct_count"] == 1
    assert body["wrong_count"] == 1
    assert body["unanswered_count"] == 0
    assert body["option_distribution"]["A"] == 1
    assert body["option_distribution"]["B"] == 1
    assert body["difficulty_estimation"] == "medium"  # 50% correct rate


def test_question_report_all_correct_is_easy(client, auth_headers, db_session):
    event = _create_open_event(client, auth_headers)
    quiz = _make_published_quiz(client, auth_headers, event["id"])
    team = _register_team(client, event, "Easy Team")
    session = _start_session(client, auth_headers, event["id"], quiz["id"])
    q1 = _open_question(client, auth_headers, session["id"])["current_question"]
    _answer(client, session["id"], q1["id"], team["team_token"], "A")
    _close(client, auth_headers, session["id"], q1["id"])
    _complete(client, auth_headers, session["id"])

    response = client.get(f"/api/v1/events/{event['id']}/questions/{q1['id']}", headers=auth_headers)
    assert response.json()["difficulty_estimation"] == "easy"


def test_question_report_unknown_difficulty_with_no_answers(client, auth_headers):
    event = _create_open_event(client, auth_headers)
    quiz = _make_published_quiz(client, auth_headers, event["id"])
    _register_team(client, event, "Idle Team")
    session = _start_session(client, auth_headers, event["id"], quiz["id"])
    q1 = _open_question(client, auth_headers, session["id"])["current_question"]
    _close(client, auth_headers, session["id"], q1["id"])
    _complete(client, auth_headers, session["id"])

    response = client.get(f"/api/v1/events/{event['id']}/questions/{q1['id']}", headers=auth_headers)
    body = response.json()
    assert body["difficulty_estimation"] == "unknown"
    assert body["unanswered_count"] == 1


# --------------------------------------------------------------------------
# Export — CSV
# --------------------------------------------------------------------------


def test_export_csv_leaderboard_matches_postgres(client, auth_headers):
    event, session, team_a, team_b, questions = _full_scenario(client, auth_headers)

    board = client.get(f"/api/v1/sessions/{session['id']}/leaderboard", headers=auth_headers).json()

    response = client.get(f"/api/v1/events/{event['id']}/export/csv?report=leaderboard", headers=auth_headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")

    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0] == ["Rank", "Team", "Score", "Correct", "Wrong", "Avg Response Time (ms)"]
    assert len(rows) - 1 == len(board["entries"])
    for row, entry in zip(rows[1:], board["entries"]):
        assert int(row[0]) == entry["rank"]
        assert row[1] == entry["team_name"]
        assert int(row[2]) == entry["total_score"]
        assert int(row[3]) == entry["correct_answers"]
        assert int(row[4]) == entry["wrong_answers"]


def test_export_csv_team_results(client, auth_headers):
    event, *_ = _full_scenario(client, auth_headers)
    response = client.get(f"/api/v1/events/{event['id']}/export/csv?report=team_results", headers=auth_headers)
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0][0] == "Rank"
    assert "Unanswered" in rows[0]
    assert len(rows) - 1 == 2  # two teams


def test_export_csv_question_analytics(client, auth_headers):
    event, *_ = _full_scenario(client, auth_headers)
    response = client.get(f"/api/v1/events/{event['id']}/export/csv?report=question_analytics", headers=auth_headers)
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0][0] == "Question"
    assert len(rows) - 1 == 2  # two questions


def test_export_csv_overall(client, auth_headers):
    event, *_ = _full_scenario(client, auth_headers)
    response = client.get(f"/api/v1/events/{event['id']}/export/csv?report=overall", headers=auth_headers)
    assert response.status_code == 200
    rows = list(csv.reader(io.StringIO(response.text)))
    assert rows[0] == ["Metric", "Value"]
    metrics = {r[0]: r[1] for r in rows[1:]}
    assert metrics["Total teams"] == "2"


def test_export_csv_invalid_report_kind_rejected(client, auth_headers):
    event, *_ = _full_scenario(client, auth_headers)
    response = client.get(f"/api/v1/events/{event['id']}/export/csv?report=bogus", headers=auth_headers)
    assert response.status_code == 422


# --------------------------------------------------------------------------
# Export — PDF
# --------------------------------------------------------------------------


def test_export_pdf_all_report_kinds_produce_valid_pdfs(client, auth_headers):
    event, *_ = _full_scenario(client, auth_headers)
    for report in ["leaderboard", "team_results", "question_analytics", "overall"]:
        response = client.get(f"/api/v1/events/{event['id']}/export/pdf?report={report}", headers=auth_headers)
        assert response.status_code == 200, report
        assert response.headers["content-type"] == "application/pdf"
        assert response.content[:5] == b"%PDF-"
        assert len(response.content) > 200


def test_export_pdf_invalid_report_kind_rejected(client, auth_headers):
    event, *_ = _full_scenario(client, auth_headers)
    response = client.get(f"/api/v1/events/{event['id']}/export/pdf?report=bogus", headers=auth_headers)
    assert response.status_code == 422


# --------------------------------------------------------------------------
# Access control
# --------------------------------------------------------------------------


def test_reports_require_admin_not_team(client, auth_headers):
    event, session, team_a, team_b, questions = _full_scenario(client, auth_headers)
    team_headers = {"Authorization": f"Bearer {team_a['team_token']}"}

    for path in [
        "/api/v1/events/history",
        f"/api/v1/events/{event['id']}/analytics",
        f"/api/v1/events/{event['id']}/teams/{team_a['id']}",
        f"/api/v1/events/{event['id']}/questions/{questions[0]['id']}",
        f"/api/v1/events/{event['id']}/export/csv",
        f"/api/v1/events/{event['id']}/export/pdf",
    ]:
        response = client.get(path, headers=team_headers)
        assert response.status_code in (401, 403), path

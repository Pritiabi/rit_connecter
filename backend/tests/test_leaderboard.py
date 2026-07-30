"""Integration tests for the live leaderboard, ranking, and winner screen
(Phase 8)."""
import time
import uuid
from datetime import datetime, timedelta, timezone

from app.models.answer import Answer
from app.models.enums import OptionLetter
from app.models.quiz_session import QuizSession
from app.models.score_summary import ScoreSummary
from app.models.team import Team
from app.services import leaderboard_service


def _create_open_event(client, auth_headers, max_teams=200):
    response = client.post(
        "/api/v1/events",
        headers=auth_headers,
        json={
            "name": f"Leaderboard Night {uuid.uuid4()}",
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


def _make_published_quiz(client, auth_headers, event_id, num_questions=2, time_limit_seconds=30):
    quiz = client.post(f"/api/v1/events/{event_id}/quiz", headers=auth_headers, json={"title": "Leaderboard Quiz"}).json()
    for i in range(num_questions):
        client.post(
            f"/api/v1/quiz/{quiz['id']}/questions",
            headers=auth_headers,
            json={
                "question_text": f"Question {i + 1}?",
                "option_a": "Correct",
                "option_b": "Wrong",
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


def _insert_answer(db_session, *, session_id, question_id, team_id, final_score, is_correct, response_time_ms):
    answer = Answer(
        session_id=session_id,
        question_id=question_id,
        team_id=team_id,
        selected_option=OptionLetter.A,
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


# --------------------------------------------------------------------------
# Ranking + tie-breaks
# --------------------------------------------------------------------------


def test_ranking_by_score(client, auth_headers, team_auth_headers, team_auth_headers_2, live_session, registered_team_2):
    opened = _open_question(client, auth_headers, live_session["id"])
    question_id = opened["current_question"]["id"]

    _answer(client, live_session["id"], question_id, team_auth_headers["Authorization"].split(" ")[1], "A")  # correct
    _answer(client, live_session["id"], question_id, team_auth_headers_2["Authorization"].split(" ")[1], "B")  # wrong
    _close(client, auth_headers, live_session["id"], question_id)

    leaderboard = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard", headers=auth_headers).json()
    assert leaderboard["entries"][0]["total_score"] > leaderboard["entries"][1]["total_score"]
    assert leaderboard["entries"][0]["rank"] == 1
    assert leaderboard["entries"][1]["rank"] == 2


def test_tie_break_correct_answers_and_response_time(client, auth_headers, db_session):
    event = _create_open_event(client, auth_headers)
    quiz = _make_published_quiz(client, auth_headers, event["id"])
    team_w = _register_team(client, event, "Team W")
    team_x = _register_team(client, event, "Team X")
    team_y = _register_team(client, event, "Team Y")
    team_z = _register_team(client, event, "Team Z")
    session = _start_session(client, auth_headers, event["id"], quiz["id"])
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]

    session_row = db_session.get(QuizSession, uuid.UUID(session["id"]))

    _insert_answer(db_session, session_id=session_row.id, question_id=question_id, team_id=uuid.UUID(team_w["id"]), final_score=2000, is_correct=True, response_time_ms=1000)
    _insert_answer(db_session, session_id=session_row.id, question_id=question_id, team_id=uuid.UUID(team_x["id"]), final_score=1000, is_correct=True, response_time_ms=1000)
    _insert_answer(db_session, session_id=session_row.id, question_id=question_id, team_id=uuid.UUID(team_y["id"]), final_score=1000, is_correct=True, response_time_ms=500)
    _insert_answer(db_session, session_id=session_row.id, question_id=question_id, team_id=uuid.UUID(team_z["id"]), final_score=0, is_correct=False, response_time_ms=500)

    # X and Y tie on score (1000) — Y answered faster, so Y must outrank X.
    summaries = leaderboard_service.recalculate(db_session, session_row)
    by_team = {str(s.team_id): s for s in summaries}

    assert by_team[team_w["id"]].current_rank == 1
    assert by_team[team_y["id"]].current_rank == 2  # same score as X, faster response time
    assert by_team[team_x["id"]].current_rank == 3
    assert by_team[team_z["id"]].current_rank == 4  # wrong answer, lowest score


def test_tie_break_registration_time(client, auth_headers, db_session, open_event):
    quiz = _make_published_quiz(client, auth_headers, open_event["id"])
    team_first = _register_team(client, open_event, "First Registered")
    team_second = _register_team(client, open_event, "Second Registered")
    session = _start_session(client, auth_headers, open_event["id"], quiz["id"])
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]
    session_row = db_session.get(QuizSession, uuid.UUID(session["id"]))

    # Identical score, correct count, and response time — only registration
    # order differs.
    _insert_answer(db_session, session_id=session_row.id, question_id=question_id, team_id=uuid.UUID(team_first["id"]), final_score=1000, is_correct=True, response_time_ms=800)
    _insert_answer(db_session, session_id=session_row.id, question_id=question_id, team_id=uuid.UUID(team_second["id"]), final_score=1000, is_correct=True, response_time_ms=800)

    summaries = leaderboard_service.recalculate(db_session, session_row)
    by_team = {str(s.team_id): s for s in summaries}
    assert by_team[team_first["id"]].current_rank == 1
    assert by_team[team_second["id"]].current_rank == 2


# --------------------------------------------------------------------------
# Rank movement + persistence
# --------------------------------------------------------------------------


def test_rank_movement_up_and_down(client, auth_headers, db_session, live_session, registered_team, registered_team_2):
    session_row = db_session.get(QuizSession, uuid.UUID(live_session["id"]))
    team_a_id = uuid.UUID(registered_team["team"]["id"])
    team_b_id = uuid.UUID(registered_team_2["team"]["id"])

    # Q1: A scores big, B scores nothing -> A is rank 1, B is rank 2 (both NEW).
    q1 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _insert_answer(db_session, session_id=session_row.id, question_id=q1["id"], team_id=team_a_id, final_score=1500, is_correct=True, response_time_ms=100)
    _close(client, auth_headers, live_session["id"], q1["id"])

    leaderboard = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard", headers=auth_headers).json()
    by_team = {e["team_id"]: e for e in leaderboard["entries"]}
    assert by_team[str(team_a_id)]["rank"] == 1
    assert by_team[str(team_a_id)]["rank_change"] == "new"
    assert by_team[str(team_b_id)]["rank"] == 2

    # Q2: B scores enough to overtake A's Q1-only total -> B moves up, A moves down.
    q2 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _insert_answer(db_session, session_id=session_row.id, question_id=q2["id"], team_id=team_b_id, final_score=2000, is_correct=True, response_time_ms=100)
    _close(client, auth_headers, live_session["id"], q2["id"])

    leaderboard2 = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard", headers=auth_headers).json()
    by_team2 = {e["team_id"]: e for e in leaderboard2["entries"]}
    assert by_team2[str(team_a_id)]["rank"] == 2
    assert by_team2[str(team_a_id)]["previous_rank"] == 1
    assert by_team2[str(team_a_id)]["rank_change"] == "down"
    assert by_team2[str(team_b_id)]["rank"] == 1
    assert by_team2[str(team_b_id)]["previous_rank"] == 2
    assert by_team2[str(team_b_id)]["rank_change"] == "up"


def test_no_duplicate_score_summaries(client, auth_headers, db_session, team_auth_headers, team_auth_headers_2, live_session, registered_team_2):
    token_a = team_auth_headers["Authorization"].split(" ")[1]
    q1 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _answer(client, live_session["id"], q1["id"], token_a, "A")
    _close(client, auth_headers, live_session["id"], q1["id"])  # recalculates once

    session_row = db_session.get(QuizSession, uuid.UUID(live_session["id"]))
    leaderboard_service.recalculate(db_session, session_row)  # recalculate again, no new answers

    count = db_session.query(ScoreSummary).filter(ScoreSummary.session_id == session_row.id).count()
    assert count == 2  # one per registered team, never duplicated


def test_completed_quiz_final_ranking(client, auth_headers, team_auth_headers, live_session):
    token_a = team_auth_headers["Authorization"].split(" ")[1]
    q1 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _answer(client, live_session["id"], q1["id"], token_a, "A")
    _close(client, auth_headers, live_session["id"], q1["id"])

    response = client.post(f"/api/v1/sessions/{live_session['id']}/complete", headers=auth_headers)
    assert response.status_code == 200

    leaderboard = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard", headers=auth_headers).json()
    assert leaderboard["entries"][0]["rank"] == 1


# --------------------------------------------------------------------------
# Access control + no leaks
# --------------------------------------------------------------------------


def test_team_cannot_access_admin_leaderboard_endpoints(client, team_auth_headers, live_session):
    response = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard", headers=team_auth_headers)
    assert response.status_code in (401, 403)

    response = client.post(f"/api/v1/sessions/{live_session['id']}/leaderboard/recalculate", headers=team_auth_headers)
    assert response.status_code in (401, 403)

    response = client.post(
        f"/api/v1/sessions/{live_session['id']}/leaderboard/reveal", headers=team_auth_headers, json={"visible": True}
    )
    assert response.status_code in (401, 403)

    response = client.post(f"/api/v1/sessions/{live_session['id']}/winner/announce", headers=team_auth_headers)
    assert response.status_code in (401, 403)


def test_distribution_hides_team_identity(client, auth_headers, team_auth_headers, team_auth_headers_2, live_session, registered_team_2):
    token_a = team_auth_headers["Authorization"].split(" ")[1]
    token_b = team_auth_headers_2["Authorization"].split(" ")[1]
    q1 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _answer(client, live_session["id"], q1["id"], token_a, "A")
    _answer(client, live_session["id"], q1["id"], token_b, "B")

    response = client.get(f"/api/v1/sessions/{live_session['id']}/questions/{q1['id']}/distribution", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["option_a"] == 1
    assert body["option_b"] == 1
    assert body["unanswered"] == 0
    assert "team_id" not in body and "teams" not in body

    # A team token cannot reach the admin-only distribution endpoint either.
    forbidden = client.get(
        f"/api/v1/sessions/{live_session['id']}/questions/{q1['id']}/distribution", headers=team_auth_headers
    )
    assert forbidden.status_code in (401, 403)


def test_leaderboard_entries_never_include_team_token(client, auth_headers, team_auth_headers, live_session):
    token_a = team_auth_headers["Authorization"].split(" ")[1]
    q1 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _answer(client, live_session["id"], q1["id"], token_a, "A")
    _close(client, auth_headers, live_session["id"], q1["id"])

    leaderboard = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard", headers=auth_headers).json()
    for entry in leaderboard["entries"]:
        assert "team_token" not in entry
        assert "members" not in entry


# --------------------------------------------------------------------------
# Visibility gate + winner announce
# --------------------------------------------------------------------------


def test_student_leaderboard_hidden_until_admin_reveals(client, auth_headers, team_auth_headers, live_session):
    token_a = team_auth_headers["Authorization"].split(" ")[1]
    q1 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _answer(client, live_session["id"], q1["id"], token_a, "A")
    _close(client, auth_headers, live_session["id"], q1["id"])

    hidden = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard/top", headers=team_auth_headers)
    assert hidden.status_code == 404

    reveal = client.post(
        f"/api/v1/sessions/{live_session['id']}/leaderboard/reveal", headers=auth_headers, json={"visible": True}
    )
    assert reveal.status_code == 200

    visible = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard/top", headers=team_auth_headers)
    assert visible.status_code == 200
    assert len(visible.json()["entries"]) >= 1


def test_my_rank_available_to_own_team(client, auth_headers, team_auth_headers, live_session):
    token_a = team_auth_headers["Authorization"].split(" ")[1]
    q1 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _answer(client, live_session["id"], q1["id"], token_a, "A")
    _close(client, auth_headers, live_session["id"], q1["id"])

    response = client.get(f"/api/v1/sessions/{live_session['id']}/my-rank", headers=team_auth_headers)
    assert response.status_code == 200
    assert response.json()["rank"] == 1


def test_winner_announce_requires_completed_session(client, auth_headers, live_session):
    response = client.post(f"/api/v1/sessions/{live_session['id']}/winner/announce", headers=auth_headers)
    assert response.status_code == 422

    client.post(f"/api/v1/sessions/{live_session['id']}/complete", headers=auth_headers)
    response = client.post(f"/api/v1/sessions/{live_session['id']}/winner/announce", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert len(body["top_three"]) >= 1


# --------------------------------------------------------------------------
# Edge cases + performance
# --------------------------------------------------------------------------


def test_empty_leaderboard_before_any_close(client, auth_headers, live_session):
    response = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["entries"] == []
    assert body["total_teams"] == 1


def test_one_team_leaderboard(client, auth_headers, team_auth_headers, live_session):
    token_a = team_auth_headers["Authorization"].split(" ")[1]
    q1 = _open_question(client, auth_headers, live_session["id"])["current_question"]
    _answer(client, live_session["id"], q1["id"], token_a, "A")
    _close(client, auth_headers, live_session["id"], q1["id"])

    leaderboard = client.get(f"/api/v1/sessions/{live_session['id']}/leaderboard", headers=auth_headers).json()
    assert len(leaderboard["entries"]) == 1
    assert leaderboard["entries"][0]["rank"] == 1
    assert leaderboard["entries"][0]["rank_change"] == "new"


def test_large_team_count_performance(client, auth_headers, db_session, open_event):
    quiz = _make_published_quiz(client, auth_headers, open_event["id"])
    _register_team(client, open_event, "Seed Team")  # session creation requires >=1 registered team
    session = _start_session(client, auth_headers, open_event["id"], quiz["id"])
    session_row = db_session.get(QuizSession, uuid.UUID(session["id"]))
    opened = _open_question(client, auth_headers, session["id"])
    question_id = opened["current_question"]["id"]

    teams = []
    for i in range(150):
        team = Team(event_id=session_row.event_id, team_name=f"Team {i:03d}", department="CSE", year="1")
        db_session.add(team)
        teams.append(team)
    db_session.commit()

    for i, team in enumerate(teams):
        is_correct = i % 3 != 0
        _insert_answer(
            db_session,
            session_id=session_row.id,
            question_id=question_id,
            team_id=team.id,
            final_score=1000 if is_correct else 0,
            is_correct=is_correct,
            response_time_ms=1000 + i,
        )

    start = time.monotonic()
    summaries = leaderboard_service.recalculate(db_session, session_row)
    elapsed = time.monotonic() - start

    total_teams = 151  # the seed team registered via the API + 150 inserted directly
    assert len(summaries) == total_teams
    assert elapsed < 5.0  # a handful of set-based queries, not 150+ round trips
    ranks = sorted(s.current_rank for s in summaries)
    assert ranks == list(range(1, total_teams + 1))

    leaderboard = client.get(f"/api/v1/sessions/{session['id']}/leaderboard", headers=auth_headers).json()
    assert leaderboard["total_teams"] == total_teams
    assert leaderboard["entries"][0]["total_score"] >= leaderboard["entries"][-1]["total_score"]

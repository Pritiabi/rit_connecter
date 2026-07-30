"""
Shared test fixtures. Runs against a real PostgreSQL database (a dedicated
`rit_connectors_test` database, override via TEST_DATABASE_URL) rather than
SQLite — the project requirement is that everything works against Postgres,
so the test suite exercises the real target engine, including its native
UUID column support and enum handling.

Each test gets a clean slate via TRUNCATE ... CASCADE rather than a
transaction-rollback wrapper, so the service layer's real `commit()` calls
behave exactly as they do in production.
"""
import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401 — populates Base.metadata
from app.core.database import Base, get_db
from app.main import app

TEST_DATABASE_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@127.0.0.1:5433/rit_connectors_test",
)

engine = create_engine(TEST_DATABASE_URL, future=True)
TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


@pytest.fixture(scope="session", autouse=True)
def _schema():
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture()
def db_session():
    with engine.begin() as conn:
        table_names = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
        conn.execute(text(f"TRUNCATE TABLE {table_names} RESTART IDENTITY CASCADE"))

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def registered_admin(client):
    """Registers one admin and returns (email, password, access_token)."""
    email = "prof.rao@rit.edu"
    password = "SuperSecret123"
    response = client.post(
        "/api/v1/auth/register",
        json={"name": "Prof. Rao", "email": email, "password": password},
    )
    assert response.status_code == 201
    return {
        "email": email,
        "password": password,
        "access_token": response.json()["access_token"],
    }


@pytest.fixture()
def auth_headers(registered_admin):
    return {"Authorization": f"Bearer {registered_admin['access_token']}"}


@pytest.fixture()
def draft_event(client, auth_headers):
    response = client.post(
        "/api/v1/events",
        headers=auth_headers,
        json={
            "name": "Tech Fiesta 2026 — Quiz Night",
            "description": "Inter-department general quiz.",
            "department": "Computer Science",
            "event_date": "2026-09-12",
            "start_time": "18:30:00",
            "max_teams": 2,
            "max_team_size": 4,
            "quiz_mode": "one_by_one",
        },
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def open_event(client, auth_headers, draft_event):
    response = client.post(
        f"/api/v1/events/{draft_event['id']}/open-registration",
        headers=auth_headers,
    )
    assert response.status_code == 200
    return response.json()


@pytest.fixture()
def draft_quiz(client, auth_headers, draft_event):
    response = client.post(
        f"/api/v1/events/{draft_event['id']}/quiz",
        headers=auth_headers,
        json={"title": "General Knowledge Round 1", "description": "Warm-up round."},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def published_quiz(client, auth_headers, draft_quiz):
    """A published quiz with 2 questions, ready to be run live."""
    client.post(
        f"/api/v1/quiz/{draft_quiz['id']}/questions",
        headers=auth_headers,
        json={
            "question_text": "What is the capital of France?",
            "option_a": "Paris",
            "option_b": "Berlin",
            "option_c": "Madrid",
            "option_d": "Rome",
            "correct_option": "A",
            "explanation": "Paris has been the capital since the 12th century.",
            "marks": 1000,
            "time_limit_seconds": 30,
        },
    )
    client.post(
        f"/api/v1/quiz/{draft_quiz['id']}/questions",
        headers=auth_headers,
        json={
            "question_text": "What is 2 + 2?",
            "option_a": "3",
            "option_b": "4",
            "correct_option": "B",
            "marks": 500,
            "time_limit_seconds": 20,
        },
    )
    response = client.post(f"/api/v1/quiz/{draft_quiz['id']}/publish", headers=auth_headers)
    assert response.status_code == 200
    return response.json()


@pytest.fixture()
def registered_team(client, open_event):
    response = client.post(
        f"/api/v1/events/by-code/{open_event['join_code']}/teams",
        json={"team_name": "Byte Busters", "leader_name": "Asha", "department": "CSE", "year": "3"},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def team_auth_headers(registered_team):
    return {"Authorization": f"Bearer {registered_team['team_token']}"}


@pytest.fixture()
def registered_team_2(client, open_event):
    response = client.post(
        f"/api/v1/events/by-code/{open_event['join_code']}/teams",
        json={"team_name": "Logic Lords", "leader_name": "Rahul", "department": "ECE", "year": "2"},
    )
    assert response.status_code == 201
    return response.json()


@pytest.fixture()
def team_auth_headers_2(registered_team_2):
    return {"Authorization": f"Bearer {registered_team_2['team_token']}"}


@pytest.fixture()
def live_session(client, auth_headers, open_event, published_quiz, registered_team):
    """A session already transitioned to LIVE, with a registered team,
    ready for question-level control tests."""
    response = client.post(
        f"/api/v1/events/{open_event['id']}/sessions",
        headers=auth_headers,
        json={"quiz_id": published_quiz["id"]},
    )
    assert response.status_code == 201
    session = response.json()
    response = client.post(f"/api/v1/sessions/{session['id']}/start", headers=auth_headers)
    assert response.status_code == 200
    return response.json()

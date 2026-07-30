import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session as DbSession

from app.core.database import get_db
from app.core.dependencies import get_current_admin, get_current_team
from app.models.admin import Admin
from app.models.question import Question
from app.models.quiz_session import QuizSession
from app.models.team import Team
from app.schemas.leaderboard import (
    DistributionOut,
    LeaderboardEntryOut,
    LeaderboardOut,
    LeaderboardRevealRequest,
    WinnerAnnounceOut,
)
from app.schemas.session import (
    AnswerSubmitRequest,
    AnswerSubmitResponse,
    AnswerSummaryOut,
    MyAnswerOut,
    MyProgressOut,
    ScoreSettingsUpdateRequest,
    SessionCreateRequest,
    SessionOut,
    StudentSessionStateOut,
)
from app.services import answer_service, event_service, leaderboard_service, question_state_service, session_service

router = APIRouter(tags=["sessions"])


def _get_question_in_quiz(db: DbSession, session: QuizSession, question_id: uuid.UUID) -> Question:
    question = db.get(Question, question_id)
    if question is None or question.quiz_id != session.quiz_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found in this session's quiz.")
    return question


def _get_team_session(db: DbSession, team: Team, session_id: uuid.UUID) -> QuizSession:
    session = db.get(QuizSession, session_id)
    if session is None or session.event_id != team.event_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return session


# --------------------------------------------------------------------------
# Admin — session lifecycle
# --------------------------------------------------------------------------


@router.post("/events/{event_id}/sessions", response_model=SessionOut, status_code=201)
def create_session(
    event_id: uuid.UUID,
    payload: SessionCreateRequest,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    event = event_service.get_owned_event(db, admin, event_id)
    session = session_service.create_session(db, admin, event, payload)
    return session_service.to_session_out(db, session)


@router.get("/events/{event_id}/active-session", response_model=SessionOut)
def get_active_session(
    event_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    event_service.get_owned_event(db, admin, event_id)  # 404s if not owned
    session = session_service.get_active_session_for_event(db, event_id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active session for this event.")
    return session_service.to_session_out(db, session)


@router.get("/sessions/{session_id}", response_model=SessionOut)
def get_session(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/start", response_model=SessionOut)
def start_session(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    session = session_service.start_session(db, session)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/pause", response_model=SessionOut)
def pause_session(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    session = session_service.pause_session(db, session)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/resume", response_model=SessionOut)
def resume_session(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    session = session_service.resume_session(db, session)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/complete", response_model=SessionOut)
def complete_session(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    session = session_service.complete_session(db, session)
    return session_service.to_session_out(db, session)


# --------------------------------------------------------------------------
# Admin — question-level control
# --------------------------------------------------------------------------


@router.post("/sessions/{session_id}/questions/next", response_model=SessionOut)
def open_next_question(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    question_state_service.open_next_question(db, session)
    db.refresh(session)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/questions/{question_id}/open", response_model=SessionOut)
def reopen_question(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    _get_question_in_quiz(db, session, question_id)
    question_state_service.reopen_current_question(db, session, question_id)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/questions/{question_id}/close", response_model=SessionOut)
def close_question(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    _get_question_in_quiz(db, session, question_id)
    question_state_service.close_question(db, session, question_id)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/questions/{question_id}/reveal", response_model=SessionOut)
def reveal_question(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    _get_question_in_quiz(db, session, question_id)
    question_state_service.reveal_question(db, session, question_id)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/questions/{question_id}/skip", response_model=SessionOut)
def skip_question(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    _get_question_in_quiz(db, session, question_id)
    question_state_service.skip_question(db, session, question_id)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/show-all", response_model=SessionOut)
def show_all_questions(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    question_state_service.show_all(db, session)
    return session_service.to_session_out(db, session)


@router.patch("/sessions/{session_id}/score-settings", response_model=SessionOut)
def update_score_settings(
    session_id: uuid.UUID,
    payload: ScoreSettingsUpdateRequest,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    session = session_service.update_score_settings(db, session, payload)
    return session_service.to_session_out(db, session)


@router.get("/sessions/{session_id}/questions/{question_id}/answer-summary", response_model=AnswerSummaryOut)
def get_answer_summary(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> AnswerSummaryOut:
    session = session_service.get_owned_session(db, admin, session_id)
    question = _get_question_in_quiz(db, session, question_id)
    return answer_service.get_answer_summary(db, session, question)


# --------------------------------------------------------------------------
# Admin — leaderboard, distribution, winner (Phase 8)
# --------------------------------------------------------------------------


@router.get("/sessions/{session_id}/leaderboard", response_model=LeaderboardOut)
def get_leaderboard(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> LeaderboardOut:
    session = session_service.get_owned_session(db, admin, session_id)
    return leaderboard_service.to_leaderboard_out(db, session)


@router.get("/sessions/{session_id}/questions/{question_id}/distribution", response_model=DistributionOut)
def get_distribution(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> DistributionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    question = _get_question_in_quiz(db, session, question_id)
    return leaderboard_service.get_distribution(db, session, question)


@router.post("/sessions/{session_id}/leaderboard/recalculate", response_model=LeaderboardOut)
def recalculate_leaderboard(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> LeaderboardOut:
    session = session_service.get_owned_session(db, admin, session_id)
    return leaderboard_service.recalculate_and_broadcast(db, session)


@router.post("/sessions/{session_id}/leaderboard/reveal", response_model=SessionOut)
def reveal_leaderboard(
    session_id: uuid.UUID,
    payload: LeaderboardRevealRequest,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> SessionOut:
    session = session_service.get_owned_session(db, admin, session_id)
    session = leaderboard_service.set_leaderboard_visible(db, session, payload.visible)
    return session_service.to_session_out(db, session)


@router.post("/sessions/{session_id}/winner/announce", response_model=WinnerAnnounceOut)
def announce_winner(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> WinnerAnnounceOut:
    session = session_service.get_owned_session(db, admin, session_id)
    return leaderboard_service.announce_winner(db, session)


# --------------------------------------------------------------------------
# Team — student-facing session state + answer submission
# --------------------------------------------------------------------------


@router.get("/teams/me/live-state", response_model=StudentSessionStateOut)
def get_my_live_state(
    db: DbSession = Depends(get_db),
    team: Team = Depends(get_current_team),
) -> StudentSessionStateOut:
    session = session_service.get_latest_session_for_event(db, team.event_id)
    return question_state_service.get_student_session_state(db, team, session)


@router.post(
    "/sessions/{session_id}/questions/{question_id}/answers", response_model=AnswerSubmitResponse, status_code=201
)
def submit_answer(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    payload: AnswerSubmitRequest,
    db: DbSession = Depends(get_db),
    team: Team = Depends(get_current_team),
) -> AnswerSubmitResponse:
    session = _get_team_session(db, team, session_id)
    question = _get_question_in_quiz(db, session, question_id)
    answer = answer_service.submit_answer(db, session, question, team, payload.selected_option)
    return AnswerSubmitResponse(
        accepted=True,
        submitted_at=answer.submitted_at,
        response_time_ms=answer.response_time_ms,
        answer_locked=True,
    )


@router.get("/sessions/{session_id}/questions/{question_id}/my-answer", response_model=MyAnswerOut)
def get_my_answer(
    session_id: uuid.UUID,
    question_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    team: Team = Depends(get_current_team),
) -> MyAnswerOut:
    session = _get_team_session(db, team, session_id)
    question = _get_question_in_quiz(db, session, question_id)
    return answer_service.get_my_answer(db, session, question, team)


@router.get("/sessions/{session_id}/my-progress", response_model=MyProgressOut)
def get_my_progress(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    team: Team = Depends(get_current_team),
) -> MyProgressOut:
    session = _get_team_session(db, team, session_id)
    return question_state_service.get_my_progress(db, team, session)


@router.get("/sessions/{session_id}/leaderboard/top", response_model=LeaderboardOut)
def get_leaderboard_top(
    session_id: uuid.UUID,
    limit: int = 5,
    db: DbSession = Depends(get_db),
    team: Team = Depends(get_current_team),
) -> LeaderboardOut:
    session = _get_team_session(db, team, session_id)
    if not session.leaderboard_visible:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="The leaderboard isn't visible right now."
        )
    return leaderboard_service.to_leaderboard_out(db, session, limit=limit)


@router.get("/sessions/{session_id}/my-rank", response_model=LeaderboardEntryOut)
def get_my_rank(
    session_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    team: Team = Depends(get_current_team),
) -> LeaderboardEntryOut:
    session = _get_team_session(db, team, session_id)
    entry = leaderboard_service.get_my_rank(db, session, team)
    if entry is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not ranked yet.")
    return entry

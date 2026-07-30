"""Business logic for the live quiz session lifecycle (Phase 6): create,
start, pause, resume, complete. Question-level state transitions
(open/close/reveal/skip/reopen/show-all) live in question_state_service.py,
which this module calls into but never the reverse (one-directional
dependency, avoids import cycles)."""
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.models.admin import Admin
from app.models.enums import EventStatus, QuizStatus, SessionStatus
from app.models.event import Event
from app.models.question import Question
from app.models.quiz_session import QuizSession
from app.models.team import Team
from app.schemas.session import AdminQuestionOut, ScoreSettingsUpdateRequest, SessionCreateRequest, SessionOut
from app.services import question_state_service, quiz_service
from app.websockets.manager import manager

_ACTIVE_STATUSES = {SessionStatus.WAITING, SessionStatus.LIVE, SessionStatus.PAUSED}


def get_owned_session(db: DbSession, admin: Admin, session_id: uuid.UUID) -> QuizSession:
    session = db.get(QuizSession, session_id)
    if session is None or session.event.admin_id != admin.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return session


def get_active_session_for_event(db: DbSession, event_id: uuid.UUID) -> QuizSession | None:
    return db.scalar(
        select(QuizSession)
        .where(QuizSession.event_id == event_id, QuizSession.status.in_(_ACTIVE_STATUSES))
        .order_by(QuizSession.created_at.desc())
    )


def get_latest_session_for_event(db: DbSession, event_id: uuid.UUID) -> QuizSession | None:
    """Unlike `get_active_session_for_event`, this also returns a COMPLETED
    session — used by the team-facing state endpoint so a student's page
    can show the "quiz completed" terminal state instead of "no session"."""
    return db.scalar(
        select(QuizSession).where(QuizSession.event_id == event_id).order_by(QuizSession.created_at.desc())
    )


def create_session(db: DbSession, admin: Admin, event: Event, payload: SessionCreateRequest) -> QuizSession:
    quiz = quiz_service.get_owned_quiz(db, admin, payload.quiz_id)
    if quiz.event_id != event.id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This quiz does not belong to this event.",
        )
    if quiz.status != QuizStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only a published quiz can be started live.",
        )

    team_count = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == event.id)) or 0
    if team_count == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This event has no registered teams yet.",
        )

    if get_active_session_for_event(db, event.id) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another session is already active for this event. Complete it before starting a new one.",
        )

    session = QuizSession(
        event_id=event.id,
        quiz_id=quiz.id,
        mode=payload.mode or quiz.mode,
        status=SessionStatus.WAITING,
        current_question_index=-1,
        # Phase 7: snapshot the quiz's current scoring/timer settings so
        # editing the quiz later never changes the rules of this run.
        base_score=quiz.base_score,
        max_time_bonus=quiz.max_time_bonus,
        negative_marking_enabled=quiz.negative_marking,
        negative_score=quiz.negative_score,
        auto_close_question=quiz.auto_close_question,
        reveal_score_after_question=quiz.reveal_score_after_question,
        reveal_correct_answer_after_question=quiz.reveal_correct_answer_after_question,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def start_session(db: DbSession, session: QuizSession) -> QuizSession:
    if session.status != SessionStatus.WAITING:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only a waiting session can be started.",
        )
    session.status = SessionStatus.LIVE
    session.started_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(session)

    manager.broadcast_threadsafe(
        session.event_id,
        {
            "type": "quiz_started",
            "payload": {
                "session_id": str(session.id),
                "quiz_title": session.quiz.title,
                "mode": session.mode.value,
            },
        },
    )
    return session


def pause_session(db: DbSession, session: QuizSession) -> QuizSession:
    if session.status != SessionStatus.LIVE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only a live session can be paused.",
        )
    session.status = SessionStatus.PAUSED
    db.commit()
    db.refresh(session)
    manager.broadcast_threadsafe(session.event_id, {"type": "quiz_paused", "payload": {}})
    return session


def resume_session(db: DbSession, session: QuizSession) -> QuizSession:
    if session.status != SessionStatus.PAUSED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only a paused session can be resumed.",
        )
    session.status = SessionStatus.LIVE
    db.commit()
    db.refresh(session)
    manager.broadcast_threadsafe(session.event_id, {"type": "quiz_resumed", "payload": {}})
    return session


def complete_session(db: DbSession, session: QuizSession) -> QuizSession:
    if session.status == SessionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This session has already been completed.",
        )

    # Safety net: close (not reveal) any question still open so its state
    # machine ends in a consistent place.
    if session.current_question_id is not None:
        state = question_state_service.get_or_create_state(db, session, session.current_question_id)
        if state.status.value == "open":
            question_state_service.close_question(db, session, session.current_question_id, _broadcast=False)

    session.status = SessionStatus.COMPLETED
    session.ended_at = datetime.now(timezone.utc)
    # Phase 9: this is the one place an event's own lifecycle reaches its
    # terminal state — `EventStatus.COMPLETED` was declared back in Phase 1
    # but nothing ever set it until now. Event History (Phase 9) reads this
    # to decide which events are "past results".
    session.event.status = EventStatus.COMPLETED
    db.commit()
    db.refresh(session)
    manager.broadcast_threadsafe(
        session.event_id, {"type": "quiz_completed", "payload": {"session_id": str(session.id)}}
    )

    from app.services import leaderboard_service

    leaderboard_service.broadcast_final(db, session)
    return session


def update_score_settings(db: DbSession, session: QuizSession, payload: ScoreSettingsUpdateRequest) -> QuizSession:
    if session.status != SessionStatus.WAITING:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Score settings can only be changed before the session is started.",
        )
    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(session, field, value)
    db.commit()
    db.refresh(session)
    return session


def to_session_out(db: DbSession, session: QuizSession) -> SessionOut:
    total_questions = (
        db.scalar(select(func.count()).select_from(Question).where(Question.quiz_id == session.quiz_id)) or 0
    )
    team_count = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == session.event_id)) or 0

    current_question_out = None
    if session.current_question_id is not None:
        question = db.get(Question, session.current_question_id)
        state = question_state_service.get_or_create_state(db, session, session.current_question_id)
        question_state_service.auto_close_if_expired(db, session, state)
        current_question_out = AdminQuestionOut(
            id=question.id,
            question_text=question.question_text,
            option_a=question.option_a,
            option_b=question.option_b,
            option_c=question.option_c,
            option_d=question.option_d,
            correct_option=question.correct_option,
            explanation=question.explanation,
            time_limit_seconds=question.time_limit_seconds,
            marks=question.marks,
            order_index=question.order_index,
            state_status=state.status,
            response_count=question_state_service.response_count_for_question(db, session.id, question.id),
            opened_at=state.opened_at,
            closes_at=state.closes_at,
            duration_seconds=state.duration_seconds,
        )

    return SessionOut(
        id=session.id,
        event_id=session.event_id,
        quiz_id=session.quiz_id,
        quiz_title=session.quiz.title,
        status=session.status,
        mode=session.mode,
        current_question_index=session.current_question_index,
        total_questions=total_questions,
        current_question=current_question_out,
        team_count=team_count,
        started_at=session.started_at,
        ended_at=session.ended_at,
        created_at=session.created_at,
        base_score=session.base_score,
        max_time_bonus=session.max_time_bonus,
        negative_marking_enabled=session.negative_marking_enabled,
        negative_score=session.negative_score,
        auto_close_question=session.auto_close_question,
        reveal_score_after_question=session.reveal_score_after_question,
        reveal_correct_answer_after_question=session.reveal_correct_answer_after_question,
        server_time=datetime.now(timezone.utc),
    )

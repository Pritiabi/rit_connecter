"""Business logic for per-question delivery state within a live session:
open/next/close/reveal/skip/reopen/show-all, plus building the student-safe
view used by both WebSocket broadcasts and the reconnect-restore endpoint.

Phase 7 adds the server-authoritative timer: `closes_at` is computed once,
at open time, from the question's `time_limit_seconds`. Every request that
touches a question's state calls `auto_close_if_expired` first, so a client
that refreshes long after a timer elapsed always sees it as closed even if
the background loop (`app/services/timer_service.py`) hasn't ticked yet.

Deliberately does NOT import session_service (session_service imports this
module, not the other way around) to keep the dependency graph acyclic.
"""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.models.answer import Answer
from app.models.enums import OptionLetter, QuestionStateStatus, QuizMode, SessionStatus
from app.models.question import Question
from app.models.question_state import QuestionState
from app.models.quiz_session import QuizSession
from app.models.team import Team
from app.schemas.session import (
    MyProgressOut,
    ProgressQuestionOut,
    StudentQuestionOut,
    StudentSessionStateOut,
)


def get_or_create_state(db: DbSession, session: QuizSession, question_id: uuid.UUID) -> QuestionState:
    state = db.scalar(
        select(QuestionState).where(
            QuestionState.session_id == session.id, QuestionState.question_id == question_id
        )
    )
    if state is None:
        state = QuestionState(session_id=session.id, question_id=question_id)
        db.add(state)
        db.commit()
        db.refresh(state)
    return state


def is_expired(state: QuestionState) -> bool:
    return state.closes_at is not None and datetime.now(timezone.utc) >= state.closes_at


def auto_close_if_expired(db: DbSession, session: QuizSession, state: QuestionState) -> bool:
    """If `auto_close_question` is enabled for this session, transitions an
    OPEN-but-expired question to CLOSED and broadcasts `question_auto_closed`.
    A no-op otherwise. Note answer submission enforces the `closes_at`
    deadline on its own regardless of this setting — see answer_service —
    so late answers are always rejected even when this is disabled; the
    setting only controls whether the state row/broadcast flips
    automatically or waits for the admin's manual close."""
    if not (session.auto_close_question and state.status == QuestionStateStatus.OPEN and is_expired(state)):
        return False

    state.status = QuestionStateStatus.CLOSED
    state.closed_at = state.closes_at
    db.commit()
    db.refresh(state)

    from app.websockets.manager import manager

    manager.broadcast_threadsafe(
        session.event_id,
        {"type": "question_auto_closed", "payload": {"question_id": str(state.question_id)}},
    )
    return True


def response_count_for_question(db: DbSession, session_id: uuid.UUID, question_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count())
            .select_from(Answer)
            .where(Answer.session_id == session_id, Answer.question_id == question_id)
        )
        or 0
    )


def _ordered_questions(db: DbSession, quiz_id: uuid.UUID) -> list[Question]:
    return list(db.scalars(select(Question).where(Question.quiz_id == quiz_id).order_by(Question.order_index)))


def _assert_live(session: QuizSession) -> None:
    if session.status != SessionStatus.LIVE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"The session must be live for this action (it is currently {session.status.value}).",
        )


def _broadcast_question_opened(db: DbSession, session: QuizSession, question: Question, index: int, state: QuestionState) -> None:
    """Broadcasts `question_opened` with the timer fields
    (opened_at/closes_at/duration_seconds) folded directly into the question
    payload, rather than as a separate `timer_started` message — one message
    per question-open keeps client-side ordering simple, and every consumer
    of `question_opened` needs the timer fields anyway to start its
    countdown, so a second event would only ever be redundant with this
    one."""
    from app.websockets.manager import manager

    total = len(_ordered_questions(db, session.quiz_id))
    payload = _question_payload(question, state)
    manager.broadcast_threadsafe(
        session.event_id,
        {
            "type": "question_opened",
            "payload": {"question": payload, "question_index": index, "total_questions": total},
        },
    )


def _question_payload(question: Question, state: QuestionState) -> dict:
    return {
        "id": str(question.id),
        "question_text": question.question_text,
        "option_a": question.option_a,
        "option_b": question.option_b,
        "option_c": question.option_c,
        "option_d": question.option_d,
        "time_limit_seconds": question.time_limit_seconds,
        "marks": question.marks,
        "order_index": question.order_index,
        "opened_at": state.opened_at.isoformat() if state.opened_at else None,
        "closes_at": state.closes_at.isoformat() if state.closes_at else None,
        "duration_seconds": state.duration_seconds,
    }


def _open_state(state: QuestionState, question: Question, now: datetime) -> None:
    state.status = QuestionStateStatus.OPEN
    state.opened_at = now
    state.closed_at = None
    state.duration_seconds = question.time_limit_seconds
    state.closes_at = now + timedelta(seconds=question.time_limit_seconds)


def open_next_question(db: DbSession, session: QuizSession) -> QuestionState:
    _assert_live(session)

    if session.current_question_id is not None:
        current_state = get_or_create_state(db, session, session.current_question_id)
        auto_close_if_expired(db, session, current_state)
        if current_state.status == QuestionStateStatus.OPEN:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Close the current question before opening the next one.",
            )

    questions = _ordered_questions(db, session.quiz_id)
    next_index = session.current_question_index + 1
    if next_index >= len(questions):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="There are no more questions in this quiz. Complete the quiz instead.",
        )

    next_question = questions[next_index]
    state = get_or_create_state(db, session, next_question.id)
    _open_state(state, next_question, datetime.now(timezone.utc))

    session.current_question_id = next_question.id
    session.current_question_index = next_index
    db.commit()
    db.refresh(state)

    _broadcast_question_opened(db, session, next_question, next_index, state)
    return state


def reopen_current_question(db: DbSession, session: QuizSession, question_id: uuid.UUID) -> QuestionState:
    _assert_live(session)
    if question_id != session.current_question_id:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only the current question can be reopened.",
        )
    state = get_or_create_state(db, session, question_id)
    if state.status != QuestionStateStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only a closed (and not yet revealed) question can be reopened.",
        )
    question = db.get(Question, question_id)
    _open_state(state, question, datetime.now(timezone.utc))
    db.commit()
    db.refresh(state)

    _broadcast_question_opened(db, session, question, session.current_question_index, state)
    return state


def close_question(
    db: DbSession, session: QuizSession, question_id: uuid.UUID, _broadcast: bool = True
) -> QuestionState:
    state = get_or_create_state(db, session, question_id)
    if state.status != QuestionStateStatus.OPEN:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only an open question can be closed.",
        )
    state.status = QuestionStateStatus.CLOSED
    state.closed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(state)

    if _broadcast:
        from app.websockets.manager import manager

        manager.broadcast_threadsafe(
            session.event_id, {"type": "question_closed", "payload": {"question_id": str(question_id)}}
        )

    from app.services import leaderboard_service

    leaderboard_service.recalculate_and_broadcast(db, session, question_id=question_id)
    return state


def reveal_question(db: DbSession, session: QuizSession, question_id: uuid.UUID) -> QuestionState:
    state = get_or_create_state(db, session, question_id)
    if state.status != QuestionStateStatus.CLOSED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Close the question before revealing its answer.",
        )
    state.status = QuestionStateStatus.REVEALED
    db.commit()
    db.refresh(state)

    question = db.get(Question, question_id)
    from app.websockets.manager import manager

    manager.broadcast_threadsafe(
        session.event_id,
        {
            "type": "answer_revealed",
            "payload": {
                "question_id": str(question_id),
                "correct_option": question.correct_option.value,
                "explanation": question.explanation,
            },
        },
    )

    from app.services import leaderboard_service

    leaderboard_service.recalculate_and_broadcast(db, session, question_id=question_id)
    return state


def skip_question(db: DbSession, session: QuizSession, question_id: uuid.UUID) -> QuestionState:
    _assert_live(session)
    state = get_or_create_state(db, session, question_id)
    if state.status == QuestionStateStatus.REVEALED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This question has already been revealed and can no longer be skipped.",
        )
    state.status = QuestionStateStatus.CLOSED
    state.closed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(state)

    from app.websockets.manager import manager

    manager.broadcast_threadsafe(
        session.event_id, {"type": "question_skipped", "payload": {"question_id": str(question_id)}}
    )
    return state


def show_all(db: DbSession, session: QuizSession) -> list[QuestionState]:
    _assert_live(session)
    if session.mode != QuizMode.SHOW_ALL:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="show-all can only be used for a session running in Show All mode.",
        )

    questions = _ordered_questions(db, session.quiz_id)
    states = []
    now = datetime.now(timezone.utc)
    for question in questions:
        state = get_or_create_state(db, session, question.id)
        if state.status == QuestionStateStatus.HIDDEN:
            _open_state(state, question, now)
        states.append(state)
    db.commit()

    from app.websockets.manager import manager

    manager.broadcast_threadsafe(
        session.event_id,
        {
            "type": "show_all_questions",
            "payload": {"questions": [_question_payload(q, s) for q, s in zip(questions, states)]},
        },
    )
    return states


def reveal_ready(state_status: QuestionStateStatus, policy_enabled: bool) -> bool:
    if state_status == QuestionStateStatus.REVEALED:
        return True
    return policy_enabled and state_status == QuestionStateStatus.CLOSED


def _to_student_question(
    db: DbSession, session: QuizSession, question: Question, state: QuestionState | None, team_id: uuid.UUID
) -> StudentQuestionOut:
    status_value = state.status if state is not None else QuestionStateStatus.HIDDEN

    answer = db.scalar(
        select(Answer).where(
            Answer.session_id == session.id, Answer.question_id == question.id, Answer.team_id == team_id
        )
    )
    already_answered = answer is not None

    show_correct = reveal_ready(status_value, session.reveal_correct_answer_after_question)
    show_score = reveal_ready(status_value, session.reveal_score_after_question)

    return StudentQuestionOut(
        id=question.id,
        question_text=question.question_text,
        option_a=question.option_a,
        option_b=question.option_b,
        option_c=question.option_c,
        option_d=question.option_d,
        time_limit_seconds=question.time_limit_seconds,
        marks=question.marks,
        order_index=question.order_index,
        state_status=status_value,
        already_answered=already_answered,
        opened_at=state.opened_at if state else None,
        closes_at=state.closes_at if state else None,
        duration_seconds=state.duration_seconds if state else None,
        my_selected_option=answer.selected_option if answer else None,
        revealed_correct_option=question.correct_option if show_correct else None,
        revealed_explanation=question.explanation if show_correct else None,
        revealed_is_correct=answer.is_correct if (answer and show_correct) else None,
        revealed_final_score=answer.final_score if (answer and show_score) else None,
    )


def get_student_session_state(db: DbSession, team: Team, session: QuizSession | None) -> StudentSessionStateOut:
    """Builds the full restore-on-reconnect payload for a team. `session` may
    be None (no session created yet for this event)."""
    now = datetime.now(timezone.utc)
    if session is None:
        return StudentSessionStateOut(
            session_id=None,
            event_id=team.event_id,
            session_status=SessionStatus.WAITING,
            mode=QuizMode.ONE_BY_ONE,
            event_name=team.event.name,
            quiz_title="",
            team_name=team.team_name,
            total_questions=0,
            current_question=None,
            all_questions=None,
            server_time=now,
        )

    questions = _ordered_questions(db, session.quiz_id)

    current_question_out = None
    if session.current_question_id is not None:
        current_question = db.get(Question, session.current_question_id)
        current_state = get_or_create_state(db, session, session.current_question_id)
        auto_close_if_expired(db, session, current_state)
        current_question_out = _to_student_question(db, session, current_question, current_state, team.id)

    all_questions_out = None
    if session.mode == QuizMode.SHOW_ALL and session.status != SessionStatus.WAITING:
        states_by_question = {
            s.question_id: s
            for s in db.scalars(select(QuestionState).where(QuestionState.session_id == session.id))
        }
        for state in states_by_question.values():
            auto_close_if_expired(db, session, state)
        all_questions_out = [
            _to_student_question(db, session, q, states_by_question.get(q.id), team.id)
            for q in questions
            if states_by_question.get(q.id) is not None
            and states_by_question[q.id].status != QuestionStateStatus.HIDDEN
        ]

    return StudentSessionStateOut(
        session_id=session.id,
        event_id=team.event_id,
        session_status=session.status,
        mode=session.mode,
        event_name=team.event.name,
        quiz_title=session.quiz.title,
        team_name=team.team_name,
        total_questions=len(questions),
        current_question=current_question_out,
        all_questions=all_questions_out,
        server_time=now,
    )


def get_my_progress(db: DbSession, team: Team, session: QuizSession) -> MyProgressOut:
    questions = _ordered_questions(db, session.quiz_id)
    states_by_question = {
        s.question_id: s
        for s in db.scalars(select(QuestionState).where(QuestionState.session_id == session.id))
    }
    answered_question_ids = set(
        db.scalars(
            select(Answer.question_id).where(Answer.session_id == session.id, Answer.team_id == team.id)
        )
    )

    out = []
    answered_count = 0
    for q in questions:
        state = states_by_question.get(q.id)
        answered = q.id in answered_question_ids
        if answered:
            answered_count += 1
        out.append(
            ProgressQuestionOut(
                question_id=q.id,
                order_index=q.order_index,
                state_status=state.status if state else QuestionStateStatus.HIDDEN,
                answered=answered,
            )
        )

    return MyProgressOut(
        total_questions=len(questions),
        answered_count=answered_count,
        unanswered_count=len(questions) - answered_count,
        questions=out,
    )

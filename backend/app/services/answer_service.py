"""Answer submission and scoring (Phase 7).

Scoring is computed here, server-side, from server clock reads only — never
trusted from the client and never computed in React. Formula:

    remaining_ratio = remaining_time_ms / total_time_ms
    time_bonus = round(max_time_bonus * remaining_ratio)
    final_score = base_score + time_bonus          (correct answer)
    final_score = -negative_score or 0             (wrong answer)

`base_score`/`max_time_bonus`/`negative_score`/`negative_marking_enabled`
all come from the session's snapshotted settings (see session_service),
never from the quiz directly, so an in-progress session's scoring rules
can't change underneath it.
"""
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DbSession

from app.models.answer import Answer
from app.models.enums import OptionLetter, QuestionStateStatus, SessionStatus
from app.models.question import Question
from app.models.quiz_session import QuizSession
from app.models.team import Team
from app.schemas.session import AnswerSummaryOut, MyAnswerOut
from app.services import question_state_service


def _score(session: QuizSession, question: Question, state, is_correct: bool, now: datetime) -> tuple[int, int, int]:
    """Returns (base_score, time_bonus, final_score)."""
    if not is_correct:
        final = -session.negative_score if session.negative_marking_enabled else 0
        return 0, 0, final

    duration_seconds = state.duration_seconds or question.time_limit_seconds
    total_time_ms = duration_seconds * 1000
    remaining_ms = max(int((state.closes_at - now).total_seconds() * 1000), 0) if state.closes_at else 0
    remaining_ratio = min(max(remaining_ms / total_time_ms, 0.0), 1.0) if total_time_ms > 0 else 0.0

    base_score = session.base_score
    time_bonus = round(session.max_time_bonus * remaining_ratio)
    return base_score, time_bonus, base_score + time_bonus


def submit_answer(
    db: DbSession,
    session: QuizSession,
    question: Question,
    team: Team,
    selected_option: OptionLetter,
) -> Answer:
    if team.event_id != session.event_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This team is not part of this event.")
    if session.status != SessionStatus.LIVE:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Answers can only be submitted while the session is live (it is {session.status.value}).",
        )

    state = question_state_service.get_or_create_state(db, session, question.id)
    question_state_service.auto_close_if_expired(db, session, state)

    if state.status != QuestionStateStatus.OPEN:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This question is not currently open for answers.",
        )

    now = datetime.now(timezone.utc)
    if state.opened_at is not None and now < state.opened_at:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="This question has not opened yet.",
        )
    # Always enforced, independent of `auto_close_question`: once the
    # deadline has passed, no answer is accepted, even if the state row
    # itself hasn't been flipped to CLOSED yet (see auto_close_if_expired).
    if question_state_service.is_expired(state):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Time's up for this question.",
        )

    opened_at = state.opened_at or now
    response_time_ms = max(int((now - opened_at).total_seconds() * 1000), 0)
    is_correct = selected_option == question.correct_option
    base_score, time_bonus, final_score = _score(session, question, state, is_correct, now)

    answer = Answer(
        session_id=session.id,
        question_id=question.id,
        team_id=team.id,
        selected_option=selected_option,
        is_correct=is_correct,
        response_time_ms=response_time_ms,
        base_score=base_score,
        time_bonus=time_bonus,
        final_score=final_score,
        submitted_at=now,
    )
    db.add(answer)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This team has already answered this question.",
        )
    db.refresh(answer)

    _broadcast_answer_count_updated(db, session, question.id)
    return answer


def get_my_answer(db: DbSession, session: QuizSession, question: Question, team: Team) -> MyAnswerOut:
    answer = db.scalar(
        select(Answer).where(
            Answer.session_id == session.id, Answer.question_id == question.id, Answer.team_id == team.id
        )
    )
    if answer is None:
        return MyAnswerOut(question_id=question.id, answered=False, answer_locked=False)

    state = question_state_service.get_or_create_state(db, session, question.id)
    show_correct = question_state_service.reveal_ready(state.status, session.reveal_correct_answer_after_question)
    show_score = question_state_service.reveal_ready(state.status, session.reveal_score_after_question)

    return MyAnswerOut(
        question_id=question.id,
        answered=True,
        selected_option=answer.selected_option,
        submitted_at=answer.submitted_at,
        response_time_ms=answer.response_time_ms,
        answer_locked=True,
        is_correct=answer.is_correct if show_correct else None,
        base_score=answer.base_score if show_score else None,
        time_bonus=answer.time_bonus if show_score else None,
        final_score=answer.final_score if show_score else None,
    )


def get_answer_summary(db: DbSession, session: QuizSession, question: Question) -> AnswerSummaryOut:
    """Admin-only aggregate — counts only, never per-team identity. The
    per-option distribution is withheld until the question is closed or
    revealed, so watching this endpoint can't be used to see live picks
    trickle in option-by-option."""
    team_count = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == session.event_id)) or 0
    answers = list(
        db.scalars(select(Answer).where(Answer.session_id == session.id, Answer.question_id == question.id))
    )
    submitted_count = len(answers)

    state = question_state_service.get_or_create_state(db, session, question.id)
    distribution = None
    if state.status in (QuestionStateStatus.CLOSED, QuestionStateStatus.REVEALED):
        distribution = {letter.value: 0 for letter in OptionLetter}
        for answer in answers:
            distribution[answer.selected_option.value] += 1

    return AnswerSummaryOut(
        question_id=question.id,
        total_teams=team_count,
        submitted_count=submitted_count,
        remaining_count=max(team_count - submitted_count, 0),
        distribution=distribution,
    )


def _broadcast_answer_count_updated(db: DbSession, session: QuizSession, question_id: uuid.UUID) -> None:
    from app.websockets.manager import manager

    team_count = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == session.event_id)) or 0
    submitted_count = question_state_service.response_count_for_question(db, session.id, question_id)
    manager.broadcast_threadsafe(
        session.event_id,
        {
            "type": "answer_count_updated",
            "payload": {
                "question_id": str(question_id),
                "total_teams": team_count,
                "submitted_count": submitted_count,
                "remaining_count": max(team_count - submitted_count, 0),
            },
        },
        role="admin",
    )

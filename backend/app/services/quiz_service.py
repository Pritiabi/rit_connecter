"""Business logic for quiz creation, editing, and publish lifecycle."""
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.admin import Admin
from app.models.enums import QuizStatus
from app.models.event import Event
from app.models.quiz import Quiz
from app.schemas.quiz import QuizCreateRequest, QuizOut, QuizUpdateRequest
from app.services.question_service import question_count


def to_quiz_out(db: Session, quiz: Quiz) -> QuizOut:
    return QuizOut(
        id=quiz.id,
        event_id=quiz.event_id,
        title=quiz.title,
        description=quiz.description,
        status=quiz.status,
        mode=quiz.mode,
        question_count=question_count(db, quiz.id),
        base_score=quiz.base_score,
        max_time_bonus=quiz.max_time_bonus,
        negative_marking_enabled=quiz.negative_marking,
        negative_score=quiz.negative_score,
        auto_close_question=quiz.auto_close_question,
        reveal_score_after_question=quiz.reveal_score_after_question,
        reveal_correct_answer_after_question=quiz.reveal_correct_answer_after_question,
        created_at=quiz.created_at,
        updated_at=quiz.updated_at,
    )


def create_quiz(db: Session, event: Event, payload: QuizCreateRequest) -> Quiz:
    quiz = Quiz(
        event_id=event.id,
        title=payload.title.strip(),
        description=payload.description,
        status=QuizStatus.DRAFT,
    )
    db.add(quiz)
    db.commit()
    db.refresh(quiz)
    return quiz


def list_quizzes_for_event(db: Session, event_id: uuid.UUID) -> list[Quiz]:
    return list(
        db.scalars(select(Quiz).where(Quiz.event_id == event_id).order_by(Quiz.created_at))
    )


def get_owned_quiz(db: Session, admin: Admin, quiz_id: uuid.UUID) -> Quiz:
    quiz = db.get(Quiz, quiz_id)
    if quiz is None or quiz.event.admin_id != admin.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Quiz not found.")
    return quiz


def update_quiz(db: Session, quiz: Quiz, payload: QuizUpdateRequest) -> Quiz:
    if quiz.status != QuizStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unpublish this quiz before editing it.",
        )

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "title" and isinstance(value, str):
            value = value.strip()
        if field == "negative_marking_enabled":
            field = "negative_marking"
        setattr(quiz, field, value)

    db.commit()
    db.refresh(quiz)
    return quiz


def delete_quiz(db: Session, quiz: Quiz) -> None:
    db.delete(quiz)
    db.commit()


def publish_quiz(db: Session, quiz: Quiz) -> Quiz:
    """No separate "are all questions valid" check is needed here: question
    creation/update (question_service) already enforces non-empty text,
    2-4 filled options, a correct_option pointing at a filled option, and
    positive marks/time-limit — so an invalid question can never exist in
    the database to begin with. The only quiz-level gate left is emptiness."""
    if quiz.status != QuizStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only a draft quiz can be published.",
        )
    if question_count(db, quiz.id) == 0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Add at least one question before publishing.",
        )
    quiz.status = QuizStatus.PUBLISHED
    db.commit()
    db.refresh(quiz)
    return quiz


def unpublish_quiz(db: Session, quiz: Quiz) -> Quiz:
    if quiz.status != QuizStatus.PUBLISHED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Only a published quiz can be unpublished.",
        )
    quiz.status = QuizStatus.DRAFT
    db.commit()
    db.refresh(quiz)
    return quiz

"""Business logic for question authoring within a quiz."""
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.admin import Admin
from app.models.enums import OptionLetter, QuizStatus
from app.models.question import Question
from app.models.quiz import Quiz
from app.schemas.question import QuestionCreateRequest, QuestionUpdateRequest

_OPTION_FIELDS = {
    OptionLetter.A: "option_a",
    OptionLetter.B: "option_b",
    OptionLetter.C: "option_c",
    OptionLetter.D: "option_d",
}


def question_count(db: Session, quiz_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(Question).where(Question.quiz_id == quiz_id)) or 0


def list_questions_for_quiz(db: Session, quiz_id: uuid.UUID) -> list[Question]:
    return list(
        db.scalars(
            select(Question).where(Question.quiz_id == quiz_id).order_by(Question.order_index)
        )
    )


def get_owned_question(db: Session, admin: Admin, question_id: uuid.UUID) -> Question:
    question = db.get(Question, question_id)
    if question is None or question.quiz.event.admin_id != admin.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    return question


def _require_draft(quiz: Quiz) -> None:
    if quiz.status != QuizStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Unpublish this quiz before editing its questions.",
        )


def create_question(db: Session, quiz: Quiz, payload: QuestionCreateRequest) -> Question:
    _require_draft(quiz)

    next_order = (
        db.scalar(select(func.max(Question.order_index)).where(Question.quiz_id == quiz.id))
    )
    question = Question(
        quiz_id=quiz.id,
        question_text=payload.question_text.strip(),
        option_a=payload.option_a.strip(),
        option_b=payload.option_b.strip(),
        option_c=payload.option_c.strip() if payload.option_c else None,
        option_d=payload.option_d.strip() if payload.option_d else None,
        correct_option=payload.correct_option,
        explanation=payload.explanation,
        marks=payload.marks,
        time_limit_seconds=payload.time_limit_seconds,
        order_index=(next_order + 1) if next_order is not None else 0,
    )
    db.add(question)
    db.commit()
    db.refresh(question)
    return question


_TEXT_FIELDS = {"question_text", "option_a", "option_b", "option_c", "option_d", "explanation"}


def update_question(db: Session, question: Question, payload: QuestionUpdateRequest) -> Question:
    _require_draft(question.quiz)

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        # `correct_option` is an OptionLetter enum that also happens to be a
        # `str` subclass — scope stripping to genuine text fields only, or
        # `.strip()` silently downgrades the enum member to a plain string.
        if field in _TEXT_FIELDS and isinstance(value, str):
            value = value.strip()
            if value == "" and field.startswith("option_"):
                value = None
        setattr(question, field, value)

    # Re-validate cross-field invariant against the merged (post-update) state.
    correct_field = _OPTION_FIELDS[question.correct_option]
    if not getattr(question, correct_field):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"correct_option is '{question.correct_option.value}' but {correct_field} is empty.",
        )

    db.commit()
    db.refresh(question)
    return question


def delete_question(db: Session, question: Question) -> None:
    _require_draft(question.quiz)
    quiz_id = question.quiz_id
    db.delete(question)
    db.commit()

    # Re-normalize order_index to a dense 0..N-1 sequence so it never
    # accumulates gaps across repeated deletes.
    remaining = list(
        db.scalars(select(Question).where(Question.quiz_id == quiz_id).order_by(Question.order_index))
    )
    for index, remaining_question in enumerate(remaining):
        if remaining_question.order_index != index:
            remaining_question.order_index = index
    db.commit()


def duplicate_question(db: Session, question: Question) -> Question:
    _require_draft(question.quiz)

    next_order = db.scalar(
        select(func.max(Question.order_index)).where(Question.quiz_id == question.quiz_id)
    )
    copy = Question(
        quiz_id=question.quiz_id,
        question_text=f"{question.question_text} (Copy)",
        option_a=question.option_a,
        option_b=question.option_b,
        option_c=question.option_c,
        option_d=question.option_d,
        correct_option=question.correct_option,
        explanation=question.explanation,
        marks=question.marks,
        time_limit_seconds=question.time_limit_seconds,
        order_index=(next_order + 1) if next_order is not None else 0,
    )
    db.add(copy)
    db.commit()
    db.refresh(copy)
    return copy


def reorder_questions(db: Session, quiz: Quiz, question_ids: list[uuid.UUID]) -> list[Question]:
    _require_draft(quiz)

    existing = list(db.scalars(select(Question).where(Question.quiz_id == quiz.id)))
    existing_ids = {q.id for q in existing}
    if set(question_ids) != existing_ids:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="question_ids must be exactly the current set of questions in this quiz.",
        )

    by_id = {q.id: q for q in existing}
    for index, qid in enumerate(question_ids):
        by_id[qid].order_index = index

    db.commit()
    return list(db.scalars(select(Question).where(Question.quiz_id == quiz.id).order_by(Question.order_index)))

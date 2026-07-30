import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_admin
from app.models.admin import Admin
from app.schemas.question import (
    QuestionCreateRequest,
    QuestionOut,
    QuestionReorderRequest,
    QuestionUpdateRequest,
)
from app.services import question_service, quiz_service

router = APIRouter(tags=["questions"])


@router.get("/quiz/{quiz_id}/questions", response_model=list[QuestionOut])
def list_quiz_questions(
    quiz_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> list[QuestionOut]:
    quiz_service.get_owned_quiz(db, admin, quiz_id)  # 404s if not owned
    return question_service.list_questions_for_quiz(db, quiz_id)


@router.post("/quiz/{quiz_id}/questions", response_model=QuestionOut, status_code=201)
def create_question(
    quiz_id: uuid.UUID,
    payload: QuestionCreateRequest,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuestionOut:
    quiz = quiz_service.get_owned_quiz(db, admin, quiz_id)
    return question_service.create_question(db, quiz, payload)


@router.put("/questions/{question_id}", response_model=QuestionOut)
def update_question(
    question_id: uuid.UUID,
    payload: QuestionUpdateRequest,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuestionOut:
    question = question_service.get_owned_question(db, admin, question_id)
    return question_service.update_question(db, question, payload)


@router.delete("/questions/{question_id}", status_code=204)
def delete_question(
    question_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> None:
    question = question_service.get_owned_question(db, admin, question_id)
    question_service.delete_question(db, question)


@router.post("/questions/{question_id}/duplicate", response_model=QuestionOut, status_code=201)
def duplicate_question(
    question_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuestionOut:
    question = question_service.get_owned_question(db, admin, question_id)
    return question_service.duplicate_question(db, question)


@router.patch("/questions/reorder", response_model=list[QuestionOut])
def reorder_questions(
    payload: QuestionReorderRequest,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> list[QuestionOut]:
    quiz = quiz_service.get_owned_quiz(db, admin, payload.quiz_id)
    return question_service.reorder_questions(db, quiz, payload.question_ids)

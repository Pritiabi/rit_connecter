import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_admin
from app.models.admin import Admin
from app.schemas.quiz import QuizCreateRequest, QuizOut, QuizUpdateRequest
from app.services import event_service, quiz_service

router = APIRouter(tags=["quizzes"])


@router.post("/events/{event_id}/quiz", response_model=QuizOut, status_code=201)
def create_quiz(
    event_id: uuid.UUID,
    payload: QuizCreateRequest,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuizOut:
    event = event_service.get_owned_event(db, admin, event_id)
    quiz = quiz_service.create_quiz(db, event, payload)
    return quiz_service.to_quiz_out(db, quiz)


@router.get("/events/{event_id}/quiz", response_model=list[QuizOut])
def list_event_quizzes(
    event_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> list[QuizOut]:
    event_service.get_owned_event(db, admin, event_id)  # 404s if not owned
    quizzes = quiz_service.list_quizzes_for_event(db, event_id)
    return [quiz_service.to_quiz_out(db, quiz) for quiz in quizzes]


@router.get("/quiz/{quiz_id}", response_model=QuizOut)
def get_quiz(
    quiz_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuizOut:
    quiz = quiz_service.get_owned_quiz(db, admin, quiz_id)
    return quiz_service.to_quiz_out(db, quiz)


@router.put("/quiz/{quiz_id}", response_model=QuizOut)
def update_quiz(
    quiz_id: uuid.UUID,
    payload: QuizUpdateRequest,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuizOut:
    quiz = quiz_service.get_owned_quiz(db, admin, quiz_id)
    quiz = quiz_service.update_quiz(db, quiz, payload)
    return quiz_service.to_quiz_out(db, quiz)


@router.delete("/quiz/{quiz_id}", status_code=204)
def delete_quiz(
    quiz_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> None:
    quiz = quiz_service.get_owned_quiz(db, admin, quiz_id)
    quiz_service.delete_quiz(db, quiz)


@router.post("/quiz/{quiz_id}/publish", response_model=QuizOut)
def publish_quiz(
    quiz_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuizOut:
    quiz = quiz_service.get_owned_quiz(db, admin, quiz_id)
    quiz = quiz_service.publish_quiz(db, quiz)
    return quiz_service.to_quiz_out(db, quiz)


@router.post("/quiz/{quiz_id}/unpublish", response_model=QuizOut)
def unpublish_quiz(
    quiz_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuizOut:
    quiz = quiz_service.get_owned_quiz(db, admin, quiz_id)
    quiz = quiz_service.unpublish_quiz(db, quiz)
    return quiz_service.to_quiz_out(db, quiz)

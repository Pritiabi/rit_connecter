import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_admin
from app.models.admin import Admin
from app.schemas.event import EventCreateRequest, EventOut, EventPublicOut, EventUpdateRequest
from app.services import event_service

router = APIRouter(prefix="/events", tags=["events"])


@router.post("", response_model=EventOut, status_code=status.HTTP_201_CREATED)
def create_event(
    payload: EventCreateRequest,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> EventOut:
    event = event_service.create_event(db, admin, payload)
    return event_service.to_event_out(db, event)


@router.get("", response_model=list[EventOut])
def list_events(
    db: Session = Depends(get_db), admin: Admin = Depends(get_current_admin)
) -> list[EventOut]:
    events = event_service.list_events_for_admin(db, admin)
    return [event_service.to_event_out(db, event) for event in events]


@router.get("/by-code/{join_code}", response_model=EventPublicOut)
def get_event_by_code(join_code: str, db: Session = Depends(get_db)) -> EventPublicOut:
    event = event_service.get_event_by_code(db, join_code)
    return event_service.to_event_public_out(db, event)


@router.get("/{event_id}", response_model=EventOut)
def get_event(
    event_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> EventOut:
    event = event_service.get_owned_event(db, admin, event_id)
    return event_service.to_event_out(db, event)


@router.patch("/{event_id}", response_model=EventOut)
def update_event(
    event_id: uuid.UUID,
    payload: EventUpdateRequest,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> EventOut:
    event = event_service.get_owned_event(db, admin, event_id)
    event = event_service.update_event(db, event, payload)
    return event_service.to_event_out(db, event)


@router.delete("/{event_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    event_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> None:
    event = event_service.get_owned_event(db, admin, event_id)
    event_service.delete_event(db, event)


@router.post("/{event_id}/open-registration", response_model=EventOut)
def open_registration(
    event_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> EventOut:
    event = event_service.get_owned_event(db, admin, event_id)
    event = event_service.open_registration(db, event)
    return event_service.to_event_out(db, event)


@router.post("/{event_id}/close-registration", response_model=EventOut)
def close_registration(
    event_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> EventOut:
    event = event_service.get_owned_event(db, admin, event_id)
    event = event_service.close_registration(db, event)
    return event_service.to_event_out(db, event)

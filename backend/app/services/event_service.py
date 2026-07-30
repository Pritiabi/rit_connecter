"""Business logic for event creation, management, and lifecycle transitions."""

import random
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.admin import Admin
from app.models.enums import EventStatus
from app.models.event import Event
from app.models.team import Team
from app.schemas.event import (
    EventCreateRequest,
    EventOut,
    EventPublicOut,
    EventUpdateRequest,
)

_JOIN_CODE_LENGTH = 6
_MAX_CODE_ATTEMPTS = 20


def _generate_unique_join_code(db: Session) -> str:
    for _ in range(_MAX_CODE_ATTEMPTS):
        code = "".join(
            random.choices("0123456789", k=_JOIN_CODE_LENGTH)
        )

        exists = db.scalar(
            select(Event.id).where(Event.join_code == code)
        )

        if not exists:
            return code

    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Could not generate a unique event code. Please try again.",
    )


def build_join_url(join_code: str) -> str:
    frontend_url = settings.FRONTEND_URL.rstrip("/")
    return f"{frontend_url}/join/{join_code}"


def _team_count(db: Session, event_id: uuid.UUID) -> int:
    count = db.scalar(
        select(func.count())
        .select_from(Team)
        .where(Team.event_id == event_id)
    )

    return count or 0


def to_event_out(db: Session, event: Event) -> EventOut:
    return EventOut(
        id=event.id,
        name=event.name,
        description=event.description,
        department=event.department,
        event_date=event.event_date,
        start_time=event.start_time,
        max_teams=event.max_teams,
        max_team_size=event.max_team_size,
        quiz_mode=event.quiz_mode,
        status=event.status,
        join_code=event.join_code,
        join_url=build_join_url(event.join_code),
        team_count=_team_count(db, event.id),
        created_at=event.created_at,
        updated_at=event.updated_at,
    )


def to_event_public_out(
    db: Session,
    event: Event,
) -> EventPublicOut:
    return EventPublicOut(
        id=event.id,
        name=event.name,
        department=event.department,
        status=event.status,
        join_code=event.join_code,
        max_teams=event.max_teams,
        max_team_size=event.max_team_size,
        registered_team_count=_team_count(db, event.id),
    )


def create_event(
    db: Session,
    admin: Admin,
    payload: EventCreateRequest,
) -> Event:
    event = Event(
        admin_id=admin.id,
        name=payload.name.strip(),
        description=payload.description,
        department=payload.department.strip(),
        event_date=payload.event_date,
        start_time=payload.start_time,
        max_teams=payload.max_teams,
        max_team_size=payload.max_team_size,
        quiz_mode=payload.quiz_mode,
        join_code=_generate_unique_join_code(db),
        status=EventStatus.DRAFT,
    )

    db.add(event)
    db.commit()
    db.refresh(event)

    return event


def list_events_for_admin(
    db: Session,
    admin: Admin,
) -> list[Event]:
    events = db.scalars(
        select(Event)
        .where(Event.admin_id == admin.id)
        .order_by(Event.created_at.desc())
    )

    return list(events)


def get_owned_event(
    db: Session,
    admin: Admin,
    event_id: uuid.UUID,
) -> Event:
    event = db.get(Event, event_id)

    if event is None or event.admin_id != admin.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Event not found.",
        )

    return event


def get_event_by_code(
    db: Session,
    join_code: str,
) -> Event:
    cleaned_code = join_code.strip()

    event = db.scalar(
        select(Event).where(
            Event.join_code == cleaned_code
        )
    )

    if event is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No event found for this code.",
        )

    return event


_EDITABLE_STATUSES = {
    EventStatus.DRAFT,
    EventStatus.REGISTRATION_OPEN,
}


def update_event(
    db: Session,
    event: Event,
    payload: EventUpdateRequest,
) -> Event:
    if event.status not in _EDITABLE_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=(
                "This event can no longer be edited "
                "once it has gone live."
            ),
        )

    updates = payload.model_dump(exclude_unset=True)

    for field, value in updates.items():
        if field in ("name", "department") and isinstance(value, str):
            value = value.strip()

        setattr(event, field, value)

    db.commit()
    db.refresh(event)

    return event


def delete_event(
    db: Session,
    event: Event,
) -> None:
    db.delete(event)
    db.commit()


def open_registration(
    db: Session,
    event: Event,
) -> Event:
    if event.status != EventStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Registration can only be opened from Draft status.",
        )

    event.status = EventStatus.REGISTRATION_OPEN

    db.commit()
    db.refresh(event)

    return event


def close_registration(
    db: Session,
    event: Event,
) -> Event:
    if event.status != EventStatus.REGISTRATION_OPEN:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Registration is not currently open.",
        )

    event.status = EventStatus.DRAFT

    db.commit()
    db.refresh(event)

    return event
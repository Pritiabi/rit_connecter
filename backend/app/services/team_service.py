"""Business logic for team registration."""
import uuid

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import create_access_token
from app.models.enums import EventStatus
from app.models.event import Event
from app.models.team import Team
from app.models.team_member import TeamMember
from app.schemas.team import TeamOut, TeamRegisterRequest
from app.websockets.manager import manager

_TEAM_TOKEN_EXPIRE_MINUTES = 60 * 24  # a campus event day, generously


def create_team_token(team_id: uuid.UUID, event_id: uuid.UUID) -> str:
    return create_access_token(
        subject=str(team_id),
        role="team",
        expires_minutes=_TEAM_TOKEN_EXPIRE_MINUTES,
        extra_claims={"event_id": str(event_id)},
    )


def _team_count(db: Session, event_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(Team).where(Team.event_id == event_id)) or 0


def list_teams_for_event(db: Session, event_id: uuid.UUID) -> list[Team]:
    return list(
        db.scalars(
            select(Team).where(Team.event_id == event_id).order_by(Team.created_at)
        )
    )


def register_team(db: Session, event: Event, payload: TeamRegisterRequest) -> Team:
    if event.status != EventStatus.REGISTRATION_OPEN:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Registration is not open for this event.",
        )

    existing = db.scalar(
        select(Team).where(
            Team.event_id == event.id,
            func.lower(Team.team_name) == payload.team_name.lower(),
        )
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A team with this name has already registered for this event.",
        )

    if event.max_teams is not None and _team_count(db, event.id) >= event.max_teams:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"This event has reached its maximum of {event.max_teams} teams.",
        )

    member_names = payload.member_names
    total_members = 1 + len(member_names)  # leader + additional members
    if event.max_team_size is not None and total_members > event.max_team_size:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"A team can have at most {event.max_team_size} member(s).",
        )

    team = Team(
        event_id=event.id,
        team_name=payload.team_name,
        department=payload.department,
        year=payload.year,
        college_name=payload.college_name,
    )
    team.members.append(TeamMember(name=payload.leader_name, is_leader=True))
    for name in member_names:
        team.members.append(TeamMember(name=name, is_leader=False))

    db.add(team)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A team with this name has already registered for this event.",
        )
    db.refresh(team)

    _broadcast_team_joined(db, event, team)
    return team


def _broadcast_team_joined(db: Session, event: Event, team: Team) -> None:
    payload = {
        "team": TeamOut.model_validate(team).model_dump(mode="json"),
        "total_teams": _team_count(db, event.id),
        "connected_teams": manager.connected_count(event.id, role="team"),
    }
    manager.broadcast_threadsafe(event.id, {"type": "team_joined", "payload": payload}, role="admin")

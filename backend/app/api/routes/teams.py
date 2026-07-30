import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import get_current_admin, get_current_team
from app.models.admin import Admin
from app.models.team import Team
from app.schemas.team import (
    TeamOut,
    TeamRegisterRequest,
    TeamRegisterResponse,
    TeamSessionResponse,
)
from app.services import event_service, team_service

router = APIRouter(tags=["teams"])


@router.get("/events/{event_id}/teams", response_model=list[TeamOut])
def list_event_teams(
    event_id: uuid.UUID,
    db: Session = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> list[Team]:
    event_service.get_owned_event(db, admin, event_id)  # 404s if not owned
    return team_service.list_teams_for_event(db, event_id)


@router.post("/events/by-code/{join_code}/teams", response_model=TeamRegisterResponse, status_code=201)
def register_team(
    join_code: str,
    payload: TeamRegisterRequest,
    db: Session = Depends(get_db),
) -> TeamRegisterResponse:
    event = event_service.get_event_by_code(db, join_code)
    team = team_service.register_team(db, event, payload)
    token = team_service.create_team_token(team.id, event.id)
    return TeamRegisterResponse(
        team=team,
        event=event_service.to_event_public_out(db, event),
        team_token=token,
    )


@router.get("/teams/me", response_model=TeamSessionResponse)
def read_current_team(
    db: Session = Depends(get_db),
    team: Team = Depends(get_current_team),
) -> TeamSessionResponse:
    return TeamSessionResponse(
        team=team,
        event=event_service.to_event_public_out(db, team.event),
    )

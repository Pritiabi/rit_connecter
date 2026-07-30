import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.orm import Session as DbSession

from app.core.database import get_db
from app.core.dependencies import get_current_admin
from app.models.admin import Admin
from app.models.question import Question
from app.models.team import Team
from app.schemas.report import EventHistoryOut, QuestionReportOut, SessionAnalyticsOut, TeamReportOut
from app.services import event_service, export_service, report_service

router = APIRouter(prefix="/events", tags=["reports"])


@router.get("/history", response_model=list[EventHistoryOut])
def get_event_history(
    db: DbSession = Depends(get_db), admin: Admin = Depends(get_current_admin)
) -> list[EventHistoryOut]:
    return report_service.list_event_history(db, admin)


@router.get("/{event_id}/analytics", response_model=SessionAnalyticsOut)
def get_event_analytics(
    event_id: uuid.UUID, db: DbSession = Depends(get_db), admin: Admin = Depends(get_current_admin)
) -> SessionAnalyticsOut:
    event = event_service.get_owned_event(db, admin, event_id)
    return report_service.get_analytics(db, event)


@router.get("/{event_id}/teams/{team_id}", response_model=TeamReportOut)
def get_team_report(
    event_id: uuid.UUID,
    team_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> TeamReportOut:
    event = event_service.get_owned_event(db, admin, event_id)
    team = db.get(Team, team_id)
    if team is None or team.event_id != event.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found in this event.")
    return report_service.get_team_report(db, event, team)


@router.get("/{event_id}/questions/{question_id}", response_model=QuestionReportOut)
def get_question_report(
    event_id: uuid.UUID,
    question_id: uuid.UUID,
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> QuestionReportOut:
    event = event_service.get_owned_event(db, admin, event_id)
    question = db.get(Question, question_id)
    if question is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found.")
    return report_service.get_question_report(db, event, question)


@router.get("/{event_id}/export/csv")
def export_csv(
    event_id: uuid.UUID,
    report: str = Query("overall"),
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> Response:
    event = event_service.get_owned_event(db, admin, event_id)
    data = export_service.build_csv(db, event, report)
    filename = f"{report}-{event.join_code}.csv"
    return Response(
        content=data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{event_id}/export/pdf")
def export_pdf(
    event_id: uuid.UUID,
    report: str = Query("overall"),
    db: DbSession = Depends(get_db),
    admin: Admin = Depends(get_current_admin),
) -> Response:
    event = event_service.get_owned_event(db, admin, event_id)
    data = export_service.build_pdf(db, event, report)
    filename = f"{report}-{event.join_code}.pdf"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

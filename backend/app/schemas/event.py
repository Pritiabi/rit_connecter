import uuid
from datetime import date, datetime, time

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import EventStatus, QuizMode


class EventCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    department: str = Field(min_length=1, max_length=120)
    event_date: date
    start_time: time
    max_teams: int | None = Field(default=None, ge=1)
    max_team_size: int | None = Field(default=4, ge=1, le=4)
    quiz_mode: QuizMode = QuizMode.ONE_BY_ONE


class EventUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)
    department: str | None = Field(default=None, min_length=1, max_length=120)
    event_date: date | None = None
    start_time: time | None = None
    max_teams: int | None = Field(default=None, ge=1)
    max_team_size: int | None = Field(default=None, ge=1, le=4)
    quiz_mode: QuizMode | None = None


class EventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    department: str
    event_date: date
    start_time: time
    max_teams: int | None
    max_team_size: int | None
    quiz_mode: QuizMode
    status: EventStatus
    join_code: str
    join_url: str
    team_count: int
    created_at: datetime
    updated_at: datetime


class EventPublicOut(BaseModel):
    """Minimal, pre-registration info shown on the public Join page — no
    admin-only details (description, counts beyond capacity checks) leak here."""

    id: uuid.UUID
    name: str
    department: str
    status: EventStatus
    join_code: str
    max_teams: int | None
    max_team_size: int | None
    registered_team_count: int

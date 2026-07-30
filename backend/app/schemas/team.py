import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.event import EventPublicOut


class TeamRegisterRequest(BaseModel):
    team_name: str = Field(min_length=2, max_length=120)
    leader_name: str = Field(min_length=2, max_length=120)
    member_2: str | None = Field(default=None, max_length=120)
    member_3: str | None = Field(default=None, max_length=120)
    member_4: str | None = Field(default=None, max_length=120)
    department: str = Field(min_length=1, max_length=120)
    year: str = Field(min_length=1, max_length=20)
    college_name: str | None = Field(default=None, max_length=200)

    @field_validator("team_name", "leader_name", "department", "year", mode="after")
    @classmethod
    def strip_required(cls, value: str) -> str:
        return value.strip()

    @field_validator("member_2", "member_3", "member_4", "college_name", mode="after")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @property
    def member_names(self) -> list[str]:
        """Additional members beyond the leader, in order, blanks dropped."""
        return [name for name in (self.member_2, self.member_3, self.member_4) if name]


class TeamMemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_leader: bool


class TeamOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    team_name: str
    department: str
    year: str
    college_name: str | None
    joined_at: datetime = Field(validation_alias="created_at")
    members: list[TeamMemberOut]


class TeamRegisterResponse(BaseModel):
    team: TeamOut
    event: EventPublicOut
    team_token: str


class TeamSessionResponse(BaseModel):
    """Returned by GET /teams/me — lets the Waiting Lobby (and later the quiz
    screen) restore state after a page refresh using the stored team_token."""

    team: TeamOut
    event: EventPublicOut

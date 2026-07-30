import uuid

from sqlalchemy import ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Team(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "teams"
    __table_args__ = (
        UniqueConstraint("event_id", "team_name", name="uq_team_name_per_event"),
    )

    event_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("events.id", ondelete="CASCADE"), index=True, nullable=False
    )
    team_name: Mapped[str] = mapped_column(String(120), nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False)
    year: Mapped[str] = mapped_column(String(20), nullable=False)
    college_name: Mapped[str | None] = mapped_column(String(200), nullable=True)

    # created_at (from TimestampMixin) doubles as the registration timestamp used
    # as the final leaderboard tie-breaker (earlier registration wins).

    event: Mapped["Event"] = relationship(back_populates="teams")
    members: Mapped[list["TeamMember"]] = relationship(
        back_populates="team", cascade="all, delete-orphan", order_by="TeamMember.created_at"
    )
    answers: Mapped[list["Answer"]] = relationship(back_populates="team", cascade="all, delete-orphan")
    score_summaries: Mapped[list["ScoreSummary"]] = relationship(
        back_populates="team", cascade="all, delete-orphan"
    )

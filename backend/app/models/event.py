import uuid
from datetime import date as date_type
from datetime import time as time_type

from sqlalchemy import Date, Enum, ForeignKey, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import EventStatus, QuizMode
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Event(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "events"

    admin_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("admins.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    event_date: Mapped[date_type] = mapped_column(Date, nullable=False)
    start_time: Mapped[time_type] = mapped_column(Time, nullable=False)
    department: Mapped[str] = mapped_column(String(120), nullable=False)

    # "participant limits" — capped independently so the admin can constrain both dimensions.
    max_teams: Mapped[int | None] = mapped_column(Integer, nullable=True)
    max_team_size: Mapped[int | None] = mapped_column(Integer, nullable=True, default=4)

    quiz_mode: Mapped[QuizMode] = mapped_column(
        Enum(QuizMode, name="quiz_mode", native_enum=False), default=QuizMode.ONE_BY_ONE, nullable=False
    )

    join_code: Mapped[str] = mapped_column(String(6), unique=True, index=True, nullable=False)
    # The QR/join URL is derived from FRONTEND_URL + join_code at request time
    # (see event_service.build_join_url) rather than stored, so it never goes
    # stale if the deployed frontend origin changes.

    status: Mapped[EventStatus] = mapped_column(
        Enum(EventStatus, name="event_status", native_enum=False),
        default=EventStatus.DRAFT,
        nullable=False,
        index=True,
    )

    admin: Mapped["Admin"] = relationship(back_populates="events")
    teams: Mapped[list["Team"]] = relationship(back_populates="event", cascade="all, delete-orphan")
    quizzes: Mapped[list["Quiz"]] = relationship(back_populates="event", cascade="all, delete-orphan")

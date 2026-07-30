import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import QuestionStateStatus
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class QuestionState(UUIDPKMixin, TimestampMixin, Base):
    """Per-session, per-question delivery state — hidden/open/closed/revealed.
    One row is created (status=HIDDEN) the first time a question is
    touched within a session; `answer_service` and `question_state_service`
    are the only things that ever mutate it."""

    __tablename__ = "question_states"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_question_state_per_session"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("quiz_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[QuestionStateStatus] = mapped_column(
        Enum(QuestionStateStatus, name="question_state_status", native_enum=False),
        default=QuestionStateStatus.HIDDEN,
        nullable=False,
    )
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # --- Phase 7: server-authoritative timer. `closes_at` is computed once,
    # at open time, as `opened_at + duration_seconds` — every later check
    # (accept/reject an answer, auto-close) compares against this instead of
    # re-deriving it, so a slow request can't shift the deadline. ---
    closes_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)

    session: Mapped["QuizSession"] = relationship(back_populates="question_states")
    question: Mapped["Question"] = relationship(viewonly=True)

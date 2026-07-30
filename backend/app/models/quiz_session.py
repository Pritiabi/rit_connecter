import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import QuizMode, SessionStatus
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class QuizSession(UUIDPKMixin, TimestampMixin, Base):
    """A single live-hosting run of a (published) quiz. Deliberately does
    NOT add a `relationship()` back on `Event`/`Quiz`/`Question` (Phase
    1-5 models stay untouched) — this model points outward at them instead."""

    __tablename__ = "quiz_sessions"

    event_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("events.id", ondelete="CASCADE"), index=True, nullable=False
    )
    quiz_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("quizzes.id", ondelete="CASCADE"), index=True, nullable=False
    )
    status: Mapped[SessionStatus] = mapped_column(
        Enum(SessionStatus, name="session_status", native_enum=False),
        default=SessionStatus.WAITING,
        nullable=False,
        index=True,
    )
    mode: Mapped[QuizMode] = mapped_column(
        Enum(QuizMode, name="quiz_mode", native_enum=False), nullable=False
    )
    current_question_id: Mapped[uuid.UUID | None] = mapped_column(
        GUID(), ForeignKey("questions.id", ondelete="SET NULL"), nullable=True
    )
    # -1 = no question opened yet; otherwise the 0-based position in the
    # quiz's order_index sequence of the question that was most recently opened.
    current_question_index: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)

    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    # --- Phase 7: a point-in-time snapshot of the quiz's scoring/behavior
    # settings, copied in at `create_session` so later edits to the quiz
    # never change the rules of a session already waiting/live/paused. ---
    base_score: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    max_time_bonus: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    negative_marking_enabled: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    negative_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    auto_close_question: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reveal_score_after_question: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reveal_correct_answer_after_question: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # --- Phase 8: leaderboard display state. Distinct from the scoring
    # settings above — these control what STUDENTS currently see, and can be
    # freely toggled without touching any persisted score. ---
    leaderboard_visible: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    winner_announced: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    event: Mapped["Event"] = relationship(viewonly=True)
    quiz: Mapped["Quiz"] = relationship(viewonly=True)
    current_question: Mapped["Question | None"] = relationship(viewonly=True)
    question_states: Mapped[list["QuestionState"]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )

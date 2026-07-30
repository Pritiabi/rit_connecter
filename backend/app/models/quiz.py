import uuid

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import QuizCreationMethod, QuizMode, QuizStatus
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Quiz(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "quizzes"

    event_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("events.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    mode: Mapped[QuizMode] = mapped_column(
        Enum(QuizMode, name="quiz_mode", native_enum=False), default=QuizMode.ONE_BY_ONE, nullable=False
    )
    status: Mapped[QuizStatus] = mapped_column(
        Enum(QuizStatus, name="quiz_status", native_enum=False),
        default=QuizStatus.DRAFT,
        nullable=False,
        index=True,
    )
    creation_method: Mapped[QuizCreationMethod] = mapped_column(
        Enum(QuizCreationMethod, name="quiz_creation_method", native_enum=False),
        default=QuizCreationMethod.MANUAL,
        nullable=False,
    )
    # `negative_marking` is the Phase 1 column name; Phase 7 exposes it to
    # the API as `negative_marking_enabled` (schemas map the name, the
    # column itself is left alone to avoid a needless rename migration).
    negative_marking: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    # --- Phase 7: scoring/timer defaults, snapshotted into QuizSession at
    # session-creation time so editing a quiz never affects a run already
    # in progress. ---
    base_score: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    max_time_bonus: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    negative_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    auto_close_question: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reveal_score_after_question: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    reveal_correct_answer_after_question: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    event: Mapped["Event"] = relationship(back_populates="quizzes")
    questions: Mapped[list["Question"]] = relationship(
        back_populates="quiz", cascade="all, delete-orphan", order_by="Question.order_index"
    )
    # Phase 8: ScoreSummary moved to being session-scoped (a quiz can be run
    # in multiple sessions, each with its own leaderboard) — see
    # QuizSession/ScoreSummary instead. This relationship was never used by
    # any Phase 1-7 code (grep-verified before removal).

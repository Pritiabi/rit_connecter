import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Index, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import OptionLetter
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Answer(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "answers"
    __table_args__ = (
        UniqueConstraint(
            "session_id", "question_id", "team_id", name="uq_one_answer_per_team_per_question_per_session"
        ),
        # Phase 10: report_service.get_team_report / answer_service.get_my_answer
        # / question_state_service.get_my_progress all filter by
        # (session_id, team_id) — the unique constraint above indexes
        # (session_id, question_id, team_id), which doesn't cover a
        # team_id-first lookup, so this composite pulls its own weight at
        # ~150 teams x N questions per session.
        Index("ix_answers_session_team", "session_id", "team_id"),
    )

    # Scoped to the specific live run (a quiz may be re-run in a later
    # session, at which point a team may legitimately answer again).
    session_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("quiz_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    question_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("questions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    team_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("teams.id", ondelete="CASCADE"), index=True, nullable=False
    )

    selected_option: Mapped[OptionLetter] = mapped_column(
        Enum(OptionLetter, name="option_letter", native_enum=False), nullable=False
    )
    is_correct: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    response_time_ms: Mapped[int] = mapped_column(Integer, nullable=False)

    # Score components stored separately (Phase 7) so a leaderboard or audit
    # can always show how a score was derived, never just the total.
    base_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    time_bonus: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    final_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    question: Mapped["Question"] = relationship(back_populates="answers")
    team: Mapped["Team"] = relationship(back_populates="answers")
    session: Mapped["QuizSession"] = relationship(viewonly=True)

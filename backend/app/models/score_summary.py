import uuid

from sqlalchemy import Enum, ForeignKey, Index, Integer, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import RankChange
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class ScoreSummary(UUIDPKMixin, TimestampMixin, Base):
    """One row per (session, team) — the materialized leaderboard entry
    (Phase 8), recomputed by `leaderboard_service.recalculate` after every
    question close/reveal so ranking reads are O(1) instead of re-aggregating
    the full `answers` table on every leaderboard broadcast.

    Scoped to a session (not a quiz) for the same reason `Answer.session_id`
    is: a quiz may be re-run in a later session, and each run needs its own
    independent standings."""

    __tablename__ = "score_summaries"
    __table_args__ = (
        UniqueConstraint("session_id", "team_id", name="uq_score_summary_per_session_team"),
        Index("ix_score_summaries_session_rank", "session_id", "current_rank"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("quiz_sessions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    team_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("teams.id", ondelete="CASCADE"), index=True, nullable=False
    )

    total_score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    correct_answers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wrong_answers: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    unanswered_questions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_response_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    average_response_time_ms: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    current_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    previous_rank: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rank_change: Mapped[RankChange] = mapped_column(
        Enum(RankChange, name="rank_change", native_enum=False), default=RankChange.NEW, nullable=False
    )

    # updated_at (from TimestampMixin) doubles as "last recalculated at".

    session: Mapped["QuizSession"] = relationship(viewonly=True)
    team: Mapped["Team"] = relationship(back_populates="score_summaries")

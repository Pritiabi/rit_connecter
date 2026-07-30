import uuid

from sqlalchemy import Boolean, Enum, ForeignKey, Integer, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.enums import OptionLetter, QuestionDifficulty
from app.models.mixins import TimestampMixin, UUIDPKMixin
from app.models.types import GUID


class Question(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "questions"

    quiz_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("quizzes.id", ondelete="CASCADE"), index=True, nullable=False
    )

    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    # Only option_a/option_b are required — a question may have 2, 3, or 4
    # options; option_c/option_d are filled in only as needed.
    option_a: Mapped[str] = mapped_column(Text, nullable=False)
    option_b: Mapped[str] = mapped_column(Text, nullable=False)
    option_c: Mapped[str | None] = mapped_column(Text, nullable=True)
    option_d: Mapped[str | None] = mapped_column(Text, nullable=True)
    correct_option: Mapped[OptionLetter] = mapped_column(
        Enum(OptionLetter, name="option_letter", native_enum=False), nullable=False
    )
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    difficulty: Mapped[QuestionDifficulty] = mapped_column(
        Enum(QuestionDifficulty, name="question_difficulty", native_enum=False),
        default=QuestionDifficulty.MEDIUM,
        nullable=False,
    )

    time_limit_seconds: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    marks: Mapped[int] = mapped_column(Integer, default=1000, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)

    # AI-generated questions land here for admin review before the quiz is published.
    is_reviewed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    quiz: Mapped["Quiz"] = relationship(back_populates="questions")
    answers: Mapped[list["Answer"]] = relationship(back_populates="question", cascade="all, delete-orphan")

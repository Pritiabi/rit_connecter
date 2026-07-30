import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import QuizMode, QuizStatus


class QuizCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)


class QuizUpdateRequest(BaseModel):
    title: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=4000)

    # Phase 7 scoring/timer defaults for this quiz. All optional so existing
    # partial-update calls (title/description only) are unaffected; a value
    # here only takes effect for sessions created AFTER the change.
    base_score: int | None = Field(default=None, gt=0)
    max_time_bonus: int | None = Field(default=None, ge=0)
    negative_marking_enabled: bool | None = None
    negative_score: int | None = Field(default=None, ge=0)
    auto_close_question: bool | None = None
    reveal_score_after_question: bool | None = None
    reveal_correct_answer_after_question: bool | None = None


class QuizOut(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    title: str
    description: str | None
    status: QuizStatus
    mode: QuizMode
    question_count: int
    base_score: int
    max_time_bonus: int
    negative_marking_enabled: bool
    negative_score: int
    auto_close_question: bool
    reveal_score_after_question: bool
    reveal_correct_answer_after_question: bool
    created_at: datetime
    updated_at: datetime

"""
Schemas for AI-assisted quiz generation (Phase 5).

Nothing here touches the Phase 1-4 `Question`/`Quiz` models or their
schemas — generated questions are pure, unpersisted drafts. They only ever
reach PostgreSQL when the admin explicitly approves them on the review page,
at which point the existing (untouched) `POST /quiz/{id}/questions`
endpoint from Phase 4 is called once per approved question.
"""
import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.models.enums import OptionLetter, QuestionDifficulty

QuestionTypeIn = Literal["mcq", "true_false"]
DifficultyIn = Literal["easy", "medium", "hard", "mixed"]
GenerationMethod = Literal["topic", "document", "mixed"]


class GeneratedQuestion(BaseModel):
    """Deliberately validator-free: this exact class is handed to the
    Gemini SDK as `response_schema` for structured output, so it must stay a
    plain data shape. Post-generation sanity checks happen in
    `quiz_generator._validate_generated_questions`, not here."""

    question: str
    option_a: str
    option_b: str
    option_c: str | None = None
    option_d: str | None = None
    correct_option: OptionLetter
    explanation: str
    difficulty: QuestionDifficulty
    estimated_answer_time_seconds: int
    marks: int


class GeneratedQuizPayload(BaseModel):
    """Top-level shape requested from Gemini — a bare list rarely works well
    as a structured-output target, so it's wrapped in an object."""

    questions: list[GeneratedQuestion]


class GeneratedQuestionOut(GeneratedQuestion):
    """What the API actually returns: adds a stable client-side id so the
    review page can track edits/deletes before anything is persisted."""

    temp_id: str = Field(default_factory=lambda: str(uuid.uuid4()))


class TopicGenerateRequest(BaseModel):
    topic: str = Field(min_length=2, max_length=200)
    question_count: int = Field(default=5, ge=1, le=20)
    difficulty: DifficultyIn = "mixed"
    question_type: QuestionTypeIn = "mcq"


class RegenerateRequest(BaseModel):
    method: GenerationMethod
    topic: str | None = Field(default=None, max_length=200)
    document_text: str | None = Field(default=None, max_length=20000)
    question_count: int = Field(default=1, ge=1, le=20)
    difficulty: DifficultyIn = "mixed"
    question_type: QuestionTypeIn = "mcq"
    avoid_questions: list[str] = Field(default_factory=list, max_length=50)


class GenerationResponse(BaseModel):
    questions: list[GeneratedQuestionOut]
    source_note: str
    document_text: str | None = None
    truncated: bool = False

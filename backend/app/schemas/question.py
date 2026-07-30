import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import OptionLetter

_OPTION_FIELDS = {
    OptionLetter.A: "option_a",
    OptionLetter.B: "option_b",
    OptionLetter.C: "option_c",
    OptionLetter.D: "option_d",
}


class QuestionCreateRequest(BaseModel):
    question_text: str = Field(min_length=1, max_length=2000)
    option_a: str = Field(min_length=1, max_length=500)
    option_b: str = Field(min_length=1, max_length=500)
    option_c: str | None = Field(default=None, max_length=500)
    option_d: str | None = Field(default=None, max_length=500)
    correct_option: OptionLetter
    explanation: str | None = Field(default=None, max_length=2000)
    marks: int = Field(default=1000, gt=0)
    time_limit_seconds: int = Field(default=30, ge=5, le=600)

    @model_validator(mode="after")
    def correct_option_must_reference_a_filled_option(self) -> "QuestionCreateRequest":
        field_name = _OPTION_FIELDS[self.correct_option]
        if not getattr(self, field_name):
            raise ValueError(
                f"correct_option is '{self.correct_option.value}' but {field_name} is empty."
            )
        return self


class QuestionUpdateRequest(BaseModel):
    """All-optional partial update — the service layer merges onto the
    existing row before re-validating that correct_option still points at a
    filled option, since that check depends on fields the caller may not
    have sent."""

    question_text: str | None = Field(default=None, min_length=1, max_length=2000)
    option_a: str | None = Field(default=None, min_length=1, max_length=500)
    option_b: str | None = Field(default=None, min_length=1, max_length=500)
    option_c: str | None = Field(default=None, max_length=500)
    option_d: str | None = Field(default=None, max_length=500)
    correct_option: OptionLetter | None = None
    explanation: str | None = Field(default=None, max_length=2000)
    marks: int | None = Field(default=None, gt=0)
    time_limit_seconds: int | None = Field(default=None, ge=5, le=600)


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    quiz_id: uuid.UUID
    question_text: str
    option_a: str
    option_b: str
    option_c: str | None
    option_d: str | None
    correct_option: OptionLetter
    explanation: str | None
    marks: int
    time_limit_seconds: int
    order_index: int
    created_at: datetime


class QuestionReorderRequest(BaseModel):
    quiz_id: uuid.UUID
    question_ids: list[uuid.UUID] = Field(min_length=1)

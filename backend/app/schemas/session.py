"""
Schemas for live quiz delivery (Phase 6) and real-time answers/scoring
(Phase 7).

Two distinct "shapes" of question data matter here:
  - the ADMIN view (`AdminQuestionOut`) includes `correct_option`/`explanation`
    — the admin authored the quiz and needs to see answers to reveal them.
  - the STUDENT-safe view (`StudentQuestionOut`) never includes them. Every
    WebSocket broadcast and every team-authenticated REST response uses only
    the student-safe shape, except `answer_revealed`'s payload, which is the
    one deliberate exception (built directly in question_state_service, not
    from this schema).

Phase 7 adds server-authoritative timer fields (`opened_at`/`closes_at`/
`duration_seconds`) to both shapes, plus per-team answer/score fields to the
student shape — gated by each session's `reveal_score_after_question` /
`reveal_correct_answer_after_question` policy, never shown before that.
"""
import uuid
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.enums import OptionLetter, QuestionStateStatus, QuizMode, SessionStatus


class SessionCreateRequest(BaseModel):
    quiz_id: uuid.UUID
    mode: QuizMode | None = None  # defaults to the quiz's own `mode` if omitted


class AdminQuestionOut(BaseModel):
    id: uuid.UUID
    question_text: str
    option_a: str
    option_b: str
    option_c: str | None
    option_d: str | None
    correct_option: OptionLetter
    explanation: str | None
    time_limit_seconds: int
    marks: int
    order_index: int
    state_status: QuestionStateStatus
    response_count: int
    opened_at: datetime | None = None
    closes_at: datetime | None = None
    duration_seconds: int | None = None


class SessionOut(BaseModel):
    id: uuid.UUID
    event_id: uuid.UUID
    quiz_id: uuid.UUID
    quiz_title: str
    status: SessionStatus
    mode: QuizMode
    current_question_index: int
    total_questions: int
    current_question: AdminQuestionOut | None
    team_count: int
    started_at: datetime | None
    ended_at: datetime | None
    created_at: datetime

    # Scoring/timer settings, snapshotted from the quiz at creation time (see
    # session_service.create_session) and adjustable via
    # PATCH /sessions/{id}/score-settings while the session is still WAITING.
    base_score: int
    max_time_bonus: int
    negative_marking_enabled: bool
    negative_score: int
    auto_close_question: bool
    reveal_score_after_question: bool
    reveal_correct_answer_after_question: bool

    # Lets the admin UI compute a server/client clock offset once, then run
    # its own countdown off `closes_at` instead of polling every second.
    server_time: datetime


class StudentQuestionOut(BaseModel):
    """`correct_option`/`explanation`/score fields are only ever populated
    once this specific question's reveal policy is satisfied — null
    otherwise. This shape is reused for both modes: the single
    `current_question` in one-by-one mode and each entry of `all_questions`
    in show-all mode, so reveal state round-trips correctly through a
    reconnect in either mode."""

    id: uuid.UUID
    question_text: str
    option_a: str
    option_b: str
    option_c: str | None
    option_d: str | None
    time_limit_seconds: int
    marks: int
    order_index: int
    state_status: QuestionStateStatus
    already_answered: bool

    opened_at: datetime | None = None
    closes_at: datetime | None = None
    duration_seconds: int | None = None

    # The team's own locked-in choice — always safe to show back to them.
    my_selected_option: OptionLetter | None = None

    revealed_correct_option: OptionLetter | None = None
    revealed_explanation: str | None = None
    revealed_is_correct: bool | None = None
    revealed_final_score: int | None = None


class StudentSessionStateOut(BaseModel):
    """Restore-on-reconnect / initial-load shape for the student quiz page —
    everything StudentQuiz.jsx needs to render the correct state from a cold
    start, without relying on having seen any prior WebSocket event."""

    session_id: uuid.UUID | None = None
    event_id: uuid.UUID
    session_status: SessionStatus
    mode: QuizMode
    event_name: str
    quiz_title: str
    team_name: str
    total_questions: int
    current_question: StudentQuestionOut | None
    all_questions: list[StudentQuestionOut] | None = None
    server_time: datetime


class AnswerSubmitRequest(BaseModel):
    selected_option: OptionLetter


class AnswerSubmitResponse(BaseModel):
    """Deliberately omits `correct_option`/`is_correct`/`final_score` —
    telling a team whether they were right (or their score) effectively
    discloses the correct option, which must wait for the session's reveal
    policy to be satisfied. Fetch `GET .../my-answer` afterwards for that."""

    accepted: bool
    submitted_at: datetime
    response_time_ms: int
    answer_locked: bool


class MyAnswerOut(BaseModel):
    """Refresh-restoration shape for a single question's answer — used to
    re-lock the option buttons and (once the reveal policy allows it) show
    the team's own result without waiting for a WebSocket event."""

    question_id: uuid.UUID
    answered: bool
    selected_option: OptionLetter | None = None
    submitted_at: datetime | None = None
    response_time_ms: int | None = None
    answer_locked: bool
    is_correct: bool | None = None
    base_score: int | None = None
    time_bonus: int | None = None
    final_score: int | None = None


class ProgressQuestionOut(BaseModel):
    question_id: uuid.UUID
    order_index: int
    state_status: QuestionStateStatus
    answered: bool


class MyProgressOut(BaseModel):
    total_questions: int
    answered_count: int
    unanswered_count: int
    questions: list[ProgressQuestionOut]


class AnswerSummaryOut(BaseModel):
    """Admin-only aggregate view of one question's answers. Never includes
    per-team identity — just counts, and (once the question is closed or
    revealed) the distribution of picks across the four options."""

    question_id: uuid.UUID
    total_teams: int
    submitted_count: int
    remaining_count: int
    distribution: dict[str, int] | None = None


class ScoreSettingsUpdateRequest(BaseModel):
    """All-optional partial update, applied only while a session is still
    WAITING — changing scoring rules mid-quiz would be unfair to teams who
    already answered under the old rules."""

    base_score: int | None = Field(default=None, gt=0)
    max_time_bonus: int | None = Field(default=None, ge=0)
    negative_marking_enabled: bool | None = None
    negative_score: int | None = Field(default=None, ge=0)
    auto_close_question: bool | None = None
    reveal_score_after_question: bool | None = None
    reveal_correct_answer_after_question: bool | None = None

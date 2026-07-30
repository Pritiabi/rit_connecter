"""Schemas for post-quiz reporting, analytics, and export (Phase 9).

Every number here is derived read-only from what earlier phases already
persisted (Answer, ScoreSummary, QuizSession) — nothing is computed only in
React, and nothing here mutates any score."""
import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.models.enums import OptionLetter


class EventHistoryOut(BaseModel):
    id: uuid.UUID
    name: str
    department: str
    event_date: date
    team_count: int
    quiz_title: str | None
    session_id: uuid.UUID | None
    completed_at: datetime | None


class TeamSpeedOut(BaseModel):
    team_id: uuid.UUID
    team_name: str
    average_response_time_ms: int


class QuestionScoreOut(BaseModel):
    question_id: uuid.UUID
    question_text: str
    average_score: float


class SessionAnalyticsOut(BaseModel):
    session_id: uuid.UUID
    quiz_title: str
    total_teams: int
    total_questions: int
    correct_percentage: float
    wrong_percentage: float
    unanswered_percentage: float
    average_response_time_ms: float
    fastest_team: TeamSpeedOut | None
    slowest_team: TeamSpeedOut | None
    highest_scoring_question: QuestionScoreOut | None
    lowest_scoring_question: QuestionScoreOut | None


class TeamQuestionResultOut(BaseModel):
    question_id: uuid.UUID
    order_index: int
    question_text: str
    selected_option: OptionLetter | None
    correct_option: OptionLetter
    is_correct: bool | None  # None means unanswered
    final_score: int
    response_time_ms: int | None


class TeamReportOut(BaseModel):
    team_id: uuid.UUID
    team_name: str
    final_rank: int | None
    total_score: int
    correct_answers: int
    wrong_answers: int
    unanswered_questions: int
    average_response_time_ms: int
    questions: list[TeamQuestionResultOut]


class QuestionReportOut(BaseModel):
    question_id: uuid.UUID
    question_text: str
    correct_count: int
    wrong_count: int
    unanswered_count: int
    option_distribution: dict[str, int]
    average_response_time_ms: float
    difficulty_estimation: str

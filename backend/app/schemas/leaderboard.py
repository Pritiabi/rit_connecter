"""Schemas for the live leaderboard, ranking, and winner screen (Phase 8).

Every shape here is deliberately identical for admins and teams — a
leaderboard is inherently public ranking data (every team can see every
other team's score), so there is no separate "admin view" the way there is
for questions. What IS gated is *when* students receive it at all
(`QuizSession.leaderboard_visible`, enforced server-side in
leaderboard_service, not just hidden in the UI) and whether any single
team's own raw answers are ever exposed to another team (they never are —
this schema only ever carries aggregates)."""
import uuid
from datetime import datetime

from pydantic import BaseModel

from app.models.enums import RankChange


class LeaderboardEntryOut(BaseModel):
    rank: int | None
    previous_rank: int | None
    rank_change: RankChange
    team_id: uuid.UUID
    team_name: str
    total_score: int
    correct_answers: int
    wrong_answers: int
    unanswered_questions: int
    total_response_time_ms: int
    average_response_time_ms: int


class LeaderboardOut(BaseModel):
    session_id: uuid.UUID
    total_teams: int
    updated_at: datetime | None
    entries: list[LeaderboardEntryOut]


class DistributionOut(BaseModel):
    question_id: uuid.UUID
    option_a: int
    option_b: int
    option_c: int
    option_d: int
    unanswered: int


class LeaderboardRevealRequest(BaseModel):
    visible: bool = True


class WinnerAnnounceOut(BaseModel):
    quiz_title: str
    event_name: str
    announced_at: datetime
    top_three: list[LeaderboardEntryOut]

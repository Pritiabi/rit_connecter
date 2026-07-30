"""
Import every model here so `Base.metadata` is fully populated for Alembic
autogeneration and so relationship string references resolve correctly.
"""
from app.models.admin import Admin
from app.models.answer import Answer
from app.models.event import Event
from app.models.question import Question
from app.models.question_state import QuestionState
from app.models.quiz import Quiz
from app.models.quiz_session import QuizSession
from app.models.score_summary import ScoreSummary
from app.models.team import Team
from app.models.team_member import TeamMember

__all__ = [
    "Admin",
    "Event",
    "Team",
    "TeamMember",
    "Quiz",
    "Question",
    "Answer",
    "ScoreSummary",
    "QuizSession",
    "QuestionState",
]

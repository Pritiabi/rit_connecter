"""Shared enum types used across models."""
import enum


class EventStatus(str, enum.Enum):
    DRAFT = "draft"
    REGISTRATION_OPEN = "registration_open"
    LIVE = "live"
    COMPLETED = "completed"


class QuizMode(str, enum.Enum):
    ONE_BY_ONE = "one_by_one"
    SHOW_ALL = "show_all"


class QuizStatus(str, enum.Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    LIVE = "live"
    COMPLETED = "completed"


class QuizCreationMethod(str, enum.Enum):
    AI_TOPIC = "ai_topic"
    AI_DOCUMENT = "ai_document"
    MANUAL = "manual"


class QuestionDifficulty(str, enum.Enum):
    EASY = "easy"
    MEDIUM = "medium"
    HARD = "hard"


class OptionLetter(str, enum.Enum):
    A = "A"
    B = "B"
    C = "C"
    D = "D"


class SessionStatus(str, enum.Enum):
    """Live-delivery lifecycle for a `QuizSession` — distinct from
    `QuizStatus` (Phase 4's draft/published authoring lifecycle, unchanged).
    A published quiz can be run in multiple sessions over time."""

    WAITING = "waiting"
    LIVE = "live"
    PAUSED = "paused"
    COMPLETED = "completed"


class QuestionStateStatus(str, enum.Enum):
    HIDDEN = "hidden"
    OPEN = "open"
    CLOSED = "closed"
    REVEALED = "revealed"


class RankChange(str, enum.Enum):
    """A team's movement on the leaderboard since the last recalculation."""

    UP = "up"
    DOWN = "down"
    SAME = "same"
    NEW = "new"

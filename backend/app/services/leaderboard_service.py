"""Leaderboard ranking, display state, and winner announcement (Phase 8).

Ranking priority — computed here, server-side, and ONLY here. React never
computes a final rank, only renders what this module already decided:

    1. Highest total_score
    2. Highest correct_answers
    3. Lowest total_response_time_ms
    4. Earliest team registration (Team.created_at) as the final tie-breaker

`recalculate` runs in a fixed, small number of queries regardless of team
count (one aggregate query over `answers`, one over `teams`, one over the
existing `score_summaries`) — never one query per team — so it stays cheap
even at ~150 registered teams.
"""
import uuid
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.models.answer import Answer
from app.models.enums import RankChange, SessionStatus
from app.models.question import Question
from app.models.quiz_session import QuizSession
from app.models.score_summary import ScoreSummary
from app.models.team import Team
from app.schemas.leaderboard import DistributionOut, LeaderboardEntryOut, LeaderboardOut, WinnerAnnounceOut

# Broadcasts are capped to keep the WebSocket payload compact at scale — the
# full table is always available on demand via GET /sessions/{id}/leaderboard.
BROADCAST_LIMIT = 10


def _total_questions(db: DbSession, quiz_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(Question).where(Question.quiz_id == quiz_id)) or 0


def recalculate(db: DbSession, session: QuizSession) -> list[ScoreSummary]:
    """Recomputes and persists every registered team's standing for this
    session. Safe to call repeatedly (e.g. after both close and reveal of
    the same question) — with no new answers in between, it simply
    reassigns the same ranks and reports rank_change=SAME."""
    total_questions = _total_questions(db, session.quiz_id)

    teams = list(db.scalars(select(Team).where(Team.event_id == session.event_id).order_by(Team.created_at)))

    stats_rows = db.execute(
        select(
            Answer.team_id,
            func.coalesce(func.sum(Answer.final_score), 0),
            func.count(Answer.id).filter(Answer.is_correct.is_(True)),
            func.count(Answer.id),
            func.coalesce(func.sum(Answer.response_time_ms), 0),
        )
        .where(Answer.session_id == session.id)
        .group_by(Answer.team_id)
    ).all()
    stats_by_team = {
        row[0]: {"total_score": row[1], "correct": row[2], "answered": row[3], "total_time": row[4]}
        for row in stats_rows
    }

    existing = {s.team_id: s for s in db.scalars(select(ScoreSummary).where(ScoreSummary.session_id == session.id))}

    ranked = []
    for team in teams:
        stats = stats_by_team.get(team.id, {"total_score": 0, "correct": 0, "answered": 0, "total_time": 0})
        answered = stats["answered"]
        correct = stats["correct"]
        avg_time = round(stats["total_time"] / answered) if answered > 0 else 0
        ranked.append(
            {
                "team": team,
                "total_score": stats["total_score"],
                "correct_answers": correct,
                "wrong_answers": answered - correct,
                "unanswered_questions": max(total_questions - answered, 0),
                "total_response_time_ms": stats["total_time"],
                "average_response_time_ms": avg_time,
            }
        )

    # `teams` is already ordered by Team.created_at (earliest first), and
    # Python's sort is stable, so ties on the three numeric keys below fall
    # through to registration order for free — the exact tie-break chain
    # the spec asks for.
    ranked.sort(key=lambda r: (-r["total_score"], -r["correct_answers"], r["total_response_time_ms"]))

    summaries = []
    for index, row in enumerate(ranked):
        team = row["team"]
        new_rank = index + 1
        summary = existing.get(team.id)
        previous_rank = summary.current_rank if summary is not None else None

        if previous_rank is None:
            rank_change = RankChange.NEW
        elif new_rank < previous_rank:
            rank_change = RankChange.UP
        elif new_rank > previous_rank:
            rank_change = RankChange.DOWN
        else:
            rank_change = RankChange.SAME

        if summary is None:
            summary = ScoreSummary(session_id=session.id, team_id=team.id)
            db.add(summary)

        summary.total_score = row["total_score"]
        summary.correct_answers = row["correct_answers"]
        summary.wrong_answers = row["wrong_answers"]
        summary.unanswered_questions = row["unanswered_questions"]
        summary.total_response_time_ms = row["total_response_time_ms"]
        summary.average_response_time_ms = row["average_response_time_ms"]
        summary.previous_rank = previous_rank
        summary.current_rank = new_rank
        summary.rank_change = rank_change
        summaries.append(summary)

    db.commit()
    for summary in summaries:
        db.refresh(summary)
    return summaries


def _entry(summary: ScoreSummary, team_name: str) -> LeaderboardEntryOut:
    return LeaderboardEntryOut(
        rank=summary.current_rank,
        previous_rank=summary.previous_rank,
        rank_change=summary.rank_change,
        team_id=summary.team_id,
        team_name=team_name,
        total_score=summary.total_score,
        correct_answers=summary.correct_answers,
        wrong_answers=summary.wrong_answers,
        unanswered_questions=summary.unanswered_questions,
        total_response_time_ms=summary.total_response_time_ms,
        average_response_time_ms=summary.average_response_time_ms,
    )


def to_leaderboard_out(db: DbSession, session: QuizSession, limit: int | None = None) -> LeaderboardOut:
    """Read-only — reports whatever was last persisted by `recalculate`.
    Before the first question closes, no ScoreSummary rows exist yet, so
    this legitimately (and safely) returns an empty `entries` list rather
    than erroring."""
    summaries = list(
        db.scalars(
            select(ScoreSummary).where(ScoreSummary.session_id == session.id).order_by(ScoreSummary.current_rank)
        )
    )
    if limit is not None:
        summaries = summaries[:limit]

    team_ids = [s.team_id for s in summaries]
    teams_by_id = {t.id: t for t in db.scalars(select(Team).where(Team.id.in_(team_ids)))} if team_ids else {}

    entries = [_entry(s, teams_by_id[s.team_id].team_name if s.team_id in teams_by_id else "") for s in summaries]
    total_teams = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == session.event_id)) or 0
    updated_at = max((s.updated_at for s in summaries), default=None)
    return LeaderboardOut(session_id=session.id, total_teams=total_teams, updated_at=updated_at, entries=entries)


def get_my_rank(db: DbSession, session: QuizSession, team: Team) -> LeaderboardEntryOut | None:
    summary = db.scalar(
        select(ScoreSummary).where(ScoreSummary.session_id == session.id, ScoreSummary.team_id == team.id)
    )
    if summary is None:
        return None
    return _entry(summary, team.team_name)


def get_distribution(db: DbSession, session: QuizSession, question: Question) -> DistributionOut:
    """Admin-only aggregate — per-option counts and how many teams haven't
    answered at all. Never includes which team picked what."""
    team_count = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == session.event_id)) or 0
    counts = {"A": 0, "B": 0, "C": 0, "D": 0}
    answered = 0
    for selected_option in db.scalars(
        select(Answer.selected_option).where(Answer.session_id == session.id, Answer.question_id == question.id)
    ):
        counts[selected_option.value] += 1
        answered += 1
    return DistributionOut(
        question_id=question.id,
        option_a=counts["A"],
        option_b=counts["B"],
        option_c=counts["C"],
        option_d=counts["D"],
        unanswered=max(team_count - answered, 0),
    )


def _broadcast(event_id, message: dict, role: str | None = None) -> None:
    from app.websockets.manager import manager

    manager.broadcast_threadsafe(event_id, message, role=role)


def _broadcast_ranked(session: QuizSession, leaderboard: LeaderboardOut, event_types: list[str], question_id=None) -> None:
    payload = {
        "entries": [e.model_dump(mode="json") for e in leaderboard.entries[:BROADCAST_LIMIT]],
        "total_teams": leaderboard.total_teams,
    }
    if question_id is not None:
        payload["question_id"] = str(question_id)
    for event_type in event_types:
        message = {"type": event_type, "payload": payload}
        # Admins can always see live standings; students only receive
        # updates while the admin has the leaderboard toggled visible —
        # this is enforced here (server-side), not left to the client.
        _broadcast(session.event_id, message, role="admin")
        if session.leaderboard_visible:
            _broadcast(session.event_id, message, role="team")


def recalculate_and_broadcast(db: DbSession, session: QuizSession, question_id: uuid.UUID | None = None) -> LeaderboardOut:
    recalculate(db, session)
    leaderboard = to_leaderboard_out(db, session)
    event_types = ["leaderboard_updated"]
    if question_id is not None:
        event_types.append("question_results_ready")
    _broadcast_ranked(session, leaderboard, event_types, question_id=question_id)
    return leaderboard


def broadcast_final(db: DbSession, session: QuizSession) -> LeaderboardOut:
    """The quiz has ended — there's no more "active question" to hide
    standings during, so the full final table goes to everyone regardless
    of the `leaderboard_visible` toggle."""
    recalculate(db, session)
    leaderboard = to_leaderboard_out(db, session)
    payload = {
        "entries": [e.model_dump(mode="json") for e in leaderboard.entries],
        "total_teams": leaderboard.total_teams,
    }
    _broadcast(session.event_id, {"type": "final_leaderboard", "payload": payload})
    return leaderboard


def set_leaderboard_visible(db: DbSession, session: QuizSession, visible: bool) -> QuizSession:
    session.leaderboard_visible = visible
    db.commit()
    db.refresh(session)
    if visible:
        leaderboard = to_leaderboard_out(db, session, limit=BROADCAST_LIMIT)
        _broadcast_ranked(session, leaderboard, ["leaderboard_updated"])
    return session


def announce_winner(db: DbSession, session: QuizSession) -> WinnerAnnounceOut:
    if session.status != SessionStatus.COMPLETED:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The quiz must be completed before announcing a winner.",
        )
    leaderboard = to_leaderboard_out(db, session)
    top_three = leaderboard.entries[:3]

    session.winner_announced = True
    db.commit()

    result = WinnerAnnounceOut(
        quiz_title=session.quiz.title,
        event_name=session.event.name,
        announced_at=datetime.now(timezone.utc),
        top_three=top_three,
    )
    _broadcast(session.event_id, {"type": "winner_announced", "payload": result.model_dump(mode="json")})
    return result

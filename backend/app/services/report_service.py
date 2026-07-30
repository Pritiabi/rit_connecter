"""Post-quiz reporting and analytics (Phase 9).

Every number here is derived read-only from what earlier phases already
persisted (`Answer`, `ScoreSummary`, `QuizSession`) via a small, fixed
number of aggregate queries — never one query per team or per question,
and never computed only in React.
"""
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session as DbSession

from app.models.admin import Admin
from app.models.answer import Answer
from app.models.enums import EventStatus, OptionLetter
from app.models.event import Event
from app.models.question import Question
from app.models.quiz_session import QuizSession
from app.models.score_summary import ScoreSummary
from app.models.team import Team
from app.schemas.report import (
    EventHistoryOut,
    QuestionReportOut,
    QuestionScoreOut,
    SessionAnalyticsOut,
    TeamQuestionResultOut,
    TeamReportOut,
    TeamSpeedOut,
)
from app.services import session_service


def list_event_history(db: DbSession, admin: Admin) -> list[EventHistoryOut]:
    events = list(
        db.scalars(
            select(Event)
            .where(Event.admin_id == admin.id, Event.status == EventStatus.COMPLETED)
            .order_by(Event.event_date.desc())
        )
    )
    out = []
    for event in events:
        session = session_service.get_latest_session_for_event(db, event.id)
        team_count = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == event.id)) or 0
        out.append(
            EventHistoryOut(
                id=event.id,
                name=event.name,
                department=event.department,
                event_date=event.event_date,
                team_count=team_count,
                quiz_title=session.quiz.title if session else None,
                session_id=session.id if session else None,
                completed_at=session.ended_at if session else None,
            )
        )
    return out


def get_session_for_event_or_404(db: DbSession, event: Event) -> QuizSession:
    session = session_service.get_latest_session_for_event(db, event.id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No quiz session found for this event.")
    return session


def _ordered_questions(db: DbSession, quiz_id) -> list[Question]:
    return list(db.scalars(select(Question).where(Question.quiz_id == quiz_id).order_by(Question.order_index)))


def _estimate_difficulty(correct: int, wrong: int) -> str:
    """A simple, response-driven estimate — distinct from the question's own
    author-assigned `difficulty` field (Phase 4): this reflects how the
    quiz actually played, not what the admin guessed beforehand."""
    attempted = correct + wrong
    if attempted == 0:
        return "unknown"
    correct_rate = correct / attempted
    if correct_rate >= 0.7:
        return "easy"
    if correct_rate >= 0.4:
        return "medium"
    return "hard"


def get_analytics(db: DbSession, event: Event) -> SessionAnalyticsOut:
    session = get_session_for_event_or_404(db, event)
    questions = _ordered_questions(db, session.quiz_id)
    total_questions = len(questions)
    total_teams = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == event.id)) or 0

    summaries = list(db.scalars(select(ScoreSummary).where(ScoreSummary.session_id == session.id)))
    total_correct = sum(s.correct_answers for s in summaries)
    total_wrong = sum(s.wrong_answers for s in summaries)
    total_unanswered = sum(s.unanswered_questions for s in summaries)
    total_slots = total_teams * total_questions

    def pct(n: int) -> float:
        return round((n / total_slots) * 100, 2) if total_slots > 0 else 0.0

    avg_response = db.scalar(select(func.avg(Answer.response_time_ms)).where(Answer.session_id == session.id))

    fastest = slowest = None
    answered_summaries = [s for s in summaries if (s.correct_answers + s.wrong_answers) > 0]
    if answered_summaries:
        team_names = {
            t.id: t.team_name
            for t in db.scalars(select(Team).where(Team.id.in_([s.team_id for s in answered_summaries])))
        }
        fastest_s = min(answered_summaries, key=lambda s: s.average_response_time_ms)
        slowest_s = max(answered_summaries, key=lambda s: s.average_response_time_ms)
        fastest = TeamSpeedOut(
            team_id=fastest_s.team_id,
            team_name=team_names.get(fastest_s.team_id, ""),
            average_response_time_ms=fastest_s.average_response_time_ms,
        )
        slowest = TeamSpeedOut(
            team_id=slowest_s.team_id,
            team_name=team_names.get(slowest_s.team_id, ""),
            average_response_time_ms=slowest_s.average_response_time_ms,
        )

    highest_q = lowest_q = None
    question_avg_rows = db.execute(
        select(Answer.question_id, func.avg(Answer.final_score))
        .where(Answer.session_id == session.id)
        .group_by(Answer.question_id)
    ).all()
    if question_avg_rows:
        questions_by_id = {q.id: q for q in questions}
        scored = [(qid, float(avg)) for qid, avg in question_avg_rows if qid in questions_by_id]
        if scored:
            highest_qid, highest_avg = max(scored, key=lambda x: x[1])
            lowest_qid, lowest_avg = min(scored, key=lambda x: x[1])
            highest_q = QuestionScoreOut(
                question_id=highest_qid,
                question_text=questions_by_id[highest_qid].question_text,
                average_score=round(highest_avg, 2),
            )
            lowest_q = QuestionScoreOut(
                question_id=lowest_qid,
                question_text=questions_by_id[lowest_qid].question_text,
                average_score=round(lowest_avg, 2),
            )

    return SessionAnalyticsOut(
        session_id=session.id,
        quiz_title=session.quiz.title,
        total_teams=total_teams,
        total_questions=total_questions,
        correct_percentage=pct(total_correct),
        wrong_percentage=pct(total_wrong),
        unanswered_percentage=pct(total_unanswered),
        average_response_time_ms=round(float(avg_response), 2) if avg_response is not None else 0.0,
        fastest_team=fastest,
        slowest_team=slowest,
        highest_scoring_question=highest_q,
        lowest_scoring_question=lowest_q,
    )


def get_team_report(db: DbSession, event: Event, team: Team) -> TeamReportOut:
    session = get_session_for_event_or_404(db, event)
    if team.event_id != event.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Team not found in this event.")

    questions = _ordered_questions(db, session.quiz_id)
    answers_by_question = {
        a.question_id: a
        for a in db.scalars(select(Answer).where(Answer.session_id == session.id, Answer.team_id == team.id))
    }
    summary = db.scalar(
        select(ScoreSummary).where(ScoreSummary.session_id == session.id, ScoreSummary.team_id == team.id)
    )

    question_results = []
    for q in questions:
        answer = answers_by_question.get(q.id)
        question_results.append(
            TeamQuestionResultOut(
                question_id=q.id,
                order_index=q.order_index,
                question_text=q.question_text,
                selected_option=answer.selected_option if answer else None,
                correct_option=q.correct_option,
                is_correct=answer.is_correct if answer else None,
                final_score=answer.final_score if answer else 0,
                response_time_ms=answer.response_time_ms if answer else None,
            )
        )

    return TeamReportOut(
        team_id=team.id,
        team_name=team.team_name,
        final_rank=summary.current_rank if summary else None,
        total_score=summary.total_score if summary else 0,
        correct_answers=summary.correct_answers if summary else 0,
        wrong_answers=summary.wrong_answers if summary else 0,
        unanswered_questions=summary.unanswered_questions if summary else len(questions),
        average_response_time_ms=summary.average_response_time_ms if summary else 0,
        questions=question_results,
    )


def get_question_report(db: DbSession, event: Event, question: Question) -> QuestionReportOut:
    session = get_session_for_event_or_404(db, event)
    if question.quiz_id != session.quiz_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Question not found in this event's quiz.")

    team_count = db.scalar(select(func.count()).select_from(Team).where(Team.event_id == event.id)) or 0
    answers = list(
        db.scalars(select(Answer).where(Answer.session_id == session.id, Answer.question_id == question.id))
    )

    distribution = {letter.value: 0 for letter in OptionLetter}
    correct = wrong = 0
    total_time = 0
    for answer in answers:
        distribution[answer.selected_option.value] += 1
        total_time += answer.response_time_ms
        if answer.is_correct:
            correct += 1
        else:
            wrong += 1
    answered = correct + wrong
    unanswered = max(team_count - answered, 0)
    avg_time = round(total_time / answered, 2) if answered > 0 else 0.0

    return QuestionReportOut(
        question_id=question.id,
        question_text=question.question_text,
        correct_count=correct,
        wrong_count=wrong,
        unanswered_count=unanswered,
        option_distribution=distribution,
        average_response_time_ms=avg_time,
        difficulty_estimation=_estimate_difficulty(correct, wrong),
    )

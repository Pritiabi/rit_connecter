"""CSV/PDF export (Phase 9).

Four report kinds — leaderboard, team_results, question_analytics, overall
— built on demand from the same read-only data `report_service` and
`leaderboard_service` already expose. Nothing is ever written to disk;
files are assembled in memory and streamed straight back in the response.

PDF generation reuses PyMuPDF (`fitz`), already a project dependency for
Phase 5's document parsing, rather than adding a new library — a `_PdfBuilder`
helper lays out simple text rows and paginates when a page fills up.
"""
import csv
import io
from datetime import datetime, timezone

import fitz
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session as DbSession

from app.models.event import Event
from app.models.question import Question
from app.models.team import Team
from app.services import leaderboard_service, report_service

REPORT_KINDS = {"leaderboard", "team_results", "question_analytics", "overall"}


def _validate_kind(report: str) -> None:
    if report not in REPORT_KINDS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Unknown report type '{report}'. Choose one of: {', '.join(sorted(REPORT_KINDS))}.",
        )


def _all_team_reports(db: DbSession, event: Event, session):
    teams = list(db.scalars(select(Team).where(Team.event_id == event.id).order_by(Team.created_at)))
    reports = [report_service.get_team_report(db, event, t) for t in teams]
    return sorted(reports, key=lambda r: (r.final_rank is None, r.final_rank or 0))


def _all_question_reports(db: DbSession, event: Event, session):
    questions = list(
        db.scalars(select(Question).where(Question.quiz_id == session.quiz_id).order_by(Question.order_index))
    )
    return [report_service.get_question_report(db, event, q) for q in questions]


def _truncate(text: str, limit: int = 40) -> str:
    return text if len(text) <= limit else text[: limit - 3] + "..."


# --------------------------------------------------------------------------
# CSV
# --------------------------------------------------------------------------


def build_csv(db: DbSession, event: Event, report: str) -> bytes:
    _validate_kind(report)
    session = report_service.get_session_for_event_or_404(db, event)
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    if report == "leaderboard":
        writer.writerow(["Rank", "Team", "Score", "Correct", "Wrong", "Avg Response Time (ms)"])
        for e in leaderboard_service.to_leaderboard_out(db, session).entries:
            writer.writerow(
                [e.rank, e.team_name, e.total_score, e.correct_answers, e.wrong_answers, e.average_response_time_ms]
            )

    elif report == "team_results":
        writer.writerow(["Rank", "Team", "Score", "Correct", "Wrong", "Unanswered", "Avg Response Time (ms)"])
        for t in _all_team_reports(db, event, session):
            writer.writerow(
                [
                    t.final_rank,
                    t.team_name,
                    t.total_score,
                    t.correct_answers,
                    t.wrong_answers,
                    t.unanswered_questions,
                    t.average_response_time_ms,
                ]
            )

    elif report == "question_analytics":
        writer.writerow(
            [
                "Question",
                "Correct",
                "Wrong",
                "Unanswered",
                "Option A",
                "Option B",
                "Option C",
                "Option D",
                "Avg Response Time (ms)",
                "Difficulty",
            ]
        )
        for q in _all_question_reports(db, event, session):
            d = q.option_distribution
            writer.writerow(
                [
                    q.question_text,
                    q.correct_count,
                    q.wrong_count,
                    q.unanswered_count,
                    d.get("A", 0),
                    d.get("B", 0),
                    d.get("C", 0),
                    d.get("D", 0),
                    q.average_response_time_ms,
                    q.difficulty_estimation,
                ]
            )

    else:  # overall
        analytics = report_service.get_analytics(db, event)
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Event", event.name])
        writer.writerow(["Quiz", analytics.quiz_title])
        writer.writerow(["Total teams", analytics.total_teams])
        writer.writerow(["Total questions", analytics.total_questions])
        writer.writerow(["Correct %", analytics.correct_percentage])
        writer.writerow(["Wrong %", analytics.wrong_percentage])
        writer.writerow(["Unanswered %", analytics.unanswered_percentage])
        writer.writerow(["Average response time (ms)", analytics.average_response_time_ms])
        writer.writerow(["Fastest team", analytics.fastest_team.team_name if analytics.fastest_team else ""])
        writer.writerow(["Slowest team", analytics.slowest_team.team_name if analytics.slowest_team else ""])
        writer.writerow(
            [
                "Highest scoring question",
                analytics.highest_scoring_question.question_text if analytics.highest_scoring_question else "",
            ]
        )
        writer.writerow(
            [
                "Lowest scoring question",
                analytics.lowest_scoring_question.question_text if analytics.lowest_scoring_question else "",
            ]
        )

    return buffer.getvalue().encode("utf-8")


# --------------------------------------------------------------------------
# PDF
# --------------------------------------------------------------------------


class _PdfBuilder:
    PAGE_WIDTH = 595
    PAGE_HEIGHT = 842
    MARGIN = 50

    def __init__(self):
        self.doc = fitz.open()
        self.page = None
        self.y = 0
        self._new_page()

    def _new_page(self):
        self.page = self.doc.new_page(width=self.PAGE_WIDTH, height=self.PAGE_HEIGHT)
        self.y = self.MARGIN

    def _ensure_space(self, needed: float) -> None:
        if self.y + needed > self.PAGE_HEIGHT - self.MARGIN:
            self._new_page()

    def heading(self, text: str, size: int = 16) -> None:
        self._ensure_space(size + 12)
        self.page.insert_text((self.MARGIN, self.y), text, fontsize=size, fontname="helv")
        self.y += size + 12

    def subheading(self, text: str, size: int = 12) -> None:
        self._ensure_space(size + 10)
        self.page.insert_text((self.MARGIN, self.y), text, fontsize=size, fontname="helv")
        self.y += size + 10

    def line(self, text: str, size: int = 10) -> None:
        self._ensure_space(size + 6)
        self.page.insert_text((self.MARGIN, self.y), str(text), fontsize=size, fontname="helv")
        self.y += size + 6

    def row(self, cells: list, widths: list[int], size: int = 9) -> None:
        self._ensure_space(size + 6)
        x = self.MARGIN
        for cell, width in zip(cells, widths):
            self.page.insert_text((x, self.y), str(cell), fontsize=size, fontname="helv")
            x += width
        self.y += size + 6

    def spacer(self, height: int = 10) -> None:
        self.y += height

    def to_bytes(self) -> bytes:
        data = self.doc.tobytes()
        self.doc.close()
        return data


LEADERBOARD_WIDTHS = [45, 150, 70, 60, 60, 100]
TEAM_RESULT_WIDTHS = [45, 140, 60, 55, 55, 70, 100]
QUESTION_WIDTHS = [220, 55, 55, 65, 110, 60]


def build_pdf(db: DbSession, event: Event, report: str) -> bytes:
    _validate_kind(report)
    session = report_service.get_session_for_event_or_404(db, event)
    pdf = _PdfBuilder()
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    if report == "leaderboard":
        pdf.heading(f"Leaderboard - {event.name}")
        pdf.line(f"Generated {generated_at}")
        pdf.spacer()
        pdf.row(["Rank", "Team", "Score", "Correct", "Wrong", "Avg Time (ms)"], LEADERBOARD_WIDTHS, size=10)
        for e in leaderboard_service.to_leaderboard_out(db, session).entries:
            pdf.row(
                [e.rank, e.team_name, e.total_score, e.correct_answers, e.wrong_answers, e.average_response_time_ms],
                LEADERBOARD_WIDTHS,
            )

    elif report == "team_results":
        pdf.heading(f"Team Results - {event.name}")
        pdf.line(f"Generated {generated_at}")
        pdf.spacer()
        pdf.row(["Rank", "Team", "Score", "Correct", "Wrong", "Unans.", "Avg Time (ms)"], TEAM_RESULT_WIDTHS, size=10)
        for t in _all_team_reports(db, event, session):
            pdf.row(
                [
                    t.final_rank,
                    t.team_name,
                    t.total_score,
                    t.correct_answers,
                    t.wrong_answers,
                    t.unanswered_questions,
                    t.average_response_time_ms,
                ],
                TEAM_RESULT_WIDTHS,
            )

    elif report == "question_analytics":
        pdf.heading(f"Question Analytics - {event.name}")
        pdf.line(f"Generated {generated_at}")
        pdf.spacer()
        pdf.row(["Question", "Correct", "Wrong", "Unans.", "Avg Time (ms)", "Difficulty"], QUESTION_WIDTHS, size=10)
        for q in _all_question_reports(db, event, session):
            pdf.row(
                [
                    _truncate(q.question_text),
                    q.correct_count,
                    q.wrong_count,
                    q.unanswered_count,
                    q.average_response_time_ms,
                    q.difficulty_estimation,
                ],
                QUESTION_WIDTHS,
            )

    else:  # overall
        analytics = report_service.get_analytics(db, event)
        pdf.heading(f"Event Report - {event.name}")
        pdf.line(f"Quiz: {analytics.quiz_title}")
        pdf.line(f"Generated {generated_at}")
        pdf.spacer()

        pdf.subheading("Summary")
        pdf.line(f"Total teams: {analytics.total_teams}")
        pdf.line(f"Total questions: {analytics.total_questions}")
        pdf.line(
            f"Correct: {analytics.correct_percentage}%   "
            f"Wrong: {analytics.wrong_percentage}%   "
            f"Unanswered: {analytics.unanswered_percentage}%"
        )
        pdf.line(f"Average response time: {analytics.average_response_time_ms} ms")
        if analytics.fastest_team:
            pdf.line(f"Fastest team: {analytics.fastest_team.team_name} ({analytics.fastest_team.average_response_time_ms} ms avg)")
        if analytics.slowest_team:
            pdf.line(f"Slowest team: {analytics.slowest_team.team_name} ({analytics.slowest_team.average_response_time_ms} ms avg)")
        if analytics.highest_scoring_question:
            pdf.line(f"Highest scoring question: {_truncate(analytics.highest_scoring_question.question_text, 60)}")
        if analytics.lowest_scoring_question:
            pdf.line(f"Lowest scoring question: {_truncate(analytics.lowest_scoring_question.question_text, 60)}")
        pdf.spacer()

        pdf.subheading("Leaderboard")
        pdf.row(["Rank", "Team", "Score", "Correct", "Wrong", "Avg Time (ms)"], LEADERBOARD_WIDTHS, size=10)
        for e in leaderboard_service.to_leaderboard_out(db, session).entries:
            pdf.row(
                [e.rank, e.team_name, e.total_score, e.correct_answers, e.wrong_answers, e.average_response_time_ms],
                LEADERBOARD_WIDTHS,
            )
        pdf.spacer()

        pdf.subheading("Questions")
        pdf.row(["Question", "Correct", "Wrong", "Unans.", "Avg Time (ms)", "Difficulty"], QUESTION_WIDTHS, size=10)
        for q in _all_question_reports(db, event, session):
            pdf.row(
                [
                    _truncate(q.question_text),
                    q.correct_count,
                    q.wrong_count,
                    q.unanswered_count,
                    q.average_response_time_ms,
                    q.difficulty_estimation,
                ],
                QUESTION_WIDTHS,
            )

    return pdf.to_bytes()

"""Background auto-close loop (Phase 7).

The backend is the source of truth for time, so an OPEN question must close
itself the instant its timer expires — even if no client ever makes another
request. `question_state_service.auto_close_if_expired` already handles this
lazily on every read/write path (so a refresh always shows the correct
state), but that alone would leave a question open in the database, with no
`question_closed`-family broadcast, until *something* happens to touch it.
This loop ticks once a second and closes any such question on its own,
using the exact same rule.

Not started under pytest (see app/main.py) — tests exercise the lazy
per-request path directly instead, which is deterministic and doesn't
depend on wall-clock sleeps.
"""
import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import select

from app.core.database import SessionLocal
from app.models.enums import QuestionStateStatus, SessionStatus
from app.models.question_state import QuestionState
from app.models.quiz_session import QuizSession
from app.websockets.manager import manager

logger = logging.getLogger(__name__)

TICK_SECONDS = 1.0


def _scan_and_close_expired() -> None:
    db = SessionLocal()
    try:
        now = datetime.now(timezone.utc)
        expired = list(
            db.scalars(
                select(QuestionState)
                .join(QuizSession, QuestionState.session_id == QuizSession.id)
                .where(
                    QuestionState.status == QuestionStateStatus.OPEN,
                    QuestionState.closes_at.is_not(None),
                    QuestionState.closes_at <= now,
                    QuizSession.status == SessionStatus.LIVE,
                    QuizSession.auto_close_question.is_(True),
                )
            )
        )
        for state in expired:
            state.status = QuestionStateStatus.CLOSED
            state.closed_at = state.closes_at
            session = db.get(QuizSession, state.session_id)
            db.commit()
            manager.broadcast_threadsafe(
                session.event_id,
                {"type": "question_auto_closed", "payload": {"question_id": str(state.question_id)}},
            )
    finally:
        db.close()


async def auto_close_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(_scan_and_close_expired)
        except Exception:
            # A transient DB hiccup should never kill the background loop,
            # but it must not vanish silently either.
            logger.exception("auto_close_loop tick failed")
        await asyncio.sleep(TICK_SECONDS)

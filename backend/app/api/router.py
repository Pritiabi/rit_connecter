"""
Aggregates all versioned API routers into one include-able router.

Route modules land in app/api/routes/ one feature at a time in later phases
(auth, events, teams, quizzes, questions, ai, documents, responses,
leaderboard, ws). Each new module is wired in here with an
`api_router.include_router(...)` call — main.py never changes.
"""
from fastapi import APIRouter

from app.api.routes import ai, auth, events, questions, quizzes, reports, sessions, teams

api_router = APIRouter(prefix="/api/v1")


@api_router.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


api_router.include_router(auth.router)
# reports.router is mounted BEFORE events.router: both share the "/events"
# prefix, and reports.router's literal `/events/history` must be matched
# before events.router's `/events/{event_id}` treats "history" as a UUID
# path param (Starlette matches routes in registration order).
api_router.include_router(reports.router)
api_router.include_router(events.router)
api_router.include_router(teams.router)
api_router.include_router(quizzes.router)
api_router.include_router(questions.router)
api_router.include_router(ai.router)
api_router.include_router(sessions.router)

# Future phases will add, e.g.:
# from app.api.routes import documents
# api_router.include_router(documents.router)
#
# Note: app.api.routes.ws is mounted directly on the app (not under /api/v1)
# in app/main.py, since it's a WebSocket path the frontend dials as
# `${WS_URL}/ws/events/{id}`, not a versioned REST resource.

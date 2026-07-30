# RIT Connectors

Real-time, team-based quiz platform for college events. Admins run live quizzes with AI-assisted or manual question creation; student teams join via QR code or a 6-digit code and compete on a real-time leaderboard with server-authoritative scoring, then get full post-event analytics and exportable reports.

**Stack:** React + Vite + Tailwind + React Router + Axios (frontend) · FastAPI + SQLAlchemy + Alembic + Pydantic + JWT + WebSockets (backend) · PostgreSQL · Google Gemini API · PyMuPDF (PDF export).

**Status:** All 10 planned phases complete. See [Final Project Evaluation](#final-project-evaluation) at the bottom for a candid assessment, and [DEPLOYMENT.md](./DEPLOYMENT.md) for deploying to Vercel + Render + Neon.

---

## Table of Contents

- [Architecture Overview](#architecture-overview)
- [Folder Structure](#folder-structure)
- [Local Development](#local-development)
- [Environment Variables](#environment-variables)
- [API Reference](#api-reference)
- [Testing](#testing)
- [Deployment](#deployment)
- [Phase-by-Phase Changelog](#phase-by-phase-changelog)
- [Final Project Evaluation](#final-project-evaluation)

---

## Architecture Overview

```
┌─────────────────┐      HTTPS/REST       ┌──────────────────┐      ┌──────────────┐
│  React (Vite)    │ ───────────────────▶ │  FastAPI          │ ──▶ │  PostgreSQL   │
│  Admin + Student  │ ◀─────────────────── │  (Pydantic/JWT)   │ ◀── │  (Neon/local) │
│  SPA, BrowserRouter│                     │                   │      └──────────────┘
└─────────────────┘  ◀── WebSocket ────── └──────────────────┘
                        (live events)             │
                                                   ▼
                                          Google Gemini API
                                          (AI quiz generation)
```

- **Frontend** is a single-page app (plain `react-router-dom` `BrowserRouter`, no server-side rendering). Every route is lazy-loaded (`React.lazy` + `Suspense`) so the initial bundle only ships the landing/auth pages — admin and student pages are separate chunks fetched on navigation.
- **Backend** is a single FastAPI process. All REST endpoints live under `/api/v1`; a separate WebSocket endpoint (`/ws/events/{event_id}`) handles real-time push (team joins, quiz start, question open/close/reveal, leaderboard updates). **The WebSocket connection registry is in-process memory** (`app/websockets/manager.py`) — this is a deliberate, documented scale decision (see [Final Project Evaluation](#final-project-evaluation)): the app is built to run one campus event at a time on a single backend instance, not to horizontally scale across processes.
- **Database** is PostgreSQL end-to-end, including the test suite (no SQLite fallback anywhere) — every phase was verified against a real Postgres instance, not a lighter substitute.
- **Timer/scoring** is fully server-authoritative: question deadlines, response-time scoring, and leaderboard ranking are all computed and persisted server-side (`app/services/timer_service.py`, `answer_service.py`, `leaderboard_service.py`); the frontend only ever renders numbers the backend already decided, never recomputes them.
- **Background task**: a single asyncio loop (`timer_service.auto_close_loop`) ticks once a second to auto-close questions whose timer has expired, even if no client makes a request — this is the one piece of the backend that runs independent of the request/response cycle.

For the original planning documents (SRS, architecture, folder structure, API design, roadmap) written before implementation began, see `docs/` — note these predate several implementation decisions made along the way and are historical, not authoritative; this README and the code are the source of truth.

---

## Folder Structure

```
RIT Menti/
├── backend/                    # FastAPI app
│   ├── app/
│   │   ├── core/                # config (env vars), database (engine/session), security (bcrypt+JWT),
│   │   │                        # dependencies (admin/team auth guards), logging_config
│   │   ├── models/              # SQLAlchemy models: Admin, Event, Team, TeamMember, Quiz, Question,
│   │   │                        # Answer, ScoreSummary, QuizSession, QuestionState + enums + cross-dialect GUID type
│   │   ├── schemas/              # Pydantic request/response schemas, one module per resource
│   │   ├── api/routes/           # auth, events, teams, quizzes, questions, ai, sessions, reports, ws
│   │   ├── services/             # business logic — one module per resource, routes stay thin
│   │   └── websockets/           # manager.py — per-event in-memory ConnectionManager (admin/team roles)
│   ├── alembic/                  # migration chain (forward-only, one per phase's schema change)
│   ├── tests/                    # pytest — 177 tests, all against real PostgreSQL
│   ├── requirements.txt / requirements-dev.txt
│   ├── render.yaml                # Render Blueprint (deployment config, see DEPLOYMENT.md)
│   └── .env.example
├── frontend/                    # React + Vite app
│   ├── src/
│   │   ├── pages/admin/           # event/quiz authoring, live control room, leaderboard, analytics, export
│   │   ├── pages/student/         # join, registration, waiting lobby, live quiz, leaderboard
│   │   ├── components/ui/         # Button, Card, PageHeader, LoadingSpinner, FullPageLoader, ConnectionStatusBadge...
│   │   ├── components/leaderboard/ · components/charts/  # shared, reusable display components
│   │   ├── components/layout/ · components/auth/
│   │   ├── constants/             # small shared style maps (e.g. difficulty badge colors)
│   │   ├── context/               # AuthContext.jsx
│   │   ├── hooks/                 # useEventSocket, useCountdown
│   │   └── services/               # apiClient + one *Api.js module per backend resource
│   ├── vercel.json                # Vercel deployment config (SPA rewrites, see DEPLOYMENT.md)
│   └── .env.example
├── DEPLOYMENT.md                 # Vercel + Render + Neon deployment guide
├── render.yaml                    # Render Blueprint (backend)
└── docs/                          # pre-implementation planning docs (historical, see note above)
```

---

## Local Development

### Backend

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in DATABASE_URL, JWT_SECRET, GEMINI_API_KEY
uvicorn app.main:app --reload
```

Backend runs at `http://localhost:8000` — `GET /` and `GET /api/v1/health` should both return `200`.

Once a PostgreSQL instance is reachable via `DATABASE_URL`, apply the full migration chain:
```bash
alembic upgrade head
```

### Frontend

```bash
cd frontend
npm install
cp .env.example .env   # adjust VITE_BACKEND_URL / VITE_WS_URL if needed
npm run dev
```

Frontend runs at `http://localhost:5173`.

### Running Backend Tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest -v
```

The suite runs against a real PostgreSQL database — a dedicated `rit_connectors_test` database (override with `TEST_DATABASE_URL`; see `tests/conftest.py`). Each test gets a clean slate via `TRUNCATE ... CASCADE` rather than a transaction-rollback wrapper, so the service layer's real `commit()` calls behave exactly as they do in production.

---

## Environment Variables

No secrets are hard-coded anywhere — everything comes from `.env` (see `backend/.env.example` / `frontend/.env.example` for the full, commented list).

| Variable | Where | Purpose |
|---|---|---|
| `DATABASE_URL` | backend | PostgreSQL connection string |
| `JWT_SECRET` | backend | Signs admin access tokens |
| `JWT_ALGORITHM` | backend | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | backend | JWT access token lifetime (default 720 = 12h) |
| `GEMINI_API_KEY` | backend | Google Gemini API key (server-side only; AI generation is optional) |
| `GEMINI_MODEL` | backend | Gemini model id |
| `FRONTEND_URL` | backend | Primary allowed CORS origin |
| `CORS_ORIGINS` | backend | Extra comma-separated CORS origins beyond `FRONTEND_URL` (e.g. a preview deployment) |
| `BACKEND_URL` | backend | Reference URL for building absolute links |
| `MAX_UPLOAD_SIZE_MB` | backend | Document-upload size cap for AI generation |
| `ENVIRONMENT` / `DEBUG` | backend | `DEBUG` **must** be `false` in production — see [DEPLOYMENT.md](./DEPLOYMENT.md) |
| `VITE_BACKEND_URL` | frontend | REST API base URL |
| `VITE_WS_URL` | frontend | WebSocket base URL |

---

## API Reference

All REST endpoints are under `/api/v1`. Full request/response shapes are enforced by Pydantic schemas (`backend/app/schemas/`) and are also viewable live via FastAPI's auto-generated docs at `/docs` (Swagger UI) or `/redoc` when the backend is running.

<details>
<summary><strong>Auth</strong> (<code>auth.py</code>)</summary>

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/auth/register` | — | Register a new admin |
| POST | `/auth/login` | — | Admin login, returns JWT |
| GET | `/auth/me` | admin | Restore admin session |
</details>

<details>
<summary><strong>Events</strong> (<code>events.py</code>, <code>reports.py</code>)</summary>

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/events` | admin | Create event |
| GET | `/events` | admin | List own events |
| GET | `/events/history` | admin | List completed events (Phase 9) |
| GET | `/events/by-code/{join_code}` | — | Public lookup for the join page |
| GET | `/events/{event_id}` | admin | Event detail |
| PATCH | `/events/{event_id}` | admin | Edit event (draft/registration_open only) |
| DELETE | `/events/{event_id}` | admin | Delete event |
| POST | `/events/{event_id}/open-registration` | admin | Draft → registration_open |
| POST | `/events/{event_id}/close-registration` | admin | registration_open → draft |
| GET | `/events/{event_id}/analytics` | admin | Session analytics (Phase 9) |
| GET | `/events/{event_id}/teams/{team_id}` | admin | Per-team report (Phase 9) |
| GET | `/events/{event_id}/questions/{question_id}` | admin | Per-question report (Phase 9) |
| GET | `/events/{event_id}/export/csv?report=` | admin | CSV export — `leaderboard` / `team_results` / `question_analytics` / `overall` |
| GET | `/events/{event_id}/export/pdf?report=` | admin | Same 4 reports as PDF |
</details>

<details>
<summary><strong>Teams</strong> (<code>teams.py</code>)</summary>

| Method | Path | Auth | Purpose |
|---|---|---|---|
| GET | `/events/{event_id}/teams` | admin | List registered teams |
| POST | `/events/by-code/{join_code}/teams` | — | Team registration, returns team JWT |
| GET | `/teams/me` | team | Restore team session |
</details>

<details>
<summary><strong>Quizzes &amp; Questions</strong> (<code>quizzes.py</code>, <code>questions.py</code>)</summary>

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/events/{event_id}/quiz` | admin | Create quiz |
| GET | `/events/{event_id}/quiz` | admin | List quizzes for event |
| GET / PUT / DELETE | `/quiz/{quiz_id}` | admin | Get/update/delete a quiz |
| POST | `/quiz/{quiz_id}/publish` / `/unpublish` | admin | Draft ↔ published |
| GET / POST | `/quiz/{quiz_id}/questions` | admin | List/add questions |
| PUT / DELETE | `/questions/{question_id}` | admin | Update/delete a question |
| POST | `/questions/{question_id}/duplicate` | admin | Duplicate a question |
| PATCH | `/questions/reorder` | admin | Reorder questions |
</details>

<details>
<summary><strong>AI Generation</strong> (<code>ai.py</code>)</summary>

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/ai/topic` | admin | Generate questions from a topic |
| POST | `/ai/document` | admin | Generate from an uploaded PDF/DOCX/TXT |
| POST | `/ai/mixed` | admin | Document-first, topic fills gaps |
| POST | `/ai/regenerate` | admin | Regenerate one or all draft questions |

Generated questions are always unpersisted drafts — nothing is saved until the admin approves and it goes through the normal `POST /quiz/{quiz_id}/questions` endpoint.
</details>

<details>
<summary><strong>Live Sessions, Answers &amp; Leaderboard</strong> (<code>sessions.py</code>)</summary>

| Method | Path | Auth | Purpose |
|---|---|---|---|
| POST | `/events/{event_id}/sessions` | admin | Create a live session for a published quiz |
| GET | `/events/{event_id}/active-session` | admin | The event's current non-terminal session |
| GET | `/sessions/{session_id}` | admin | Full session state (admin view) |
| POST | `/sessions/{session_id}/start` \| `/pause` \| `/resume` \| `/complete` | admin | Session lifecycle |
| POST | `/sessions/{session_id}/questions/next` | admin | Open the next question (one-by-one mode) |
| POST | `/sessions/{session_id}/questions/{question_id}/open` \| `/close` \| `/reveal` \| `/skip` | admin | Per-question control |
| POST | `/sessions/{session_id}/show-all` | admin | Release all questions at once (show-all mode) |
| PATCH | `/sessions/{session_id}/score-settings` | admin | Adjust scoring rules (only while WAITING) |
| GET | `/sessions/{session_id}/questions/{question_id}/answer-summary` \| `/distribution` | admin | Aggregate answer stats (never per-team identity) |
| GET | `/sessions/{session_id}/leaderboard` | admin | Full ranked leaderboard |
| POST | `/sessions/{session_id}/leaderboard/recalculate` | admin | Force a recalculation |
| POST | `/sessions/{session_id}/leaderboard/reveal` | admin | Toggle student-facing leaderboard visibility |
| POST | `/sessions/{session_id}/winner/announce` | admin | Announce top 3 (requires COMPLETED) |
| GET | `/teams/me/live-state` | team | Restore-on-reconnect quiz state |
| POST | `/sessions/{session_id}/questions/{question_id}/answers` | team | Submit an answer |
| GET | `/sessions/{session_id}/questions/{question_id}/my-answer` | team | Restore a locked answer after refresh |
| GET | `/sessions/{session_id}/my-progress` | team | Answered/unanswered counts (show-all mode) |
| GET | `/sessions/{session_id}/leaderboard/top` | team | Student-safe top-N leaderboard (gated by reveal) |
| GET | `/sessions/{session_id}/my-rank` | team | Own rank/score |
</details>

<details>
<summary><strong>WebSocket</strong> (<code>ws.py</code>)</summary>

`GET /ws/events/{event_id}?token=<jwt>` — one connection per client, role-scoped (admin sees everything; teams see only student-safe payloads). Events broadcast over this socket: `team_joined`, `quiz_started`/`paused`/`resumed`/`completed`, `question_opened`/`closed`/`auto_closed`, `answer_revealed`, `question_skipped`, `show_all_questions`, `answer_count_updated` (admin-only aggregate), `leaderboard_updated`, `question_results_ready`, `final_leaderboard`, `winner_announced`.
</details>

---

## Testing

- **Backend:** 177 pytest tests, 100% against a real PostgreSQL instance (no SQLite substitution anywhere, including CI). Run with `pytest -v` from `backend/`.
- **Frontend:** `npm run build` from `frontend/` — Vite build must complete with zero errors. No frontend unit-test framework is currently wired up (see [Final Project Evaluation](#final-project-evaluation) for why, and what that trades off).
- **End-to-end smoke tests:** every phase's delivery included a real smoke test with both dev servers actually running (not mocked) — admin login → event → quiz → live session → WebSocket verification → scoring → leaderboard → analytics/export, exercised against real Postgres and (where relevant) the real Gemini API. These aren't automated/repeatable scripts kept in the repo; they were throwaway verification scripts run during development. This is a known gap — see [Final Project Evaluation](#final-project-evaluation).

---

## Deployment

See **[DEPLOYMENT.md](./DEPLOYMENT.md)** for the full guide — Neon (Postgres) → Render (backend, `render.yaml` blueprint included) → Vercel (frontend, `vercel.json` included). No deployment has been performed; these are prepared configs and step-by-step instructions.

---

## Phase-by-Phase Changelog

<details>
<summary><strong>Phase 1 — Foundation</strong></summary>

Backend project skeleton, config/DB/security core, all initial SQLAlchemy models with relationships/FKs/indexes/timestamps, Alembic wired up, FastAPI app with CORS + health check. Frontend: Vite + React + Tailwind scaffold, Axios client with JWT interceptor, a WebSocket wrapper, and every page routed (many as inert stubs at this point).
</details>

<details>
<summary><strong>Phase 2 — Authentication</strong></summary>

`POST /auth/register`, `/login`, `GET /auth/me`, bcrypt password hashing, JWT access tokens tagged with a `role` claim (admin/team tokens can never be swapped). `AuthContext`, `ProtectedRoute`/`RedirectIfAuthenticated`, working login/register/logout.

**Notable fix:** `passlib`'s bcrypt backend detection is broken against modern `bcrypt` releases — dropped `passlib`, call `bcrypt` directly.
</details>

<details>
<summary><strong>Phase 3 — Event Management, QR Registration &amp; Waiting Lobby</strong></summary>

Full event lifecycle (draft → registration_open → live → completed), team registration with server-side validation (duplicate names, capacity, team size), team JWT session tokens. Real-time: per-event WebSocket with an in-memory `ConnectionManager`, `team_joined` broadcasts live. Frontend: `EventList`, `EventDetails`, `QRCodePage`, `CreateEvent`, `StudentJoin`, `TeamRegistration`, `WaitingLobby`.

Verified: 35 tests against real PostgreSQL (a portable no-install Postgres 16 binary, since the sandbox had no admin rights/Docker) + a full live smoke test with an admin socket receiving a real `team_joined` broadcast. `npm run build` clean.
</details>

<details>
<summary><strong>Phase 4 — Manual Quiz Creation &amp; Quiz Management</strong></summary>

Full quiz lifecycle (draft ↔ published), question authoring with server-side validation (2–4 options, correct_option must reference a filled option, positive marks/time limit), drag-and-drop reordering (`@dnd-kit`) with an accessible Up/Down button fallback, unsaved-changes guard.

**Two real bugs caught by testing:** an enum-that's-also-a-`str` footgun in the update merge logic, and `order_index` gaps left after deletion (fixed by re-normalizing to a dense sequence).

Verified: 65 tests + a full live smoke test including a simulated refresh confirming persistence. `npm run build` clean.
</details>

<details>
<summary><strong>Phase 5 — AI Quiz Generation</strong></summary>

`POST /ai/topic` / `/document` (PyMuPDF + python-docx + stdlib text extraction) / `/mixed` / `/regenerate`. Generated questions are always unpersisted drafts — the existing Phase 4 endpoint is what actually saves anything. `AIQuizPage`, review/approval screen reusing Phase 4's editor components.

**A real, live-only bug:** passing a nested Pydantic model directly as Gemini's `response_schema` fails (`$ref`/`$defs` aren't supported by Gemini's `Schema` type) — no mock would have caught this; fixed by hand-building an inlined dict schema for the Gemini request only.

Verified: 94 tests (29 new, Gemini calls mocked) + a full live smoke test against the **real** Gemini API and real PostgreSQL. `npm run build` clean.
</details>

<details>
<summary><strong>Phase 6 — Live Quiz Delivery &amp; Admin Quiz Control</strong></summary>

`QuizSession`/`QuestionState` models (one-directional `viewonly` relationships so no Phase 1–5 model needed editing), session lifecycle (waiting/live/paused/completed), one-by-one and show-all delivery modes, student-safe vs admin-full question payloads (never leak `correct_option` before reveal). `LiveQuizControl`, `QuizSessionSetup`, `StudentQuiz` and its sub-states, WaitingLobby wired to auto-navigate on `quiz_started`.

Verified: 123 tests (29 new) + a full live smoke test covering both modes, pause/resume, and WebSocket reconnect-restore. `npm run build` clean.
</details>

<details>
<summary><strong>Phase 7 — Timer, Answer Submission, Locking &amp; Scoring</strong></summary>

Server-authoritative timer (`closes_at` computed once at open time; a background asyncio loop auto-closes expired questions even with no client requests). Scoring formula (`base_score + time_bonus`, `time_bonus = round(max_time_bonus * remaining_ratio)`), negative marking, reveal-policy gating (`reveal_score_after_question`/`reveal_correct_answer_after_question`), settings snapshotted into the session at creation so a later quiz edit can't change an in-progress run's rules.

Verified: 141 tests (18 new) + a full live smoke test including a genuine time-bonus race between two teams and a real auto-close (no manual trigger). `npm run build` clean.
</details>

<details>
<summary><strong>Phase 8 — Live Leaderboard, Ranking &amp; Winner Screen</strong></summary>

`ScoreSummary` reworked to be session-scoped (was quiz-scoped Phase 1 scaffolding). Ranking: score desc → correct answers desc → response time asc → registration time asc, computed via a fixed number of aggregate queries (never one query per team — tested at 150+ teams). Rank movement tracking (up/down/same/new), leaderboard visibility gate (hidden during questions, admin-controlled reveal), winner announcement with a CSS-only confetti effect (no external assets).

Verified: 156 tests (15 new, including a 150-team performance test) + a full live smoke test with a genuine rank-flip and correct `previous_rank` tracking. `npm run build` clean.
</details>

<details>
<summary><strong>Phase 9 — Results, Analytics, Event History &amp; Export</strong></summary>

Wired up the dormant `EventStatus.COMPLETED` (set when a session completes). Session analytics (correct/wrong/unanswered %, fastest/slowest team, highest/lowest-scoring question), per-team and per-question reports, response-driven difficulty estimation (distinct from the author-assigned Phase 4 difficulty). CSV export (stdlib `csv`) and PDF export (PyMuPDF, already a dependency — no new library added) for 4 report kinds.

Verified: 177 tests (21 new) + a full live smoke test with exported CSV values cross-checked row-for-row against the live PostgreSQL-backed leaderboard endpoint. `npm run build` clean.
</details>

<details open>
<summary><strong>Phase 10 — Final Polish, Production Readiness &amp; Deployment (this delivery)</strong></summary>

**Backend:** app-wide logging (previously nonexistent — nothing was visible outside uvicorn's own output), a global unhandled-exception handler (logs server-side, returns a clean generic 500 to clients when `DEBUG=false` instead of leaking a traceback), multi-origin CORS support (`CORS_ORIGINS` alongside `FRONTEND_URL`), one new composite database index (`answers(session_id, team_id)`, justified by and tested at the 150-team scale target), and confirmed the existing WebSocket disconnect handling (`finally: manager.disconnect(...)`) was already leak-free — no structural change needed there, just added logging for genuinely unexpected errors.

**Frontend:** every route converted to `React.lazy` + `Suspense` (initial bundle 403KB → 225KB, ~44% smaller; heavy pages like the drag-and-drop quiz editor and the QR code library now load only when visited). A dedicated UI audit (dispatched as a background research agent) found and fixed: an error-state bug where an admin action's failure silently replaced an entire leaderboard page instead of showing an inline banner; a page with zero error handling that could get stuck on "Loading…" forever; inconsistent error-box styling and missing borders across several student-facing pages; a hand-styled link instead of the shared `Button` component; missing keyboard-focus indicators app-wide (added a global `focus-visible` ring); missing `id`/`htmlFor` pairing on form labels across 10 forms (accessibility — clicking a label now correctly focuses its field); non-responsive grids that broke on narrow phones; and duplicated style-constant definitions consolidated into one shared source.

**Production readiness:** `.env.example` files updated with production-specific guidance (Neon connection string format, `DEBUG=false` warning), `render.yaml` (Render Blueprint) and `frontend/vercel.json` added as ready-to-use deployment configs, `DEPLOYMENT.md` written end-to-end (Neon → Render → Vercel, with an explicit, load-bearing note on why this app must run as a single backend instance).

Verified: 177/177 backend tests still passing after every change (zero regressions), `npm run build` clean, and a full live regression smoke test across the entire user journey. See the report at the end of this phase's delivery for the complete checklist and final evaluation.
</details>

---

## Final Project Evaluation

See the end-of-phase report delivered alongside this README for: final completion percentage, production-readiness checklist, deployment checklist, and a candid list of strengths, limitations, and real (not invented) future improvements.

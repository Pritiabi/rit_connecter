# Development Roadmap

Scoped for a **single-developer final year project delivered over ~14 weeks**, with clear phase gates and a sprint-level breakdown inside each phase. Built strictly on the stack fixed in [SRS §2.5](01-SRS.md#25-design-and-implementation-constraints--strict-technology-stack).

---

## Phase 0 — Foundation & Planning (Week 1)
*Goal: everything needed before writing feature code.*
- Finalize and approve all `/docs` planning artifacts (this package).
- Scaffold repositories: `frontend/` (Vite + React + TS + Tailwind + React Router) and `backend/` (FastAPI + SQLAlchemy + Pydantic + JWT), per [Folder Structure](03-folder-structure.md).
- Set up PostgreSQL locally + Docker Compose skeleton.
- Configure linting/formatting (ESLint/Prettier, Ruff/Black), first Alembic migration baseline.
- **Gate:** Project builds and runs end-to-end as an empty shell (frontend hits a `/health` backend endpoint).

## Phase 1 — Core Platform: Auth & Session/Question CRUD (Weeks 2–4)
*Goal: a Presenter can log in and build a session; no live/real-time yet.*

**Sprint 1 — Authentication**
- DB: `users`, `password_reset_tokens` + migration.
- Backend: register, login, refresh, forgot/reset password, `me` endpoints; JWT security utils; `require_role` dependency.
- Frontend: Login, Register, Forgot/Reset Password pages; `AuthProvider` + `useAuth`; route guards.
- **DoD:** A user can register, log in, get redirected by role, log out, and complete a password reset.

**Sprint 2 — Session & Question CRUD**
- DB: `sessions`, `questions`, `question_banks` + migration.
- Backend: sessions CRUD (create/edit/delete), questions CRUD, question_banks CRUD + import-to-session.
- Frontend: Presenter Dashboard, Session Create/Edit (all 8 question types), Question Bank page.
- **DoD:** A Presenter can create a Draft session with all 8 question types, save/reuse questions via the Question Bank, edit and delete sessions and questions.

## Phase 2 — Real-Time Live Session Engine (Weeks 5–7)
*Goal: the core "wow factor" — live hosting works end-to-end.*

**Sprint 3 — Join Flow & WebSocket Foundation**
- Backend: `join_code` + QR generation on Start, native WebSocket gateway + ConnectionManager, `/join` endpoints, `participants` table + migration.
- Frontend: Join page (QR scan + room code), display-name form, Presenter Waiting Room (lobby) page.
- **DoD:** Starting a session produces a working room code + QR; a second browser can join anonymously (via code or QR) and appears live in the Presenter's lobby count.

**Sprint 4 — Gameplay & Scoring**
- DB: `responses` table + migration; scoring service.
- Backend: next/close-question flow, response submission (WS + REST fallback), tally aggregation, leaderboard computation, session-end broadcast, reconnection state endpoint.
- Frontend: Live Session Control (Presenter), Live Quiz Screen with per-type answer renderers (Mcq/MultiSelect/TrueFalse/Poll/WordCloud/Rating/OpenEnded/ShortAnswer), Leaderboard, Session Summary screen.
- **DoD:** A full session (2+ questions of mixed types) runs live across 2+ simulated participants with correct scoring, live leaderboard updates, and a clean end-of-session summary. Duplicate/late submissions are rejected.

## Phase 3 — AI Features (Weeks 8–9)
*Goal: integrate Gemini for the platform's key differentiator.*

**Sprint 5 — AI Generation**
- DB: `ai_generations`, `session_summaries` + migration.
- Backend: AI service (prompt building, Gemini call, Pydantic validation of structured output), PDF text extraction, rate limiting on AI routes.
- Frontend: "Generate with AI" modal (Topic + PDF tabs) with editable draft review before accept; AI Summary card on Reports.
- **DoD:** Generating from a topic and from a sample PDF both produce valid, editable draft questions within the 20s target (NFR-PERF-03); a Presenter can generate a summary for an ended session.

## Phase 4 — Reporting, Admin & Polish (Weeks 10–12)
*Goal: complete the feature set and make it presentation-ready.*

**Sprint 6 — Reporting & Admin**
- Backend: attendance/participation report endpoints, CSV/PDF export generation, admin users/sessions endpoints.
- Frontend: Reports Dashboard (tabs + export buttons), Admin Overview/Users/Sessions pages.
- **DoD:** Both report types render correctly for a completed demo session and export cleanly as CSV and PDF; Super Admin can search users, deactivate one, and browse all sessions.

**Sprint 7 — UI Polish**
- Tailwind-driven transitions/keyframes across key screens (no animation library, per the fixed stack).
- Empty states, loading/skeleton states, responsive QA across breakpoints (NFR-USE-02).
- Accessibility pass (contrast, keyboard navigation) against NFR-USE-03.
- **Gate:** Every Functional Requirement in [SRS §3](01-SRS.md#3-functional-requirements) is demonstrable.

## Phase 5 — Hardening, Testing & Demo Prep (Weeks 13–14)
*Goal: production-quality confidence and a smooth final demo/defense.*

**Sprint 8 — Hardening & Demo Prep**
- Unit tests for scoring logic, AI response validation, auth flows; integration tests for critical API routes.
- Manual load check of WebSocket broadcast latency against NFR-PERF-01 (scripted multi-client simulation).
- Security review pass against [SRS §4](01-SRS.md#4-non-functional-requirements) (rate limiting, CORS, secrets handling, input validation).
- Deployment: containerize, deploy to a demo host, seed demo data, rehearse the live demo script.
- **Gate:** Project is deployed, demoable live, and all `/docs` reflect what was actually built.

---

## Post-MVP / Future Work
| Item | Notes |
|---|---|
| Refresh-token revocation list / rotation | Hardens FR-AUTH-07 beyond MVP baseline |
| Drag-and-drop question reordering | UX enhancement on top of FR-QBANK-01–06 |
| Duplicate/clone session | Convenience feature |
| Multi-instance WebSocket scaling via a shared broker (e.g. Redis Pub/Sub) | Only needed beyond single-node scale (see [Architecture §5](02-architecture.md#5-real-time-communication-design)) |
| Admin audit log | Extends FR-ADMIN |
| Native mobile app, LMS integrations, localization | Explicitly out of scope per [SRS §1.2](01-SRS.md#12-scope) |

## Milestone Timeline

```mermaid
gantt
    title RIT Engage — 14-Week Development Roadmap
    dateFormat  YYYY-MM-DD
    axisFormat  Wk %W
    section Phase 0
    Foundation & Planning              :p0, 2026-08-03, 7d
    section Phase 1
    Sprint 1 - Authentication           :p1a, after p0, 7d
    Sprint 2 - Session/Question CRUD    :p1b, after p1a, 14d
    section Phase 2
    Sprint 3 - Join + WebSocket         :p2a, after p1b, 10d
    Sprint 4 - Gameplay + Scoring       :p2b, after p2a, 11d
    section Phase 3
    Sprint 5 - AI Generation            :p3, after p2b, 14d
    section Phase 4
    Sprint 6 - Reporting + Admin        :p4a, after p3, 10d
    Sprint 7 - UI Polish                :p4b, after p4a, 11d
    section Phase 5
    Sprint 8 - Hardening + Demo Prep    :p5, after p4b, 14d
```

> Start date shown (2026-08-03) assumes term kickoff the first Monday after planning approval; adjust to the actual academic calendar without changing phase durations/order.

## Risk Notes
- **Sprints 3–4** (the real-time engine) are the highest-risk, highest-effort block — protect this pair first if time pressure hits, since it's the platform's core differentiator and everything downstream depends on Sessions/Participants/Responses already working.
- **AI features (Sprint 5)** are designed to degrade gracefully (NFR-AVAIL-02) — if Gemini integration slips, the platform remains fully demoable via manual question authoring alone.
- Post-MVP backlog items are only pulled forward once a phase's Must-have gate is met, never before.

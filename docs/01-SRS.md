# Software Requirements Specification (SRS)
## RIT Engage — AI-Powered Real-Time Audience Engagement Platform

**Version:** 2.0
**Status:** Draft for Approval
**Document Owner:** Project Team
**Last Updated:** 2026-07-28

> This version supersedes v1.0. The technology stack is now stricter ("use only" the listed tools) and the planning package is consolidated into 7 documents instead of 12: this SRS now folds in functional requirements, non-functional requirements, and key use cases as sections rather than standalone files.

---

## 1. Introduction

### 1.1 Purpose
This document specifies the software requirements for **RIT Engage**, a real-time audience engagement web platform that lets presenters, teachers, and trainers run live quizzes, polls, word clouds, and Q&A sessions with an audience, enhanced by AI-assisted content generation. It is the single source of truth for scope, functional behavior, and quality expectations, and drives the [Architecture](02-architecture.md), [Database Design](04-database-design.md), [API Design](05-api-design.md), and [Roadmap](07-roadmap.md).

### 1.2 Scope
RIT Engage is a web application consisting of:
- A **React + TypeScript** single-page frontend serving three role-based experiences (Super Admin, Presenter, Participant).
- A **FastAPI (Python)** backend exposing REST APIs and WebSocket channels for real-time session delivery.
- A **PostgreSQL** relational database as the system of record.
- An **AI layer** powered by the **Google Gemini API** for quiz generation (from a topic or a PDF) and post-session summary generation.

The system covers the full lifecycle of an engagement session: creation, question authoring (manual or AI-assisted), live hosting, participant join (QR code or 6-digit room code), real-time interaction, scoring/leaderboard, and post-session reporting/export.

**Out of scope for this build:** native mobile apps, payment/billing, multi-language localization, video/audio conferencing, third-party LMS integrations. Noted as future work in the [Roadmap](07-roadmap.md).

### 1.3 Intended Audience
Project guide/evaluators, the development team (sole developer), and future contributors extending the system.

### 1.4 Definitions, Acronyms, and Abbreviations

| Term | Definition |
|---|---|
| **Session** | A single live engagement event created and hosted by a Presenter, containing an ordered set of Questions. |
| **Room Code** | A unique 6-digit code Participants use to join a live Session. |
| **Question Bank** | A reusable, presenter-owned collection of Questions not tied to a specific Session. |
| **Participant** | An audience member (authenticated or anonymous) who joins a Session to respond. |
| **Presenter** | A user who creates and hosts Sessions. |
| **Super Admin** | A platform administrator with visibility and control over all users and sessions. |
| **JWT** | JSON Web Token, used for stateless authentication. |
| **WS** | WebSocket. |

---

## 2. Overall Description

### 2.1 Product Perspective
RIT Engage is a new, standalone system, conceptually adjacent to tools like Mentimeter/Kahoot in the audience-engagement space, but with an original data model, UI/branding, and workflow, implemented on a FastAPI + React stack as a production-quality final year project.

### 2.2 Product Functions (Summary)
- Secure authentication and role-based authorization (Super Admin, Presenter, Participant)
- Presenter session lifecycle: create, edit, delete, start, end
- Question authoring across 8 question types, manually or via AI generation, plus a reusable Question Bank
- Participant join via QR code or 6-digit room code, live participation, real-time leaderboard
- AI-assisted quiz generation from a topic or an uploaded PDF; AI-assisted session summary
- Attendance and participation reporting with CSV/PDF export

### 2.3 User Classes and Characteristics

| Role | Description | Technical Proficiency |
|---|---|---|
| **Super Admin** | Manages the platform: users and platform-wide session oversight. | Moderate–high |
| **Presenter** | Teacher/trainer/speaker who creates and runs Sessions. | Low–moderate |
| **Participant** | Audience member joining a Session to respond. | Low — must be near-zero-friction to join and answer. |

### 2.4 Operating Environment
- **Client:** Modern evergreen browsers (Chrome, Edge, Firefox, Safari) on desktop, tablet, and mobile viewports.
- **Server:** Linux-based container (Docker) running Python 3.11+/FastAPI, deployable to any standard cloud VM/PaaS.
- **Database:** PostgreSQL 15+.
- **External Services:** Google Gemini API (AI generation), SMTP provider (password reset email).

### 2.5 Design and Implementation Constraints — Strict Technology Stack
| Layer | Permitted technologies (use only these) |
|---|---|
| Frontend | React, TypeScript, Vite, Tailwind CSS, React Router |
| Backend | FastAPI, SQLAlchemy, Pydantic, JWT Authentication |
| Database | PostgreSQL |
| AI | Google Gemini API |

Implications of this constraint on design (elaborated in [Architecture](02-architecture.md)):
- **No client-side data-fetching/cache library** (e.g., no TanStack Query) — server state is handled through a small hand-rolled `useApi` hook layer over the native `fetch` API.
- **No animation library** (e.g., no Framer Motion) — motion/polish comes from Tailwind's transition/keyframe utilities and plain CSS.
- **No global state library** (Redux/Zustand) — React Context + component state is sufficient at this scope.
- Django, Flask, Express, NestJS, and Spring Boot are explicitly disallowed on the backend.
- Real-time delivery uses FastAPI's native WebSocket support — no third-party real-time SaaS.
- Database schema evolves via SQLAlchemy-driven migrations (Alembic) — a companion tool to SQLAlchemy, not a competing framework, so it stays within the stated constraint while keeping schema changes production-safe.

### 2.6 Assumptions and Dependencies
- Gemini API keys/quota are available throughout development.
- Single-region deployment is sufficient; no multi-region/HA requirement.
- Participants join primarily via mobile browsers with normal internet connectivity (no offline mode).
- A free-tier SMTP/email API is acceptable for password-reset email in development.

---

## 3. Functional Requirements

Each requirement has a unique ID: `FR-<MODULE>-<NUMBER>`.

### FR-AUTH — Authentication & Authorization
| ID | Requirement |
|---|---|
| FR-AUTH-01 | Users can register with name, email, password, and role (Presenter or Participant); Super Admin accounts are seeded/assigned, not self-registered. |
| FR-AUTH-02 | Passwords are hashed (bcrypt) before storage; never logged or returned by any API. |
| FR-AUTH-03 | Users log in with email + password and receive a JWT access token and a refresh token. |
| FR-AUTH-04 | Users can request a password reset via email with a time-limited, single-use token. |
| FR-AUTH-05 | Users can set a new password using a valid reset token; expired/used tokens are rejected. |
| FR-AUTH-06 | Role-based access control (RBAC) is enforced on every protected route. |
| FR-AUTH-07 | Access tokens are short-lived; refresh tokens can be exchanged for a new access token without re-login. |
| FR-AUTH-08 | Participants may join anonymously (display name only) or as an authenticated user. |

### FR-PRES — Presenter Session Management
| ID | Requirement |
|---|---|
| FR-PRES-01 | A Presenter can create a Session (title, description, ordered Questions). |
| FR-PRES-02 | A Presenter has a Dashboard listing their Sessions with status (Draft/Live/Ended). |
| FR-PRES-03 | A Presenter can edit a Draft Session (title, description, questions, order). |
| FR-PRES-04 | A Presenter can delete a Session they own. |
| FR-PRES-05 | A Presenter can start a Session, generating a unique 6-digit room code and QR code, transitioning status to Live. |
| FR-PRES-06 | A Presenter can advance through Questions one at a time during a Live session. |
| FR-PRES-07 | A Presenter can view live response counts for the currently active question. |
| FR-PRES-08 | A Presenter can end a Session, freezing further responses. |
| FR-PRES-09 | A Presenter can view Reports for any Ended session. |

### FR-QBANK — Question Authoring & Question Bank
| ID | Requirement |
|---|---|
| FR-QBANK-01 | A Presenter can create a Question of type: Multiple Choice, Multiple Select, True/False, Poll, Word Cloud, Rating, Open-ended, or Short Answer. |
| FR-QBANK-02 | Each Question supports a configurable point value and an optional time limit. |
| FR-QBANK-03 | Multiple Choice / Multiple Select / True-False questions support marking correct answer(s) for auto-scoring. |
| FR-QBANK-04 | A Presenter can save any Question to a personal, reusable Question Bank. |
| FR-QBANK-05 | A Presenter can browse/search their Question Bank and import Questions into a Session being authored. |
| FR-QBANK-06 | A Presenter can edit or delete a Question in their Question Bank. |

### FR-PART — Participant Experience
| ID | Requirement |
|---|---|
| FR-PART-01 | A Participant can join a Live session by scanning a QR code. |
| FR-PART-02 | A Participant can join a Live session by entering a 6-digit room code. |
| FR-PART-03 | A Participant provides a display name (or logs in) before entering the session. |
| FR-PART-04 | A Participant receives the active Question in real time and can submit exactly one response per question. |
| FR-PART-05 | A Participant sees immediate feedback after submitting. |
| FR-PART-06 | A Participant can view a live Leaderboard with their rank/score. |
| FR-PART-07 | The system prevents duplicate or late submissions after a question closes. |

### FR-LIVE — Real-Time Session Engine
| ID | Requirement |
|---|---|
| FR-LIVE-01 | The backend maintains a live WebSocket channel per Session for the Presenter and all connected Participants. |
| FR-LIVE-02 | The system broadcasts `question_started` to all Participants when the Presenter advances. |
| FR-LIVE-03 | The system broadcasts live response tallies to the Presenter as Participants answer. |
| FR-LIVE-04 | The system broadcasts `leaderboard_update` after each scored question closes. |
| FR-LIVE-05 | The system broadcasts `session_ended` so Participants are redirected to a summary screen. |

### FR-AI — AI-Assisted Features (Gemini API)
| ID | Requirement |
|---|---|
| FR-AI-01 | A Presenter can generate a quiz by providing a topic, question count, and desired type(s); the system calls Gemini and returns structured, editable draft Questions. |
| FR-AI-02 | A Presenter can upload a PDF; the system extracts its text and calls Gemini to generate Questions grounded in that content. |
| FR-AI-03 | AI-generated Questions are shown as an editable draft; nothing is persisted until the Presenter accepts. |
| FR-AI-04 | After a Session ends, a Presenter can request an AI-generated Session Summary. |
| FR-AI-05 | AI output is schema-validated before being persisted or displayed as accepted data. |

### FR-REP — Reporting
| ID | Requirement |
|---|---|
| FR-REP-01 | The system generates an Attendance Report per Session (who joined, when). |
| FR-REP-02 | The system generates a Participation Report per Session (responses, correctness, scores). |
| FR-REP-03 | A Presenter can export any Report as CSV. |
| FR-REP-04 | A Presenter can export any Report as PDF. |

### FR-ADMIN — Super Admin
| ID | Requirement |
|---|---|
| FR-ADMIN-01 | Super Admin can view and search all registered Users. |
| FR-ADMIN-02 | Super Admin can activate/deactivate or delete a User account. |
| FR-ADMIN-03 | Super Admin can view all Sessions across all Presenters. |

---

## 4. Non-Functional Requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-PERF-01 | Performance | A live Question broadcast reaches all connected Participants within 500ms (p95) at up to 200 concurrent participants per session. |
| NFR-PERF-02 | Performance | Non-AI REST endpoints respond within 300ms (p95) under nominal load. |
| NFR-PERF-03 | Performance | AI generation endpoints return within 20s, with a visible loading state beyond 2s. |
| NFR-SCALE-01 | Scalability | The backend is stateless at the HTTP layer (JWT auth, no server-side session affinity) to allow horizontal scaling. |
| NFR-SEC-01 | Security | All traffic is served over HTTPS/WSS in production. |
| NFR-SEC-02 | Security | Passwords are hashed (bcrypt); never logged or returned by any API. |
| NFR-SEC-03 | Security | All input is validated server-side via Pydantic regardless of client-side validation. |
| NFR-SEC-04 | Security | Protection against SQL injection (ORM parameterization), XSS (output encoding, CSP), and CSRF (token-based auth for state changes). |
| NFR-SEC-05 | Security | Gemini API keys and secrets live server-side only (environment variables), never in the frontend bundle. |
| NFR-SEC-06 | Security | Rate limiting is applied to authentication and AI endpoints. |
| NFR-SEC-07 | Security | CORS allows only known frontend origins. |
| NFR-USE-01 | Usability | A first-time Participant can join and answer their first question within 30 seconds of scanning a QR code, with no required account. |
| NFR-USE-02 | Usability | The UI is fully responsive from 360px to 1920px+ viewports. |
| NFR-USE-03 | Usability | The UI meets WCAG 2.1 AA color-contrast guidance at minimum. |
| NFR-AVAIL-01 | Availability | A Participant's brief WebSocket disconnect/reconnect does not lose their accumulated score. |
| NFR-AVAIL-02 | Availability | If the Gemini API is unavailable, manual question authoring remains fully functional; AI features show a clear error state instead of blocking the workflow. |
| NFR-MAINT-01 | Maintainability | Backend follows a layered/Clean Architecture separation (API, service, repository, models/schemas). |
| NFR-MAINT-02 | Maintainability | Frontend follows a feature-based folder structure with a single API service layer — no ad-hoc fetch calls scattered across components. |
| NFR-MAINT-03 | Maintainability | Database schema changes go exclusively through migrations — no manual schema edits. |
| NFR-MAINT-04 | Maintainability | Code is typed end-to-end: TypeScript (strict mode) on the frontend, Pydantic/type hints on the backend. |
| NFR-PORT-01 | Portability | The application runs identically via Docker Compose on any Docker-compatible host. |

---

## 5. Key Use Cases (Summary)

Full sequence diagram for the live-question round trip is in [Architecture §5](02-architecture.md#5-real-time-communication-design).

| ID | Use Case | Actor | Summary |
|---|---|---|---|
| UC-01 | Register / Log In | Presenter, Participant | Standard credential-based auth issuing JWT access + refresh tokens. |
| UC-02 | Create & Configure Session | Presenter | Author a Session with questions (manual, from Question Bank, or AI-generated), save as Draft. |
| UC-03 | Start Live Session | Presenter | Draft → Live; system issues a unique room code + QR code and opens a WebSocket room. |
| UC-04 | Join Session | Participant | Scan QR or enter room code → provide display name → connect to the session's WebSocket channel. |
| UC-05 | Live Question Round-Trip | Presenter, Participant | Presenter advances a question → broadcast to Participants → Participants submit → live tally to Presenter → close → score/leaderboard update to all. |
| UC-06 | Generate Quiz via AI | Presenter | Provide a topic or PDF → Gemini returns structured draft questions → Presenter reviews/edits/accepts. |
| UC-07 | Generate Session Summary | Presenter | After Session ends, request an AI-written summary of participation/themes. |
| UC-08 | View & Export Reports | Presenter | View Attendance/Participation reports for an Ended session; export CSV or PDF. |
| UC-09 | Manage Users / Sessions | Super Admin | Search/deactivate/delete users; view all sessions platform-wide. |

---

## 6. External Interfaces

- **User Interfaces:** see [Frontend Page Structure](06-frontend-pages.md).
- **API Interfaces:** see [API Design](05-api-design.md) for the full REST + WebSocket contract.
- **Software Interfaces:** Google Gemini API (server-side only), SMTP/email API (password reset).
- **Hardware Interfaces:** none beyond a standard client device with a browser and (for QR scanning) a camera.

---

## 7. Approval
This SRS and its companion documents — [Architecture](02-architecture.md), [Folder Structure](03-folder-structure.md), [Database Design](04-database-design.md), [API Design](05-api-design.md), [Frontend Page Structure](06-frontend-pages.md), and [Development Roadmap](07-roadmap.md) — constitute the full planning package for RIT Engage. **No code will be generated until this package is explicitly approved.**

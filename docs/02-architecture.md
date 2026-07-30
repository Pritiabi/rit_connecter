# Software Architecture

## 1. Architectural Style
RIT Engage uses a **layered, Clean-Architecture-influenced backend** and a **feature-based, component-driven frontend**, connected via a versioned REST API for CRUD/business operations and a WebSocket channel for real-time session delivery — built strictly from the stack in [SRS §2.5](01-SRS.md#25-design-and-implementation-constraints--strict-technology-stack): React/TypeScript/Vite/Tailwind/React Router on the client, FastAPI/SQLAlchemy/Pydantic/JWT on the server, PostgreSQL for storage, Gemini for AI.

Guiding principles:
- **Separation of concerns** — routing, business logic, and data access are distinct layers; only the repository/data-access layer touches SQLAlchemy directly.
- **Dependency direction** — business rules never depend on framework details; FastAPI routers and SQLAlchemy models plug into services, not the reverse.
- **No incidental dependencies** — every library in the stack is one the constraints explicitly allow. Where a common convenience library would normally be reached for (data-fetching cache, animation, global state), a small purpose-built alternative is used instead (see §4).

---

## 2. High-Level System Diagram

```mermaid
graph TB
    subgraph Client["Client (Browser)"]
        UI[React SPA — TypeScript + Vite + Tailwind CSS + React Router]
    end

    subgraph Edge["Edge / Reverse Proxy"]
        NGINX[Nginx — TLS termination, static file serving]
    end

    subgraph Backend["FastAPI Backend"]
        REST[REST API Layer — Routers]
        WSGW[WebSocket Gateway]
        SVC[Service Layer — Business Logic]
        REPO[Repository Layer — SQLAlchemy]
        AI[AI Integration Service]
    end

    DB[(PostgreSQL)]
    GEMINI[Google Gemini API]
    SMTP[Email Provider]

    UI -- HTTPS/REST --> NGINX
    UI -- WSS --> NGINX
    NGINX --> REST
    NGINX --> WSGW
    REST --> SVC
    WSGW --> SVC
    SVC --> REPO
    SVC --> AI
    REPO --> DB
    AI --> GEMINI
    SVC --> SMTP
```

---

## 3. Backend — Clean Architecture Layers

```mermaid
graph TB
    A["API Layer (app/api/v1/routers/*)<br/>FastAPI routers, request/response schemas, JWT auth guards"]
    B["Service Layer (app/services/*)<br/>Business rules: scoring, session lifecycle, AI orchestration"]
    C["Repository Layer (app/repositories/*)<br/>SQLAlchemy queries, isolated from business rules"]
    D["Domain Models (app/models/*)<br/>SQLAlchemy ORM entities"]
    E["Schemas (app/schemas/*)<br/>Pydantic request/response/validation models"]

    A --> B --> C --> D
    A -.uses.-> E
    B -.uses.-> E
```

| Layer | Responsibility | Depends on |
|---|---|---|
| **API / Routers** | HTTP/WebSocket contract, request parsing, JWT auth dependency injection, calling services, shaping responses. | Services, Schemas |
| **Services** | All business logic: session state machine, scoring rules, AI prompt orchestration, report generation. | Repositories, Schemas |
| **Repositories** | Encapsulate all SQLAlchemy queries; return domain objects, not raw rows. | Models |
| **Models** | SQLAlchemy ORM table definitions and relationships. | — |
| **Schemas** | Pydantic models for validation and serialization; ORM models are never exposed directly over the API. | — |

This lets, for example, the scoring rule be unit-tested by mocking the repository — no FastAPI app or real database required.

---

## 4. Frontend — Feature-Based Architecture (No External State/Animation Libraries)

```mermaid
graph LR
    subgraph "src/"
        App[app/ — routing, providers, layout shells]
        Features[features/ — auth, sessions, questions, live-quiz, reports, admin]
        Shared[shared/ — ui components, hooks, utils, types]
        ServicesL[services/ — typed fetch client, ws client]
    end
    App --> Features
    Features --> Shared
    Features --> ServicesL
```

Full tree in [Folder Structure](03-folder-structure.md). Because the stack intentionally excludes a data-fetching/cache library, an animation library, and a global state library, each of those concerns is handled with a small, explicit in-house pattern instead of a third-party dependency:

| Concern | Approach (given the allowed stack only) |
|---|---|
| **Server state** (sessions, questions, reports) | A thin `useApi<T>()` hook wraps `fetch`, returning `{ data, error, loading, refetch }`. Each feature's `api.ts` exposes typed functions (`getSessions()`, `createSession()`, ...) built on a shared `httpClient` (adds the JWT header, handles 401 → refresh-token retry once, centralizes error shape). No implicit caching — components request what they need on mount/action, which is appropriate at this app's read/write volume. |
| **Live session state** (current question, live tally, leaderboard) | A dedicated `useLiveSession(sessionId)` hook owns one native `WebSocket` connection and exposes the latest event payloads via React state, distributed through a small `LiveSessionContext` to the Live Quiz Screen and its children. Push-based by nature, so it is intentionally separate from the request/response `useApi` pattern. |
| **Local/UI state** | Component-local `useState`/`useReducer` for forms, modals, wizard steps. No global store is introduced — the app doesn't have enough cross-cutting client state to justify one. |
| **Motion/polish** | Tailwind's `transition-*`, `duration-*`, `ease-*`, and custom `@keyframes` (registered in `tailwind.config.ts`) drive hover states, panel transitions, and the timer/score animations on the Live Quiz Screen — no animation library needed for the target interactions. |

---

## 5. Real-Time Communication Design

- One WebSocket endpoint per session: `/ws/sessions/{session_id}`.
- A server-side **ConnectionManager** service tracks active sockets per session (in-memory `dict[session_id, set[WebSocket]]`), tagging each connection with its role (presenter vs. participant) and identity.
- Events are typed JSON envelopes: `{ "type": "question_started", "payload": {...} }`. Full event catalog in [API Design §7](05-api-design.md#7-websocket-events).
- Single-process, in-memory connection tracking is sufficient at the target concurrency (NFR-PERF-01); the ConnectionManager sits behind a small interface so a future move to a shared broker (e.g., Redis Pub/Sub) for multi-instance scaling is additive, not a rewrite.

### Sequence Diagram — Live Question Round-Trip

```mermaid
sequenceDiagram
    participant P as Presenter (Browser)
    participant WS as WebSocket Gateway (FastAPI)
    participant SVC as Session Service
    participant DB as PostgreSQL
    participant A as Participant (Browser)

    P->>WS: next_question(session_id)
    WS->>SVC: advance_question()
    SVC->>DB: fetch next Question
    SVC-->>WS: question payload
    WS-->>A: broadcast question_started
    A->>WS: submit_response(answer)
    WS->>SVC: record_response()
    SVC->>DB: insert Response, update score
    SVC-->>WS: response_ack + updated tally
    WS-->>P: response_update (live counts)
    P->>WS: close_question()
    WS->>SVC: finalize_question()
    SVC->>DB: compute leaderboard
    SVC-->>WS: leaderboard
    WS-->>A: leaderboard_update
    WS-->>P: leaderboard_update
```

---

## 6. AI Integration Design

```mermaid
graph LR
    SVC[AI Service] -->|1. Build structured prompt +<br/>JSON schema instructions| PROMPT[Prompt Builder]
    PROMPT -->|2. Call| GEMINI[Google Gemini API]
    GEMINI -->|3. Raw text/JSON response| PARSE[Response Parser +<br/>Pydantic Validator]
    PARSE -->|4. Valid structured Questions| DRAFT[Draft returned to Presenter for review]
    PARSE -->|4b. Invalid/malformed| ERR[Structured error + one retry]
```

- All Gemini calls happen **server-side only**; the API key never reaches the client bundle (NFR-SEC-05).
- Prompts request a strict JSON output shape; responses are parsed and validated against a Pydantic schema before ever reaching the client or database (FR-AI-05).
- PDF text extraction (e.g., via `pypdf`) happens before the Gemini call; extracted text is size-capped to control token cost.
- Nothing AI-generated is persisted automatically — it is always returned as a draft for explicit Presenter acceptance (FR-AI-03), which also avoids needing rollback/undo logic.

---

## 7. Deployment Architecture

```mermaid
graph TB
    subgraph "Docker Compose (single host)"
        FE[Frontend container<br/>Vite build served via Nginx]
        BE[Backend container<br/>FastAPI + Uvicorn]
        PG[(PostgreSQL container)]
    end
    Users((Users)) --> FE
    Users --> BE
    BE --> PG
    BE --> GeminiCloud[Gemini API - external]
```

- Local/dev: `docker-compose up` runs frontend, backend, and Postgres together.
- Schema migrations run via Alembic as an explicit one-off command (`alembic upgrade head`) on deploy — never inferred automatically at runtime (NFR-MAINT-03).
- Configuration (DB URL, JWT secret, Gemini API key, SMTP credentials) is externalized via `.env` files per environment, never committed.

---

## 8. Key Architectural Decisions

| Decision | Rationale |
|---|---|
| REST for CRUD, WebSocket only for live session events | Keeps the mental model simple: standard resources are standard REST; only genuinely push-based data (live question/leaderboard) uses sockets. |
| Hand-rolled `useApi` hook instead of a data-fetching library | The stack intentionally excludes one; a thin wrapper over `fetch` is enough at this app's scale and keeps every dependency traceable to an explicit requirement. |
| No global state library | Server state lives in `useApi`/`useLiveSession`; UI state is local. Nothing in the feature set needs cross-tree shared mutable state beyond that. |
| Tailwind-only motion | Covers all target interactions (hover, panel transitions, score/timer animation) without adding an animation dependency. |
| In-memory WebSocket connection manager (not Redis) | Target scale (NFR-PERF-01) doesn't require multi-instance fan-out yet; the interface is abstracted so a later swap is additive. |
| AI output always reviewed before persistence | Removes the need for complex undo/audit logic and protects data integrity against AI errors. |
| JWT (access + refresh) over server-side sessions | Stateless auth aligns with horizontal scalability (NFR-SCALE-01) and fits a decoupled SPA + API naturally. |
| Alembic for migrations | A companion tool to SQLAlchemy (not a competing framework), required to satisfy NFR-MAINT-03 without manual schema edits. |

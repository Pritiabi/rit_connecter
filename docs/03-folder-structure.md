# Folder Structure

## 1. Repository Root

```
rit-engage/
├── frontend/                  # React + TypeScript + Vite app
├── backend/                   # FastAPI app
├── docs/                      # This planning documentation
├── docker-compose.yml
├── .env.example
└── README.md
```

---

## 2. Frontend (`/frontend`)

No TanStack Query, no Framer Motion, no Redux/Zustand — see [Architecture §4](02-architecture.md#4-frontend--feature-based-architecture-no-external-stateanimation-libraries) for how those concerns are handled instead.

```
frontend/
├── public/
│   └── favicon, static assets
├── src/
│   ├── app/
│   │   ├── App.tsx                  # Root component, providers
│   │   ├── router.tsx               # React Router route definitions
│   │   ├── layouts/                 # AppShell, PresenterLayout, ParticipantLayout, AdminLayout
│   │   └── providers/               # AuthProvider, ThemeProvider
│   │
│   ├── features/
│   │   ├── auth/
│   │   │   ├── components/          # LoginForm, RegisterForm, ForgotPasswordForm, ResetPasswordForm
│   │   │   ├── hooks/                # useLogin, useRegister, useAuth
│   │   │   ├── api.ts                 # auth API calls (built on services/httpClient)
│   │   │   └── types.ts
│   │   │
│   │   ├── landing/
│   │   │   └── components/           # Hero, FeatureGrid, CTASection, Footer
│   │   │
│   │   ├── sessions/
│   │   │   ├── components/           # SessionCard, SessionForm, SessionList, StartSessionModal
│   │   │   ├── hooks/                # useSessions, useSession, useCreateSession, useStartSession
│   │   │   ├── api.ts
│   │   │   └── types.ts
│   │   │
│   │   ├── questions/
│   │   │   ├── components/           # QuestionEditor, QuestionTypePicker, QuestionBankBrowser
│   │   │   ├── hooks/                # useQuestionBank, useCreateQuestion
│   │   │   ├── api.ts
│   │   │   └── types.ts
│   │   │
│   │   ├── ai-generation/
│   │   │   ├── components/           # TopicQuizForm, PdfUploadForm, AiDraftReview
│   │   │   ├── hooks/                # useGenerateFromTopic, useGenerateFromPdf, useGenerateSummary
│   │   │   ├── api.ts
│   │   │   └── types.ts
│   │   │
│   │   ├── join/
│   │   │   ├── components/           # RoomCodeInput, QrScanner, DisplayNameForm
│   │   │   ├── hooks/                # useJoinSession
│   │   │   └── api.ts
│   │   │
│   │   ├── live-quiz/
│   │   │   ├── components/           # PresenterLiveControls, ParticipantAnswerCard,
│   │   │   │                         # question-types/ (Mcq, MultiSelect, TrueFalse,
│   │   │   │                         # Poll, WordCloud, Rating, OpenEnded, ShortAnswer)
│   │   │   ├── hooks/                # useLiveSession (native WebSocket state), useSubmitResponse
│   │   │   ├── ws-client.ts          # Thin native WebSocket connection wrapper
│   │   │   └── types.ts
│   │   │
│   │   ├── leaderboard/
│   │   │   └── components/           # LeaderboardList, RankBadge
│   │   │
│   │   ├── reports/
│   │   │   ├── components/           # AttendanceTable, ParticipationTable, ExportButtons, AiSummaryCard
│   │   │   ├── hooks/                # useSessionReport, useExportReport
│   │   │   └── api.ts
│   │   │
│   │   └── admin/
│   │       ├── components/           # UserTable, SessionOversightTable
│   │       ├── hooks/                # useUsers, useAdminSessions
│   │       └── api.ts
│   │
│   ├── shared/
│   │   ├── components/               # Button, Input, Modal, Card, Badge, Toast, Spinner,
│   │   │                             # EmptyState, PageHeader, Avatar
│   │   ├── hooks/                    # useApi (fetch wrapper), useDebounce, useMediaQuery
│   │   ├── utils/                    # formatDate, csvUtils, validators
│   │   └── types/                    # shared TS types/enums (QuestionType, SessionStatus, Role)
│   │
│   ├── services/
│   │   └── httpClient.ts             # fetch wrapper: base URL, JWT header injection,
│   │                                 # 401 → refresh-token retry, typed error shape
│   │
│   ├── styles/
│   │   └── index.css                 # Tailwind entry + design tokens + custom @keyframes
│   │
│   └── main.tsx
│
├── index.html
├── tailwind.config.ts
├── vite.config.ts
├── tsconfig.json
└── package.json
```

---

## 3. Backend (`/backend`)

```
backend/
├── app/
│   ├── main.py                        # FastAPI app instantiation, middleware, router mounting
│   ├── core/
│   │   ├── config.py                  # Pydantic Settings (env vars)
│   │   ├── security.py                # password hashing, JWT encode/decode
│   │   ├── dependencies.py            # get_current_user, require_role(), get_db
│   │   └── exceptions.py              # custom exception classes + global handlers
│   │
│   ├── models/                        # SQLAlchemy ORM models
│   │   ├── user.py
│   │   ├── session.py
│   │   ├── question.py
│   │   ├── question_bank.py
│   │   ├── participant.py
│   │   ├── response.py
│   │   └── base.py                    # Base, mixins (TimestampMixin, UUIDMixin)
│   │
│   ├── schemas/                       # Pydantic request/response schemas
│   │   ├── auth.py
│   │   ├── user.py
│   │   ├── session.py
│   │   ├── question.py
│   │   ├── participant.py
│   │   ├── response.py
│   │   ├── report.py
│   │   └── ai.py
│   │
│   ├── repositories/                  # Data access layer
│   │   ├── user_repository.py
│   │   ├── session_repository.py
│   │   ├── question_repository.py
│   │   ├── participant_repository.py
│   │   └── response_repository.py
│   │
│   ├── services/                      # Business logic layer
│   │   ├── auth_service.py
│   │   ├── session_service.py         # lifecycle, room code generation, QR
│   │   ├── question_service.py
│   │   ├── scoring_service.py
│   │   ├── live_session_manager.py    # WebSocket ConnectionManager + broadcast logic
│   │   ├── ai_service.py              # Gemini prompt orchestration + validation
│   │   ├── report_service.py          # aggregation + CSV/PDF generation
│   │   └── email_service.py           # password reset emails
│   │
│   ├── api/
│   │   └── v1/
│   │       ├── router.py              # aggregates all v1 routers
│   │       └── routers/
│   │           ├── auth.py
│   │           ├── users.py
│   │           ├── sessions.py
│   │           ├── questions.py
│   │           ├── question_banks.py
│   │           ├── join.py
│   │           ├── responses.py
│   │           ├── reports.py
│   │           ├── ai.py
│   │           ├── admin.py
│   │           └── ws.py              # WebSocket endpoint(s)
│   │
│   └── db/
│       ├── session.py                 # SQLAlchemy engine/session factory
│       └── init_db.py                 # seed Super Admin, etc.
│
├── alembic/
│   ├── versions/
│   └── env.py
├── alembic.ini
├── tests/
│   ├── unit/                          # service-layer tests (mocked repositories)
│   └── integration/                   # API tests (test DB)
├── requirements.txt
└── pyproject.toml
```

---

## 4. Naming & Organization Conventions
- **Frontend:** `PascalCase` for component files, `camelCase` for hooks/utils. One feature = one folder with its own `api.ts`/`types.ts`. No cross-feature imports except from `shared/` and `services/`.
- **Backend:** one router per resource; routers depend only on services (never directly on repositories or models); services depend only on repositories; repositories are the only layer importing SQLAlchemy models directly.
- **Tests mirror source structure** (`tests/unit/services/test_scoring_service.py` mirrors `app/services/scoring_service.py`).

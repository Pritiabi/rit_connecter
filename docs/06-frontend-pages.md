# Frontend Page Structure

Route conventions: `:param` = dynamic segment. **Access** column indicates the minimum role required (`Public` = no auth needed).

## 1. Public / Marketing

| Page | Route | Access | Purpose | Key Components |
|---|---|---|---|---|
| Landing Page | `/` | Public | Original, modern marketing page introducing RIT Engage — hero, feature highlights, how-it-works, CTA to sign up / join a session. | Hero, FeatureGrid, HowItWorksSteps, CTASection, Footer, Navbar |
| Login | `/login` | Public | Authenticate existing users. | LoginForm |
| Register | `/register` | Public | Create a Presenter or Participant account. | RegisterForm |
| Forgot Password | `/forgot-password` | Public | Request a reset email. | ForgotPasswordForm |
| Reset Password | `/reset-password/:token` | Public | Set a new password. | ResetPasswordForm |
| Join Session | `/join` | Public | Scan a QR code or enter a 6-digit room code, then set a display name. | QrScanner, RoomCodeInput, DisplayNameForm |
| Join via QR Deep-link | `/join/:joinCode` | Public | Pre-fills the code from a scanned QR URL, then continues into the same flow as `/join`. | RoomCodeInput (prefilled), DisplayNameForm |

## 2. Presenter

| Page | Route | Access | Purpose | Key Components |
|---|---|---|---|---|
| Presenter Dashboard | `/presenter` | Presenter | Overview of all sessions (Draft/Live/Ended), quick stats, "Create Session" CTA. | SessionList, SessionCard, StatsSummary, SearchFilterBar |
| Create / Edit Session | `/presenter/sessions/new`, `/presenter/sessions/:sessionId/edit` | Presenter (owner) | Author session metadata and question list; add manually, from Question Bank, or via AI. | SessionForm, QuestionListEditor, QuestionEditor, AiGenerateModal, QuestionBankPicker |
| Question Bank | `/presenter/question-bank` | Presenter | Browse/search/manage reusable questions. | QuestionBankBrowser, QuestionCard, QuestionEditor |
| Session Waiting Room | `/presenter/sessions/:sessionId/live/lobby` | Presenter (owner) | Shown right after Start — displays room code + QR + live join count before the first question begins. | RoomCodeDisplay, QrCodePanel, LiveParticipantCounter |
| Live Session Control | `/presenter/sessions/:sessionId/live` | Presenter (owner) | Main hosting screen: current question, live response tally/chart, Next/Close controls, mini-leaderboard. | PresenterLiveControls, LiveResultsChart, LeaderboardMini, ParticipantCounter |
| Reports Dashboard | `/presenter/sessions/:sessionId/reports` | Presenter (owner) | Tabs: Attendance, Participation, AI Summary; export actions. | AttendanceTable, ParticipationTable, AiSummaryCard, ExportButtons |
| Presenter Profile / Settings | `/presenter/settings` | Presenter | Update name/password. | ProfileForm |

## 3. Participant

| Page | Route | Access | Purpose | Key Components |
|---|---|---|---|---|
| Live Quiz Screen | `/play/:sessionId` | Participant (joined) | Core participation screen — renders the active question by type, submission control, immediate feedback state, waiting state between questions. | QuestionTypeRenderer (Mcq/MultiSelect/TrueFalse/Poll/WordCloud/Rating/OpenEnded/ShortAnswer), Timer, FeedbackOverlay |
| Live Leaderboard | in-place panel on the Live Quiz Screen (or `/play/:sessionId/leaderboard`) | Participant (joined) | Real-time rank/score view between questions. | LeaderboardList, RankBadge |
| Session Summary | `/play/:sessionId/summary` | Participant (joined) | Final screen after `session_ended` — final score/rank, thank-you state. | SummaryCard, FinalRankBadge |

## 4. Super Admin

| Page | Route | Access | Purpose | Key Components |
|---|---|---|---|---|
| Admin Overview | `/admin` | Super Admin | Platform snapshot: user/session counts and quick links into management pages. | PlatformStatsCards |
| User Management | `/admin/users` | Super Admin | Search/filter/paginate all users; activate/deactivate/delete. | UserTable, UserDetailDrawer |
| Session Oversight | `/admin/sessions` | Super Admin | Browse all sessions platform-wide with filters. | SessionOversightTable |

## 5. Shared / Cross-Cutting

| Element | Notes |
|---|---|
| 404 / Not Found | `*` catch-all route with a friendly "page not found" state and role-aware "go home" link. |
| Error Boundary | Global React error boundary rendering a graceful fallback instead of a blank screen. |
| Toast/Notification layer | App-wide toast host for success/error feedback (mounted once in `app/App.tsx`), built with plain component state + CSS transitions (no animation library). |
| Route Guards | `RequireAuth` / `RequireRole` wrapper components redirect unauthenticated or wrong-role users appropriately. |

## 6. Navigation Map

```mermaid
graph TD
    Landing[/ Landing] --> Login[/login]
    Landing --> Register[/register]
    Landing --> Join[/join]

    Login --> PDash[/presenter Dashboard]
    Register --> PDash

    PDash --> SessionEdit[/presenter/sessions/:id/edit]
    PDash --> QBank[/presenter/question-bank]
    SessionEdit --> Lobby[/presenter/sessions/:id/live/lobby]
    Lobby --> LiveControl[/presenter/sessions/:id/live]
    LiveControl --> Reports[/presenter/sessions/:id/reports]

    Join --> Play[/play/:sessionId]
    Play --> Summary[/play/:sessionId/summary]

    Login -->|role=super_admin| AdminOverview[/admin]
    AdminOverview --> AdminUsers[/admin/users]
    AdminOverview --> AdminSessions[/admin/sessions]
```

**Total MVP screens: 18** (7 Public/Auth-adjacent, 7 Presenter, 2–3 Participant depending on whether the Leaderboard ships as its own route, 3 Admin).

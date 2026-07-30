# Deployment Guide

Target stack: **Vercel** (frontend) + **Render** (backend) + **Neon** (PostgreSQL).

This document describes how to deploy RIT Connectors to that stack. Config
artifacts (`render.yaml`, `frontend/vercel.json`) are already in the repo so
the steps below are mostly "connect and set env vars" — **no deployment has
actually been performed**; this is preparation only.

---

## 1. Prerequisites

- A GitHub (or similar) remote with this repo pushed to it — both Vercel and
  Render deploy from a connected git repository.
- Accounts on [Neon](https://neon.tech), [Render](https://render.com), and
  [Vercel](https://vercel.com) (all have free tiers sufficient for a single
  college event).
- A Google Gemini API key (for AI quiz generation — optional; the app works
  without it, `POST /ai/*` endpoints just won't function).

---

## 2. Database — Neon PostgreSQL

1. Create a new Neon project. Note the connection string it gives you —
   it looks like:
   ```
   postgresql://<user>:<password>@<host>/<database>?sslmode=require
   ```
2. RIT Connectors uses the `psycopg2` driver, so convert the scheme:
   ```
   postgresql+psycopg2://<user>:<password>@<host>/<database>?sslmode=require
   ```
   This full string is your `DATABASE_URL`.
3. Neon databases sleep after inactivity on the free tier and wake on the
   first connection — the first request after idle time will be slower
   (a few seconds), which is fine for this app's usage pattern (admin sets
   up an event well before it starts).
4. No manual schema setup needed — the Render build step runs
   `alembic upgrade head` automatically (see `render.yaml`), which creates
   every table via the existing migration chain.

---

## 3. Backend — Render

**Option A — Blueprint (recommended):** In the Render dashboard, "New +" →
"Blueprint", point it at this repo. Render reads `render.yaml` at the repo
root and provisions the service described there (root directory `backend`,
build command `pip install -r requirements.txt && alembic upgrade head`,
start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`).

**Option B — Manual web service:** New Web Service → connect the repo → set
root directory to `backend` → same build/start commands as above → Python
runtime.

Either way, set these environment variables (Render's dashboard, not
committed anywhere):

| Variable | Value |
|---|---|
| `DATABASE_URL` | the Neon connection string from step 2 |
| `JWT_SECRET` | a long random string (`render.yaml` can auto-generate this) |
| `JWT_ALGORITHM` | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `720` |
| `GEMINI_API_KEY` | your Gemini key (or leave blank to disable AI generation) |
| `GEMINI_MODEL` | `gemini-flash-latest` |
| `FRONTEND_URL` | your Vercel URL, e.g. `https://rit-connectors.vercel.app` |
| `BACKEND_URL` | Render's own assigned URL, e.g. `https://rit-connectors-api.onrender.com` |
| `CORS_ORIGINS` | any *additional* allowed origins beyond `FRONTEND_URL` (comma-separated), e.g. a Vercel preview URL — leave blank otherwise |
| `MAX_UPLOAD_SIZE_MB` | `15` |
| `ENVIRONMENT` | `production` |
| `DEBUG` | `false` — **must** be false in production (see below) |

**Why `DEBUG=false` matters:** with `DEBUG=true`, an unhandled exception
re-raises into FastAPI's interactive traceback page instead of the clean
generic 500 response `app/main.py`'s exception handler returns — that page
can expose stack traces (and anything captured in local variables, e.g.
partial query data) to real users. Never run a public deployment with
`DEBUG=true`.

**Scaling constraint — read before changing instance count:** the
WebSocket connection registry (`app/websockets/manager.py`) is in-process
memory, not a shared store. This app is built for **one event at a time**,
which is also the deployment target here — do not enable multiple Render
instances or add `--workers N` to the start command. Either would split
traffic across processes with separate connection registries, so a
broadcast (e.g. `question_opened`) sent from the process handling the
admin's request might never reach a team connected to a different process.
Scaling beyond one process would require moving the connection registry to
a shared pub/sub (e.g. Redis) first — not implemented, and not needed at
this app's target scale (~150 teams in one event).

**Health check:** Render pings `GET /api/v1/health` (already implemented,
returns `{"status": "ok"}`) to know the service is up.

---

## 4. Frontend — Vercel

1. New Project → import the same repo → set **root directory** to
   `frontend`.
2. Vercel auto-detects the Vite framework preset; `frontend/vercel.json`
   pins the build command (`npm run build`) and output directory (`dist`)
   explicitly, and adds the SPA rewrite rule every path needs (this app
   uses `react-router-dom`'s `BrowserRouter`, so a hard refresh on e.g.
   `/admin/dashboard` needs to still serve `index.html`, not 404).
3. Set environment variables (Vercel dashboard → Settings → Environment
   Variables):

   | Variable | Value |
   |---|---|
   | `VITE_BACKEND_URL` | your Render backend URL, e.g. `https://rit-connectors-api.onrender.com` |
   | `VITE_WS_URL` | the same host with `wss://` instead of `https://`, e.g. `wss://rit-connectors-api.onrender.com` |

4. Deploy. Vercel gives you a `*.vercel.app` URL — that's the value to put
   in the backend's `FRONTEND_URL` env var (step 3), and CORS won't allow
   the frontend to reach the API until that's set correctly.

---

## 5. Post-deploy verification checklist

Once both are live, confirm the full loop works end to end:

- [ ] `GET https://<render-url>/api/v1/health` returns `{"status": "ok"}`
- [ ] Frontend loads at the Vercel URL with no console CORS errors
- [ ] Admin can register/log in (confirms `DATABASE_URL` + `JWT_SECRET` are correct)
- [ ] Creating an event generates a join code and QR code
- [ ] Opening the browser devtools Network tab, the admin dashboard's
      WebSocket connects to `wss://<render-url>/ws/events/{id}` with a 101
      response (confirms `VITE_WS_URL` and Render's WebSocket support are
      both working — Render supports WebSockets on all plans by default)
- [ ] A team can join via the QR code / join link from a second device or
      incognito window, and the admin dashboard's team list updates live
      (confirms the WS broadcast path end-to-end in the deployed environment)
- [ ] AI quiz generation works if `GEMINI_API_KEY` was set (skip if not configured)
- [ ] A quiz's CSV/PDF export downloads successfully (confirms PyMuPDF's
      font resources load correctly in Render's container — this app's PDF
      generation only uses the built-in Helvetica font, which requires no
      extra system fonts)

---

## 6. Environment variable reference

See `backend/.env.example` and `frontend/.env.example` for the authoritative
list with inline comments — this section is a quick summary only.

| Variable | Where | Purpose |
|---|---|---|
| `DATABASE_URL` | backend | PostgreSQL connection string (Neon in prod) |
| `JWT_SECRET` | backend | Signs admin access tokens — must be a long random value in prod |
| `JWT_ALGORITHM` | backend | `HS256` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | backend | JWT access token lifetime (default 720 = 12h) |
| `GEMINI_API_KEY` | backend | Google Gemini API key (server-side only) |
| `GEMINI_MODEL` | backend | Gemini model id |
| `FRONTEND_URL` | backend | Primary allowed CORS origin |
| `CORS_ORIGINS` | backend | Extra comma-separated CORS origins beyond `FRONTEND_URL` |
| `BACKEND_URL` | backend | Reference URL (used when building absolute links) |
| `MAX_UPLOAD_SIZE_MB` | backend | Document-upload size cap for AI generation |
| `ENVIRONMENT` | backend | `development` / `production` label |
| `DEBUG` | backend | Must be `false` in production |
| `VITE_BACKEND_URL` | frontend | REST API base URL |
| `VITE_WS_URL` | frontend | WebSocket base URL |

---

## 7. Rolling back / re-deploying

- **Backend:** Render re-runs the build command (including
  `alembic upgrade head`) on every deploy — migrations are additive and
  forward-only in this codebase (no destructive migration has been
  written), so redeploying an older commit is safe as long as it predates
  whichever migration you're rolling back past. There is no automated
  `alembic downgrade` step in the build; run it manually via Render's shell
  if a rollback ever needs to reverse a specific migration.
- **Frontend:** Vercel keeps every deployment and supports instant rollback
  to a previous build from its dashboard — no rebuild needed.

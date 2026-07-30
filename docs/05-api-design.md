# API Design

**Base URL:** `/api/v1`
**Auth:** Bearer JWT in `Authorization` header, except public endpoints noted `Public`.
**Format:** JSON; error envelope: `{ "error": { "code": "STRING", "message": "human readable" } }`
**Roles shorthand:** `SA` = Super Admin, `PR` = Presenter, `PA` = Participant (may be anonymous unless noted).

---

## 1. Authentication — `/auth`

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/auth/register` | Public | Register a new Presenter/Participant account. |
| POST | `/auth/login` | Public | Exchange email+password for access + refresh JWTs. |
| POST | `/auth/refresh` | Public (refresh token) | Exchange a valid refresh token for a new access token. |
| POST | `/auth/logout` | Any | Revoke the current refresh token. |
| POST | `/auth/forgot-password` | Public | Send password reset email if account exists (generic response either way). |
| POST | `/auth/reset-password` | Public (reset token) | Set a new password using a valid reset token. |
| GET | `/auth/me` | Any | Return the current authenticated user's profile. |

**Example — POST `/auth/login`**
```json
// Request
{ "email": "prof@rit.edu", "password": "••••••••" }
// Response 200
{ "access_token": "eyJ...", "refresh_token": "eyJ...", "token_type": "bearer",
  "user": { "id": "uuid", "name": "Prof. Rao", "email": "prof@rit.edu", "role": "presenter" } }
```

---

## 2. Sessions — `/sessions`

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/sessions` | PR | Create a new Draft session. |
| GET | `/sessions` | PR | List own sessions (filter: `status`, `q` search, pagination). |
| GET | `/sessions/{session_id}` | PR (owner) / PA (if joined) | Get session detail. |
| PATCH | `/sessions/{session_id}` | PR (owner) | Update title/description/settings/questions (Draft only). |
| DELETE | `/sessions/{session_id}` | PR (owner) | Delete a session. |
| POST | `/sessions/{session_id}/start` | PR (owner) | Transition Draft → Live; generates `join_code` + QR. |
| POST | `/sessions/{session_id}/end` | PR (owner) | Transition Live → Ended. |
| POST | `/sessions/{session_id}/next-question` | PR (owner) | Advance to next question (also emitted over WS). |
| POST | `/sessions/{session_id}/close-question` | PR (owner) | Close current question early / finalize on timeout. |
| GET | `/sessions/{session_id}/qr` | PR (owner) | Retrieve QR code image/URL for a Live session. |

---

## 3. Questions & Question Bank

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/sessions/{session_id}/questions` | PR (owner) | Add a question directly to a session. |
| GET | `/sessions/{session_id}/questions` | PR (owner) / PA (active question only, via WS) | List a session's questions (ordered). |
| PATCH | `/questions/{question_id}` | PR (owner) | Edit a question. |
| DELETE | `/questions/{question_id}` | PR (owner) | Remove a question. |
| POST | `/question-banks` | PR | Create a Question Bank. |
| GET | `/question-banks` | PR | List own banks. |
| GET | `/question-banks/{bank_id}` | PR (owner) | Get bank detail + its questions (search/filter by `type`, `q`). |
| PATCH | `/question-banks/{bank_id}` | PR (owner) | Edit bank metadata. |
| DELETE | `/question-banks/{bank_id}` | PR (owner) | Delete a bank. |
| POST | `/question-banks/{bank_id}/questions` | PR (owner) | Add a question to a bank. |
| POST | `/question-banks/{bank_id}/import` | PR (owner) | Copy selected bank question(s) into a target session. |

---

## 4. Join & Participation

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/join` | Public | Body: `{ "join_code": "123456", "display_name": "Aditi" }` → validates a Live session, creates a `Participant`, and returns a short-lived **participant token** for WS auth. |
| GET | `/join/{join_code}` | Public | Pre-check a code's validity (used for the QR deep-link landing page). |
| GET | `/participant/session/{session_id}/state` | PA | Fetch current session state on reconnect (current question, own score) — supports NFR-AVAIL-01. |

**Example — POST `/join`**
```json
// Response 200
{ "participant_token": "eyJ...", "session": { "id": "uuid", "title": "Intro to DBMS", "status": "live" },
  "participant": { "id": "uuid", "display_name": "Aditi", "score": 0 } }
```

---

## 5. Responses

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/questions/{question_id}/responses` | PA | Submit an answer for the currently active question (also mirrored over WS for lower latency; REST kept as a reliable fallback). |
| GET | `/questions/{question_id}/responses/summary` | PR (owner) | Aggregated tally (counts per option / word-cloud terms / rating distribution) for the Presenter's live view. |

---

## 6. AI — `/ai`

| Method | Path | Auth | Description |
|---|---|---|---|
| POST | `/ai/generate-quiz-from-topic` | PR | Body: `{ "topic": str, "question_count": int, "types": [str], "difficulty": str }` → returns draft `Question[]` (not persisted). |
| POST | `/ai/generate-quiz-from-pdf` | PR | Multipart upload (PDF) + generation params → returns draft `Question[]`. |
| POST | `/ai/sessions/{session_id}/generate-summary` | PR (owner) | Requires session status = Ended → generates and persists a `SessionSummary`. |
| GET | `/ai/sessions/{session_id}/summary` | PR (owner) | Retrieve a previously generated summary. |

---

## 7. Reports — `/sessions/{session_id}/reports`

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/sessions/{session_id}/reports/attendance` | PR (owner) | Join/leave times, roster. |
| GET | `/sessions/{session_id}/reports/participation` | PR (owner) | Per-participant answer/score breakdown. |
| GET | `/sessions/{session_id}/reports/export.csv` | PR (owner) | Streamed CSV download (`?type=participation\|attendance`). |
| GET | `/sessions/{session_id}/reports/export.pdf` | PR (owner) | Generated PDF download (`?type=participation\|attendance`). |

---

## 8. Admin — `/admin`

| Method | Path | Auth | Description |
|---|---|---|---|
| GET | `/admin/users` | SA | List/search all users (filter: role, is_active, q). |
| PATCH | `/admin/users/{user_id}` | SA | Activate/deactivate a user. |
| DELETE | `/admin/users/{user_id}` | SA | Delete a user account. |
| GET | `/admin/sessions` | SA | List all sessions platform-wide (filter: status, presenter, date range). |

---

## 9. WebSocket Events

**Endpoint:** `wss://.../ws/sessions/{session_id}?token={jwt_or_participant_token}`

One socket connection per client; role (`presenter` | `participant`) is derived from the token. Envelope shape: `{ "type": "<event>", "payload": {...} }`.

### 9.1 Client → Server
| Type | Sent by | Payload | Description |
|---|---|---|---|
| `next_question` | Presenter | `{}` | Advance to the next question. |
| `close_question` | Presenter | `{ "question_id" }` | Close the active question early. |
| `submit_response` | Participant | `{ "question_id", "answer_data" }` | Submit an answer (mirrors REST endpoint for real-time latency). |
| `ping` | Any | `{}` | Keepalive. |

### 9.2 Server → Client
| Type | Sent to | Payload | Description |
|---|---|---|---|
| `participant_joined` | Presenter | `{ "participant": {...}, "total_count" }` | A new participant joined. |
| `participant_left` | Presenter | `{ "participant_id", "total_count" }` | A participant disconnected. |
| `question_started` | All | `{ "question": {...}, "time_limit_seconds", "started_at" }` | New active question broadcast. |
| `response_update` | Presenter | `{ "question_id", "tally": {...}, "response_count" }` | Live aggregate as answers arrive. |
| `response_ack` | Submitting participant | `{ "question_id", "is_correct", "points_awarded", "correct_answer" }` | Immediate personal feedback. |
| `question_ended` | All | `{ "question_id", "final_tally": {...} }` | Question closed; final results. |
| `leaderboard_update` | All | `{ "leaderboard": [{ "participant_id", "display_name", "score", "rank" }] }` | Updated rankings. |
| `session_ended` | All | `{ "session_id", "ended_at" }` | Session concluded; clients redirect to summary/reports. |
| `error` | Target client | `{ "code", "message" }` | e.g., "already answered", "question closed". |

---

## 10. Standard Error Codes

| HTTP Status | code | Meaning |
|---|---|---|
| 400 | `VALIDATION_ERROR` | Request body failed schema validation. |
| 401 | `UNAUTHENTICATED` | Missing/invalid/expired token. |
| 403 | `FORBIDDEN` | Authenticated but lacks required role/ownership. |
| 404 | `NOT_FOUND` | Resource does not exist or isn't visible to this user. |
| 409 | `CONFLICT` | e.g., duplicate response submission, email already registered. |
| 422 | `UNPROCESSABLE` | Business rule violation (e.g., starting a session with 0 questions). |
| 429 | `RATE_LIMITED` | Too many requests to a throttled endpoint (auth, AI). |
| 502 | `AI_PROVIDER_ERROR` | Gemini API call failed or returned unparseable output. |
| 500 | `INTERNAL_ERROR` | Unhandled server error (generic message only; details logged server-side). |

## 11. Pagination Convention
List endpoints accept `?page=1&page_size=20` and return:
```json
{ "items": [...], "page": 1, "page_size": 20, "total": 137, "total_pages": 7 }
```

## 12. Versioning
All routes are prefixed `/api/v1`. Breaking changes would ship under `/api/v2` rather than mutating v1 in place — not expected within this project's scope, but documented for completeness.

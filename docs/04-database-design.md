# Database Design

**Engine:** PostgreSQL 15+ | **ORM:** SQLAlchemy | **Migrations:** Alembic
**Primary keys:** UUID (v4) for all tables — avoids sequential-ID enumeration and simplifies future distributed scenarios.

---

## 1. Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ SESSIONS : "presents"
    USERS ||--o{ QUESTION_BANKS : "owns"
    USERS ||--o{ PARTICIPANTS : "may authenticate as"
    SESSIONS ||--o{ QUESTIONS : "contains"
    SESSIONS ||--o{ PARTICIPANTS : "has"
    SESSIONS ||--o{ AI_GENERATIONS : "logs"
    SESSIONS ||--o| SESSION_SUMMARIES : "has"
    QUESTION_BANKS ||--o{ QUESTIONS : "stores"
    QUESTIONS ||--o{ RESPONSES : "receives"
    PARTICIPANTS ||--o{ RESPONSES : "submits"

    USERS {
        uuid id PK
        string name
        string email UK
        string password_hash
        enum role
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    SESSIONS {
        uuid id PK
        uuid presenter_id FK
        string title
        string description
        enum status
        string join_code UK
        string qr_code_url
        jsonb settings
        timestamp started_at
        timestamp ended_at
        timestamp created_at
        timestamp updated_at
    }

    QUESTION_BANKS {
        uuid id PK
        uuid presenter_id FK
        string title
        string description
        timestamp created_at
    }

    QUESTIONS {
        uuid id PK
        uuid session_id FK "nullable"
        uuid question_bank_id FK "nullable"
        enum type
        string text
        jsonb options
        jsonb correct_answers
        int points
        int time_limit_seconds
        int order_index
        timestamp created_at
    }

    PARTICIPANTS {
        uuid id PK
        uuid session_id FK
        uuid user_id FK "nullable"
        string display_name
        boolean is_anonymous
        int score
        timestamp joined_at
        timestamp left_at
    }

    RESPONSES {
        uuid id PK
        uuid question_id FK
        uuid participant_id FK
        jsonb answer_data
        boolean is_correct
        int points_awarded
        int response_time_ms
        timestamp submitted_at
    }

    AI_GENERATIONS {
        uuid id PK
        uuid presenter_id FK
        uuid session_id FK "nullable"
        enum generation_type
        jsonb input_meta
        jsonb output
        timestamp created_at
    }

    SESSION_SUMMARIES {
        uuid id PK
        uuid session_id FK
        text summary_text
        jsonb key_insights
        timestamp generated_at
    }
```

---

## 2. Table Definitions

### 2.1 `users`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK, default `gen_random_uuid()` |
| name | VARCHAR(120) | NOT NULL |
| email | VARCHAR(255) | NOT NULL, UNIQUE, indexed |
| password_hash | VARCHAR(255) | NOT NULL |
| role | ENUM(`super_admin`, `presenter`, `participant`) | NOT NULL, default `presenter` |
| is_active | BOOLEAN | NOT NULL, default `true` |
| created_at | TIMESTAMPTZ | NOT NULL, default `now()` |
| updated_at | TIMESTAMPTZ | NOT NULL, default `now()`, on update `now()` |

> An anonymous Participant (FR-AUTH-08) never creates a `users` row — it exists only as a `participants` row with `user_id = NULL`.

### 2.2 `password_reset_tokens`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| user_id | UUID | FK → users.id, NOT NULL |
| token_hash | VARCHAR(255) | NOT NULL, UNIQUE |
| expires_at | TIMESTAMPTZ | NOT NULL |
| used_at | TIMESTAMPTZ | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL, default `now()` |

### 2.3 `sessions`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| presenter_id | UUID | FK → users.id, NOT NULL, indexed |
| title | VARCHAR(200) | NOT NULL |
| description | TEXT | NULLABLE |
| status | ENUM(`draft`, `live`, `ended`) | NOT NULL, default `draft`, indexed |
| join_code | VARCHAR(6) | UNIQUE, NULLABLE (assigned on start), partial index WHERE status='live' |
| qr_code_url | VARCHAR(500) | NULLABLE |
| settings | JSONB | NOT NULL, default `{}` — e.g. `{ "shuffle_questions": false, "show_leaderboard": true, "allow_anonymous": true }` |
| started_at | TIMESTAMPTZ | NULLABLE |
| ended_at | TIMESTAMPTZ | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL, default `now()` |
| updated_at | TIMESTAMPTZ | NOT NULL, default `now()` |

### 2.4 `question_banks`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| presenter_id | UUID | FK → users.id, NOT NULL, indexed |
| title | VARCHAR(200) | NOT NULL |
| description | TEXT | NULLABLE |
| created_at | TIMESTAMPTZ | NOT NULL, default `now()` |

### 2.5 `questions`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| session_id | UUID | FK → sessions.id, NULLABLE, indexed |
| question_bank_id | UUID | FK → question_banks.id, NULLABLE, indexed |
| type | ENUM(`mcq`, `multi_select`, `true_false`, `poll`, `word_cloud`, `rating`, `open_ended`, `short_answer`) | NOT NULL |
| text | TEXT | NOT NULL |
| options | JSONB | NULLABLE — e.g. `[{"id":"a","label":"Paris"}, ...]` for choice-based types; `{min:1,max:5}` for rating |
| correct_answers | JSONB | NULLABLE — e.g. `["a"]` or `["a","c"]`; NULL for non-scored types |
| points | INTEGER | NOT NULL, default `0` |
| time_limit_seconds | INTEGER | NULLABLE (NULL = no limit) |
| order_index | INTEGER | NOT NULL, default `0` |
| created_at | TIMESTAMPTZ | NOT NULL, default `now()` |

> Importing a Question Bank entry into a Session copies it into a new row with `session_id` set, leaving the bank original untouched — avoids shared-mutable-state bugs between the bank copy and any session-specific edits.

### 2.6 `participants`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| session_id | UUID | FK → sessions.id, NOT NULL, indexed |
| user_id | UUID | FK → users.id, NULLABLE (NULL = anonymous) |
| display_name | VARCHAR(60) | NOT NULL |
| is_anonymous | BOOLEAN | NOT NULL, default `true` |
| score | INTEGER | NOT NULL, default `0` |
| joined_at | TIMESTAMPTZ | NOT NULL, default `now()` |
| left_at | TIMESTAMPTZ | NULLABLE |

Unique constraint: (`session_id`, `user_id`) where `user_id IS NOT NULL` — an authenticated user can only join a given session once.

### 2.7 `responses`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| question_id | UUID | FK → questions.id, NOT NULL, indexed |
| participant_id | UUID | FK → participants.id, NOT NULL, indexed |
| answer_data | JSONB | NOT NULL — shape depends on question type (selected option ids, free text, rating value, word-cloud tokens) |
| is_correct | BOOLEAN | NULLABLE (NULL for non-scored types) |
| points_awarded | INTEGER | NOT NULL, default `0` |
| response_time_ms | INTEGER | NULLABLE |
| submitted_at | TIMESTAMPTZ | NOT NULL, default `now()` |

Unique constraint: (`question_id`, `participant_id`) — enforces "one response per participant per question" at the DB level (FR-PART-07), not just in application logic.

### 2.8 `ai_generations`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| presenter_id | UUID | FK → users.id, NOT NULL |
| session_id | UUID | FK → sessions.id, NULLABLE |
| generation_type | ENUM(`topic_to_quiz`, `pdf_to_quiz`, `session_summary`) | NOT NULL |
| input_meta | JSONB | NOT NULL — e.g. `{"topic":"Photosynthesis","count":5}` or `{"filename":"lecture.pdf","pages":12}` (never stores raw PDF bytes) |
| output | JSONB | NOT NULL — the generated draft returned to the client, kept for audit/history |
| created_at | TIMESTAMPTZ | NOT NULL, default `now()` |

### 2.9 `session_summaries`
| Column | Type | Constraints |
|---|---|---|
| id | UUID | PK |
| session_id | UUID | FK → sessions.id, NOT NULL, UNIQUE |
| summary_text | TEXT | NOT NULL |
| key_insights | JSONB | NULLABLE — structured bullet points/themes |
| generated_at | TIMESTAMPTZ | NOT NULL, default `now()` |

---

## 3. Indexing Strategy
| Table | Index | Purpose |
|---|---|---|
| users | UNIQUE(email) | Login lookup, uniqueness |
| sessions | UNIQUE(join_code) partial WHERE status='live' | Fast, collision-safe room-code lookup during join |
| sessions | (presenter_id, status) | Dashboard listing/filtering |
| questions | (session_id, order_index) | Ordered question retrieval for a session |
| questions | (question_bank_id) | Question bank browsing |
| participants | (session_id) | Live roster / leaderboard queries |
| responses | UNIQUE(question_id, participant_id) | Duplicate-submission prevention + fast lookup |
| responses | (question_id) | Live tally aggregation |

## 4. Data Integrity Notes
- Foreign keys use `ON DELETE CASCADE` from `sessions` → `questions`/`participants`/`ai_generations`/`session_summaries`, and from `questions`/`participants` → `responses`, so deleting a Session (FR-PRES-04) cleanly removes its dependent data.
- `question_bank_id` FK uses `ON DELETE SET NULL` on `questions` — deleting a bank entry should not delete questions already copied into past sessions.
- Scoring fields (`is_correct`, `points_awarded`) are computed and stored at submission time, not recomputed on read, so historical reports remain stable even if question metadata is edited later.
- Alembic migrations are the only sanctioned way to alter schema (NFR-MAINT-03); `alembic revision --autogenerate` is reviewed manually before applying.

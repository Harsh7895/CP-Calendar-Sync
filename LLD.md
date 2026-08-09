# Low-Level Design — CP Calendar Sync

Companion to [`HLD.md`](HLD.md). Covers database schema, API contract, provider interface, and the sync/dedup algorithm in implementation-level detail.

## 1. Database Schema (PostgreSQL)

```
users
──────────────────────────────
id                          UUID PK
google_id                   VARCHAR(64)  UNIQUE, NOT NULL
email                       VARCHAR(320) UNIQUE, NOT NULL
name                        VARCHAR(255)
picture_url                 VARCHAR(1024)
timezone                    VARCHAR(64)  DEFAULT 'UTC'
google_refresh_token_encrypted  VARCHAR(2048)   -- Fernet ciphertext, never returned by any API
google_access_token_encrypted   VARCHAR(2048)   -- Fernet ciphertext, refreshed transparently
google_token_expiry         VARCHAR(64)
is_active                   BOOLEAN DEFAULT true
created_at / updated_at     TIMESTAMPTZ

platforms
──────────────────────────────
id            UUID PK
key           VARCHAR(32) UNIQUE   -- "codeforces" | "leetcode" | "atcoder" | "codechef"
name          VARCHAR(64)
is_active     BOOLEAN              -- false for not-yet-implemented platforms
created_at / updated_at

contests
──────────────────────────────
id                 UUID PK
platform_id        UUID FK → platforms.id
external_id        VARCHAR(128)     -- platform's own contest ID/slug
name               VARCHAR(512)
url                VARCHAR(1024)
start_time         TIMESTAMPTZ
end_time           TIMESTAMPTZ
duration_seconds   INTEGER
status             ENUM(upcoming, running, finished, cancelled)
contest_type       ENUM(rated, unrated, educational, unknown)
raw_data           JSONB            -- full provider payload, for debugging/future fields
last_synced_at     TIMESTAMPTZ
created_at / updated_at
UNIQUE (platform_id, external_id)   -- ← primary anti-duplicate constraint for ingestion

user_platforms
──────────────────────────────
id            UUID PK
user_id       UUID FK → users.id
platform_id   UUID FK → platforms.id
enabled       BOOLEAN
UNIQUE (user_id, platform_id)

user_settings
──────────────────────────────
id                       UUID PK
user_id                  UUID FK → users.id, UNIQUE (1:1)
target_calendar_id       VARCHAR(255) DEFAULT 'primary'
target_calendar_name     VARCHAR(255)
event_color_id           VARCHAR(8)          -- Google Calendar colorId
reminder_minutes         JSONB   e.g. [30, 60]
contest_types_enabled    JSONB   e.g. ["rated","unrated","educational","unknown"]
auto_sync_enabled        BOOLEAN DEFAULT true
sync_only_future         BOOLEAN DEFAULT true
min_duration_minutes     INTEGER DEFAULT 0
prep_block_minutes       INTEGER NULLABLE    -- null = disabled
review_block_minutes     INTEGER NULLABLE    -- null = disabled

calendar_events
──────────────────────────────
id                UUID PK
user_id           UUID FK → users.id
contest_id        UUID FK → contests.id
google_event_id   VARCHAR(255)        -- ← the field Plan.txt calls out as critical
calendar_id       VARCHAR(255)
event_type        ENUM(contest, prep, review)
status            ENUM(active, cancelled, error)
error_message     VARCHAR(1024)
created_at / updated_at
UNIQUE (user_id, contest_id, event_type)  -- ← primary anti-duplicate constraint for calendar sync

sync_logs
──────────────────────────────
id                    UUID PK
user_id               UUID FK → users.id, NULLABLE   -- null for platform-level ingestion runs
platform_id           UUID FK → platforms.id, NULLABLE  -- null for user-level calendar sync runs
started_at / finished_at   TIMESTAMPTZ
status                ENUM(success, partial, failed, running)
contests_created / contests_updated / contests_cancelled   INTEGER
error_message         VARCHAR(2048)
```

**ER relationships**: `users 1─N user_platforms N─1 platforms`; `platforms 1─N contests`; `users 1─N calendar_events N─1 contests`; `users 1─1 user_settings`.

## 2. Provider Interface (`app/providers/base.py`)

```python
@dataclass
class NormalizedContest:
    external_id: str
    name: str
    url: str | None
    start_time: datetime        # tz-aware, UTC
    duration_seconds: int
    contest_type: str           # "rated" | "unrated" | "educational" | "unknown"
    raw: dict

class ContestProvider(ABC):
    platform_key: str
    platform_name: str

    @abstractmethod
    def fetch_upcoming(self) -> list[NormalizedContest]: ...
```

| Provider | Source | Stability |
|---|---|---|
| `CodeforcesProvider` | `GET https://codeforces.com/api/contest.list` (official, documented) | Stable. Filters `phase == "BEFORE"`. Contest type inferred from name (`"Educational"` → educational, `"Fools"/"Unrated"` → unrated, else rated). |
| `LeetcodeProvider` | `GET https://leetcode.com/contest/api/list/` (unofficial, used by LeetCode's own frontend) | **Fragile by design** — wrapped in try/except, logs a warning and returns `[]` on any failure instead of raising, so one broken scrape never takes down the rest of the sync run (see HLD §6). |
| `AtCoderProvider` / `CodeChefProvider` | Not implemented | Registered in `PROVIDER_REGISTRY` and `platforms.is_active=false` so enabling them later is a one-file change, no schema/API change. |

`PROVIDER_REGISTRY: dict[str, type[ContestProvider]]` in `app/providers/__init__.py` maps `platform.key → ProviderClass`, looked up at ingestion time — this is the seam that keeps `ContestIngestionResult`/`sync_user_calendar` platform-agnostic.

## 3. API Contract

All endpoints are prefixed `/api/v1`. Auth endpoints aside, every route requires the `cpcal_session` httpOnly cookie (enforced by the `get_current_user` FastAPI dependency).

| Method | Path | Purpose |
|---|---|---|
| GET | `/auth/google/login` | Redirect to Google's consent screen; sets short-lived `cpcal_oauth_state` cookie. |
| GET | `/auth/google/callback` | Exchanges `code` for tokens, upserts `User` + default `UserSettings`, issues session/refresh JWT cookies, redirects to `/dashboard`. |
| POST | `/auth/logout` | Clears session cookies. |
| GET | `/auth/me` | Current user profile. |
| GET | `/platforms` | All platforms (including inactive, for UI "coming soon" display). |
| GET | `/platforms/me` | Current user's enabled/disabled platforms. |
| PUT | `/platforms/me` | Body `{"platforms": {"codeforces": true, "leetcode": false}}` — upserts `user_platforms`. |
| GET | `/contests?platform=&upcoming_only=` | Contests already ingested into the DB. |
| POST | `/contests/preview` | Body `{"platform_keys": [...]}` — fetches **live** from providers, no DB write; powers the dashboard's "Preview Contests" button. |
| GET | `/settings` / PUT `/settings` | Get/update `UserSettings` (creates a default row on first access). |
| GET | `/calendar/list` | User's Google calendars (id/summary/primary), via `GoogleCalendarClient.list_calendars`. |
| GET | `/calendar/events` | This user's `calendar_events`, joined with contest info. |
| DELETE | `/calendar/events/{id}` | Deletes the Google Calendar event and marks the row `cancelled` ("unsync" action in the UI). |
| POST | `/sync/run` | Enqueues `sync_user_now_task`, returns `{"task_id": ...}`. |
| GET | `/sync/status/{task_id}` | Polls Celery `AsyncResult` state (`PENDING`/`STARTED`/`SUCCESS`/`FAILURE`). |
| GET | `/sync/logs` | Last 20 `sync_logs` rows for this user. |
| GET | `/healthz` | Liveness probe (no auth). |

Interactive OpenAPI/Swagger docs are auto-generated at `/docs` (FastAPI default).

## 4. Background Jobs (`app/workers/`)

| Task | Trigger | What it does |
|---|---|---|
| `fetch_contests_all_platforms_task` | Celery beat, every `CONTEST_FETCH_INTERVAL_SECONDS` (default 900s) | For each active `Platform`, calls `ingest_platform_contests` (§5.1) and writes a `SyncLog(platform_id=..., user_id=None)`. |
| `sync_all_user_calendars_task` | Celery beat, every `CALENDAR_SYNC_INTERVAL_SECONDS` (default 900s) | For each active `User`, calls `sync_user_calendar` (§5.2) and writes a `SyncLog(user_id=..., platform_id=None)`. |
| `sync_user_now_task(user_id)` | `POST /sync/run` | Same as above for a single user, synchronously awaited by the polling `/sync/status/{task_id}` endpoint. Retries once (`countdown=10s`) on unexpected exceptions. |

Celery's default worker pool is synchronous (prefork), while the FastAPI app and all service functions are `async`. Each task wraps its async service call in `asyncio.run(...)` (`app/workers/tasks.py::_run`) rather than duplicating sync/async logic — one event loop per task execution, using the same `AsyncSessionLocal` as the API process against the same Postgres instance.

## 5. Core Algorithms

### 5.1 Contest ingestion (`app/services/contest_ingestion.py::ingest_platform_contests`)

```
fetched = provider.fetch_upcoming()
fetched_ids = {c.external_id for c in fetched}
existing = { c.external_id: c for c in Contest WHERE platform_id=X AND start_time > now }

for normalized in fetched:
    if normalized.external_id not in existing:
        INSERT Contest(status=upcoming, ...)              # new contest announced
    elif existing[...] differs (name/start_time/duration/status):
        UPDATE existing row in place, status=upcoming       # reschedule / detail change
    existing[...].last_synced_at = now                      # touched this run either way

for external_id in existing not in fetched_ids:
    existing[external_id].status = CANCELLED                # disappeared from source ⇒ treat as cancelled
```

Only contests with `start_time > now` are loaded into the diff set — finished contests are left untouched (no risk of a past contest being "cancelled" just because the provider stopped listing it).

### 5.2 Calendar sync (`app/services/calendar_sync.py::sync_user_calendar`)

```
settings = UserSettings for user            # bail out if missing or Google not connected
enabled_platform_ids = UserPlatform WHERE user_id=X AND enabled=true
contests = Contest WHERE platform_id IN enabled_platform_ids
existing_events = { (contest_id, event_type): CalendarEvent } for this user & these contests

for contest in contests:
    wants = contest.status == UPCOMING
            AND contest.contest_type IN settings.contest_types_enabled
            AND contest.duration_seconds >= settings.min_duration_minutes * 60

    blocks = [(CONTEST, contest.start_time, contest.end_time)]
    if wants and settings.prep_block_minutes:   blocks += [(PREP,   start-prep_minutes,  start)]
    if wants and settings.review_block_minutes: blocks += [(REVIEW, end,                 end+review_minutes)]

    for (event_type, start, end) in blocks (only when wants=true):
        existing = existing_events.get((contest.id, event_type))
        if existing is None or existing.status != ACTIVE:
            google_event_id = GoogleCalendarClient.create_event(...)
            upsert CalendarEvent(google_event_id, status=ACTIVE)
        else:
            GoogleCalendarClient.update_event(existing.google_event_id, ...)

    for event_type in (CONTEST, PREP, REVIEW):
        existing = existing_events.get((contest.id, event_type))
        if existing is ACTIVE and (not wants or event_type not requested this run):
            GoogleCalendarClient.delete_event(existing.google_event_id)
            existing.status = CANCELLED
```

**Why this can't create duplicates** (the exact concern `Plan.txt` calls out): the unique key for "does a Google event already exist for this contest+block-type?" is the DB row `(user_id, contest_id, event_type)`, not a re-query of Google. Before ever calling `events.insert`, the code checks `existing_events_by_key` built from `calendar_events`. A second run against unchanged contests finds `existing.status == ACTIVE` for every block and calls `events.patch` (idempotent) instead of `events.insert`.

Google API errors during create/update/delete are caught per-block: the failing block is marked `status=error` with `error_message`, and the loop continues to the next contest — one bad event never aborts the whole sync (ties to HLD §6).

### 5.3 Google token refresh (`app/services/google_calendar.py::GoogleCalendarClient`)

Wraps `google.oauth2.credentials.Credentials`. `_ensure_fresh()` checks `credentials.valid`; if expired, calls `credentials.refresh(GoogleAuthRequest())` using the stored (decrypted) `refresh_token`, then re-encrypts and persists the new `access_token`/`expiry` onto the `User` row before the caller's DB session commits — so a refresh during a Celery task is durable, not just in-memory for that run.

## 6. Frontend ↔ Backend Contract Notes

- All frontend requests use `fetch(..., { credentials: "include" })` (`frontend/src/lib/api.ts`) so the httpOnly session cookie is sent; backend CORS is configured with `allow_credentials=True` and an explicit origin allowlist (`CORS_ORIGINS`), not `*`.
- `middleware.ts` gates `/dashboard`, `/settings`, `/calendar` on the mere *presence* of the `cpcal_session` cookie (fast, no network call); actual validity is enforced server-side by every API call via `get_current_user`, so an expired/tampered cookie still fails safely at the API layer.
- `POST /contests/preview` intentionally returns synthetic `id`/`platform_id` UUIDs (rows don't exist in the DB yet) — the frontend never treats preview contest IDs as stable references; it only re-fetches real IDs from `/calendar/events` after a sync.

## 7. Testing Strategy

- `backend/tests/test_codeforces_provider.py` — contest-type inference is pure logic, unit-tested without network access.
- `backend/tests/test_security.py` — Fernet encrypt/decrypt round-trip and JWT encode/decode round-trip, guarding the two security-critical primitives.
- `backend/tests/test_calendar_sync_filters.py` — `_wants_block` filter logic (contest type + minimum duration) against in-memory model instances, no DB required.
- Provider network calls (`CodeforcesProvider.fetch_upcoming`, `LeetcodeProvider.fetch_upcoming`) and Google API calls are intentionally not unit-tested against live services; in a fuller test suite these would be covered with `httpx`/`googleapiclient` mocks (`respx` / `unittest.mock`) — flagged here rather than silently skipped.

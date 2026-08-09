# High-Level Design — CP Calendar Sync

## 1. Purpose & Scope

CP Calendar Sync connects a user's Google account to competitive-programming contest sources (Codeforces, LeetCode, and future platforms), and keeps a Google Calendar automatically up to date with contest events — creating, updating, and cancelling events as contests are scheduled, rescheduled, or cancelled upstream.

This document describes system-level architecture: components, data flow, and cross-cutting concerns (consistency, reliability, security, scalability). For schema/API/algorithm detail, see [`LLD.md`](LLD.md).

## 2. Goals / Non-Goals

**Goals**
- Single Google OAuth login; user grants Calendar access once.
- Reliable, idempotent sync — no duplicate or orphaned calendar events, ever.
- Pluggable contest sources so adding a platform doesn't touch calendar/sync logic.
- Background automation with a manual override ("Sync now").

**Non-goals (v1)**
- Multi-tenant organizations / shared calendars / team roles (single-user-per-account model only).
- Contest rating/performance analytics (roadmap item, V2 in `Plan.txt`).
- Non-Google calendar providers (Outlook/CalDAV) — architecture allows it later behind the same Calendar-service seam, but not built.

## 3. System Context

```
                    ┌────────────────────────┐
                    │        Browser          │
                    │  (Next.js frontend)     │
                    └────────────┬────────────┘
                                 │ HTTPS (cookies: httpOnly JWT)
                                 ▼
                    ┌────────────────────────┐
                    │      FastAPI API        │
                    │  (backend/app/api/v1)   │
                    └───┬─────────┬───────────┘
                        │         │
           reads/writes │         │ enqueues jobs
                        ▼         ▼
              ┌─────────────┐  ┌─────────┐
              │ PostgreSQL  │  │  Redis  │◄──────────────┐
              │ (system of  │  │ (broker,│                │
              │  record)    │  │  cache, │                │
              └──────┬──────┘  │ rate-   │                │
                     ▲          │ limit)  │                │
                     │          └────┬────┘                │
                     │               │ dequeues              │
                     │               ▼                       │
                     │     ┌───────────────────┐             │
                     │     │  Celery worker(s)  │             │
                     └─────┤  + Celery beat     │─────────────┘
                           │  (scheduler)        │
                           └─────────┬───────────┘
                                     │
                    ┌────────────────┼─────────────────┐
                    ▼                ▼                 ▼
           ┌───────────────┐ ┌───────────────┐ ┌────────────────┐
           │ Codeforces API│ │ LeetCode data  │ │ Google Calendar │
           │ (official)    │ │ source(unoffic.)│ │      API        │
           └───────────────┘ └───────────────┘ └────────────────┘
```

## 4. Component Breakdown

| Component | Responsibility |
|---|---|
| **Next.js frontend** | Landing/login page, dashboard (platform picker + contest preview + manual sync), settings, synced-calendar view. Talks only to the FastAPI backend over HTTPS with credentials. |
| **FastAPI backend** | Auth (Google OAuth exchange, session JWT issuance), CRUD for platforms/settings/calendar-events, contest preview (on-demand, no DB write), sync trigger + status polling. Stateless — horizontally scalable behind a load balancer. |
| **PostgreSQL** | System of record: users, platforms, contests, per-user platform/settings, calendar_events (the join between a contest and the Google event it produced), sync_logs. |
| **Redis** | Celery broker + result backend; also usable for API rate limiting (slowapi) and short-lived OAuth state/nonce storage. |
| **Celery worker** | Executes background jobs: fetch contests from all active platforms, sync each user's calendar, run a specific user's sync on demand. |
| **Celery beat** | Cron-like scheduler; triggers `fetch_contests_all_platforms` and `sync_all_user_calendars` every N minutes (configurable, default 15). |
| **Contest providers** | One class per platform behind a common `ContestProvider` interface (`fetch_upcoming() -> list[NormalizedContest]`). Isolates platform-specific quirks (official API vs. unofficial scraping) from the rest of the system. |
| **Google Calendar service** | Wraps `google-api-python-client`; handles credential refresh and exposes `create_event` / `update_event` / `delete_event` / `list_calendars`. |

## 5. Key Data Flows

### 5.1 Onboarding / first sync

```
User → "Continue with Google" → Google consent screen (Calendar scopes)
     → callback with auth code → backend exchanges code for tokens
     → refresh_token encrypted + stored, session JWT issued (cookie)
     → user redirected to /dashboard
User → selects platforms → "Preview Contests" → live provider fetch (no DB write)
User → "Sync Contests" → user_platforms saved → Celery task enqueued
     → worker: for each enabled platform's contests, create Google Calendar events
     → calendar_events rows created (contest_id, google_event_id) → user sees them on /calendar
```

### 5.2 Automatic re-sync (steady state)

```
Celery beat (every 15 min)
   │
   ├─► fetch_contests_all_platforms
   │      for each active Platform:
   │        provider.fetch_upcoming()
   │        upsert into contests (new / changed / disappeared-from-source ⇒ cancelled)
   │
   └─► sync_all_user_calendars
          for each user with auto_sync_enabled:
            diff enabled contests against calendar_events
            NEW      → create Google event, insert calendar_events row
            UPDATED  → patch Google event
            CANCELLED / filtered out → delete Google event, mark row cancelled
```

The two jobs are decoupled: ingestion never talks to Google, and calendar sync never talks to a contest platform. This means a Codeforces outage can't block LeetCode users' calendar updates, and a Google API outage can't corrupt the contest catalog.

### 5.3 Duplicate prevention (the plan's core engineering concern)

Every `Contest` is uniquely keyed by `(platform_id, external_id)`. Every `CalendarEvent` is uniquely keyed by `(user_id, contest_id, event_type)` and stores the `google_event_id` returned by Google on creation. Re-running sync always looks up the existing row before deciding to create vs. patch vs. delete — so a second run against unchanged data is a no-op against the Google Calendar API (see `LLD.md` §5 for the exact algorithm).

## 6. Reliability & Failure Handling

- **Per-platform isolation**: `fetch_contests_all_platforms` iterates platforms independently and logs a `SyncLog` row per platform; one provider throwing (e.g., LeetCode's unofficial endpoint breaking) doesn't stop others.
- **Per-user isolation**: same pattern for calendar sync — one user's Google token expiring doesn't block others.
- **Retries**: provider HTTP calls use `tenacity` exponential backoff (3 attempts for Codeforces, 2 for LeetCode given it's expected to be flakier). The manual "sync now" Celery task retries once on unexpected exceptions.
- **Partial failure visibility**: `sync_logs` records created/updated/cancelled counts and `status` (`success` / `partial` / `failed`) per run, surfaced via `GET /api/v1/sync/logs`.
- **Idempotency over transactions**: rather than wrapping an entire multi-contest sync in one DB transaction (which would roll back valid work because of one bad contest), each contest/event decision is evaluated and persisted independently within the run; errors are captured on the specific `CalendarEvent` row (`status=error`, `error_message`) instead of aborting the whole sync.

## 7. Security

- OAuth: standard authorization-code flow with `state` CSRF protection (short-lived httpOnly cookie), `access_type=offline` + `prompt=consent` to guarantee a refresh token on first consent.
- Token storage: Google access/refresh tokens are Fernet-encrypted before being written to Postgres; the encryption key is a deployment secret, never the JWT secret.
- Session auth: app-issued JWT (HS256) in an httpOnly, SameSite=Lax cookie — distinct from the Google token, so the frontend never sees either.
- Least privilege: Calendar OAuth scope requests `calendar.events` (create/edit/delete events) and `calendar.readonly` (list calendars), not full `calendar` scope.
- Rate limiting: `slowapi` + Redis on the API layer to blunt abuse/credential-stuffing against `/auth/*`.
- No password is ever collected — see `Plan.txt`'s explicit requirement.

## 8. Scalability Notes

- FastAPI is async and stateless: scale horizontally behind a load balancer; sessions live in the JWT, not server memory.
- Celery worker concurrency and beat interval are both configurable (`CONTEST_FETCH_INTERVAL_SECONDS`, `CALENDAR_SYNC_INTERVAL_SECONDS`); as the user base grows, `sync_all_user_calendars` can be split into per-user tasks fanned out via Celery's `group()` instead of one large task (the DB access pattern already supports this — see `LLD.md` §5.2).
- Google Calendar API has per-user quota; the sync engine already processes one user at a time and could add a token-bucket limiter if quota errors (`HttpError 403 rateLimitExceeded`) appear at scale.
- Read-heavy endpoints (`/contests`, `/calendar/events`) are straightforward to cache in Redis if needed; not required at current scale.

## 9. Deliberate Simplifications (and why)

| Simplification | Rationale |
|---|---|
| AtCoder/CodeChef providers are stubs | `Plan.txt` explicitly sequences these as V1.3; the `ContestProvider` interface and `PROVIDER_REGISTRY` already make adding them additive, not a redesign. |
| No rating/performance dashboard | `Plan.txt` explicitly says "don't build this initially" (V2). |
| Single Google Calendar target per user, not per-platform | Keeps settings simple for v1; `target_calendar_id` in `UserSettings` is the seam to extend to per-platform calendars later. |
| Celery beat (single scheduler) instead of a distributed cron | Sufficient at single-instance scale; `celery-beat` service is already isolated in `docker-compose.yml` so swapping in `celery[redbeat]` for HA later doesn't change job code. |

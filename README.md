# CP Calendar Sync

Automatically sync competitive programming contests (Codeforces, LeetCode, and more) into your Google Calendar — no more manually copying contest times.

```
Sign in with Google  →  pick platforms  →  preview contests  →  Sync
                                                                    │
                                                                    ▼
                                                     Events appear in Google Calendar
                                                     and stay in sync automatically.
```

## Features

- **Google OAuth login** with Calendar access (read calendar list, create/update/delete events) — no passwords ever touch this app.
- **Multi-platform contest ingestion** via a pluggable provider abstraction (Codeforces live today, LeetCode best-effort, AtCoder/CodeChef stubbed for a future release).
- **Idempotent calendar sync** — re-running sync never creates duplicate events; contest reschedules/cancellations update or remove the matching Google Calendar event instead.
- **Per-user settings**: which platforms/contest types to sync, minimum duration filter, target calendar, reminder minutes, and optional prep/review focus blocks around each contest.
- **Background automation**: Celery + Redis periodically re-fetch contests and re-sync every connected user's calendar, plus a manual "Sync now" button.
- **Sync history**: every automated or manual sync run is logged (created/updated/cancelled counts, errors) for observability.

## Tech Stack

| Layer | Choice |
|---|---|
| Backend | Python, FastAPI (async), SQLAlchemy 2.0, Pydantic v2 |
| Frontend | Next.js 15 (App Router), TypeScript, Tailwind CSS |
| Database | PostgreSQL |
| Cache / Queue | Redis (Celery broker + result backend, rate limiting) |
| Background jobs | Celery worker + Celery beat |
| Auth | Google OAuth 2.0, JWT session cookies (httpOnly) |
| Migrations | Alembic |
| Containerization | Docker, Docker Compose |
| CI | GitHub Actions (lint, type-check, tests) |

See [`HLD.md`](HLD.md) for system architecture and [`LLD.md`](LLD.md) for schema/API/algorithm-level detail.

## Project Layout

```
UpdateCalender/
├── backend/                 FastAPI service
│   ├── app/
│   │   ├── api/v1/          HTTP routers (auth, platforms, contests, settings, calendar, sync)
│   │   ├── core/            config, security (JWT + Fernet encryption)
│   │   ├── db/              SQLAlchemy base + async session
│   │   ├── models/          ORM models
│   │   ├── schemas/         Pydantic request/response models
│   │   ├── providers/       ContestProvider abstraction + per-platform implementations
│   │   ├── services/        Google OAuth, Google Calendar client, sync engines
│   │   └── workers/         Celery app, beat schedule, tasks
│   ├── alembic/              DB migrations
│   ├── tests/                 pytest unit tests
│   └── scripts/seed_platforms.py
├── frontend/                 Next.js app (/, /login, /dashboard, /settings, /calendar)
├── docker-compose.yml         postgres, redis, backend, celery-worker, celery-beat, frontend
├── HLD.md / LLD.md / README.md
└── Plan.txt                   original product plan this project was built from
```

## Getting Started

### 1. Google OAuth credentials

1. Create a project at the [Google Cloud Console](https://console.cloud.google.com/).
2. Enable the **Google Calendar API**.
3. Create an **OAuth 2.0 Client ID** (type: Web application).
4. Add authorized redirect URI: `http://localhost:8000/api/v1/auth/google/callback`.
5. Copy the client ID/secret into `backend/.env` (see below).

### 2. Environment files

```bash
cp backend/.env.example backend/.env      # fill in GOOGLE_CLIENT_ID/SECRET, JWT_SECRET_KEY, TOKEN_ENCRYPTION_KEY
cp frontend/.env.example frontend/.env
```

Generate strong secrets:

```bash
python -c "import secrets; print(secrets.token_urlsafe(64))"
```

### 3. Run with Docker Compose (recommended)

```bash
docker compose up --build
```

This starts Postgres, Redis, the FastAPI backend (auto-runs Alembic migrations + platform seed on boot), a Celery worker, Celery beat, and the Next.js frontend.

- Frontend: http://localhost:3000
- Backend API docs (Swagger UI): http://localhost:8000/docs

### 4. Run locally without Docker

**Backend:**

```bash
cd backend
python -m venv .venv && .venv\Scripts\activate   # or `source .venv/bin/activate` on macOS/Linux
pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed_platforms
uvicorn app.main:app --reload
```

In separate terminals:

```bash
celery -A app.workers.celery_app worker --loglevel=info
celery -A app.workers.celery_app beat --loglevel=info
```

**Frontend:**

```bash
cd frontend
npm install
npm run dev
```

## Testing

```bash
cd backend
pytest --cov=app

cd frontend
npm run lint && npm run typecheck && npm run build
```

CI runs both automatically on every push/PR — see `.github/workflows/ci.yml`.

## Roadmap

This repo implements the plan's V1 → V1.2 scope end-to-end (Google login, Codeforces + LeetCode sync, automatic background re-sync) plus the settings/prep-review-block features from V2, applied early since the provider/schema design already supports them. Deliberately not yet built (see `Plan.txt` and `HLD.md` §9 for rationale):

- AtCoder / CodeChef / HackerRank providers (stubs exist, disabled by default)
- Contest performance/rating tracking dashboard

## Security Notes

- Google refresh/access tokens are encrypted at rest (Fernet) before being stored in Postgres — see `app/core/security.py`.
- Session auth uses short-lived JWT access tokens in httpOnly, SameSite=Lax cookies; the app never asks for or stores the user's Google password.
- Rotate `TOKEN_ENCRYPTION_KEY` and `JWT_SECRET_KEY` per environment; changing `TOKEN_ENCRYPTION_KEY` invalidates all stored Google tokens (users must reconnect).

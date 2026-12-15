# Installation and configuration

## Requirements

- Windows 10/11, macOS or Linux with **Docker Desktop** (or Docker Engine + Compose v2).
- About 6 GB free disk for images (about 2 GB less with `INSTALL_ML=false`) plus space for uploads.
- Internet access on the first run to download images, Python/Node packages and (optionally) the AI model.

## Start with Docker (recommended)

Windows: `start.bat`. macOS/Linux: `scripts/start.sh`. The script:

1. checks that Docker is installed and running;
2. creates `.env` from `.env.example` on the first run, generating a random database password and session secret;
3. creates the data folders (`data/uploads`, `data/resumes`, `data/organization_documents`, `data/opportunity_images`, `data/backups`, `ai_models`, `logs`);
4. builds the images;
5. starts PostgreSQL (pgvector), Redis and Mailpit and waits until they are healthy;
6. runs database migrations (this also enables the `vector` extension);
7. seeds reference data (skills taxonomy, categories, curated project ideas), which is safe to repeat;
8. runs the one-time bootstrap admin step (only if `BOOTSTRAP_ADMIN_*` is set and no admin exists);
9. starts the API, Celery worker, Celery beat scheduler and the web app, and waits for them;
10. tries to load the semantic model (`SKIP_MODEL=1` skips this);
11. prints the URLs.

Options (set before running the script): `SKIP_BUILD=1` reuses existing images, `SKIP_MODEL=1` skips the model step.
In `.env`, `INSTALL_ML=false` builds a smaller backend image without PyTorch (matching then uses exact, alias and
related-skill logic only).

### First administrator

There is no default admin account. Either:

- run `docker compose exec backend python -m app.cli create-admin` and answer the prompts (the password is typed, not
  stored anywhere else), or
- set `BOOTSTRAP_ADMIN_EMAIL` and `BOOTSTRAP_ADMIN_PASSWORD` in `.env` before the first start. This creates an admin only
  if none exists, never changes an existing account, and forces a password change at first login. Remove the password
  from `.env` afterwards.

### Services

| Service | Purpose | Port (localhost only) |
|---|---|---|
| frontend | Next.js web app | 3000 |
| backend | FastAPI | 8000 (`/docs`) |
| worker | Celery jobs: emails, matching, parsing, embeddings | none |
| beat | Scheduler: expiry every 10 min, email retry every 5 min, deadline reminders, digests, nightly match refresh | none |
| db | PostgreSQL 16 + pgvector | not published |
| redis | queue and rate limiting | not published |
| mailpit | catches all email in development | 8025 (web UI) |

## Configuration (`.env`)

See `.env.example`; every variable is commented. Important ones:

| Variable | Meaning |
|---|---|
| `POSTGRES_PASSWORD`, `JWT_SECRET_OR_SESSION_SECRET` | generated on first start; keep them secret |
| `COOKIE_SECURE` | `true` when served over HTTPS (forced on when `APP_ENV=production`) |
| `SMTP_*`, `EMAIL_FROM` | real SMTP server for production; Mailpit by default |
| `INSTALL_ML`, `EMBEDDINGS_ENABLED`, `EMBEDDING_MODEL` | semantic matching |
| `LLM_PROVIDER`, `LLM_*` | optional OpenAI-compatible adapter; core features do not need it |
| `BOOTSTRAP_ADMIN_*` | one-time first admin (see above) |

In production (`APP_ENV=production`) the API refuses to start with a weak session secret.

## Backups

`backup.bat` / `scripts/backup.sh` writes `data/backups/<timestamp>/` with a PostgreSQL custom-format dump, a
`files.tar.gz` of all private files, SHA-256 checksums and a manifest. The dump is verified with `pg_restore --list`
and the archive is test-read before the script reports success.

`restore.bat <folder>` / `scripts/restore.sh <folder>` checks the checksums, asks you to type `RESTORE`, takes a safety
backup of the current state, stops the app services, restores the database and files, and starts the services again.

Copy `data/backups` to another disk or cloud storage regularly; a backup on the same disk does not protect against
disk failure.

## Development without Docker

Backend (Python 3.12+):
```
cd backend
python -m venv .venv && .venv/Scripts/activate      # Windows; use source .venv/bin/activate on macOS/Linux
pip install -r requirements-dev.txt                  # optional: pip install torch --index-url https://download.pytorch.org/whl/cpu && pip install -r requirements-ml.txt
# PostgreSQL 16 with pgvector and Redis must be running; create backend/.env with DATABASE_URL, REDIS_URL, SMTP_HOST, SMTP_PORT, UPLOAD_DIR=../data
alembic upgrade head
python -m app.cli seed
uvicorn app.main:app --reload --port 8000
celery -A app.tasks.celery_app worker -B -l info     # second terminal
```

Frontend (Node 22):
```
cd frontend
npm ci
npm run dev        # http://localhost:3000, proxies /api to BACKEND_INTERNAL_URL (default http://localhost:8000)
```

## Tests

| Suite | Command | Needs |
|---|---|---|
| Backend unit + API integration | `cd backend && python -m pytest tests/ -q` | PostgreSQL with pgvector (creates/uses `skillbridge_test`), Redis optional |
| Frontend unit | `cd frontend && npm test` | nothing |
| Type check | `cd frontend && npm run typecheck` | nothing |
| End-to-end | `cd frontend && npm run e2e` | the running stack and Chrome |

End-to-end tests create fictional accounts (`@example.com`) in the database they run against, so run them against a
development or test installation, not production. They need an admin: set `E2E_ADMIN_EMAIL`/`E2E_ADMIN_PASSWORD`, or
let `e2e/global-setup.ts` create a throwaway admin with a random password through
`docker compose exec -T backend python -m app.cli create-admin` (override with `E2E_ADMIN_CMD`). Use
`E2E_CHROME_PATH` to point at a Chrome binary if Playwright's `chrome` channel is not installed
(`npx playwright install chrome`).

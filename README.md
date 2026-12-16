# SkillBridge

**Connect Skills. Discover Opportunities. Build Careers.**

SkillBridge matches students with internships, jobs, volunteering, research and software projects based on their
skills. Organizations register, are verified by an administrator, publish opportunities and review candidates.
Every match score is explained, reproducible and advisory: it never replaces human judgement.

> Status: see [PROJECT_STATUS.md](PROJECT_STATUS.md) for exactly what is implemented, what was tested and what is not.

## What it does

| Students | Organizations (providers) | Administrators |
|---|---|---|
| Register, verify email, build a profile (education, experience, projects, certifications) | Register with registration documents (private files) | Verification queue with document review and full status history |
| Add skills with aliases normalized (JS → JavaScript, React.js → React) | Team members with roles: Owner, HR Manager, Recruiter, Read-only | Users: suspend, deactivate, reactivate (sessions revoked) |
| Upload resumes; parsed suggestions need approval before they change anything | Create opportunities (14 types) with required/preferred skills, eligibility, questions | Moderate opportunities and reports, moderation history |
| Explainable recommendations, skill gap, learning roadmap, project ideas | Only verified organizations can publish; listings auto-expire | Skills taxonomy: aliases, relations, merge duplicates, suggestions |
| Apply, track status history, interviews, messages | Candidates ranked by an explainable score, notes, status changes, interviews, CSV export | Matching weights, recalculation, AI model status |
| Email + in-app notifications with preferences | Analytics from real data | Email logs (retry), audit logs, platform settings, analytics |

## Quick start (Windows)

1. Install and start **Docker Desktop**.
2. Double-click **`start.bat`** (or run it in a terminal). The first run builds the images and takes several minutes.
3. Open **http://localhost:3000**. Emails (verification links etc.) appear in **Mailpit at http://localhost:8025**.
4. Create the first administrator:
   ```
   docker compose exec backend python -m app.cli create-admin
   ```

`stop.bat` stops everything (data is kept), `logs.bat [service]` follows logs, `backup.bat` makes a verified backup and
`restore.bat <folder>` restores one after you type `RESTORE` to confirm.

macOS/Linux: the same steps with `scripts/start.sh`, `scripts/stop.sh`, `scripts/logs.sh`, `scripts/backup.sh`, `scripts/restore.sh`.

`start.bat` / `start.sh` create `.env` from `.env.example` with freshly generated database and session secrets the first
time. Never commit `.env`.

| URL | What |
|---|---|
| http://localhost:3000 | Web app |
| http://localhost:8000/docs | Interactive API documentation |
| http://localhost:8025 | Mailpit (all outgoing email, unless real SMTP is set in `.env`) |

### Sending real email (Gmail or another provider)

By default every email, including registration verification codes, goes to Mailpit and never reaches a real inbox.
To deliver real email, edit the email block in your local `.env` (never commit it):

```
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=yourname@gmail.com
SMTP_PASSWORD=your16letterapppassword
SMTP_TLS=true
SMTP_SSL=false
EMAIL_FROM=SkillBridge <yourname@gmail.com>
```

For Gmail, `SMTP_PASSWORD` must be an **app password**: turn on 2-Step Verification for the Google account, then create
one at https://myaccount.google.com/apppasswords. Your normal Gmail password is refused. Other providers work the same
way (port 587 with `SMTP_TLS=true`, or port 465 with `SMTP_SSL=true`).

Apply and check:
```
docker compose up -d backend worker beat
docker compose exec backend python -m app.cli send-test-email --to yourname@gmail.com
```
Failed deliveries and their errors are listed in Admin > Emails. Set the values back to `mailpit` / `1025` /
`SMTP_TLS=false` to return to Mailpit.

### Optional demo data

```
docker compose exec backend python -m app.cli demo-data      # sample records, emails @skillbridge.example.com
docker compose exec backend python -m app.cli remove-demo-data
```
For a larger data set, generate verified organizations (one published internship each, with required and preferred
skills) and students with skills and proficiency levels. Match scores are computed for all of them:
```
docker compose exec backend python -m app.cli demo-data --orgs 50 --students 100 --password "DemoPass123!"
```
Logins are `org01` … `org50` and `student001` … `student100` at `@skillbridge.example.com`, all with that password.
Add more published jobs (full-time, part-time, remote, internship, training, apprenticeship, freelance) spread over the
sample organizations, on top of what is already there:
```
docker compose exec backend python -m app.cli demo-data --jobs 1000
```
Add listings of the project and event types (research project, software project, open source, hackathon,
competition, collaborative project), 250 of each:
```
docker compose exec backend python -m app.cli demo-data --per-type 250
```
Use `--types hackathon,competition` to pick only some of them.

The data is seeded (`--seed`, default 2026), so the same arguments always give the same records.

Sample records read like real listings but are flagged `is_demo` in the database and can be removed at any time; they are never needed for the app to work.

## Architecture

```
Browser ──> Next.js (3000) ──/api/*──> FastAPI (8000) ──> PostgreSQL 16 + pgvector
                                          │                Redis ──> Celery worker + beat
                                          └─ local private storage (./data)    Mailpit (SMTP)
```

- **Frontend** `frontend/`: Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4, TanStack Query, React Hook Form + Zod, Recharts, Radix UI primitives, Lucide icons.
- **Backend** `backend/`: Python, FastAPI, Pydantic v2, SQLAlchemy 2, Alembic, Argon2id, Celery + Redis, RapidFuzz, pypdf, python-docx, Pillow.
- **Matching** `backend/app/matching/`: hybrid, explainable engine (`hybrid-1.0`). Optional semantic similarity with
  `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` stored in pgvector; without the model it falls back to
  exact, alias and related-skill matching. See [docs/MATCHING.md](docs/MATCHING.md).
- **Storage**: private files under `./data` (`uploads/`, `resumes/`, `organization_documents/`, `opportunity_images/`),
  served only through access-checked endpoints. An S3 adapter interface exists for later deployment.

```
backend/app/{api/v1/endpoints, core, database, models, schemas, services, permissions, security,
             matching, ai, tasks, emails, storage, utils, main.py, cli.py}
backend/migrations   backend/tests   frontend/src   frontend/tests/unit   frontend/e2e
data/   ai_models/   scripts/   docs/
```

## Tests

```
# Backend (needs PostgreSQL with pgvector and Redis; see docs/INSTALL.md)
cd backend && python -m pytest tests/ -q

# Frontend unit tests and type check
cd frontend && npm test && npm run typecheck

# End-to-end (Playwright) against a running stack
cd frontend && npm run e2e
```

## Documentation

- [docs/INSTALL.md](docs/INSTALL.md): installation, configuration, development without Docker
- [docs/USER_GUIDE.md](docs/USER_GUIDE.md): students and organizations
- [docs/ADMIN_GUIDE.md](docs/ADMIN_GUIDE.md): administrators
- [docs/MATCHING.md](docs/MATCHING.md): how scores are calculated and explained
- [docs/API.md](docs/API.md): endpoint reference (generated from OpenAPI)
- [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md)
- Privacy policy and terms of use: `/privacy` and `/terms` in the app. **They are drafts and must be reviewed by a lawyer before public launch.**

## Security in brief

Argon2id password hashing; HttpOnly + SameSite session cookies with server-side session records, rotation and
revocation; CSRF double-submit tokens; rate limiting on login and sensitive actions; roles and organization membership
checked on the server for every request; uploads validated by content (magic bytes) and size, stored outside the web
root and served only after an access check; registration documents are never public; audit log for security and
admin actions; no default admin account (use `create-admin` or the one-time `BOOTSTRAP_ADMIN_*` variables, which force a
password change and never reset an existing account). Protected personal characteristics are not collected for matching
and are never used to rank candidates.

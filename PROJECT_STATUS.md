# SkillBridge project status

Last updated: 16 December 2026. Every "passed" below is a run that was actually executed; nothing here is estimated.

## Summary

| Area | State |
|---|---|
| Backend API (FastAPI, 219 operations, 72 tables, 2 Alembic migrations) | Complete and tested |
| Frontend (Next.js, 70 pages: public, student, provider, admin) | Complete; production build passes |
| Matching engine `hybrid-1.0` (exact, alias, related; semantic optional) | Complete; semantic path tested only with a fake embedding provider (see known limitations) |
| Email (Mailpit locally, retries, de-duplication, preferences, logs) | Complete and tested with real delivery to Mailpit |
| Background jobs (Celery worker + beat) | Complete; worker exercised by the end-to-end run |
| Docker Compose stack, start/stop/logs/backup/restore scripts (bash) | Complete and tested on Linux |
| Windows `.bat` scripts | Written; **not executed** (no Windows machine available here) |
| Documentation | Complete (README, install, user, admin, matching, API, troubleshooting) |
| Privacy policy / terms of use | Drafts in the app; **need legal review** before public launch |

## Completed features (implemented, connected to the backend and covered by tests)

- **Accounts and security**: student registration gated by an emailed 6-digit code (account created only after the
  code is confirmed; 10-minute expiry, 5 tries, 60 s resend cooldown), provider registration with email verification
  (single-use, expiring tokens),
  login/logout, session rotation and idle/absolute expiry, password reset, change password (other sessions revoked),
  login history, rate limiting, CSRF double-submit, Argon2id hashes, suspension and deactivation with immediate session
  revocation, one-time bootstrap admin with forced password change, `create-admin` CLI, security headers.
- **Student profile**: basic info, education, experience, projects, certifications, photo, visibility and discovery
  settings, job preferences, completion checklist, profile assistant (suggestions only).
- **Skills**: taxonomy with categories, aliases, relations; alias/fuzzy normalization; duplicate prevention;
  evidence linking; unknown skills routed to admin suggestions.
- **Resumes**: PDF/DOCX upload with content validation, parsing into suggestions that require approval, default resume,
  per-application sharing consent.
- **Organizations**: registration with private documents, verification workflow (submit, approve, reject, request
  corrections, suspend, revoke, reinstate) with history and audit trail, member invitations and roles
  (Owner/HR Manager/Recruiter/Read-only), logo, public organization pages.
- **Opportunities**: 14 types, drafts, publish only when verified (optional admin moderation), edit, pause, close,
  reopen, duplicate, delete draft, banner/attachments, questions, automatic expiry, full-text search with filters and
  sorting, saved opportunities, saved searches with alerts, AI skill extraction (confirmed by the provider) and listing
  assistant.
- **Matching**: weighted, explainable, reproducible, idempotent scores with N/A redistribution and separate hard
  eligibility; recalculation on publication, profile changes, weight changes and nightly; deduplicated match
  notifications by `match_version`; admin weights, statistics and recompute.
- **Guidance**: skill gap against career paths or chosen opportunities, learning roadmap, project idea generator and
  curated idea directory.
- **Applications**: apply with answers and consented resume sharing, duplicate prevention, status workflow with allowed
  transitions and history, withdrawal (admin-switchable), provider notes, CSV export, interviews (online/in person,
  reschedule, cancel, complete, student confirm/decline/reschedule request).
- **Projects**: student and organization projects, join requests and decisions, members, files, saved projects.
- **Communication**: in-app notifications with unread count, email notifications with preferences (instant/daily/weekly,
  minimum score, per-type alerts, daily cap), conversations between organizations and their applicants, block and report.
- **Admin**: dashboard and analytics from live data, users, organizations and verification queue with document review,
  opportunity moderation, applications overview, reports and moderation history, skills taxonomy (CRUD, aliases,
  relations, merge, suggestions, categories), project ideas, matching configuration and AI status, email logs with retry,
  audit logs, platform settings (each enforced), maintenance banner.
- **Operations**: Docker Compose with health checks, start/stop/logs scripts, verified backup and confirmed restore,
  fictional demo data with removal command, OpenAPI-generated API reference.

## In progress

Nothing is partially implemented.

## Pending / not done

- Production deployment configuration (HTTPS reverse proxy, real SMTP, S3 storage, monitoring). The S3 storage adapter
  exists but is not tested and needs `boto3` plus `STORAGE_BACKEND=s3`.
- Legal review of the privacy policy and terms.
- Real-device accessibility audit and cross-browser testing (only Chrome was used).

## Tests written

| Suite | Count | Location |
|---|---|---|
| Backend: matching engine (pure) | 22 | `backend/tests/test_matching_engine.py` |
| Backend: auth and security | 13 | `test_auth.py` |
| Backend: admin, security, email, uploads | 20 | `test_admin_security_email.py` |
| Backend: profiles, skills, resumes (PDF and DOCX) | 10 | `test_profiles.py` |
| Backend: organizations | 7 | `test_organizations.py` |
| Backend: opportunities and search | 7 | `test_opportunities.py` |
| Backend: applications and interviews | 6 | `test_applications.py` |
| Backend: matching service and notifications | 7 | `test_matching_service.py` |
| Backend: projects, guidance, messaging | 8 | `test_projects_guidance_messaging.py` |
| Backend: database integrity and migrations | 7 | `test_database.py` |
| Backend: analytics and dashboards | 4 | `test_analytics.py` |
| Backend: platform settings | 4 | `test_platform_settings.py` |
| Frontend unit (Vitest + Testing Library) | 17 | `frontend/tests/unit/` |
| End-to-end (Playwright, Chrome) | 10 | `frontend/e2e/workflows.spec.ts` (A–G), `smoke.spec.ts` (every nav page of each role) |

End-to-end workflows: **A** student registration with an emailed code read from Mailpit (wrong code refused), alias-normalized skills, duplicate
refusal; **B** provider registration with a private document, unverified publish blocked, verification submitted;
**C** admin approval with audit entry; **D** publish, recommendation appears, explanation and reproducibility;
**E** apply, duplicate refused, shortlist, interview scheduled, student sees interview and status, email sent;
**F** messaging both ways, ownership checks; **G** role protection, client-supplied role ignored, suspension revokes the
existing session and blocks login.

## Tests passed (actual runs on 15 December 2026)

- Backend: **120 passed, 0 failed** (`python -m pytest tests/`, Python 3.13, PostgreSQL 16 + pgvector 0.6), 16 Dec 2026.
- End-to-end (16 Dec 2026): **10 passed** against local processes (uvicorn, `next dev`, Mailpit 1.35), after the
  registration-code and match-notification changes.
- Frontend unit: **17 passed** (`npm test`). TypeScript `tsc --noEmit`: no errors. `next build`: success.
- End-to-end: **10 passed** against the local processes, and **10 passed** again against the full Docker Compose stack
  (images built from the Dockerfiles in this repository with `INSTALL_ML=false`).
- Docker: all 7 services healthy; `scripts/start.sh` completed from an empty database (migrations, seed, health waits).
- Backup/restore: `scripts/backup.sh` produced a verified dump (73 tables with data) and file archive; `restore.sh`
  refused without the typed confirmation, then restored and reverted a deliberate change.
- Demo data: created (4 users, 3 opportunities) and fully removed with `remove-demo-data`.

Bugs found by these runs and fixed: student dashboard crashed (SQL GROUP BY on SQLAlchemy 2.1); match explanation did
not show partial-credit skills; form labels were not linked to their inputs on several forms (accessibility);
uploads failed in Docker on Linux because of bind-mount ownership; three admin settings had no effect and the maintenance
banner was never displayed.

## Known problems and limitations

- **Semantic model not tested with real weights.** This build environment could not download PyTorch's CPU wheels or the
  Hugging Face model, so the backend image used here was built with `INSTALL_ML=false`, and the semantic path was tested
  with a deterministic fake embedding provider. With the default `INSTALL_ML=true`, the first start downloads PyTorch
  (CPU) and the model (~470 MB). If that fails, matching continues without semantic similarity and the admin page says so.
- **Windows scripts not executed.** `start.bat`, `stop.bat`, `logs.bat`, `backup.bat`, `restore.bat` mirror the tested
  bash scripts but have not been run on Windows. `backup.bat` relies on `tar`, which ships with Windows 10 (1803+) and 11.
- **Optional LLM adapter** (OpenAI-compatible) is implemented but was not tested against a real provider; all core
  features work without it.
- **spaCy** is optional and not installed; sentence splitting for CV parsing uses a rule-based fallback.
- **Resume parsing** was tested with small generated PDF and DOCX files, not a corpus of real CVs; accuracy on unusual
  layouts is unknown, which is why every suggestion requires the student's approval.
- **Organization verification** is a manual document review. Passing it does not prove legal registration.
- **Match scores are advisory.** No accuracy figure is claimed; scores were checked for determinism, explanation
  consistency and the documented weighting rules, not validated against hiring outcomes.
- End-to-end tests create fictional accounts in the database they run against; run them on a development instance.

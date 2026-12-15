# SkillBridge administrator guide

Administrators sign in at the normal login page and land on **/admin**. Every admin action requires a specific
permission and is written to the audit log with the actor, time, IP and details.

## Creating administrators
```
docker compose exec backend python -m app.cli create-admin
```
There is no default admin. The optional `BOOTSTRAP_ADMIN_*` variables create one admin only if none exists, force a
password change at first login, and never modify an existing account.

## Dashboard
Counts of users, organizations, opportunities, applications, projects, match results, emails and the semantic model
state, a "waiting for review" panel, and activity charts for a chosen date range (up to one year). All figures are
queried live from the database.

## Organization verification
**Verification queue** lists requests oldest first. Open one to see registration details, the private documents (open
each file and mark it accepted or rejected), members, previous requests and the status history.

Decisions:
- **Approve verification**: the organization can publish. Only approve after checking the documents and website;
  email verification alone does not prove that an organization exists.
- **Request corrections** / **Reject**: a reason is required and is sent to the organization.
- **Suspend** / **Revoke verification**: reason required; published opportunities are paused.
- **Reinstate for re-review**: puts a suspended organization back in the queue.

## Users
Search by name or email and filter by role and status. A user's page shows roles, organizations, sign-in history and
audit trail. **Suspend** and **Deactivate** need a reason and immediately sign the user out of all sessions.
Administrators cannot change their own status.

## Opportunities and reports
- **Opportunities**: approve (when moderation is required), reject, pause, remove or restore listings. A reason is
  required and the organization's owners and HR managers are notified.
- **Reports & moderation**: user reports about listings, organizations, users, projects and messages. Act on the target
  from its linked page, then mark the report reviewing, resolved or dismissed with a note. The moderation history keeps
  every action.

## Skills taxonomy
- **Skills**: create skills with category, description and aliases; edit; add or remove aliases; add relations
  (related, prerequisite, parent) with a strength from 0 to 1. Related skills give partial credit in matching.
- **Merge duplicates**: moves all student skills, listing requirements, aliases and relations from the duplicate to the
  canonical skill (keeping the higher proficiency or importance), keeps the duplicate's name as an alias, and queues a
  recalculation of matches. This cannot be undone automatically; take a backup first if unsure.
- **Suggestions**: names users typed that are not in the taxonomy. Approve a genuine new skill (optionally setting a
  category), map a variant to an existing skill (this merges them), or reject it.
- **Categories**: create and rename categories.

## Project ideas
Curated ideas used by the generator and the skill-gap roadmap. Edit or add ideas (lists are one item per line) and
unpublish ideas that should no longer be suggested.

## Matching & AI
Edit the five weights (must total 100, required skills at least 30) and the related/semantic credits, similarity
threshold and minimum score for notifications. Saving can queue a recalculation of all matches. The page also shows the
score distribution, eligibility failures, how often semantic similarity was used, results per algorithm version, and the
model status with a **Retry loading model** button. When the model is unavailable, matching continues without semantic
similarity.

## Email and audit logs
- **Email logs**: every email with status (queued, sending, sent, retrying, failed, skipped), attempts and the last
  error. Failed emails can be retried. Emails containing one-time links (verification, password reset) are never
  resent; the user must request a new link. Message bodies are not stored.
- **Audit logs**: filter by action or entity type.

## Settings
Platform settings (moderation required before publishing, whether students may withdraw applications, deadline reminder
days, default match notification threshold, maximum instant match emails per day, maintenance banner, support email),
plus your own password and sessions.

## Operations
- Backups: `backup.bat` (Windows) or `scripts/backup.sh`; restore with `restore.bat <folder>` after typing `RESTORE`.
- Demo data: `python -m app.cli demo-data` / `remove-demo-data` (fictional, flagged `is_demo`). Add `--orgs 50 --students 100` for a larger generated set.
- Other CLI commands: `seed`, `bootstrap-admin`, `init-model`, `expire-opportunities`, `recompute-matches`.

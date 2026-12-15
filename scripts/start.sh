#!/usr/bin/env bash
# Start SkillBridge with Docker Compose (macOS/Linux). Windows users: start.bat in the project root.
set -euo pipefail
cd "$(dirname "$0")/.."

say() { printf '\n==> %s\n' "$*"; }
fail() { printf '\nERROR: %s\n' "$*" >&2; exit 1; }

command -v docker >/dev/null || fail "Docker is not installed. Install Docker Desktop / Docker Engine first."
docker info >/dev/null 2>&1 || fail "Docker is not running. Start Docker and run this script again."
docker compose version >/dev/null 2>&1 || fail "Docker Compose v2 is required (docker compose)."

if [ ! -f .env ]; then
  say "Creating .env with freshly generated secrets"
  cp .env.example .env
  gen() { LC_ALL=C tr -dc 'A-Za-z0-9' </dev/urandom | head -c "$1"; }
  sed -i.bak "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(gen 32)/; s/^JWT_SECRET_OR_SESSION_SECRET=.*/JWT_SECRET_OR_SESSION_SECRET=$(gen 64)/" .env && rm -f .env.bak
fi
grep -q "CHANGE_ME" .env && fail ".env still contains CHANGE_ME placeholders. Replace them or delete .env to regenerate."

say "Preparing folders"
mkdir -p data/uploads data/resumes data/organization_documents data/opportunity_images data/backups ai_models logs

if [ "${SKIP_BUILD:-0}" = "1" ]; then
  say "Using existing images (SKIP_BUILD=1)"
else
  say "Building images (first run can take several minutes)"
  docker compose build
fi

say "Starting database, Redis and Mailpit"
docker compose up -d db redis mailpit
for svc in db redis; do
  for i in $(seq 1 60); do
    state=$(docker inspect -f '{{.State.Health.Status}}' "$(docker compose ps -q "$svc")" 2>/dev/null || echo starting)
    [ "$state" = healthy ] && break
    [ "$i" = 60 ] && fail "$svc did not become healthy. Run scripts/logs.sh $svc"
    sleep 2
  done
  echo "   $svc is healthy"
done

say "Applying database migrations (also enables the pgvector extension)"
docker compose run --rm --no-deps backend alembic upgrade head
say "Seeding reference data (skills taxonomy, categories, curated project ideas; safe to repeat)"
docker compose run --rm --no-deps backend python -m app.cli seed
docker compose run --rm --no-deps backend python -m app.cli bootstrap-admin

say "Starting API, background worker, scheduler and web app"
docker compose up -d backend worker beat frontend
for i in $(seq 1 90); do
  curl -fs http://localhost:8000/api/v1/health >/dev/null 2>&1 && break
  [ "$i" = 90 ] && fail "The API did not start. Run scripts/logs.sh backend"
  sleep 2
done
for i in $(seq 1 90); do
  curl -fs -o /dev/null http://localhost:3000/login && break
  [ "$i" = 90 ] && fail "The web app did not start. Run scripts/logs.sh frontend"
  sleep 2
done

if [ "${SKIP_MODEL:-0}" != "1" ]; then
  say "Loading the semantic matching model (downloaded once into ./ai_models; matching works without it)"
  docker compose exec -T worker python -m app.cli init-model || echo "   Model not available yet; exact/alias/related-skill matching is used. Retry later from Admin > Matching & AI."
fi

cat <<MSG

SkillBridge is running:
  Web app ............ http://localhost:3000
  API docs ........... http://localhost:8000/docs
  Mailpit (emails) ... http://localhost:8025

No administrator? Create one:  docker compose exec backend python -m app.cli create-admin
Stop: scripts/stop.sh    Logs: scripts/logs.sh [service]    Backup: scripts/backup.sh
MSG

#!/usr/bin/env bash
# Follow logs: scripts/logs.sh            (all services)
#              scripts/logs.sh backend    (one service: db redis mailpit backend worker beat frontend)
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose logs -f --tail=200 "$@"

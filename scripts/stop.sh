#!/usr/bin/env bash
# Stop SkillBridge containers. Data (database, uploads, model cache) is kept.
set -euo pipefail
cd "$(dirname "$0")/.."
docker compose stop
echo "SkillBridge stopped. Data is preserved. Start again with scripts/start.sh"

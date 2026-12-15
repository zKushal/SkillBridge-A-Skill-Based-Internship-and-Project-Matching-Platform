#!/usr/bin/env bash
# Restore a backup made by backup.sh. THIS REPLACES the current database and files.
set -euo pipefail
cd "$(dirname "$0")/.."
SRC="${1:-}"
[ -n "$SRC" ] && [ -f "$SRC/database.dump" ] || { echo "Usage: scripts/restore.sh data/backups/<timestamp>"; exit 1; }
( cd "$SRC" && sha256sum -c SHA256SUMS ) || { echo "ERROR: checksum mismatch; backup is damaged"; exit 1; }
echo "This will REPLACE the current SkillBridge database and uploaded files with the backup in $SRC."
read -r -p "Type RESTORE to continue: " ok
[ "$ok" = "RESTORE" ] || { echo "Cancelled. Nothing was changed."; exit 1; }
echo "==> Taking a safety backup of the current state first"
scripts/backup.sh
docker compose stop backend worker beat frontend
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner' < "$SRC/database.dump"
find data -mindepth 1 -maxdepth 1 ! -name backups ! -name .gitkeep -exec rm -rf {} +
tar -xzf "$SRC/files.tar.gz" -C data
docker compose up -d backend worker beat frontend
echo "Restore complete."

#!/usr/bin/env bash
# Create a verified backup: PostgreSQL dump (custom format) + private files, with SHA-256 checksums.
set -euo pipefail
cd "$(dirname "$0")/.."
STAMP=$(date +%Y%m%d_%H%M%S)
DEST="data/backups/$STAMP"
mkdir -p "$DEST"
echo "==> Dumping database"
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$DEST/database.dump"
echo "==> Verifying dump"
docker compose exec -T db pg_restore --list < "$DEST/database.dump" > "$DEST/database.toc" || { echo "ERROR: dump verification failed"; exit 1; }
TABLES=$(grep -c " TABLE DATA " "$DEST/database.toc" || true)
[ "$TABLES" -gt 0 ] || { echo "ERROR: dump contains no table data"; exit 1; }
echo "==> Archiving private files"
tar -czf "$DEST/files.tar.gz" -C data --exclude=./backups .
tar -tzf "$DEST/files.tar.gz" > /dev/null || { echo "ERROR: file archive is unreadable"; exit 1; }
( cd "$DEST" && sha256sum database.dump files.tar.gz > SHA256SUMS )
cat > "$DEST/MANIFEST.txt" <<MAN
SkillBridge backup $STAMP
database.dump  PostgreSQL custom-format dump ($TABLES tables with data; verified with pg_restore --list)
files.tar.gz   uploads, resumes, organization documents, opportunity images (verified readable)
SHA256SUMS     checksums
Restore: scripts/restore.sh $DEST
MAN
rm -f "$DEST/database.toc"
echo "Backup complete and verified: $DEST"

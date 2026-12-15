@echo off
setlocal EnableExtensions
rem Verified backup: PostgreSQL dump + private files + SHA-256 checksums, in data\backups\<timestamp>
cd /d "%~dp0"
for /f %%T in ('powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmmss"') do set "STAMP=%%T"
set "DEST=data\backups\%STAMP%"
mkdir "%DEST%" || goto :fail
echo === Dumping database ===
docker compose exec -T db sh -c "pg_dump -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\" -Fc -f /tmp/backup.dump" || goto :fail
for /f "delims=" %%I in ('docker compose ps -q db') do set "DBID=%%I"
docker cp "%DBID%:/tmp/backup.dump" "%DEST%\database.dump" || goto :fail
echo === Verifying dump ===
docker compose exec -T db sh -c "pg_restore --list /tmp/backup.dump | grep -c 'TABLE DATA'" > "%DEST%\tables.txt" || (echo ERROR: dump verification failed & goto :fail)
set /p TABLES=<"%DEST%\tables.txt"
del "%DEST%\tables.txt"
docker compose exec -T db rm -f /tmp/backup.dump
if "%TABLES%"=="0" (echo ERROR: dump contains no table data & goto :fail)
echo === Archiving private files ===
tar -czf "%DEST%\files.tar.gz" -C data --exclude=./backups . || goto :fail
tar -tzf "%DEST%\files.tar.gz" >nul || (echo ERROR: file archive is unreadable & goto :fail)
powershell -NoProfile -Command "Get-FileHash -Algorithm SHA256 '%DEST%\database.dump','%DEST%\files.tar.gz' | ForEach-Object { $_.Hash.ToLower() + '  ' + (Split-Path $_.Path -Leaf) } | Set-Content -Encoding ascii '%DEST%\SHA256SUMS'" || goto :fail
(
  echo SkillBridge backup %STAMP%
  echo database.dump  PostgreSQL custom-format dump ^(%TABLES% tables with data; verified with pg_restore --list^)
  echo files.tar.gz   uploads, resumes, organization documents, opportunity images ^(verified readable^)
  echo SHA256SUMS     checksums
  echo Restore: restore.bat %DEST%
) > "%DEST%\MANIFEST.txt"
echo Backup complete and verified: %DEST%
exit /b 0
:fail
echo Backup FAILED.
exit /b 1

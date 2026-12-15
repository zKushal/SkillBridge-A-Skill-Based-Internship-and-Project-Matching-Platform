@echo off
setlocal EnableExtensions
rem Restore a backup made by backup.bat. THIS REPLACES the current database and uploaded files.
rem Usage: restore.bat data\backups\<timestamp>
cd /d "%~dp0"
set "SRC=%~1"
if "%SRC%"=="" (echo Usage: restore.bat data\backups\^<timestamp^> & exit /b 1)
if not exist "%SRC%\database.dump" (echo ERROR: %SRC%\database.dump not found & exit /b 1)
powershell -NoProfile -Command "$ok=$true; Get-Content '%SRC%\SHA256SUMS' | ForEach-Object { $h,$f=$_ -split '\s+',2; if((Get-FileHash -Algorithm SHA256 (Join-Path '%SRC%' $f)).Hash.ToLower() -ne $h){$ok=$false; Write-Host ('Checksum mismatch: '+$f)} }; if(-not $ok){exit 1}" || (echo ERROR: backup is damaged & exit /b 1)
echo This will REPLACE the current SkillBridge database and uploaded files with the backup in %SRC%.
set /p CONFIRM=Type RESTORE to continue: 
if not "%CONFIRM%"=="RESTORE" (echo Cancelled. Nothing was changed. & exit /b 1)
echo === Safety backup of the current state ===
call backup.bat || (echo ERROR: safety backup failed; restore aborted & exit /b 1)
docker compose stop backend worker beat frontend
for /f "delims=" %%I in ('docker compose ps -q db') do set "DBID=%%I"
docker cp "%SRC%\database.dump" "%DBID%:/tmp/restore.dump" || goto :fail
docker compose exec -T db sh -c "pg_restore -U \"$POSTGRES_USER\" -d \"$POSTGRES_DB\" --clean --if-exists --no-owner /tmp/restore.dump; rm -f /tmp/restore.dump"
for %%D in (uploads resumes organization_documents opportunity_images) do if exist "data\%%D" rmdir /s /q "data\%%D"
tar -xzf "%SRC%\files.tar.gz" -C data || goto :fail
docker compose up -d backend worker beat frontend
echo Restore complete.
exit /b 0
:fail
echo Restore FAILED. Your safety backup is in data\backups.
exit /b 1

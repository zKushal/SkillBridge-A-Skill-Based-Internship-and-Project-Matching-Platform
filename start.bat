@echo off
setlocal EnableExtensions EnableDelayedExpansion
rem ==========================================================================
rem  SkillBridge - start everything with Docker Desktop (Windows)
rem  Usage: start.bat            (set SKIP_MODEL=1 to skip the AI model download)
rem ==========================================================================
cd /d "%~dp0"
title SkillBridge

echo.
echo === SkillBridge: checking Docker ===
where docker >nul 2>&1 || (echo ERROR: Docker is not installed. Install Docker Desktop from https://www.docker.com/products/docker-desktop/ & goto :fail)
docker info >nul 2>&1 || (echo ERROR: Docker Desktop is not running. Start it, wait until it says "Engine running", then run start.bat again. & goto :fail)
docker compose version >nul 2>&1 || (echo ERROR: Docker Compose v2 is required. Update Docker Desktop. & goto :fail)

if not exist ".env" (
  echo === Creating .env with freshly generated secrets ===
  copy /y ".env.example" ".env" >nul || goto :fail
  powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$r=[Security.Cryptography.RandomNumberGenerator]::Create();" ^
    "function G($n){$b=New-Object byte[] $n;$r.GetBytes($b);(-join ($b|ForEach-Object{'{0:x2}' -f $_}))};" ^
    "$c=Get-Content -Raw .env;" ^
    "$c=$c -replace '(?m)^POSTGRES_PASSWORD=.*$',('POSTGRES_PASSWORD='+(G 24));" ^
    "$c=$c -replace '(?m)^JWT_SECRET_OR_SESSION_SECRET=.*$',('JWT_SECRET_OR_SESSION_SECRET='+(G 48));" ^
    "[IO.File]::WriteAllText((Resolve-Path .env),$c)" || goto :fail
)
findstr /c:"CHANGE_ME" ".env" >nul && (echo ERROR: .env still contains CHANGE_ME placeholders. Delete .env to regenerate it. & goto :fail)

echo === Preparing folders ===
for %%D in (data\uploads data\resumes data\organization_documents data\opportunity_images data\backups ai_models logs) do if not exist "%%D" mkdir "%%D"

if /i "%SKIP_BUILD%"=="1" (
  echo === Using existing images ^(SKIP_BUILD=1^) ===
) else (
  echo === Building images ^(the first run can take 10+ minutes^) ===
  docker compose build || goto :fail
)

echo === Starting database, Redis and Mailpit ===
docker compose up -d db redis mailpit || goto :fail
call :wait_healthy db || goto :fail
call :wait_healthy redis || goto :fail

echo === Applying database migrations ^(also enables pgvector^) ===
docker compose run --rm --no-deps backend alembic upgrade head || goto :fail
echo === Seeding reference data ^(safe to repeat^) ===
docker compose run --rm --no-deps backend python -m app.cli seed || goto :fail
docker compose run --rm --no-deps backend python -m app.cli bootstrap-admin

echo === Starting API, worker, scheduler and web app ===
docker compose up -d backend worker beat frontend || goto :fail
call :wait_url http://localhost:8000/api/v1/health API || goto :fail
call :wait_url http://localhost:3000/login "web app" || goto :fail

if /i not "%SKIP_MODEL%"=="1" (
  echo === Loading the semantic matching model ^(downloaded once into ai_models; matching works without it^) ===
  docker compose exec -T worker python -m app.cli init-model || echo    Model not available yet. Exact, alias and related-skill matching is used. Retry later in Admin ^> Matching ^& AI.
)

echo.
echo ==========================================================
echo  SkillBridge is running
echo    Web app ............ http://localhost:3000
echo    API docs ........... http://localhost:8000/docs
echo    Mailpit (emails) ... http://localhost:8025
echo.
echo  No administrator yet?  docker compose exec backend python -m app.cli create-admin
echo  Stop: stop.bat    Logs: logs.bat [service]    Backup: backup.bat
echo ==========================================================
start "" http://localhost:3000
exit /b 0

:wait_healthy
set /a tries=0
:wait_healthy_loop
for /f "delims=" %%I in ('docker compose ps -q %1') do set "cid=%%I"
for /f "delims=" %%S in ('docker inspect -f "{{.State.Health.Status}}" !cid! 2^>nul') do set "state=%%S"
if "!state!"=="healthy" (echo    %1 is healthy & exit /b 0)
set /a tries+=1
if !tries! geq 60 (echo ERROR: %1 did not become healthy. Run: logs.bat %1 & exit /b 1)
timeout /t 2 /nobreak >nul
goto :wait_healthy_loop

:wait_url
set /a tries=0
:wait_url_loop
powershell -NoProfile -Command "try{$r=Invoke-WebRequest -UseBasicParsing -TimeoutSec 4 '%~1';exit 0}catch{exit 1}" >nul 2>&1 && (echo    %~2 is up & exit /b 0)
set /a tries+=1
if !tries! geq 90 (echo ERROR: %~2 did not start. Run: logs.bat & exit /b 1)
timeout /t 2 /nobreak >nul
goto :wait_url_loop

:fail
echo.
echo Start-up failed. See the message above. Logs: logs.bat
exit /b 1

@echo off
rem Follow logs:  logs.bat            (all services)
rem               logs.bat backend    (one of: db redis mailpit backend worker beat frontend)
cd /d "%~dp0"
docker compose logs -f --tail=200 %*

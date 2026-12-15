@echo off
rem Stop SkillBridge. Database, uploads and the model cache are kept.
cd /d "%~dp0"
docker compose stop
echo SkillBridge stopped. Your data is preserved. Start again with start.bat

# Troubleshooting

| Symptom | Cause and fix |
|---|---|
| `start.bat` says Docker is not running | Start Docker Desktop and wait for "Engine running", then run `start.bat` again. |
| Port 3000, 8000 or 8025 already in use | Stop the other program, or change the left side of the port mapping in `docker-compose.yml` (for example `"127.0.0.1:3001:3000"`) and set `FRONTEND_URL` accordingly in `.env`. |
| "`.env still contains CHANGE_ME`" | Delete `.env` and run the start script again to regenerate it, or replace the placeholders yourself. |
| No verification email | Open Mailpit at http://localhost:8025. Check **Admin > Email logs** for failures. In production check the `SMTP_*` settings. |
| Student registration: "This code has expired" / "Too many wrong codes" | Codes last 10 minutes and allow 5 wrong tries. Click **Resend code** (after 60 s). Locally the email is in Mailpit (http://localhost:8025). |
| "Verification link invalid or expired" | Links work once and expire after 48 hours. Log in and use **Resend email**. |
| Login says "Too many attempts" | Rate limit: 10 login attempts per 15 minutes. Wait and try again. |
| Recommendations are empty | The student needs a verified email and skills, and there must be published opportunities from verified organizations. Matches are calculated in the background (worker); check `logs.bat worker`. |
| Admin shows "Semantic model: unavailable" | The image was built with `INSTALL_ML=false`, or the model download failed (no internet). Matching still works without it. Rebuild with `INSTALL_ML=true` and use **Retry loading model**, or run `docker compose exec worker python -m app.cli init-model`. |
| Uploads fail with "Permission denied" on Linux | The containers fix ownership of `data/*` and `ai_models` at start. If you created these folders with another user, run `sudo chown -R 1000:1000 data ai_models`. |
| Uploaded file rejected | Only PDF/DOCX resumes (10 MB) and PDF/JPG/PNG documents (10 MB) or JPG/PNG images (5 MB) are accepted, and the content must match the extension. |
| Migrations fail | `logs.bat db` and `docker compose run --rm backend alembic upgrade head` to see the error. Restore the last backup if the database was damaged. |
| A page shows "An unexpected error occurred" | Run `logs.bat backend` and look for the traceback; please report it with the time it happened. |
| Start over with an empty database (deletes everything) | `docker compose down -v` removes the database and Redis volumes. Take a backup first. Uploaded files in `data/` are not deleted by this. |

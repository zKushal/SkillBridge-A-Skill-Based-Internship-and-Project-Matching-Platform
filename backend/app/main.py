"""SkillBridge FastAPI application."""
from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

import app.tasks.dispatch  # noqa: F401  (registers after-commit task dispatch)
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.errors import register_error_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def _log_email_target() -> None:
    from app.services.email import smtp_summary

    logging.getLogger("skillbridge.email").info("Email delivery: %s", smtp_summary())


_log_email_target()

app = FastAPI(
    title="SkillBridge API",
    version="1.0.0",
    description="Connect Skills. Discover Opportunities. Build Careers. — REST API (v1). "
    "Authentication uses an HttpOnly session cookie; unsafe requests need the X-CSRF-Token header "
    "matching the sb_csrf cookie.",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-CSRF-Token"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if not request.url.path.startswith(("/docs", "/redoc", "/openapi.json")):
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
    if settings.is_production:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


register_error_handlers(app)
app.include_router(api_router)


@app.get("/", include_in_schema=False)
def root():
    return {"name": settings.APP_NAME, "docs": "/docs", "health": "/api/v1/health"}

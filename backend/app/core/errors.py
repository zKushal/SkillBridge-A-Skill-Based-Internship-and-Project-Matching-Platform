"""Consistent error response format: {"error": {"code", "message", "details"}}."""
from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.friendly_errors import friendly_message, summary_message

log = logging.getLogger("skillbridge")


class AppError(Exception):
    def __init__(self, status_code: int, code: str, message: str, details: Any = None):
        self.status_code, self.code, self.message, self.details = status_code, code, message, details


def NotFound(what: str = "Resource") -> AppError:
    return AppError(404, "not_found", f"{what} not found")


def Forbidden(message: str = "You do not have permission to perform this action") -> AppError:
    return AppError(403, "forbidden", message)


def BadRequest(message: str, code: str = "bad_request", details: Any = None) -> AppError:
    return AppError(400, code, message, details)


def Conflict(message: str, code: str = "conflict") -> AppError:
    return AppError(409, code, message)


def ValidationFailed(errors: list[dict], loc_prefix: int = 0) -> AppError:
    """422 with one friendly message per field. `loc_prefix` drops leading loc parts such as "body"."""
    details, seen = [], set()
    for e in errors:
        field = ".".join(str(p) for p in e["loc"][loc_prefix:])
        message = friendly_message(e)
        if (field, message) in seen:  # e.g. one bad value tried against several union types
            continue
        seen.add((field, message))
        details.append({"field": field, "message": message})
    return AppError(422, "validation_error", summary_message(list(dict.fromkeys(d["message"] for d in details))), details)


def _body(code: str, message: str, details: Any = None) -> dict:
    return {"error": {"code": code, "message": message, "details": details}}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(_: Request, exc: AppError):
        return JSONResponse(status_code=exc.status_code, content=_body(exc.code, exc.message, exc.details))

    @app.exception_handler(StarletteHTTPException)
    async def _http_error(_: Request, exc: StarletteHTTPException):
        code = {401: "unauthenticated", 403: "forbidden", 404: "not_found", 405: "method_not_allowed", 429: "rate_limited"}.get(
            exc.status_code, "http_error"
        )
        return JSONResponse(
            status_code=exc.status_code, content=_body(code, str(exc.detail)), headers=getattr(exc, "headers", None)
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError):
        err = ValidationFailed(exc.errors(), loc_prefix=1)
        return JSONResponse(status_code=422, content=_body(err.code, err.message, err.details))

    @app.exception_handler(IntegrityError)
    async def _integrity(_: Request, exc: IntegrityError):
        log.warning("Integrity error: %s", exc.orig)
        return JSONResponse(status_code=409, content=_body("conflict", "This change conflicts with existing data"))

    @app.exception_handler(Exception)
    async def _unhandled(_: Request, exc: Exception):
        log.exception("Unhandled error", exc_info=exc)
        return JSONResponse(status_code=500, content=_body("server_error", "An unexpected error occurred"))

"""Application error taxonomy and FastAPI exception handlers.

Every non-2xx response uses the envelope from §5.1 of the rewrite plan::

    {"error": {"code": ..., "message": ..., "retryable": ..., "details": ..., "request_id": ...}}
"""

from __future__ import annotations

import contextlib
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.ids import new_id

_RETRYABLE_CODES = {
    "VLM_UNAVAILABLE",
    "VLM_TIMEOUT",
    "VLM_RATE_LIMITED",
    "OCP_UNAVAILABLE",
    "INTERNAL",
}


class AppError(Exception):
    """A domain error with a stable code, safe message, and optional details."""

    status_code = 400

    def __init__(
        self,
        code: str,
        message: str,
        *,
        status_code: int | None = None,
        retryable: bool | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.retryable = retryable if retryable is not None else code in _RETRYABLE_CODES
        self.details = details or {}


class RunCancelled(AppError):
    """Raised inside a run when a cancellation was requested."""

    def __init__(self, message: str = "The run was cancelled.") -> None:
        super().__init__("RUN_CANCELLED", message, status_code=409)


# --- Common constructors -----------------------------------------------------


def validation_failed(message: str, details: dict[str, Any] | None = None) -> AppError:
    return AppError("VALIDATION_FAILED", message, status_code=422, details=details)


def not_found(code: str, message: str) -> AppError:
    return AppError(code, message, status_code=404)


def conflict(code: str, message: str, details: dict[str, Any] | None = None) -> AppError:
    return AppError(code, message, status_code=409, details=details)


def _error_payload(
    code: str,
    message: str,
    retryable: bool,
    details: dict[str, Any] | None,
    request_id: str,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "retryable": retryable,
            "details": details or {},
            "request_id": request_id,
        }
    }


@contextlib.contextmanager
def request_id_context(request: Request):
    """Attach a request id to the request state (used by middleware/logging)."""

    request.state.request_id = getattr(request.state, "request_id", None) or f"req_{new_id()[:16]}"
    yield request.state.request_id


def install_exception_handlers(app: FastAPI) -> None:
    """Register handlers that translate every failure into the error envelope."""

    @app.exception_handler(AppError)
    async def _app_error_handler(request: Request, exc: AppError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or f"req_{new_id()[:16]}"
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(exc.code, exc.message, exc.retryable, exc.details, request_id),
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or f"req_{new_id()[:16]}"

        def _clean(value: object) -> object:
            if isinstance(value, (str, int, float, bool)) or value is None:
                return value
            if isinstance(value, (list, tuple)):
                return [_clean(item) for item in value]
            if isinstance(value, dict):
                return {str(k): _clean(v) for k, v in value.items()}
            return str(value)

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=_error_payload(
                "VALIDATION_FAILED",
                "The request payload failed validation.",
                False,
                {"errors": _clean(exc.errors())},
                request_id,
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or f"req_{new_id()[:16]}"
        code = {404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}.get(exc.status_code, "HTTP_ERROR")
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_payload(code, str(exc.detail), False, None, request_id),
        )

    @app.exception_handler(Exception)
    async def _unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or f"req_{new_id()[:16]}"
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=_error_payload(
                "INTERNAL",
                "An unexpected error occurred. Check the server logs for details.",
                True,
                None,
                request_id,
            ),
        )

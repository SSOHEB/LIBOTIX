"""RFC 9457 Problem Details, correlation IDs, and security response headers."""

from __future__ import annotations

import uuid
from collections.abc import Mapping

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse, Response

from .logging import get_api_logger, set_log_request_id

DEFAULT_PROBLEM_UUID = "00000000-0000-4000-8000-000000000000"
_LOGGER = get_api_logger("libotix_api.http")


def normalize_request_id(candidate: str | None) -> str:
    """Validate incoming X-Request-ID as UUID, generating a fresh UUID4 otherwise."""
    if candidate:
        try:
            parsed = uuid.UUID(candidate.strip())
            return str(parsed)
        except ValueError:
            pass
    return str(uuid.uuid4())


def security_headers(request_id: str, extra: Mapping[str, str] | None = None) -> dict[str, str]:
    headers = {
        "X-Request-ID": request_id,
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
    }
    if extra:
        headers.update(extra)
    return headers


class ProblemDetailError(Exception):
    """Contract-aligned RFC 9457 domain/HTTP failure without leaking internals."""

    def __init__(
        self,
        *,
        status_code: int,
        slug: str,
        title: str,
        detail: str | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(title)
        self.status_code = status_code
        self.slug = slug
        self.title = title
        self.detail = detail
        self.headers = dict(headers) if headers else {}


def build_problem_response(
    *,
    status_code: int,
    slug: str,
    title: str,
    request_id: str,
    detail: str | None = None,
    extra_headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    """Build a schema-valid Problem response matching reference/api/schemas/domain-contracts.json."""
    payload: dict[str, object] = {
        "type": f"urn:libotix:problem:{slug}",
        "title": title,
        "status": status_code,
        "request_id": request_id,
    }
    if detail:
        payload["detail"] = detail[:4096]
    hdrs = dict(extra_headers or {})
    if status_code in (429, 503) and "Retry-After" not in hdrs:
        hdrs["Retry-After"] = "5"
    return JSONResponse(
        content=payload,
        status_code=status_code,
        media_type="application/problem+json",
        headers=security_headers(request_id, hdrs),
    )


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach validated UUID request_id and fail-safe security headers to every response."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        request_id = normalize_request_id(request.headers.get("X-Request-ID"))
        request.state.request_id = request_id
        set_log_request_id(request_id)
        try:
            response = await call_next(request)
        finally:
            set_log_request_id(None)
        for key, value in security_headers(request_id).items():
            response.headers.setdefault(key, value)
        return response


def register_exception_handlers(app: FastAPI) -> None:
    """Ensure all framework and unhandled exceptions produce sanitized RFC 9457 Problem JSON."""

    @app.exception_handler(ProblemDetailError)
    async def handle_problem_error(request: Request, exc: ProblemDetailError) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
        return build_problem_response(
            status_code=exc.status_code,
            slug=exc.slug,
            title=exc.title,
            request_id=request_id,
            detail=exc.detail,
            extra_headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
        # Distinguish JSON syntax decode errors vs schema field validation
        errors = exc.errors()
        is_json_decode = any(err.get("type") == "json_invalid" for err in errors)
        if is_json_decode:
            return build_problem_response(
                status_code=400,
                slug="malformed-request",
                title="Malformed JSON request body",
                request_id=request_id,
            )
        return build_problem_response(
            status_code=422,
            slug="invalid-request",
            title="Request validation failed",
            request_id=request_id,
            detail="One or more request parameters failed contract validation.",
        )

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_exception(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
        slug_map = {
            400: "bad-request",
            401: "authentication-required",
            403: "forbidden",
            404: "not-found",
            405: "method-not-allowed",
            409: "conflict",
            410: "gone",
            412: "precondition-failed",
            413: "payload-too-large",
            422: "invalid-request",
            428: "precondition-required",
            429: "quota-or-rate-limit",
            503: "temporarily-unavailable",
        }
        status_code = exc.status_code if 400 <= exc.status_code <= 599 else 500
        slug = slug_map.get(status_code, "http-error")
        title = slug.replace("-", " ").title()
        return build_problem_response(
            status_code=status_code,
            slug=slug,
            title=title,
            request_id=request_id,
            extra_headers=exc.headers,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None) or str(uuid.uuid4())
        _LOGGER.error(
            "unhandled_api_error",
            extra={"fields": {"error_type": type(exc).__name__, "path": request.url.path}},
        )
        return build_problem_response(
            status_code=503,
            slug="temporarily-unavailable",
            title="Service temporarily unavailable",
            request_id=request_id,
            detail="An unexpected server condition prevented completing the request.",
        )

"""Typed fail-closed configuration for LIBOTIX CT-02 Application API."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal
from urllib.parse import urlparse

ApiMode = Literal["disabled", "local_control_plane"]

_VALID_MODES = frozenset({"disabled", "local_control_plane"})
_MIN_SECRET_LENGTH = 32
_PLACEHOLDER_SECRETS = frozenset(
    {
        "",
        "changeme",
        "change-me",
        "replace-me",
        "secret",
        "dev-secret",
        "test-secret",
    }
)


def _parse_bool(raw: str | None, *, default: bool) -> bool:
    if raw is None:
        return default
    normalized = raw.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError("invalid boolean configuration flag")


def _parse_positive_int(raw: str | None, *, default: int, name: str) -> int:
    if raw is None:
        return default
    try:
        value = int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if value <= 0:
        raise ValueError(f"{name} must be positive")
    return value


def _validate_secret(value: str | None, *, field_name: str, required: bool) -> str | None:
    if value is None or not value.strip():
        if required:
            raise ValueError(f"{field_name} is required and cannot be empty")
        return None
    stripped = value.strip()
    if stripped.lower() in _PLACEHOLDER_SECRETS or len(stripped) < _MIN_SECRET_LENGTH:
        raise ValueError(f"{field_name} does not meet minimum strength")
    return stripped


def _parse_origins(raw: str | None) -> tuple[str, ...]:
    if raw is None or not raw.strip():
        return ("http://127.0.0.1:5173", "http://localhost:5173")
    items = tuple(part.strip() for part in raw.split(",") if part.strip())
    for origin in items:
        if origin == "*":
            raise ValueError("wildcard CORS origin is forbidden")
        parsed = urlparse(origin)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc:
            raise ValueError("CORS origin must be an explicit http/https origin")
    return items


@dataclass(frozen=True)
class APIConfig:
    """Fail-closed configuration for CT-02 Application API."""

    mode: ApiMode = "disabled"
    host: str = "127.0.0.1"
    port: int = 8000
    database_url: str | None = None
    session_secret: str | None = None
    github_webhook_secret: str | None = None
    github_client_id: str | None = None
    github_client_secret: str | None = None
    github_oauth_redirect_allowlist: tuple[str, ...] = ("http://127.0.0.1:5173/auth/complete",)
    github_api_base_url: str = "https://api.github.com"
    s3_endpoint_url: str | None = None
    s3_bucket: str | None = None
    s3_access_key: str | None = None
    s3_secret_key: str | None = None
    s3_region: str = "us-east-1"
    s3_max_object_bytes: int = 10 * 1024 * 1024
    max_webhook_body_bytes: int = 1024 * 1024
    allowed_origins: tuple[str, ...] = ("http://127.0.0.1:5173", "http://localhost:5173")
    cookie_secure: bool = True
    enable_local_test_auth: bool = False
    langsmith_tracing: bool = False
    external_telemetry_enabled: bool = False

    def __post_init__(self) -> None:
        if self.mode not in _VALID_MODES:
            raise ValueError("api mode is unavailable")
        if self.langsmith_tracing is not False:
            raise ValueError("LangSmith tracing must remain disabled until Q01")
        if self.external_telemetry_enabled is not False:
            raise ValueError("external telemetry must remain disabled")
        for origin in self.allowed_origins:
            if origin == "*":
                raise ValueError("wildcard CORS origin is forbidden")
        if self.mode == "local_control_plane":
            if not self.database_url or not self.database_url.startswith("postgresql"):
                raise ValueError("postgresql database_url is required in local_control_plane mode")
            _validate_secret(
                self.session_secret, field_name="LIBOTIX_SESSION_SECRET", required=True
            )
            _validate_secret(
                self.github_webhook_secret,
                field_name="LIBOTIX_GITHUB_WEBHOOK_SECRET",
                required=True,
            )
        else:
            if self.enable_local_test_auth:
                raise ValueError("local test auth cannot be enabled when api mode is disabled")

        parsed_gh = urlparse(self.github_api_base_url)
        if parsed_gh.scheme != "https" or parsed_gh.netloc != "api.github.com":
            raise ValueError("github_api_base_url must remain on https://api.github.com")

    @classmethod
    def from_environment(cls, environment: Mapping[str, str] | None = None) -> APIConfig:
        """Build and validate APIConfig from environment mapping without leaking secrets."""
        env = os.environ if environment is None else environment
        raw_mode = env.get("LIBOTIX_API_MODE", "disabled")
        if raw_mode not in _VALID_MODES:
            raise ValueError("api mode is unavailable")

        langsmith = _parse_bool(env.get("LIBOTIX_LANGSMITH_TRACING"), default=False)
        langchain_v2 = _parse_bool(env.get("LANGCHAIN_TRACING_V2"), default=False)
        if langsmith or langchain_v2:
            raise ValueError("LangSmith tracing must remain disabled until Q01")

        ext_telemetry = _parse_bool(env.get("LIBOTIX_EXTERNAL_TELEMETRY"), default=False)
        if ext_telemetry:
            raise ValueError("external telemetry must remain disabled")

        is_local = raw_mode == "local_control_plane"
        session_secret = _validate_secret(
            env.get("LIBOTIX_SESSION_SECRET"),
            field_name="LIBOTIX_SESSION_SECRET",
            required=is_local,
        )
        webhook_secret = _validate_secret(
            env.get("LIBOTIX_GITHUB_WEBHOOK_SECRET"),
            field_name="LIBOTIX_GITHUB_WEBHOOK_SECRET",
            required=is_local,
        )

        redirect_raw = env.get(
            "LIBOTIX_OAUTH_REDIRECT_ALLOWLIST", "http://127.0.0.1:5173/auth/complete"
        )
        redirects = tuple(item.strip() for item in redirect_raw.split(",") if item.strip())
        if not redirects:
            raise ValueError("LIBOTIX_OAUTH_REDIRECT_ALLOWLIST cannot be empty")
        for redirect in redirects:
            parsed = urlparse(redirect)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("OAuth redirect URI must be an explicit http/https URL")

        return cls(
            mode=raw_mode,  # type: ignore[arg-type]
            host=env.get("LIBOTIX_API_HOST", "127.0.0.1").strip() or "127.0.0.1",
            port=_parse_positive_int(env.get("LIBOTIX_API_PORT"), default=8000, name="port"),
            database_url=(env.get("LIBOTIX_DATABASE_URL") or "").strip() or None,
            session_secret=session_secret,
            github_webhook_secret=webhook_secret,
            github_client_id=(env.get("LIBOTIX_GITHUB_CLIENT_ID") or "").strip() or None,
            github_client_secret=(env.get("LIBOTIX_GITHUB_CLIENT_SECRET") or "").strip() or None,
            github_oauth_redirect_allowlist=redirects,
            github_api_base_url=env.get(
                "LIBOTIX_GITHUB_API_BASE_URL", "https://api.github.com"
            ).strip(),
            s3_endpoint_url=(env.get("LIBOTIX_S3_ENDPOINT_URL") or "").strip() or None,
            s3_bucket=(env.get("LIBOTIX_S3_BUCKET") or "").strip() or None,
            s3_access_key=(env.get("LIBOTIX_S3_ACCESS_KEY") or "").strip() or None,
            s3_secret_key=(env.get("LIBOTIX_S3_SECRET_KEY") or "").strip() or None,
            s3_region=env.get("LIBOTIX_S3_REGION", "us-east-1").strip() or "us-east-1",
            s3_max_object_bytes=_parse_positive_int(
                env.get("LIBOTIX_S3_MAX_OBJECT_BYTES"),
                default=10 * 1024 * 1024,
                name="s3_max_object_bytes",
            ),
            max_webhook_body_bytes=_parse_positive_int(
                env.get("LIBOTIX_MAX_WEBHOOK_BODY_BYTES"),
                default=1024 * 1024,
                name="max_webhook_body_bytes",
            ),
            allowed_origins=_parse_origins(env.get("LIBOTIX_ALLOWED_ORIGINS")),
            cookie_secure=_parse_bool(env.get("LIBOTIX_COOKIE_SECURE"), default=True),
            enable_local_test_auth=_parse_bool(
                env.get("LIBOTIX_ENABLE_LOCAL_TEST_AUTH"),
                default=False,
            ),
            langsmith_tracing=False,
            external_telemetry_enabled=False,
        )

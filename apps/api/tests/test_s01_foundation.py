"""S01 unit tests for CT-02 config, readiness, RFC 9457 errors, request IDs, and redaction."""

from __future__ import annotations

import json
import logging
import sys
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from libotix_api.app import create_app
from libotix_api.config import APIConfig
from libotix_api.errors import ProblemDetailError
from libotix_api.health import readiness_snapshot
from libotix_api.logging import RedactingJsonFormatter

STRONG_SECRET = "a" * 40


def _local_env(**overrides: str) -> dict[str, str]:
    base = {
        "LIBOTIX_API_MODE": "local_control_plane",
        "LIBOTIX_DATABASE_URL": "postgresql+psycopg://user:pass@127.0.0.1:5432/libotix",
        "LIBOTIX_SESSION_SECRET": STRONG_SECRET,
        "LIBOTIX_GITHUB_WEBHOOK_SECRET": "b" * 40,
    }
    base.update(overrides)
    return base


def test_default_config_fails_closed_disabled() -> None:
    cfg = APIConfig.from_environment({})
    assert cfg.mode == "disabled"
    assert cfg.langsmith_tracing is False
    assert cfg.external_telemetry_enabled is False
    assert cfg.enable_local_test_auth is False


def test_invalid_mode_and_weak_secrets_rejected_without_echo() -> None:
    with pytest.raises(ValueError) as exc_mode:
        APIConfig.from_environment({"LIBOTIX_API_MODE": "live-secret-mode"})
    assert "live-secret-mode" not in str(exc_mode.value)

    secret_val = "short-secret-value-xyz"
    with pytest.raises(ValueError) as exc_sec:
        APIConfig.from_environment(_local_env(LIBOTIX_SESSION_SECRET=secret_val))
    assert secret_val not in str(exc_sec.value)

    with pytest.raises(ValueError):
        APIConfig.from_environment(_local_env(LIBOTIX_ALLOWED_ORIGINS="*"))


def test_langsmith_and_external_telemetry_cannot_be_enabled() -> None:
    with pytest.raises(ValueError):
        APIConfig.from_environment(_local_env(LIBOTIX_LANGSMITH_TRACING="true"))
    with pytest.raises(ValueError):
        APIConfig.from_environment(_local_env(LANGCHAIN_TRACING_V2="1"))
    with pytest.raises(ValueError):
        APIConfig.from_environment(_local_env(LIBOTIX_EXTERNAL_TELEMETRY="true"))


def test_readiness_requires_strict_boolean_true_for_db_and_storage() -> None:
    assert readiness_snapshot(running=True, dependencies={"database": True, "storage": True}).ready

    for bad_value in (None, 1, "ok", "true", [], {}):
        snap = readiness_snapshot(
            running=True,
            dependencies={"database": bad_value, "storage": True},
        )
        assert snap.ready is False
        assert snap.contract_status == "DEGRADED"

    missing = readiness_snapshot(running=True, dependencies={"database": True})
    assert missing.ready is False
    assert "MISSING_DEPENDENCY_STORAGE" in missing.reason_codes

    stopped = readiness_snapshot(
        running=False,
        dependencies={"database": True, "storage": True},
    )
    assert stopped.live is False
    assert stopped.ready is False
    assert stopped.contract_status == "UNAVAILABLE"


def test_app_factory_no_public_health_or_docs_and_emits_rfc9457_problem() -> None:
    cfg = APIConfig.from_environment(_local_env())
    app = create_app(cfg)

    @app.get("/_test/boom")
    def _boom() -> None:
        raise RuntimeError("postgresql://secret_user:secret_pass@127.0.0.1/internal")

    @app.get("/_test/domain")
    def _domain() -> None:
        raise ProblemDetailError(status_code=409, slug="idempotency-conflict", title="Conflict")

    with TestClient(app, raise_server_exceptions=False) as client:
        assert app.state.evaluate_readiness().live is True
        assert app.state.evaluate_readiness().ready is False

        # No invented public health/docs/openapi endpoints
        for route in ("/health", "/healthz", "/ready", "/docs", "/openapi.json"):
            res = client.get(route)
            assert res.status_code == 404
            assert res.headers["content-type"].startswith("application/problem+json")
            uuid.UUID(res.headers["X-Request-ID"])

        # Custom correlation ID propagates cleanly
        custom_id = "10000000-0000-4000-8000-000000000099"
        domain_res = client.get("/_test/domain", headers={"X-Request-ID": custom_id})
        assert domain_res.status_code == 409
        assert domain_res.headers["X-Request-ID"] == custom_id
        assert domain_res.json() == {
            "type": "urn:libotix:problem:idempotency-conflict",
            "title": "Conflict",
            "status": 409,
            "request_id": custom_id,
        }

        # Unexpected exception never exposes SQL URL, password, or stack trace
        boom_res = client.get("/_test/boom")
        assert boom_res.status_code == 503
        assert boom_res.headers["Retry-After"] == "5"
        body = boom_res.json()
        assert body["status"] == 503
        assert "secret_pass" not in boom_res.text
        assert "postgresql://" not in boom_res.text
        assert "Traceback" not in boom_res.text


def test_structured_logger_redacts_secrets() -> None:
    formatter = RedactingJsonFormatter()
    record = logging.LogRecord(
        name="libotix_api.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Attempt with " + "ghp_" + "0" * 36,
        args=(),
        exc_info=None,
    )
    record.fields = {"session_secret": "top-secret-value", "safe": "ok"}  # type: ignore[attr-defined]
    rendered = json.loads(formatter.format(record))
    assert "ghp_" not in rendered["message"]
    assert rendered["fields"]["session_secret"] == "[REDACTED]"
    assert rendered["fields"]["safe"] == "ok"

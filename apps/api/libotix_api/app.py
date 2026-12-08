"""Application factory for LIBOTIX CT-02 Application API."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import APIConfig
from .db.session import DatabaseManager
from .errors import RequestContextMiddleware, register_exception_handlers
from .health import ReadinessSnapshot, readiness_snapshot
from .logging import get_api_logger
from .routers import auth, cases, github, workspaces
from .security.auth import SessionManager
from .services.artifacts import ArtifactService, ArtifactStore, Boto3S3ArtifactStore

_LOGGER = get_api_logger("libotix_api.app")


class DisabledDependencyChecks:
    """Default dependency probes that fail closed (False) when disabled."""

    def check_dependencies(self) -> Mapping[str, object]:
        return {"database": False, "storage": False}


def create_app(
    config: APIConfig | None = None,
    *,
    dependency_probe: Callable[[], Mapping[str, object]] | None = None,
    db_manager: DatabaseManager | None = None,
    artifact_store: ArtifactStore | None = None,
    lifespan_hooks: tuple[Callable[[FastAPI], Any] | None, Callable[[FastAPI], Any] | None] = (
        None,
        None,
    ),
) -> FastAPI:
    """Construct the CT-02 FastAPI application with fail-closed defaults."""
    resolved = config if config is not None else APIConfig.from_environment()
    on_startup, on_shutdown = lifespan_hooks

    owned_db: DatabaseManager | None = None
    active_db: DatabaseManager | None = db_manager
    active_store: ArtifactStore | None = artifact_store
    session_mgr: SessionManager | None = None

    if resolved.mode == "local_control_plane":
        if active_db is None and resolved.database_url:
            owned_db = DatabaseManager(resolved.database_url)
            active_db = owned_db
        if active_store is None:
            active_store = Boto3S3ArtifactStore.from_config(resolved)
        if resolved.session_secret:
            session_mgr = SessionManager(resolved.session_secret)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.running = True
        if on_startup is not None:
            result = on_startup(app)
            if hasattr(result, "__await__"):
                await result
        _LOGGER.info("api_started", extra={"fields": {"mode": resolved.mode}})
        try:
            yield
        finally:
            app.state.running = False
            if on_shutdown is not None:
                result = on_shutdown(app)
                if hasattr(result, "__await__"):
                    await result
            if owned_db is not None:
                owned_db.dispose()
            _LOGGER.info("api_stopped")

    app = FastAPI(
        title="LIBOTIX Application API",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
        lifespan=lifespan,
    )
    app.state.config = resolved
    app.state.running = False
    app.state.db_manager = active_db
    app.state.artifact_store = active_store
    app.state.artifact_service = ArtifactService(active_store) if active_store else None
    app.state.session_manager = session_mgr

    def _default_probe() -> Mapping[str, object]:
        return {
            "database": active_db.health_check() if active_db is not None else False,
            "storage": active_store.health_check() if active_store is not None else False,
        }

    def evaluate_readiness() -> ReadinessSnapshot:
        running = bool(getattr(app.state, "running", False))
        if resolved.mode == "disabled":
            return readiness_snapshot(running=running, dependencies={})
        probe_fn = dependency_probe or _default_probe
        deps = probe_fn()
        return readiness_snapshot(running=running, dependencies=deps)

    app.state.evaluate_readiness = evaluate_readiness

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(resolved.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "If-Match",
            "X-CSRF-Token",
            "X-Request-ID",
        ],
        expose_headers=["ETag", "Location", "Retry-After", "X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)
    register_exception_handlers(app)

    if resolved.mode == "local_control_plane":
        app.include_router(auth.router)
        app.include_router(workspaces.router)
        app.include_router(github.router)
        app.include_router(cases.router)

    return app

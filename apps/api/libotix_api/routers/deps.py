"""Shared FastAPI dependencies for database sessions, auth, and services."""

from __future__ import annotations

import uuid
from collections.abc import Generator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from ..config import APIConfig
from ..db.session import DatabaseManager
from ..errors import ProblemDetailError
from ..security.auth import SessionClaims, SessionManager, extract_session_claims
from ..services.artifacts import ArtifactService


def get_config(request: Request) -> APIConfig:
    return request.app.state.config


def get_request_id(request: Request) -> uuid.UUID:
    raw = getattr(request.state, "request_id", None)
    return uuid.UUID(raw) if raw else uuid.uuid4()


def get_db_manager(request: Request) -> DatabaseManager:
    mgr: DatabaseManager | None = getattr(request.app.state, "db_manager", None)
    if mgr is None:
        raise ProblemDetailError(
            status_code=503,
            slug="temporarily-unavailable",
            title="Database service is unavailable",
        )
    return mgr


def get_db(request: Request) -> Generator[Session, None, None]:
    mgr = get_db_manager(request)
    with mgr.session() as db:
        yield db


def get_session_manager(request: Request) -> SessionManager:
    mgr: SessionManager | None = getattr(request.app.state, "session_manager", None)
    if mgr is None:
        raise ProblemDetailError(
            status_code=503,
            slug="temporarily-unavailable",
            title="Session service is unavailable",
        )
    return mgr


def get_artifact_service(request: Request) -> ArtifactService:
    svc: ArtifactService | None = getattr(request.app.state, "artifact_service", None)
    if svc is None:
        raise ProblemDetailError(
            status_code=503,
            slug="temporarily-unavailable",
            title="Artifact storage service is unavailable",
        )
    return svc


def require_session_read(request: Request) -> SessionClaims:
    return extract_session_claims(request, require_csrf=False)


def require_session_mutation(request: Request) -> SessionClaims:
    return extract_session_claims(request, require_csrf=True)


ConfigDep = Annotated[APIConfig, Depends(get_config)]
RequestIdDep = Annotated[uuid.UUID, Depends(get_request_id)]
DbDep = Annotated[Session, Depends(get_db)]
SessionMgrDep = Annotated[SessionManager, Depends(get_session_manager)]
ArtifactSvcDep = Annotated[ArtifactService, Depends(get_artifact_service)]
ReadClaimsDep = Annotated[SessionClaims, Depends(require_session_read)]
MutationClaimsDep = Annotated[SessionClaims, Depends(require_session_mutation)]

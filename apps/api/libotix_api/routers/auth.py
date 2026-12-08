"""Authentication, session, CSRF token issuance, and logout endpoints."""

from __future__ import annotations

from typing import Annotated
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request
from sqlalchemy import select
from starlette.responses import RedirectResponse, Response

from ..config import APIConfig
from ..db.models import Membership, User
from ..errors import ProblemDetailError
from ..schemas import RoleName, SessionDTO, SessionMembershipDTO
from ..security.auth import ALL_ROLES, session_cookie_name
from .deps import ConfigDep, DbDep, MutationClaimsDep, ReadClaimsDep, SessionMgrDep

router = APIRouter(prefix="/api/v1", tags=["auth"])


def _safe_redirect_target(redirect_uri: str | None, config: APIConfig) -> str:
    if redirect_uri is None:
        return config.github_oauth_redirect_allowlist[0]
    if redirect_uri not in config.github_oauth_redirect_allowlist:
        raise ProblemDetailError(
            status_code=400,
            slug="disallowed-redirect",
            title="Redirect URI is not in the configured allowlist",
        )
    return redirect_uri


@router.get("/auth/github/start")
def begin_login(
    config: ConfigDep,
    session_mgr: SessionMgrDep,
    redirect_uri: Annotated[str | None, Query(min_length=1, max_length=2048)] = None,
) -> RedirectResponse:
    target = _safe_redirect_target(redirect_uri, config)
    state = session_mgr.issue_oauth_state(redirect_uri=target)
    if config.github_client_id:
        params = urlencode(
            {
                "client_id": config.github_client_id,
                "redirect_uri": target,
                "state": state,
            }
        )
        return RedirectResponse(
            url=f"https://github.com/login/oauth/authorize?{params}", status_code=303
        )
    if config.enable_local_test_auth:
        params = urlencode({"state": state})
        return RedirectResponse(url=f"{target}?{params}", status_code=303)
    raise ProblemDetailError(
        status_code=503,
        slug="oauth-unconfigured",
        title="GitHub OAuth login is not configured",
    )


@router.get("/auth/github/callback")
def finish_login(
    request: Request,
    config: ConfigDep,
    db: DbDep,
    session_mgr: SessionMgrDep,
    code: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
    state: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
    error: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
) -> RedirectResponse:
    if error:
        raise ProblemDetailError(
            status_code=401,
            slug="oauth-denied",
            title="External identity authorization denied",
        )
    if not state or not code:
        raise ProblemDetailError(
            status_code=400,
            slug="invalid-oauth-callback",
            title="Missing OAuth state or authorization code",
        )
    redirect_target = session_mgr.verify_oauth_state(state)
    _safe_redirect_target(redirect_target, config)

    if not config.enable_local_test_auth:
        raise ProblemDetailError(
            status_code=503,
            slug="oauth-exchange-unavailable",
            title="Live GitHub OAuth code exchange is unavailable offline",
        )

    if not code.startswith("test-subject:"):
        raise ProblemDetailError(
            status_code=401,
            slug="invalid-local-test-code",
            title="Invalid local test authentication code",
        )
    subject = code[len("test-subject:") :].strip()
    user = db.scalars(select(User).where(User.github_subject == subject)).first()
    if user is None:
        raise ProblemDetailError(
            status_code=403,
            slug="invitation-required",
            title="User is not invited to any workspace",
        )

    token, _claims = session_mgr.issue_session(user_id=user.id)
    response = RedirectResponse(url=redirect_target, status_code=303)
    response.set_cookie(
        key=session_cookie_name(config),
        value=token,
        httponly=True,
        secure=config.cookie_secure,
        samesite="lax",
        path="/",
    )
    _ = request
    return response


@router.get("/session", response_model=SessionDTO)
def get_session(
    claims: ReadClaimsDep,
    db: DbDep,
) -> SessionDTO:
    memberships = db.scalars(
        select(Membership).where(
            Membership.user_id == claims.user_id,
            Membership.active.is_(True),
        )
    ).all()
    membership_dtos: list[SessionMembershipDTO] = []
    for row in memberships:
        valid_roles: list[RoleName] = [
            str(r)
            for r in row.roles
            if str(r) in ALL_ROLES  # type: ignore[misc]
        ]
        membership_dtos.append(
            SessionMembershipDTO(workspace_id=row.workspace_id, roles=valid_roles)
        )
    return SessionDTO(
        user_id=claims.user_id,
        memberships=membership_dtos,
        csrf_token=claims.csrf_token,
    )


@router.post("/session/logout", status_code=204)
def logout(
    claims: MutationClaimsDep,
    config: ConfigDep,
    session_mgr: SessionMgrDep,
) -> Response:
    session_mgr.revoke(claims.jti)
    response = Response(status_code=204)
    response.delete_cookie(key=session_cookie_name(config), path="/")
    return response

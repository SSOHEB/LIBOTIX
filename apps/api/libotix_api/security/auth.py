"""Signed session cookies, CSRF validation, OAuth state/redirects, and RBAC checks."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time
import uuid
from collections.abc import Iterable
from dataclasses import dataclass

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import APIConfig
from ..db.models import AuditEvent, Membership, Repository, RepositoryGrant, User
from ..errors import ProblemDetailError

SESSION_COOKIE_SECURE = "__Host-libotix_session"
SESSION_COOKIE_LOCAL = "libotix_session"

ROLE_ENGINEER = "ENGINEER"
ROLE_REVIEWER = "REVIEWER"
ROLE_REPOSITORY_OWNER = "REPOSITORY_OWNER"
ROLE_ENGINEERING_LEAD = "ENGINEERING_LEAD"
ROLE_OPERATOR = "OPERATOR"
ROLE_TESTER = "TESTER"

ALL_ROLES = frozenset(
    {
        ROLE_ENGINEER,
        ROLE_REVIEWER,
        ROLE_REPOSITORY_OWNER,
        ROLE_ENGINEERING_LEAD,
        ROLE_OPERATOR,
        ROLE_TESTER,
    }
)


@dataclass(frozen=True)
class SessionClaims:
    user_id: uuid.UUID
    csrf_token: str
    jti: str
    exp: int


@dataclass(frozen=True)
class AuthorizedContext:
    claims: SessionClaims
    user: User
    membership: Membership
    roles: frozenset[str]


class SessionManager:
    """Stateless HMAC-SHA256 signed session tokens with server-side revocation set."""

    def __init__(self, secret: str, *, ttl_seconds: int = 3600) -> None:
        self._secret = secret.encode("utf-8")
        self._ttl_seconds = ttl_seconds
        self._revoked_jtis: set[str] = set()

    def _sign(self, payload_b64: str) -> str:
        sig = hmac.new(self._secret, payload_b64.encode("ascii"), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(sig).decode("ascii").rstrip("=")

    def issue_session(
        self,
        *,
        user_id: uuid.UUID,
        now: int | None = None,
    ) -> tuple[str, SessionClaims]:
        current = int(time.time()) if now is None else now
        claims = SessionClaims(
            user_id=user_id,
            csrf_token=secrets.token_urlsafe(24),
            jti=str(uuid.uuid4()),
            exp=current + self._ttl_seconds,
        )
        raw = json.dumps(
            {
                "uid": str(claims.user_id),
                "csrf": claims.csrf_token,
                "jti": claims.jti,
                "exp": claims.exp,
            },
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        payload_b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
        token = f"{payload_b64}.{self._sign(payload_b64)}"
        return token, claims

    def verify_session(self, token: str, *, now: int | None = None) -> SessionClaims:
        if "." not in token:
            raise ProblemDetailError(
                status_code=401,
                slug="authentication-required",
                title="Authentication required",
            )
        payload_b64, sig_b64 = token.split(".", 1)
        expected = self._sign(payload_b64)
        if not hmac.compare_digest(sig_b64, expected):
            raise ProblemDetailError(
                status_code=401,
                slug="authentication-required",
                title="Authentication required",
            )
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        try:
            data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
            claims = SessionClaims(
                user_id=uuid.UUID(data["uid"]),
                csrf_token=str(data["csrf"]),
                jti=str(data["jti"]),
                exp=int(data["exp"]),
            )
        except (ValueError, KeyError, TypeError) as exc:
            raise ProblemDetailError(
                status_code=401,
                slug="authentication-required",
                title="Authentication required",
            ) from exc

        current = int(time.time()) if now is None else now
        if claims.exp <= current or claims.jti in self._revoked_jtis:
            raise ProblemDetailError(
                status_code=401,
                slug="authentication-required",
                title="Session expired or revoked",
            )
        return claims

    def revoke(self, jti: str) -> None:
        self._revoked_jtis.add(jti)

    def issue_oauth_state(self, *, redirect_uri: str, now: int | None = None) -> str:
        current = int(time.time()) if now is None else now
        raw = json.dumps(
            {
                "nonce": secrets.token_urlsafe(16),
                "redirect_uri": redirect_uri,
                "exp": current + 600,
            },
            separators=(",", ":"),
            sort_keys=True,
        ).encode("utf-8")
        payload_b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
        return f"{payload_b64}.{self._sign(payload_b64)}"

    def verify_oauth_state(self, state: str, *, now: int | None = None) -> str:
        if "." not in state:
            raise ProblemDetailError(
                status_code=400,
                slug="invalid-oauth-state",
                title="Invalid OAuth state",
            )
        payload_b64, sig_b64 = state.split(".", 1)
        if not hmac.compare_digest(sig_b64, self._sign(payload_b64)):
            raise ProblemDetailError(
                status_code=400,
                slug="invalid-oauth-state",
                title="Invalid OAuth state",
            )
        padded = payload_b64 + "=" * (-len(payload_b64) % 4)
        try:
            data = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")))
            exp = int(data["exp"])
            redirect_uri = str(data["redirect_uri"])
        except (ValueError, KeyError, TypeError) as exc:
            raise ProblemDetailError(
                status_code=400,
                slug="invalid-oauth-state",
                title="Invalid OAuth state",
            ) from exc
        current = int(time.time()) if now is None else now
        if exp <= current:
            raise ProblemDetailError(
                status_code=400,
                slug="invalid-oauth-state",
                title="Expired OAuth state",
            )
        return redirect_uri


def session_cookie_name(config: APIConfig) -> str:
    return SESSION_COOKIE_SECURE if config.cookie_secure else SESSION_COOKIE_LOCAL


def extract_session_claims(
    request: Request,
    *,
    require_csrf: bool,
) -> SessionClaims:
    config: APIConfig = request.app.state.config
    manager: SessionManager | None = getattr(request.app.state, "session_manager", None)
    if manager is None:
        raise ProblemDetailError(
            status_code=503,
            slug="temporarily-unavailable",
            title="Authentication unavailable",
        )
    token = request.cookies.get(SESSION_COOKIE_SECURE) or request.cookies.get(SESSION_COOKIE_LOCAL)
    if not token:
        raise ProblemDetailError(
            status_code=401,
            slug="authentication-required",
            title="Authentication required",
        )
    claims = manager.verify_session(token)
    if require_csrf:
        csrf_header = request.headers.get("X-CSRF-Token")
        if not csrf_header or not hmac.compare_digest(csrf_header, claims.csrf_token):
            raise ProblemDetailError(
                status_code=403,
                slug="csrf-validation-failed",
                title="CSRF validation failed",
            )
    _ = config
    return claims


def authorize_workspace(
    db: Session,
    *,
    claims: SessionClaims,
    workspace_id: uuid.UUID,
    allowed_roles: Iterable[str],
    request_id: uuid.UUID | None = None,
) -> AuthorizedContext:
    user = db.get(User, claims.user_id)
    membership = db.scalars(
        select(Membership).where(
            Membership.workspace_id == workspace_id,
            Membership.user_id == claims.user_id,
            Membership.active.is_(True),
        )
    ).first()
    # Cross-workspace denial must not leak workspace existence (SEC-02).
    if user is None or membership is None:
        raise ProblemDetailError(
            status_code=404,
            slug="not-found",
            title="Resource not found",
        )
    roles = frozenset(str(r) for r in membership.roles if str(r) in ALL_ROLES)
    required = frozenset(allowed_roles)
    if not roles.intersection(required):
        if request_id is not None:
            db.add(
                AuditEvent(
                    workspace_id=workspace_id,
                    actor_user_id=user.id,
                    action="ACCESS_DENIED",
                    resource_type="workspace",
                    resource_id=str(workspace_id),
                    request_id=request_id,
                    outcome="DENIED",
                )
            )
            db.flush()
        raise ProblemDetailError(
            status_code=403,
            slug="forbidden",
            title="Insufficient workspace permissions",
        )
    return AuthorizedContext(
        claims=claims,
        user=user,
        membership=membership,
        roles=roles,
    )


def authorize_repository(
    db: Session,
    *,
    ctx: AuthorizedContext,
    workspace_id: uuid.UUID,
    repository_id: uuid.UUID,
) -> Repository:
    repo = db.scalars(
        select(Repository).where(
            Repository.id == repository_id,
            Repository.workspace_id == workspace_id,
        )
    ).first()
    if repo is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Repository not found")
    grant = db.scalars(
        select(RepositoryGrant).where(
            RepositoryGrant.workspace_id == workspace_id,
            RepositoryGrant.repository_id == repository_id,
            RepositoryGrant.membership_id == ctx.membership.id,
            RepositoryGrant.active.is_(True),
        )
    ).first()
    if grant is None and ROLE_REPOSITORY_OWNER not in ctx.roles:
        raise ProblemDetailError(
            status_code=403,
            slug="forbidden",
            title="Repository grant required",
        )
    return repo

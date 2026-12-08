"""Read-only GitHub App connections, repository grants, webhooks, and failure intake."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Header, Query, Request
from sqlalchemy import select

from ..db.models import (
    AuditEvent,
    Failure,
    Membership,
    Repository,
    RepositoryGrant,
    Revision,
    SourceConnection,
)
from ..errors import ProblemDetailError
from ..schemas import (
    ConnectionDTO,
    ConnectionPageDTO,
    ConnectionStartDTO,
    FailureDTO,
    FailurePageDTO,
    GrantDTO,
    GrantPageDTO,
    GrantRequestDTO,
    GrantUpdateDTO,
    ImportRequestDTO,
    PriorityRequestDTO,
    ReceiptDTO,
    RepositoryDTO,
    RepositoryPageDTO,
)
from ..security.auth import (
    ROLE_ENGINEER,
    ROLE_ENGINEERING_LEAD,
    ROLE_OPERATOR,
    ROLE_REPOSITORY_OWNER,
    ROLE_REVIEWER,
    ROLE_TESTER,
    authorize_repository,
    authorize_workspace,
)
from ..services.artifacts import StorageUnavailableError
from ..services.github import GitHubWebhookService
from .deps import (
    ArtifactSvcDep,
    ConfigDep,
    DbDep,
    MutationClaimsDep,
    ReadClaimsDep,
    RequestIdDep,
    SessionMgrDep,
)

router = APIRouter(prefix="/api/v1", tags=["github-intake"])
_WEBHOOK_SERVICE = GitHubWebhookService()


def _to_failure_dto(row: Failure) -> FailureDTO:
    return FailureDTO(
        id=row.id,
        repository_id=row.repository_id,
        revision_id=row.revision_id,
        commit_sha=row.commit_sha,
        job_id=row.job_id,
        run_attempt=row.run_attempt,
        observed_at=row.observed_at,
        evidence_ids=[uuid.UUID(eid) for eid in row.evidence_ids],
        missing_inputs=list(row.missing_inputs),
        priority=row.priority,  # type: ignore[arg-type]
    )


@router.post(
    "/workspaces/{workspace_id}/source-connections/start",
    response_model=ConnectionStartDTO,
    status_code=201,
)
def start_connection(
    workspace_id: uuid.UUID,
    claims: MutationClaimsDep,
    db: DbDep,
    config: ConfigDep,
    session_mgr: SessionMgrDep,
    request_id: RequestIdDep,
) -> ConnectionStartDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_ENGINEER, ROLE_REPOSITORY_OWNER),
        request_id=request_id,
    )
    state = session_mgr.issue_oauth_state(redirect_uri=config.github_oauth_redirect_allowlist[0])
    state_digest = hashlib.sha256(state.encode("utf-8")).hexdigest()
    conn = SourceConnection(
        workspace_id=workspace_id,
        provider="GITHUB",
        status="PENDING",
        oauth_state_digest=state_digest,
    )
    db.add(conn)
    db.flush()
    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=ctx.user.id,
            action="CONNECTION_STARTED",
            resource_type="source_connection",
            resource_id=str(conn.id),
            request_id=request_id,
            outcome="ALLOWED",
        )
    )
    db.commit()
    return ConnectionStartDTO(
        connection_id=conn.id,
        redirect_url=f"https://github.com/apps/libotix/installations/new?state={state}",
    )


@router.get("/integrations/github/installation/callback", response_model=ConnectionDTO)
def complete_connection(
    installation_id: Annotated[int, Query(ge=1)],
    state: Annotated[str, Query(min_length=1, max_length=4096)],
    claims: ReadClaimsDep,
    db: DbDep,
    session_mgr: SessionMgrDep,
    request_id: RequestIdDep,
    setup_action: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
) -> ConnectionDTO:
    _ = setup_action
    session_mgr.verify_oauth_state(state)
    state_digest = hashlib.sha256(state.encode("utf-8")).hexdigest()
    conn = db.scalars(
        select(SourceConnection).where(SourceConnection.oauth_state_digest == state_digest)
    ).first()
    if conn is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Connection not found")
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=conn.workspace_id,
        allowed_roles=(ROLE_ENGINEER, ROLE_REPOSITORY_OWNER),
        request_id=request_id,
    )
    conn.installation_id = installation_id
    conn.status = "ACTIVE"
    conn.credential_ref = f"github-app-installation:{installation_id}"
    conn.oauth_state_digest = None
    db.add(
        AuditEvent(
            workspace_id=conn.workspace_id,
            actor_user_id=ctx.user.id,
            action="CONNECTION_ACTIVATED",
            resource_type="source_connection",
            resource_id=str(conn.id),
            request_id=request_id,
            outcome="ALLOWED",
        )
    )
    db.commit()
    return ConnectionDTO(id=conn.id, provider="GITHUB", status=conn.status)  # type: ignore[arg-type]


@router.get("/workspaces/{workspace_id}/source-connections", response_model=ConnectionPageDTO)
def list_connections(
    workspace_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> ConnectionPageDTO:
    authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(
            ROLE_ENGINEER,
            ROLE_REVIEWER,
            ROLE_REPOSITORY_OWNER,
            ROLE_ENGINEERING_LEAD,
            ROLE_OPERATOR,
        ),
        request_id=request_id,
    )
    rows = db.scalars(
        select(SourceConnection)
        .where(SourceConnection.workspace_id == workspace_id)
        .order_by(SourceConnection.created_at.asc())
    ).all()
    return ConnectionPageDTO(
        items=[
            ConnectionDTO(id=r.id, provider="GITHUB", status=r.status)  # type: ignore[arg-type]
            for r in rows
        ],
        next_cursor=None,
    )


@router.post(
    "/workspaces/{workspace_id}/source-connections/{connection_id}/revoke",
    response_model=ConnectionDTO,
)
def revoke_connection(
    workspace_id: uuid.UUID,
    connection_id: uuid.UUID,
    claims: MutationClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> ConnectionDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_REPOSITORY_OWNER, ROLE_OPERATOR),
        request_id=request_id,
    )
    conn = db.scalars(
        select(SourceConnection).where(
            SourceConnection.id == connection_id,
            SourceConnection.workspace_id == workspace_id,
        )
    ).first()
    if conn is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Connection not found")
    conn.status = "REVOKED"
    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=ctx.user.id,
            action="CONNECTION_REVOKED",
            resource_type="source_connection",
            resource_id=str(conn.id),
            request_id=request_id,
            outcome="ALLOWED",
        )
    )
    db.commit()
    return ConnectionDTO(id=conn.id, provider="GITHUB", status="REVOKED")


@router.get("/workspaces/{workspace_id}/repositories", response_model=RepositoryPageDTO)
def list_repositories(
    workspace_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> RepositoryPageDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(
            ROLE_ENGINEER,
            ROLE_REVIEWER,
            ROLE_REPOSITORY_OWNER,
            ROLE_ENGINEERING_LEAD,
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    if ROLE_REPOSITORY_OWNER in ctx.roles:
        rows = db.scalars(
            select(Repository)
            .where(Repository.workspace_id == workspace_id)
            .order_by(Repository.name.asc())
        ).all()
    else:
        rows = db.scalars(
            select(Repository)
            .join(RepositoryGrant, RepositoryGrant.repository_id == Repository.id)
            .where(
                Repository.workspace_id == workspace_id,
                RepositoryGrant.membership_id == ctx.membership.id,
                RepositoryGrant.active.is_(True),
            )
            .order_by(Repository.name.asc())
        ).all()
    return RepositoryPageDTO(
        items=[
            RepositoryDTO(
                id=r.id,
                name=r.name,
                connection_id=r.connection_id,
                owner_label=r.owner_label,
                owner_evidence_id=r.owner_evidence_id,
            )
            for r in rows
        ],
        next_cursor=None,
    )


@router.get("/workspaces/{workspace_id}/repository-grants", response_model=GrantPageDTO)
def list_grants(
    workspace_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> GrantPageDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(
            ROLE_ENGINEER,
            ROLE_REVIEWER,
            ROLE_REPOSITORY_OWNER,
            ROLE_ENGINEERING_LEAD,
            ROLE_OPERATOR,
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    stmt = select(RepositoryGrant).where(RepositoryGrant.workspace_id == workspace_id)
    if ROLE_REPOSITORY_OWNER not in ctx.roles and ROLE_OPERATOR not in ctx.roles:
        stmt = stmt.where(RepositoryGrant.membership_id == ctx.membership.id)
    rows = db.scalars(stmt.order_by(RepositoryGrant.created_at.asc())).all()
    return GrantPageDTO(
        items=[
            GrantDTO(
                id=g.id,
                repository_id=g.repository_id,
                membership_id=g.membership_id,
                active=g.active,
            )
            for g in rows
        ],
        next_cursor=None,
    )


@router.post(
    "/workspaces/{workspace_id}/repository-grants",
    response_model=GrantDTO,
    status_code=201,
)
def create_grant(
    workspace_id: uuid.UUID,
    body: GrantRequestDTO,
    claims: MutationClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> GrantDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_REPOSITORY_OWNER, ROLE_OPERATOR),
        request_id=request_id,
    )
    repo = db.scalars(
        select(Repository).where(
            Repository.id == body.repository_id,
            Repository.workspace_id == workspace_id,
        )
    ).first()
    member = db.scalars(
        select(Membership).where(
            Membership.id == body.membership_id,
            Membership.workspace_id == workspace_id,
        )
    ).first()
    if repo is None or member is None:
        raise ProblemDetailError(
            status_code=404,
            slug="not-found",
            title="Repository or membership not found in workspace",
        )
    existing = db.scalars(
        select(RepositoryGrant).where(
            RepositoryGrant.repository_id == body.repository_id,
            RepositoryGrant.membership_id == body.membership_id,
        )
    ).first()
    if existing is None:
        grant = RepositoryGrant(
            workspace_id=workspace_id,
            repository_id=body.repository_id,
            membership_id=body.membership_id,
            active=True,
        )
        db.add(grant)
        db.flush()
    else:
        existing.active = True
        grant = existing
    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=ctx.user.id,
            action="REPOSITORY_GRANT_CREATED",
            resource_type="repository_grant",
            resource_id=str(grant.id),
            request_id=request_id,
            outcome="ALLOWED",
        )
    )
    db.commit()
    return GrantDTO(
        id=grant.id,
        repository_id=grant.repository_id,
        membership_id=grant.membership_id,
        active=grant.active,
    )


@router.get("/workspaces/{workspace_id}/repository-grants/{grant_id}", response_model=GrantDTO)
def get_grant(
    workspace_id: uuid.UUID,
    grant_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> GrantDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(
            ROLE_ENGINEER,
            ROLE_REVIEWER,
            ROLE_REPOSITORY_OWNER,
            ROLE_ENGINEERING_LEAD,
            ROLE_OPERATOR,
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    grant = db.scalars(
        select(RepositoryGrant).where(
            RepositoryGrant.id == grant_id,
            RepositoryGrant.workspace_id == workspace_id,
        )
    ).first()
    if grant is None or (
        ROLE_REPOSITORY_OWNER not in ctx.roles
        and ROLE_OPERATOR not in ctx.roles
        and grant.membership_id != ctx.membership.id
    ):
        raise ProblemDetailError(status_code=404, slug="not-found", title="Grant not found")
    return GrantDTO(
        id=grant.id,
        repository_id=grant.repository_id,
        membership_id=grant.membership_id,
        active=grant.active,
    )


@router.patch("/workspaces/{workspace_id}/repository-grants/{grant_id}", response_model=GrantDTO)
def update_grant(
    workspace_id: uuid.UUID,
    grant_id: uuid.UUID,
    body: GrantUpdateDTO,
    claims: MutationClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> GrantDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_REPOSITORY_OWNER, ROLE_OPERATOR),
        request_id=request_id,
    )
    grant = db.scalars(
        select(RepositoryGrant).where(
            RepositoryGrant.id == grant_id,
            RepositoryGrant.workspace_id == workspace_id,
        )
    ).first()
    if grant is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Grant not found")
    grant.active = body.active
    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=ctx.user.id,
            action="REPOSITORY_GRANT_UPDATED",
            resource_type="repository_grant",
            resource_id=str(grant.id),
            request_id=request_id,
            outcome="ALLOWED",
        )
    )
    db.commit()
    return GrantDTO(
        id=grant.id,
        repository_id=grant.repository_id,
        membership_id=grant.membership_id,
        active=grant.active,
    )


@router.post("/webhooks/github", response_model=ReceiptDTO, status_code=202)
async def github_webhook(
    request: Request,
    x_github_delivery: Annotated[str, Header(min_length=1, max_length=255)],
    x_github_event: Annotated[str, Header(min_length=1, max_length=128)],
    config: ConfigDep,
    db: DbDep,
    request_id: RequestIdDep,
    x_hub_signature_256: Annotated[str | None, Header()] = None,
) -> ReceiptDTO:
    if not config.github_webhook_secret:
        raise ProblemDetailError(
            status_code=503,
            slug="webhook-unconfigured",
            title="GitHub webhook secret is unconfigured",
        )
    raw_body = await request.body()
    if len(raw_body) > config.max_webhook_body_bytes:
        raise ProblemDetailError(
            status_code=413,
            slug="payload-too-large",
            title="Webhook payload exceeds maximum allowed size",
        )
    receipt_id, status = _WEBHOOK_SERVICE.process_delivery(
        db,
        webhook_secret=config.github_webhook_secret,
        delivery_id=x_github_delivery,
        event_type=x_github_event,
        signature_header=x_hub_signature_256,
        raw_body=raw_body,
        request_id=request_id,
    )
    db.commit()
    return ReceiptDTO(receipt_id=receipt_id, status=status)  # type: ignore[arg-type]


@router.post(
    "/workspaces/{workspace_id}/failures/import",
    response_model=FailureDTO,
    status_code=201,
)
def import_failure(
    workspace_id: uuid.UUID,
    body: ImportRequestDTO,
    claims: MutationClaimsDep,
    db: DbDep,
    artifact_svc: ArtifactSvcDep,
    request_id: RequestIdDep,
) -> FailureDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_ENGINEER, ROLE_TESTER),
        request_id=request_id,
    )
    repo = authorize_repository(
        db,
        ctx=ctx,
        workspace_id=workspace_id,
        repository_id=body.repository_id,
    )

    existing = db.scalars(
        select(Failure).where(
            Failure.repository_id == repo.id,
            Failure.job_id == body.job_id,
            Failure.run_attempt == body.run_attempt,
        )
    ).first()
    if existing is not None:
        return _to_failure_dto(existing)

    now = datetime.now(UTC)
    revision = db.scalars(
        select(Revision).where(
            Revision.repository_id == repo.id,
            Revision.commit_sha == body.commit_sha,
        )
    ).first()
    if revision is None:
        revision = Revision(
            workspace_id=workspace_id,
            repository_id=repo.id,
            commit_sha=body.commit_sha,
            observed_at=body.observed_at,
        )
        db.add(revision)
        db.flush()

    evidence_ids: list[str] = []
    missing_inputs: list[str] = []
    if body.logs is not None:
        try:
            artifact = artifact_svc.store_artifact(
                db,
                workspace_id=workspace_id,
                case_id=None,
                data=body.logs.encode("utf-8"),
                content_type="text/plain; charset=utf-8",
                classification="INTERNAL",
                actor_user_id=ctx.user.id,
                request_id=request_id,
            )
            evidence_ids.append(str(artifact.id))
        except StorageUnavailableError:
            missing_inputs.append("artifact_storage_unavailable")
    else:
        missing_inputs.append("raw_ci_log_pending")

    failure = Failure(
        workspace_id=workspace_id,
        repository_id=repo.id,
        revision_id=revision.id,
        commit_sha=body.commit_sha,
        job_id=body.job_id,
        run_attempt=body.run_attempt,
        observed_at=body.observed_at,
        evidence_ids=evidence_ids,
        missing_inputs=missing_inputs,
        priority="NORMAL",
        created_at=now,
    )
    db.add(failure)
    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=ctx.user.id,
            action="FAILURE_IMPORTED",
            resource_type="failure",
            resource_id=str(failure.id),
            request_id=request_id,
            outcome="ALLOWED",
        )
    )
    db.commit()
    return _to_failure_dto(failure)


@router.get("/workspaces/{workspace_id}/failures", response_model=FailurePageDTO)
def list_failures(
    workspace_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> FailurePageDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(
            ROLE_ENGINEER,
            ROLE_REVIEWER,
            ROLE_REPOSITORY_OWNER,
            ROLE_ENGINEERING_LEAD,
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    stmt = select(Failure).where(Failure.workspace_id == workspace_id)
    if ROLE_REPOSITORY_OWNER not in ctx.roles:
        stmt = stmt.join(
            RepositoryGrant, RepositoryGrant.repository_id == Failure.repository_id
        ).where(
            RepositoryGrant.membership_id == ctx.membership.id,
            RepositoryGrant.active.is_(True),
        )
    rows = db.scalars(stmt.order_by(Failure.observed_at.desc())).all()
    return FailurePageDTO(items=[_to_failure_dto(f) for f in rows], next_cursor=None)


@router.get("/workspaces/{workspace_id}/failures/{failure_id}", response_model=FailureDTO)
def get_failure(
    workspace_id: uuid.UUID,
    failure_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> FailureDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(
            ROLE_ENGINEER,
            ROLE_REVIEWER,
            ROLE_REPOSITORY_OWNER,
            ROLE_ENGINEERING_LEAD,
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    failure = db.scalars(
        select(Failure).where(Failure.id == failure_id, Failure.workspace_id == workspace_id)
    ).first()
    if failure is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Failure not found")
    authorize_repository(
        db,
        ctx=ctx,
        workspace_id=workspace_id,
        repository_id=failure.repository_id,
    )
    return _to_failure_dto(failure)


@router.patch("/workspaces/{workspace_id}/failures/{failure_id}", response_model=FailureDTO)
def set_failure_priority(
    workspace_id: uuid.UUID,
    failure_id: uuid.UUID,
    body: PriorityRequestDTO,
    claims: MutationClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> FailureDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_ENGINEER,),
        request_id=request_id,
    )
    failure = db.scalars(
        select(Failure).where(Failure.id == failure_id, Failure.workspace_id == workspace_id)
    ).first()
    if failure is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Failure not found")
    authorize_repository(
        db,
        ctx=ctx,
        workspace_id=workspace_id,
        repository_id=failure.repository_id,
    )
    failure.priority = body.priority
    db.commit()
    return _to_failure_dto(failure)

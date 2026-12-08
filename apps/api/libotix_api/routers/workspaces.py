"""Workspace, membership, and operator-scoped operational health endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Request
from sqlalchemy import func, select

from ..db.models import AuditEvent, Membership, Operation, User, Workspace
from ..errors import ProblemDetailError
from ..schemas import (
    HealthDTO,
    InviteRequestDTO,
    MembershipDTO,
    MembershipPageDTO,
    MembershipUpdateDTO,
    RoleName,
    WorkspaceDTO,
    WorkspacePageDTO,
)
from ..security.auth import ALL_ROLES, ROLE_OPERATOR, authorize_workspace
from .deps import DbDep, MutationClaimsDep, ReadClaimsDep, RequestIdDep

router = APIRouter(prefix="/api/v1", tags=["workspaces"])


def _to_membership_dto(row: Membership) -> MembershipDTO:
    roles: list[RoleName] = [
        str(r)
        for r in row.roles
        if str(r) in ALL_ROLES  # type: ignore[misc]
    ]
    return MembershipDTO(
        id=row.id,
        user_id=row.user_id,
        workspace_id=row.workspace_id,
        roles=roles,
        active=row.active,
    )


@router.get("/workspaces", response_model=WorkspacePageDTO)
def list_workspaces(
    claims: ReadClaimsDep,
    db: DbDep,
) -> WorkspacePageDTO:
    rows = db.scalars(
        select(Workspace)
        .join(Membership, Membership.workspace_id == Workspace.id)
        .where(Membership.user_id == claims.user_id, Membership.active.is_(True))
        .order_by(Workspace.created_at.asc())
    ).all()
    return WorkspacePageDTO(
        items=[WorkspaceDTO(id=w.id, name=w.name) for w in rows],
        next_cursor=None,
    )


@router.get("/workspaces/{workspace_id}/memberships", response_model=MembershipPageDTO)
def list_memberships(
    workspace_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> MembershipPageDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=ALL_ROLES,
        request_id=request_id,
    )
    query = select(Membership).where(Membership.workspace_id == workspace_id)
    if ROLE_OPERATOR not in ctx.roles:
        query = query.where(Membership.id == ctx.membership.id)
    rows = db.scalars(query.order_by(Membership.created_at.asc())).all()
    return MembershipPageDTO(
        items=[_to_membership_dto(m) for m in rows],
        next_cursor=None,
    )


@router.post(
    "/workspaces/{workspace_id}/memberships",
    response_model=MembershipDTO,
    status_code=201,
)
def invite_member(
    workspace_id: uuid.UUID,
    body: InviteRequestDTO,
    claims: MutationClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> MembershipDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_OPERATOR,),
        request_id=request_id,
    )
    user = db.scalars(select(User).where(User.github_subject == body.github_subject)).first()
    if user is None:
        user = User(github_subject=body.github_subject)
        db.add(user)
        db.flush()

    existing = db.scalars(
        select(Membership).where(
            Membership.workspace_id == workspace_id,
            Membership.user_id == user.id,
        )
    ).first()
    unique_roles = [str(r) for r in dict.fromkeys(body.roles)]
    if existing is None:
        membership = Membership(
            workspace_id=workspace_id,
            user_id=user.id,
            roles=unique_roles,
            active=True,
        )
        db.add(membership)
        db.flush()
    else:
        existing.roles = unique_roles
        existing.active = True
        membership = existing

    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=ctx.user.id,
            action="MEMBERSHIP_GRANTED",
            resource_type="membership",
            resource_id=str(membership.id),
            request_id=request_id,
            outcome="ALLOWED",
        )
    )
    db.commit()
    return _to_membership_dto(membership)


@router.get(
    "/workspaces/{workspace_id}/memberships/{membership_id}",
    response_model=MembershipDTO,
)
def get_membership(
    workspace_id: uuid.UUID,
    membership_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> MembershipDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=ALL_ROLES,
        request_id=request_id,
    )
    row = db.scalars(
        select(Membership).where(
            Membership.id == membership_id,
            Membership.workspace_id == workspace_id,
        )
    ).first()
    if row is None or (ROLE_OPERATOR not in ctx.roles and row.id != ctx.membership.id):
        raise ProblemDetailError(status_code=404, slug="not-found", title="Membership not found")
    return _to_membership_dto(row)


@router.patch(
    "/workspaces/{workspace_id}/memberships/{membership_id}",
    response_model=MembershipDTO,
)
def update_membership(
    workspace_id: uuid.UUID,
    membership_id: uuid.UUID,
    body: MembershipUpdateDTO,
    claims: MutationClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> MembershipDTO:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_OPERATOR,),
        request_id=request_id,
    )
    row = db.scalars(
        select(Membership).where(
            Membership.id == membership_id,
            Membership.workspace_id == workspace_id,
        )
    ).first()
    if row is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Membership not found")
    row.active = body.active
    if body.roles is not None:
        row.roles = [str(r) for r in dict.fromkeys(body.roles)]
    db.add(
        AuditEvent(
            workspace_id=workspace_id,
            actor_user_id=ctx.user.id,
            action="MEMBERSHIP_UPDATED",
            resource_type="membership",
            resource_id=str(row.id),
            request_id=request_id,
            outcome="ALLOWED",
        )
    )
    db.commit()
    return _to_membership_dto(row)


@router.get("/workspaces/{workspace_id}/operations-health", response_model=HealthDTO)
def get_operational_health(
    workspace_id: uuid.UUID,
    request: Request,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> HealthDTO:
    authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_OPERATOR,),
        request_id=request_id,
    )
    readiness = request.app.state.evaluate_readiness()
    pending_count = db.scalar(
        select(func.count(Operation.id)).where(
            Operation.workspace_id == workspace_id,
            Operation.status == "PENDING",
        )
    )
    return HealthDTO(
        status=readiness.contract_status,
        queue_pending=int(pending_count or 0),
        execution_active=0,
        reason_codes=list(readiness.reason_codes),
    )

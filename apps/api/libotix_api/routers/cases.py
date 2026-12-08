"""Case lifecycle, idempotency, ETag cancel, SSE replay, artifact content, and audit routes."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Header, Query, Request
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.responses import JSONResponse, Response, StreamingResponse

from ..db.models import (
    AuditEvent,
    Budget,
    Case,
    CaseEvent,
    CaseFailure,
    Failure,
    Operation,
)
from ..errors import ProblemDetailError, security_headers
from ..schemas import (
    AuditEventDTO,
    AuditEventPageDTO,
    BudgetDTO,
    CancelRequestDTO,
    CaseCreateDTO,
    CaseDTO,
    CasePageDTO,
    CaseReportDTO,
    CaseStatusDTO,
    EvidencePageDTO,
    OperationDTO,
    ProgressEventDTO,
    ReportEntryDTO,
    UsageDTO,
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
from ..services.artifacts import (
    ArtifactIntegrityError,
    ArtifactNotFoundError,
    StorageUnavailableError,
)
from ..services.idempotency import IdempotencyService, canonical_body_fingerprint
from ..services.queue import (
    CaseNotFoundError,
    InvalidFailureSelectionError,
    OperationQueueService,
    VersionConflictError,
    case_etag,
    parse_etag,
)
from .deps import ArtifactSvcDep, DbDep, MutationClaimsDep, ReadClaimsDep, RequestIdDep

router = APIRouter(prefix="/api/v1", tags=["cases"])
_QUEUE_SERVICE = OperationQueueService()
_IDEMPOTENCY_SERVICE = IdempotencyService()


def _case_dto(db: Session, case: Case) -> CaseDTO:
    fids = db.scalars(select(CaseFailure.failure_id).where(CaseFailure.case_id == case.id)).all()
    return CaseDTO(
        id=case.id,
        workspace_id=case.workspace_id,
        failure_ids=list(fids),
        status=case.status,  # type: ignore[arg-type]
        terminal_reason=case.terminal_reason,
        coverage=case.coverage,  # type: ignore[arg-type]
        last_event_sequence=case.last_event_sequence,
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


def _get_case_or_404(db: Session, *, workspace_id: uuid.UUID, case_id: uuid.UUID) -> Case:
    case = db.scalars(
        select(Case).where(Case.id == case_id, Case.workspace_id == workspace_id)
    ).first()
    if case is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Case not found")
    return case


@router.post("/workspaces/{workspace_id}/cases", status_code=202)
def create_case(
    workspace_id: uuid.UUID,
    body: CaseCreateDTO,
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key", min_length=16, max_length=128)],
    claims: MutationClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> JSONResponse:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_ENGINEER, ROLE_TESTER),
        request_id=request_id,
    )
    normalized_path = f"/api/v1/workspaces/{workspace_id}/cases"
    fingerprint = canonical_body_fingerprint({"failure_ids": [str(f) for f in body.failure_ids]})

    hit = _IDEMPOTENCY_SERVICE.lookup(
        db,
        actor_user_id=ctx.user.id,
        workspace_id=workspace_id,
        method="POST",
        normalized_path=normalized_path,
        idempotency_key=idempotency_key,
        body_fingerprint=fingerprint,
    )
    if hit is not None:
        headers = security_headers(str(request_id), hit.response_headers)
        return JSONResponse(content=hit.response_body, status_code=hit.status_code, headers=headers)

    selected_failures = db.scalars(
        select(Failure).where(
            Failure.workspace_id == workspace_id,
            Failure.id.in_(body.failure_ids),
        )
    ).all()
    if len(selected_failures) != len(set(body.failure_ids)):
        raise ProblemDetailError(
            status_code=422,
            slug="invalid-request",
            title="One or more failures do not exist in workspace",
        )
    for failure in selected_failures:
        authorize_repository(
            db,
            ctx=ctx,
            workspace_id=workspace_id,
            repository_id=failure.repository_id,
        )

    try:
        case, _op = _QUEUE_SERVICE.enqueue_case_with_operation(
            db,
            workspace_id=workspace_id,
            failure_ids=body.failure_ids,
            actor_user_id=ctx.user.id,
            request_id=request_id,
        )
    except InvalidFailureSelectionError as exc:
        raise ProblemDetailError(
            status_code=422,
            slug="invalid-request",
            title=str(exc),
        ) from exc

    dto = _case_dto(db, case)
    location = f"/api/v1/workspaces/{workspace_id}/cases/{case.id}/status"
    payload = dto.model_dump(mode="json")
    _IDEMPOTENCY_SERVICE.store(
        db,
        actor_user_id=ctx.user.id,
        workspace_id=workspace_id,
        method="POST",
        normalized_path=normalized_path,
        idempotency_key=idempotency_key,
        body_fingerprint=fingerprint,
        status_code=202,
        response_body=payload,
        response_headers={"Location": location},
    )
    db.commit()
    return JSONResponse(
        content=payload,
        status_code=202,
        headers=security_headers(str(request_id), {"Location": location}),
    )


@router.get("/workspaces/{workspace_id}/cases", response_model=CasePageDTO)
def list_cases(
    workspace_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> CasePageDTO:
    authorize_workspace(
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
    rows = db.scalars(
        select(Case).where(Case.workspace_id == workspace_id).order_by(Case.created_at.desc())
    ).all()
    return CasePageDTO(items=[_case_dto(db, c) for c in rows], next_cursor=None)


@router.get("/workspaces/{workspace_id}/cases/{case_id}", response_model=CaseDTO)
def get_case(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> CaseDTO:
    authorize_workspace(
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
    case = _get_case_or_404(db, workspace_id=workspace_id, case_id=case_id)
    return _case_dto(db, case)


@router.get("/workspaces/{workspace_id}/cases/{case_id}/status")
def get_case_status(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> JSONResponse:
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
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    case = _get_case_or_404(db, workspace_id=workspace_id, case_id=case_id)
    dto = CaseStatusDTO(
        id=case.id,
        status=case.status,  # type: ignore[arg-type]
        terminal_reason=case.terminal_reason,
        coverage=case.coverage,  # type: ignore[arg-type]
        last_event_sequence=case.last_event_sequence,
    )
    return JSONResponse(
        content=dto.model_dump(mode="json"),
        status_code=200,
        headers=security_headers(str(request_id), {"ETag": case_etag(case.version)}),
    )


@router.post("/workspaces/{workspace_id}/cases/{case_id}/cancel")
def cancel_case(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    claims: MutationClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
    body: CancelRequestDTO | None = None,
    if_match: Annotated[str | None, Header(alias="If-Match")] = None,
) -> JSONResponse:
    ctx = authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(ROLE_ENGINEER, ROLE_ENGINEERING_LEAD, ROLE_OPERATOR, ROLE_TESTER),
        request_id=request_id,
    )
    if not if_match:
        raise ProblemDetailError(
            status_code=428,
            slug="precondition-required",
            title="If-Match header is required",
        )
    expected_version = parse_etag(if_match)
    if expected_version is None:
        raise ProblemDetailError(
            status_code=412,
            slug="precondition-failed",
            title="Invalid or stale If-Match ETag",
        )
    try:
        case = _QUEUE_SERVICE.cancel_case_and_operations(
            db,
            workspace_id=workspace_id,
            case_id=case_id,
            expected_version=expected_version,
            reason=body.reason if body else None,
            actor_user_id=ctx.user.id,
            request_id=request_id,
        )
    except CaseNotFoundError as exc:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Case not found") from exc
    except VersionConflictError as exc:
        raise ProblemDetailError(
            status_code=412,
            slug="precondition-failed",
            title="Case version has changed",
        ) from exc
    dto = _case_dto(db, case)
    db.commit()
    return JSONResponse(
        content=dto.model_dump(mode="json"),
        status_code=200,
        headers=security_headers(str(request_id), {"ETag": case_etag(case.version)}),
    )


@router.get("/workspaces/{workspace_id}/operations/{operation_id}", response_model=OperationDTO)
def get_operation(
    workspace_id: uuid.UUID,
    operation_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> OperationDTO:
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
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    op = db.scalars(
        select(Operation).where(
            Operation.id == operation_id, Operation.workspace_id == workspace_id
        )
    ).first()
    if op is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Operation not found")
    return OperationDTO(
        id=op.id,
        case_id=op.case_id,
        status=op.status,  # type: ignore[arg-type]
        kind=op.kind,
        reason=op.reason,
    )


@router.get("/workspaces/{workspace_id}/cases/{case_id}/events")
def stream_case_events(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    request: Request,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
    after: Annotated[int | None, Query()] = None,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
) -> Response:
    authorize_workspace(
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
    case = _get_case_or_404(db, workspace_id=workspace_id, case_id=case_id)

    cursor = 0
    if last_event_id is not None:
        try:
            cursor = int(last_event_id.strip())
        except ValueError as exc:
            raise ProblemDetailError(
                status_code=422, slug="invalid-request", title="Invalid Last-Event-ID cursor"
            ) from exc
    elif after is not None:
        cursor = after

    if cursor < 0 or cursor > case.last_event_sequence:
        raise ProblemDetailError(
            status_code=409,
            slug="stream-cursor-invalid",
            title="Requested SSE cursor exceeds recorded event sequence",
        )

    events = db.scalars(
        select(CaseEvent)
        .where(
            CaseEvent.case_id == case.id,
            CaseEvent.workspace_id == workspace_id,
            CaseEvent.sequence > cursor,
        )
        .order_by(CaseEvent.sequence.asc())
    ).all()

    if not events:
        return Response(status_code=204, headers=security_headers(str(request_id)))

    serialized_frames: list[str] = []
    for ev in events:
        dto = ProgressEventDTO(
            case_id=ev.case_id,
            sequence=ev.sequence,
            occurred_at=ev.occurred_at,
            kind=ev.kind,  # type: ignore[arg-type]
            status=ev.status,  # type: ignore[arg-type]
            operation_id=ev.operation_id,
            message_code=ev.message_code,
        )
        serialized_frames.append(
            f"id: {ev.sequence}\nevent: case-progress\ndata: {json.dumps(dto.model_dump(mode='json'))}\n\n"
        )

    def _emit():
        yield from serialized_frames

    _ = request
    return StreamingResponse(
        _emit(),
        media_type="text/event-stream",
        headers=security_headers(str(request_id), {"X-Accel-Buffering": "no"}),
    )


@router.get("/workspaces/{workspace_id}/cases/{case_id}/artifacts/{artifact_id}/content")
def download_artifact(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    artifact_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    artifact_svc: ArtifactSvcDep,
    request_id: RequestIdDep,
) -> Response:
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
    _get_case_or_404(db, workspace_id=workspace_id, case_id=case_id)
    try:
        artifact, content = artifact_svc.read_artifact_bytes(
            db,
            workspace_id=workspace_id,
            case_id=case_id,
            artifact_id=artifact_id,
            actor_user_id=ctx.user.id,
            request_id=request_id,
        )
    except ArtifactNotFoundError as exc:
        raise ProblemDetailError(
            status_code=404, slug="not-found", title="Artifact not found"
        ) from exc
    except StorageUnavailableError as exc:
        raise ProblemDetailError(
            status_code=503,
            slug="temporarily-unavailable",
            title="Private artifact store unavailable",
        ) from exc
    except ArtifactIntegrityError as exc:
        raise ProblemDetailError(
            status_code=503,
            slug="artifact-integrity-failed",
            title="Artifact integrity verification failed",
        ) from exc

    db.commit()
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers=security_headers(
            str(request_id),
            {"X-Content-Digest": artifact.digest},
        ),
    )


@router.get("/workspaces/{workspace_id}/cases/{case_id}/report", response_model=CaseReportDTO)
def get_report(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> CaseReportDTO:
    authorize_workspace(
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
    case = _get_case_or_404(db, workspace_id=workspace_id, case_id=case_id)
    fids = db.scalars(select(CaseFailure.failure_id).where(CaseFailure.case_id == case.id)).all()
    entries = [
        ReportEntryDTO(
            failure_id=fid,
            finding_ids=[],
            unresolved_symptom_ids=[],
            limitations=[
                "S03 local control-plane skeleton: Q01 LLM gateway and Q03 execution supervisor remain disabled."
            ],
            next_action="Complete Q01/Q03 qualification and I06-I11 verification before causal findings.",
        )
        for fid in fids
    ]
    return CaseReportDTO(
        id=case.id,
        case_id=case.id,
        version=case.version,
        published_at=case.updated_at,
        entries=entries,
        shared_findings=[],
        candidate_ids=[],
        freshness="UNKNOWN",
    )


@router.get("/workspaces/{workspace_id}/cases/{case_id}/budget", response_model=BudgetDTO)
def get_budget(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> BudgetDTO:
    authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(
            ROLE_ENGINEER,
            ROLE_REVIEWER,
            ROLE_ENGINEERING_LEAD,
            ROLE_OPERATOR,
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    _get_case_or_404(db, workspace_id=workspace_id, case_id=case_id)
    budget = db.scalars(
        select(Budget).where(Budget.case_id == case_id, Budget.workspace_id == workspace_id)
    ).first()
    if budget is None:
        raise ProblemDetailError(status_code=404, slug="not-found", title="Budget not found")
    return BudgetDTO(
        version=budget.version,
        admission_open=budget.admission_open,
        max_test_invocations=budget.max_test_invocations,
        remaining_test_invocations=budget.remaining_test_invocations,
        max_duration_seconds=budget.max_duration_seconds,
        remaining_aggregate_tokens=budget.remaining_aggregate_tokens,
        cash_cap_inr=0,
        profile=budget.profile,
        reserved_aggregate_tokens=budget.reserved_aggregate_tokens,
        plan_digest=budget.plan_digest,
        deadline_at=budget.deadline_at,
        max_hypothesis_revisions=2,
        max_experiment_plans=budget.max_experiment_plans,
    )


@router.get("/workspaces/{workspace_id}/cases/{case_id}/usage", response_model=UsageDTO)
def get_usage(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> UsageDTO:
    authorize_workspace(
        db,
        claims=claims,
        workspace_id=workspace_id,
        allowed_roles=(
            ROLE_ENGINEER,
            ROLE_REVIEWER,
            ROLE_ENGINEERING_LEAD,
            ROLE_OPERATOR,
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    case = _get_case_or_404(db, workspace_id=workspace_id, case_id=case_id)
    elapsed_ms = max(0, int((datetime.now(UTC) - case.created_at).total_seconds() * 1000))
    return UsageDTO(
        elapsed_ms=elapsed_ms,
        test_invocations=0,
        input_tokens=None,
        output_tokens=None,
        cash_cost_inr=0.0,
        accounting_status="UNKNOWN",
        active_reservations=0,
    )


@router.get("/workspaces/{workspace_id}/cases/{case_id}/evidence", response_model=EvidencePageDTO)
def list_evidence(
    workspace_id: uuid.UUID,
    case_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> EvidencePageDTO:
    authorize_workspace(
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
    _get_case_or_404(db, workspace_id=workspace_id, case_id=case_id)
    return EvidencePageDTO(items=[], next_cursor=None)


@router.get("/workspaces/{workspace_id}/audit-events", response_model=AuditEventPageDTO)
def list_audit_events(
    workspace_id: uuid.UUID,
    claims: ReadClaimsDep,
    db: DbDep,
    request_id: RequestIdDep,
) -> AuditEventPageDTO:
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
            ROLE_TESTER,
        ),
        request_id=request_id,
    )
    rows = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.workspace_id == workspace_id)
        .order_by(AuditEvent.occurred_at.desc())
        .limit(100)
    ).all()
    return AuditEventPageDTO(
        items=[
            AuditEventDTO(
                id=a.id,
                action=a.action,
                occurred_at=a.occurred_at,
                request_id=a.request_id,
                outcome=a.outcome,
            )
            for a in rows
        ],
        next_cursor=None,
    )

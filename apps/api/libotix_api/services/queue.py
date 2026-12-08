"""PostgreSQL durable queue, transaction boundaries, fencing, and cancellation."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..db.models import AuditEvent, Budget, Case, CaseEvent, CaseFailure, Failure, Operation


class QueueError(Exception):
    """Base error for durable queue operations."""


class CaseNotFoundError(QueueError):
    """Raised when a case is missing or outside workspace scope."""


class InvalidFailureSelectionError(QueueError):
    """Raised when failure selection violates R1 cardinality or workspace ownership."""


class StaleLeaseError(QueueError):
    """Raised when a worker lease token, fence generation, or status is no longer valid."""


class VersionConflictError(QueueError):
    """Raised when optimistic concurrency ETag/version check fails."""


@dataclass(frozen=True)
class ClaimedOperation:
    operation_id: uuid.UUID
    workspace_id: uuid.UUID
    case_id: uuid.UUID
    lease_token: uuid.UUID
    fence_generation: int
    kind: str
    lease_expires_at: datetime


def case_etag(version: int) -> str:
    return f'"{version}"'


def parse_etag(header_value: str) -> int | None:
    stripped = header_value.strip()
    if len(stripped) >= 3 and stripped.startswith('"') and stripped.endswith('"'):
        inner = stripped[1:-1]
        if inner.isdigit():
            val = int(inner)
            return val if val >= 1 else None
    return None


def compute_plan_digest(workspace_id: uuid.UUID, failure_ids: Sequence[uuid.UUID]) -> str:
    canonical = json.dumps(
        {
            "workspace_id": str(workspace_id),
            "failure_ids": sorted(str(fid) for fid in failure_ids),
            "profile": "local_s03_skeleton",
        },
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


class OperationQueueService:
    """PostgreSQL-backed durable handoff between CT-02 API and CT-03 worker."""

    def enqueue_case_with_operation(
        self,
        db: Session,
        *,
        workspace_id: uuid.UUID,
        failure_ids: Sequence[uuid.UUID],
        actor_user_id: uuid.UUID,
        request_id: uuid.UUID,
    ) -> tuple[Case, Operation]:
        unique_failures = list(dict.fromkeys(failure_ids))
        if (
            len(unique_failures) < 2
            or len(unique_failures) > 20
            or len(unique_failures) != len(failure_ids)
        ):
            raise InvalidFailureSelectionError(
                "Case requires 2 to 20 distinct authorized failures."
            )

        rows = db.scalars(
            select(Failure).where(
                Failure.workspace_id == workspace_id,
                Failure.id.in_(unique_failures),
            )
        ).all()
        if len(rows) != len(unique_failures):
            raise InvalidFailureSelectionError(
                "One or more failures do not exist in the authorized workspace."
            )

        now = datetime.now(UTC)
        case = Case(
            workspace_id=workspace_id,
            status="QUEUED",
            terminal_reason=None,
            coverage=None,
            last_event_sequence=1,
            version=1,
            created_at=now,
            updated_at=now,
        )
        db.add(case)
        db.flush()

        for fid in unique_failures:
            db.add(CaseFailure(case_id=case.id, failure_id=fid, workspace_id=workspace_id))

        operation = Operation(
            workspace_id=workspace_id,
            case_id=case.id,
            status="PENDING",
            kind="INVESTIGATION_SKELETON",
            reason=None,
            fence_generation=0,
            attempt_count=0,
            created_at=now,
            updated_at=now,
        )
        db.add(operation)
        db.flush()

        db.add(
            CaseEvent(
                workspace_id=workspace_id,
                case_id=case.id,
                sequence=1,
                occurred_at=now,
                kind="CASE_PROGRESS",
                status="QUEUED",
                operation_id=operation.id,
                message_code="CASE_QUEUED",
            )
        )
        db.add(
            Budget(
                case_id=case.id,
                workspace_id=workspace_id,
                version=1,
                admission_open=True,
                max_test_invocations=0,
                remaining_test_invocations=0,
                max_duration_seconds=1800,
                remaining_aggregate_tokens=None,
                cash_cap_inr=0,
                profile="local_s03_skeleton",
                reserved_aggregate_tokens=0,
                plan_digest=compute_plan_digest(workspace_id, unique_failures),
                deadline_at=now + timedelta(hours=24),
                max_hypothesis_revisions=2,
                max_experiment_plans=1,
            )
        )
        db.add(
            AuditEvent(
                workspace_id=workspace_id,
                actor_user_id=actor_user_id,
                action="CASE_CREATED",
                resource_type="case",
                resource_id=str(case.id),
                request_id=request_id,
                outcome="ALLOWED",
                occurred_at=now,
            )
        )
        db.flush()
        return case, operation

    def claim_next_operation(
        self,
        db: Session,
        *,
        worker_id: str,
        lease_seconds: int = 60,
        now: datetime | None = None,
    ) -> ClaimedOperation | None:
        current = now or datetime.now(UTC)
        stmt = (
            select(Operation)
            .where(Operation.status == "PENDING")
            .order_by(Operation.created_at.asc(), Operation.id.asc())
            .with_for_update(skip_locked=True)
            .limit(1)
        )
        operation = db.scalars(stmt).first()
        if operation is None or operation.case_id is None:
            return None

        lease_token = uuid.uuid4()
        expires_at = current + timedelta(seconds=lease_seconds)
        operation.status = "ADMITTED"
        operation.worker_id = worker_id
        operation.lease_token = lease_token
        operation.fence_generation += 1
        operation.attempt_count += 1
        operation.lease_expires_at = expires_at
        operation.updated_at = current

        case = db.scalars(
            select(Case).where(Case.id == operation.case_id).with_for_update()
        ).first()
        if case is not None and case.status == "QUEUED":
            case.status = "RUNNING"
            case.last_event_sequence += 1
            case.version += 1
            case.updated_at = current
            db.add(
                CaseEvent(
                    workspace_id=case.workspace_id,
                    case_id=case.id,
                    sequence=case.last_event_sequence,
                    occurred_at=current,
                    kind="CASE_PROGRESS",
                    status="RUNNING",
                    operation_id=operation.id,
                    message_code="OPERATION_ADMITTED",
                )
            )
        db.flush()
        return ClaimedOperation(
            operation_id=operation.id,
            workspace_id=operation.workspace_id,
            case_id=operation.case_id,
            lease_token=lease_token,
            fence_generation=operation.fence_generation,
            kind=operation.kind,
            lease_expires_at=expires_at,
        )

    def _get_fenced_operation(
        self,
        db: Session,
        *,
        operation_id: uuid.UUID,
        lease_token: uuid.UUID,
        fence_generation: int,
        now: datetime,
    ) -> tuple[Operation, Case]:
        op = db.scalars(
            select(Operation).where(Operation.id == operation_id).with_for_update()
        ).first()
        if (
            op is None
            or op.case_id is None
            or op.status not in ("ADMITTED", "RUNNING")
            or op.lease_token != lease_token
            or op.fence_generation != fence_generation
            or op.lease_expires_at is None
            or op.lease_expires_at <= now
        ):
            raise StaleLeaseError("Operation lease is missing, expired, cancelled, or fenced.")
        case = db.scalars(select(Case).where(Case.id == op.case_id).with_for_update()).first()
        if case is None:
            raise StaleLeaseError("Associated case does not exist.")
        return op, case

    def heartbeat_operation(
        self,
        db: Session,
        *,
        operation_id: uuid.UUID,
        lease_token: uuid.UUID,
        fence_generation: int,
        lease_seconds: int = 60,
        now: datetime | None = None,
    ) -> datetime:
        current = now or datetime.now(UTC)
        op, _ = self._get_fenced_operation(
            db,
            operation_id=operation_id,
            lease_token=lease_token,
            fence_generation=fence_generation,
            now=current,
        )
        new_expiry = current + timedelta(seconds=lease_seconds)
        op.lease_expires_at = new_expiry
        op.updated_at = current
        db.flush()
        return new_expiry

    def checkpoint_progress(
        self,
        db: Session,
        *,
        operation_id: uuid.UUID,
        lease_token: uuid.UUID,
        fence_generation: int,
        event_kind: str,
        message_code: str,
        case_status: str = "RUNNING",
        now: datetime | None = None,
    ) -> CaseEvent:
        current = now or datetime.now(UTC)
        op, case = self._get_fenced_operation(
            db,
            operation_id=operation_id,
            lease_token=lease_token,
            fence_generation=fence_generation,
            now=current,
        )
        op.status = "RUNNING"
        op.updated_at = current
        case.status = case_status
        case.last_event_sequence += 1
        case.version += 1
        case.updated_at = current
        event = CaseEvent(
            workspace_id=case.workspace_id,
            case_id=case.id,
            sequence=case.last_event_sequence,
            occurred_at=current,
            kind=event_kind,
            status=case_status,
            operation_id=op.id,
            message_code=message_code,
        )
        db.add(event)
        db.flush()
        return event

    def complete_operation(
        self,
        db: Session,
        *,
        operation_id: uuid.UUID,
        lease_token: uuid.UUID,
        fence_generation: int,
        coverage: str = "UNRESOLVED",
        terminal_reason: str = "SKELETON_NO_EXECUTION_OR_LLM",
        message_code: str = "REPORT_READY",
        now: datetime | None = None,
    ) -> Case:
        current = now or datetime.now(UTC)
        op, case = self._get_fenced_operation(
            db,
            operation_id=operation_id,
            lease_token=lease_token,
            fence_generation=fence_generation,
            now=current,
        )
        op.status = "SUCCEEDED"
        op.reason = terminal_reason
        op.lease_token = None
        op.lease_expires_at = None
        op.updated_at = current

        case.status = "REPORT_READY"
        case.coverage = coverage
        case.terminal_reason = terminal_reason
        case.last_event_sequence += 1
        case.version += 1
        case.updated_at = current

        db.add(
            CaseEvent(
                workspace_id=case.workspace_id,
                case_id=case.id,
                sequence=case.last_event_sequence,
                occurred_at=current,
                kind="REPORT_READY",
                status="REPORT_READY",
                operation_id=op.id,
                message_code=message_code,
            )
        )
        db.flush()
        return case

    def reclaim_expired_leases(
        self,
        db: Session,
        *,
        max_attempts: int = 3,
        now: datetime | None = None,
    ) -> int:
        current = now or datetime.now(UTC)
        expired = db.scalars(
            select(Operation)
            .where(
                Operation.status.in_(("ADMITTED", "RUNNING")),
                Operation.lease_expires_at.is_not(None),
                Operation.lease_expires_at <= current,
            )
            .with_for_update(skip_locked=True)
        ).all()
        count = 0
        for op in expired:
            op.fence_generation += 1
            op.lease_token = None
            op.worker_id = None
            op.lease_expires_at = None
            op.updated_at = current
            if op.attempt_count >= max_attempts:
                op.status = "INCOMPLETE"
                op.reason = "LEASE_EXPIRED_MAX_ATTEMPTS"
            else:
                op.status = "PENDING"
                op.reason = "LEASE_RECLAIMED"
            count += 1
        db.flush()
        return count

    def cancel_case_and_operations(
        self,
        db: Session,
        *,
        workspace_id: uuid.UUID,
        case_id: uuid.UUID,
        expected_version: int,
        reason: str | None,
        actor_user_id: uuid.UUID,
        request_id: uuid.UUID,
        now: datetime | None = None,
    ) -> Case:
        current = now or datetime.now(UTC)
        case = db.scalars(
            select(Case)
            .where(Case.id == case_id, Case.workspace_id == workspace_id)
            .with_for_update()
        ).first()
        if case is None:
            raise CaseNotFoundError("Case not found in workspace.")
        if case.version != expected_version:
            raise VersionConflictError("Case version precondition failed.")

        cancel_reason = reason or "CANCELLED_BY_OPERATOR"
        db.execute(
            update(Operation)
            .where(
                Operation.case_id == case.id,
                Operation.status.in_(("PENDING", "ADMITTED", "RUNNING")),
            )
            .values(
                status="CANCELLED",
                reason=cancel_reason,
                lease_token=None,
                lease_expires_at=None,
                fence_generation=Operation.fence_generation + 1,
                updated_at=current,
            )
        )

        if case.status != "REPORT_READY":
            case.status = "FINALIZING"
            case.terminal_reason = cancel_reason
            case.coverage = "UNRESOLVED"
            case.last_event_sequence += 1
            case.version += 1
            case.updated_at = current
            db.add(
                CaseEvent(
                    workspace_id=workspace_id,
                    case_id=case.id,
                    sequence=case.last_event_sequence,
                    occurred_at=current,
                    kind="CANCELLATION_ACCEPTED",
                    status="FINALIZING",
                    operation_id=None,
                    message_code="CANCELLATION_ACCEPTED",
                )
            )
        db.add(
            AuditEvent(
                workspace_id=workspace_id,
                actor_user_id=actor_user_id,
                action="CASE_CANCELLED",
                resource_type="case",
                resource_id=str(case.id),
                request_id=request_id,
                outcome="ALLOWED",
                detail=cancel_reason,
                occurred_at=current,
            )
        )
        db.flush()
        return case

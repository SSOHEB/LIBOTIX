"""Strict Pydantic DTOs matching reference/api/contracts/openapi.yaml."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")


RoleName = Literal[
    "ENGINEER",
    "REVIEWER",
    "REPOSITORY_OWNER",
    "ENGINEERING_LEAD",
    "OPERATOR",
    "TESTER",
]


class HealthDTO(StrictDTO):
    status: Literal["OK", "DEGRADED", "UNAVAILABLE"]
    queue_pending: int = Field(ge=0)
    execution_active: int = Field(ge=0)
    reason_codes: list[str]


class SessionMembershipDTO(StrictDTO):
    workspace_id: uuid.UUID
    roles: list[RoleName]


class SessionDTO(StrictDTO):
    user_id: uuid.UUID
    memberships: list[SessionMembershipDTO]
    csrf_token: str


class WorkspaceDTO(StrictDTO):
    id: uuid.UUID
    name: str


class WorkspacePageDTO(StrictDTO):
    items: list[WorkspaceDTO]
    next_cursor: str | None = None


class MembershipDTO(StrictDTO):
    id: uuid.UUID
    user_id: uuid.UUID
    workspace_id: uuid.UUID
    roles: list[RoleName]
    active: bool


class MembershipPageDTO(StrictDTO):
    items: list[MembershipDTO]
    next_cursor: str | None = None


class InviteRequestDTO(StrictDTO):
    github_subject: str = Field(min_length=1, max_length=4096)
    roles: list[RoleName] = Field(min_length=1)


class MembershipUpdateDTO(StrictDTO):
    active: bool
    roles: list[RoleName] | None = Field(default=None, min_length=1)


class ConnectionDTO(StrictDTO):
    id: uuid.UUID
    provider: Literal["GITHUB"]
    status: Literal["PENDING", "ACTIVE", "REVOKED", "ERROR"]


class ConnectionPageDTO(StrictDTO):
    items: list[ConnectionDTO]
    next_cursor: str | None = None


class ConnectionStartDTO(StrictDTO):
    connection_id: uuid.UUID
    redirect_url: str


class RepositoryDTO(StrictDTO):
    id: uuid.UUID
    name: str
    connection_id: uuid.UUID
    owner_label: str | None
    owner_evidence_id: uuid.UUID | None


class RepositoryPageDTO(StrictDTO):
    items: list[RepositoryDTO]
    next_cursor: str | None = None


class GrantDTO(StrictDTO):
    id: uuid.UUID
    repository_id: uuid.UUID
    membership_id: uuid.UUID
    active: bool


class GrantPageDTO(StrictDTO):
    items: list[GrantDTO]
    next_cursor: str | None = None


class GrantRequestDTO(StrictDTO):
    repository_id: uuid.UUID
    membership_id: uuid.UUID


class GrantUpdateDTO(StrictDTO):
    active: bool


class FailureDTO(StrictDTO):
    id: uuid.UUID
    repository_id: uuid.UUID
    revision_id: uuid.UUID | None
    commit_sha: str | None
    job_id: str
    run_attempt: int | None
    observed_at: datetime
    evidence_ids: list[uuid.UUID]
    missing_inputs: list[str]
    priority: Literal["LOW", "NORMAL", "HIGH"] | None


class FailurePageDTO(StrictDTO):
    items: list[FailureDTO]
    next_cursor: str | None = None


class ImportRequestDTO(StrictDTO):
    repository_id: uuid.UUID
    job_id: str = Field(min_length=1, max_length=4096)
    run_attempt: int = Field(ge=1)
    commit_sha: str = Field(min_length=1, max_length=4096)
    observed_at: datetime
    logs: str | None = Field(default=None, max_length=262144)


class PriorityRequestDTO(StrictDTO):
    priority: Literal["LOW", "NORMAL", "HIGH"]


class CaseCreateDTO(StrictDTO):
    failure_ids: list[uuid.UUID] = Field(min_length=2, max_length=20)


class CaseDTO(StrictDTO):
    id: uuid.UUID
    workspace_id: uuid.UUID
    failure_ids: list[uuid.UUID]
    status: Literal["DRAFT", "QUEUED", "RUNNING", "FINALIZING", "REPORT_READY"]
    terminal_reason: str | None
    coverage: Literal["COMPLETE", "PARTIAL", "UNRESOLVED"] | None
    last_event_sequence: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime


class CasePageDTO(StrictDTO):
    items: list[CaseDTO]
    next_cursor: str | None = None


class CaseStatusDTO(StrictDTO):
    id: uuid.UUID
    status: Literal["DRAFT", "QUEUED", "RUNNING", "FINALIZING", "REPORT_READY"]
    terminal_reason: str | None
    coverage: Literal["COMPLETE", "PARTIAL", "UNRESOLVED"] | None
    last_event_sequence: int = Field(ge=0)


class CancelRequestDTO(StrictDTO):
    reason: str | None = Field(default=None, min_length=1, max_length=4096)


class OperationDTO(StrictDTO):
    id: uuid.UUID
    case_id: uuid.UUID | None
    status: Literal[
        "PENDING", "ADMITTED", "RUNNING", "SUCCEEDED", "FAILED", "CANCELLED", "INCOMPLETE"
    ]
    kind: str
    reason: str | None


class ProgressEventDTO(StrictDTO):
    case_id: uuid.UUID
    sequence: int = Field(ge=0)
    occurred_at: datetime
    kind: Literal[
        "CASE_PROGRESS",
        "EXPERIMENT_RECORDED",
        "FINDING_AVAILABLE",
        "RECOVERY_AVAILABLE",
        "CANCELLATION_ACCEPTED",
        "REPORT_READY",
    ]
    status: Literal["DRAFT", "QUEUED", "RUNNING", "FINALIZING", "REPORT_READY"]
    operation_id: uuid.UUID | None
    message_code: str


class ReportEntryDTO(StrictDTO):
    failure_id: uuid.UUID
    finding_ids: list[uuid.UUID]
    unresolved_symptom_ids: list[uuid.UUID]
    limitations: list[str]
    next_action: str


class CaseReportDTO(StrictDTO):
    id: uuid.UUID
    case_id: uuid.UUID
    version: int = Field(ge=1)
    published_at: datetime
    entries: list[ReportEntryDTO]
    shared_findings: list[dict[str, object]]
    candidate_ids: list[uuid.UUID]
    freshness: Literal["CURRENT", "STALE", "UNKNOWN", "EVIDENCE_REMOVED"]


class BudgetDTO(StrictDTO):
    version: int = Field(ge=0)
    admission_open: bool
    max_test_invocations: int = Field(ge=0)
    remaining_test_invocations: int = Field(ge=0)
    max_duration_seconds: int = Field(ge=0)
    remaining_aggregate_tokens: int | None
    cash_cap_inr: Literal[0]
    profile: str
    reserved_aggregate_tokens: int = Field(ge=0)
    plan_digest: str
    deadline_at: datetime
    max_hypothesis_revisions: Literal[2]
    max_experiment_plans: int = Field(ge=0)


class UsageDTO(StrictDTO):
    elapsed_ms: int = Field(ge=0)
    test_invocations: int = Field(ge=0)
    input_tokens: int | None
    output_tokens: int | None
    cash_cost_inr: float | None
    accounting_status: Literal["KNOWN", "ESTIMATED", "UNKNOWN"]
    active_reservations: int = Field(ge=0)


class EvidenceDTO(StrictDTO):
    id: uuid.UUID
    repository_id: uuid.UUID
    revision_id: uuid.UUID | None
    artifact_id: uuid.UUID | None
    digest: str | None
    classification: Literal["PUBLIC", "INTERNAL", "CONFIDENTIAL", "RESTRICTED"]
    origin: str
    captured_at: datetime
    availability: Literal["AVAILABLE", "MISSING", "EXPIRED", "QUARANTINED"]
    description: str


class EvidencePageDTO(StrictDTO):
    items: list[EvidenceDTO]
    next_cursor: str | None = None


class AuditEventDTO(StrictDTO):
    id: uuid.UUID
    action: str
    occurred_at: datetime
    request_id: uuid.UUID
    outcome: str


class AuditEventPageDTO(StrictDTO):
    items: list[AuditEventDTO]
    next_cursor: str | None = None


class ReceiptDTO(StrictDTO):
    receipt_id: uuid.UUID
    status: Literal["ACCEPTED", "DUPLICATE", "IGNORED"]

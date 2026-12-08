"""S02 tests for Alembic migrations, PostgreSQL 16 persistence, SKIP LOCKED queue, and CT-05 S3 adapter."""

from __future__ import annotations

import hashlib
import os
import sys
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from disposable_db import DisposableDatabaseManager, OwnedDisposableDatabase
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from libotix_api.db.models import (
    Case,
    CaseEvent,
    Failure,
    Operation,
    Repository,
    SourceConnection,
    User,
    Workspace,
)
from libotix_api.db.session import DatabaseManager
from libotix_api.services.artifacts import (
    ArtifactIntegrityError,
    ArtifactService,
    ArtifactValidationError,
    Boto3S3ArtifactStore,
    StorageUnavailableError,
    build_opaque_object_key,
    validate_object_key,
)
from libotix_api.services.queue import (
    InvalidFailureSelectionError,
    OperationQueueService,
    StaleLeaseError,
    VersionConflictError,
)


def _run_s02_migrations(disp: DisposableDatabaseManager, owned: OwnedDisposableDatabase) -> None:
    api_dir = Path(__file__).resolve().parents[1]
    cfg = disp.alembic_config(
        owned,
        ini_path=api_dir / "alembic.ini",
        script_location=api_dir / "migrations",
    )
    command.upgrade(cfg, "head")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


class _FakeBody:
    def __init__(self, data: bytes) -> None:
        self._data = data

    def read(self, limit: int = -1) -> bytes:
        return self._data if limit < 0 else self._data[:limit]


class _FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], bytes] = {}
        self.head_ok = True

    def head_bucket(self, *, Bucket: str) -> None:
        if not self.head_ok:
            raise RuntimeError("bucket unreachable")

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[(Bucket, Key)] = Body

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
        return {"Body": _FakeBody(self.objects[(Bucket, Key)])}


def test_boto3_artifact_store_fail_closed_and_sha256_integrity() -> None:
    unconfigured = Boto3S3ArtifactStore(
        endpoint_url=None,
        bucket=None,
        access_key=None,
        secret_key=None,
    )
    assert unconfigured.health_check() is False
    with pytest.raises(StorageUnavailableError):
        unconfigured.put_bytes(
            object_key="workspaces/a/artifacts/b/c",
            data=b"abc",
            content_type="text/plain",
        )

    fake_s3 = _FakeS3Client()
    store = Boto3S3ArtifactStore(
        endpoint_url="http://127.0.0.1:8333",
        bucket="libotix-private",
        access_key="ak",
        secret_key="sk",
        max_bytes=64,
        client_factory=lambda: fake_s3,
    )
    assert store.health_check() is True

    ws_id = uuid.uuid4()
    art_id = uuid.uuid4()
    payload = b"synthetic-log-bytes"
    digest = hashlib.sha256(payload).hexdigest()
    key = build_opaque_object_key(workspace_id=ws_id, digest=digest, artifact_id=art_id)
    assert key.startswith(f"workspaces/{ws_id}/artifacts/{digest}/")

    put_digest, size = store.put_bytes(
        object_key=key,
        data=payload,
        content_type="application/octet-stream",
        expected_digest=digest,
    )
    assert put_digest == digest
    assert size == len(payload)
    assert store.get_bytes(object_key=key, expected_digest=digest) == payload

    # Detect byte tampering
    fake_s3.objects[("libotix-private", key)] = b"tampered-bytes"
    with pytest.raises(ArtifactIntegrityError):
        store.get_bytes(object_key=key, expected_digest=digest)

    # Reject traversal and oversized uploads
    with pytest.raises(ArtifactValidationError):
        validate_object_key("workspaces/../etc/passwd")
    with pytest.raises(ArtifactValidationError):
        store.put_bytes(object_key=key, data=b"x" * 65, content_type="text/plain")


def test_alembic_upgrade_downgrade_and_durable_queue_across_restart() -> None:
    disp = DisposableDatabaseManager(environment=os.environ)
    if not disp.can_connect_maintenance():
        pytest.skip("PostgreSQL 16 maintenance connection unreachable")

    with disp.disposable_database() as owned:
        disp.verify_owned_database(db_url=owned.db_url, expected_handle=owned)
        _run_s02_migrations(disp, owned)
        _run_s02_durable_queue_and_migration_checks(owned.db_url)


def _run_s02_durable_queue_and_migration_checks(db_url: str) -> None:
    mgr1 = DatabaseManager(db_url)
    queue = OperationQueueService()
    fake_s3 = _FakeS3Client()
    art_store = Boto3S3ArtifactStore(
        endpoint_url="http://127.0.0.1:8333",
        bucket="libotix-private",
        access_key="ak",
        secret_key="sk",
        client_factory=lambda: fake_s3,
    )
    artifact_svc = ArtifactService(art_store)

    ws_id = uuid.uuid4()
    user_id = uuid.uuid4()
    req_id = uuid.uuid4()
    case_id: uuid.UUID
    op_id: uuid.UUID
    art_id: uuid.UUID

    with mgr1.session() as db:
        assert mgr1.health_check() is True
        db.add(Workspace(id=ws_id, name=f"ws-{ws_id}"))
        db.add(User(id=user_id, github_subject="octo-dev-b"))
        db.flush()
        conn = SourceConnection(workspace_id=ws_id, provider="GITHUB", status="ACTIVE")
        db.add(conn)
        db.flush()
        repo = Repository(workspace_id=ws_id, connection_id=conn.id, name="org/repo-one")
        db.add(repo)
        db.flush()

        f1 = Failure(
            workspace_id=ws_id,
            repository_id=repo.id,
            job_id="job-1",
            run_attempt=1,
            observed_at=datetime.now(UTC),
        )
        f2 = Failure(
            workspace_id=ws_id,
            repository_id=repo.id,
            job_id="job-2",
            run_attempt=1,
            observed_at=datetime.now(UTC),
        )
        db.add_all([f1, f2])
        db.flush()

        # Less than 2 failures must fail
        with pytest.raises(InvalidFailureSelectionError):
            queue.enqueue_case_with_operation(
                db,
                workspace_id=ws_id,
                failure_ids=[f1.id],
                actor_user_id=user_id,
                request_id=req_id,
            )

        case, op = queue.enqueue_case_with_operation(
            db,
            workspace_id=ws_id,
            failure_ids=[f1.id, f2.id],
            actor_user_id=user_id,
            request_id=req_id,
        )
        artifact = artifact_svc.store_artifact(
            db,
            workspace_id=ws_id,
            case_id=case.id,
            data=b"synthetic-fixture-content",
            actor_user_id=user_id,
            request_id=req_id,
        )
        case_id = case.id
        op_id = op.id
        art_id = artifact.id
        db.commit()

    # Simulate process restart with a brand new engine/pool
    mgr1.dispose()
    mgr2 = DatabaseManager(db_url)
    try:
        with mgr2.session() as db:
            claimed = queue.claim_next_operation(db, worker_id="worker-a", lease_seconds=30)
            assert claimed is not None
            assert claimed.operation_id == op_id
            assert claimed.fence_generation == 1

            # Second worker finds nothing left via SKIP LOCKED
            assert queue.claim_next_operation(db, worker_id="worker-b") is None

            # Wrong fence rejected
            with pytest.raises(StaleLeaseError):
                queue.checkpoint_progress(
                    db,
                    operation_id=op_id,
                    lease_token=claimed.lease_token,
                    fence_generation=999,
                    event_kind="CASE_PROGRESS",
                    message_code="BAD_FENCE",
                )

            # Valid progress checkpoint & completion
            ev = queue.checkpoint_progress(
                db,
                operation_id=op_id,
                lease_token=claimed.lease_token,
                fence_generation=claimed.fence_generation,
                event_kind="CASE_PROGRESS",
                message_code="SKELETON_CHECKPOINT",
            )
            assert ev.sequence == 3
            finished_case = queue.complete_operation(
                db,
                operation_id=op_id,
                lease_token=claimed.lease_token,
                fence_generation=claimed.fence_generation,
            )
            assert finished_case.status == "REPORT_READY"
            assert finished_case.coverage == "UNRESOLVED"
            assert finished_case.last_event_sequence == 4

            # Retrieve stored artifact with integrity check
            art_row, content = artifact_svc.read_artifact_bytes(
                db,
                workspace_id=ws_id,
                case_id=case_id,
                artifact_id=art_id,
                actor_user_id=user_id,
                request_id=uuid.uuid4(),
            )
            assert content == b"synthetic-fixture-content"
            assert art_row.digest == hashlib.sha256(content).hexdigest()
            db.commit()

        # Verify lease expiry reclaim & cancellation fencing
        with mgr2.session() as db:
            f3 = db.scalars(select(Failure).limit(2)).all()
            c2, op2 = queue.enqueue_case_with_operation(
                db,
                workspace_id=ws_id,
                failure_ids=[f3[0].id, f3[1].id],
                actor_user_id=user_id,
                request_id=uuid.uuid4(),
            )
            now = datetime.now(UTC)
            claim2 = queue.claim_next_operation(db, worker_id="worker-c", lease_seconds=5, now=now)
            assert claim2 is not None
            reclaimed = queue.reclaim_expired_leases(db, now=now + timedelta(seconds=10))
            assert reclaimed == 1
            with pytest.raises(StaleLeaseError):
                queue.heartbeat_operation(
                    db,
                    operation_id=op2.id,
                    lease_token=claim2.lease_token,
                    fence_generation=claim2.fence_generation,
                )

            # ETag mismatch on cancel must fail with VersionConflictError
            with pytest.raises(VersionConflictError):
                queue.cancel_case_and_operations(
                    db,
                    workspace_id=ws_id,
                    case_id=c2.id,
                    expected_version=999,
                    reason="test",
                    actor_user_id=user_id,
                    request_id=uuid.uuid4(),
                )
            fresh_case = db.get(Case, c2.id)
            assert fresh_case is not None
            cancelled = queue.cancel_case_and_operations(
                db,
                workspace_id=ws_id,
                case_id=c2.id,
                expected_version=fresh_case.version,
                reason="owner-stop",
                actor_user_id=user_id,
                request_id=uuid.uuid4(),
            )
            assert cancelled.status == "FINALIZING"
            op2_db = db.get(Operation, op2.id)
            assert op2_db is not None and op2_db.status == "CANCELLED"
            events = db.scalars(
                select(CaseEvent).where(CaseEvent.case_id == case_id).order_by(CaseEvent.sequence)
            ).all()
            assert [e.sequence for e in events] == [1, 2, 3, 4]
            db.commit()
    finally:
        mgr2.dispose()

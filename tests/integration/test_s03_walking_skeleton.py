"""S03 local walking-skeleton integration trace (API -> PostgreSQL -> Queue -> Storage -> Report)."""

from __future__ import annotations

import hashlib
import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "apps" / "api"))
sys.path.insert(0, str(ROOT / "apps" / "api" / "tests"))

from disposable_db import DisposableDatabaseManager, OwnedDisposableDatabase
from libotix_api.app import create_app
from libotix_api.config import APIConfig
from libotix_api.db.models import (
    Membership,
    Repository,
    RepositoryGrant,
    SourceConnection,
    User,
    Workspace,
)
from libotix_api.db.session import DatabaseManager
from libotix_api.services.artifacts import ArtifactService, ArtifactStore
from libotix_api.services.queue import OperationQueueService


class _SyntheticArtifactStore(ArtifactStore):
    """Explicit synthetic CT-05 store used until boto3 is installed in the shared venv."""

    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}

    def health_check(self) -> bool:
        return True

    def put_bytes(
        self,
        *,
        object_key: str,
        data: bytes,
        content_type: str,
        expected_digest: str | None = None,
    ) -> tuple[str, int]:
        digest = hashlib.sha256(data).hexdigest()
        if expected_digest is not None:
            assert digest == expected_digest
        self.blobs[object_key] = data
        return digest, len(data)

    def get_bytes(self, *, object_key: str, expected_digest: str) -> bytes:
        data = self.blobs[object_key]
        assert hashlib.sha256(data).hexdigest() == expected_digest
        return data


def test_s03_end_to_end_local_control_plane_skeleton() -> None:
    disp = DisposableDatabaseManager(environment=os.environ)
    if not disp.can_connect_maintenance():
        pytest.skip("PostgreSQL 16 maintenance connection unreachable")

    with disp.disposable_database() as owned:
        disp.verify_owned_database(db_url=owned.db_url, expected_handle=owned)
        _run_walking_skeleton(disp, owned)


def _run_walking_skeleton(
    disp: DisposableDatabaseManager, owned: OwnedDisposableDatabase
) -> None:
    mgr = DatabaseManager(owned.db_url)
    alembic_cfg = disp.alembic_config(
        owned,
        ini_path=ROOT / "apps" / "api" / "alembic.ini",
        script_location=ROOT / "apps" / "api" / "migrations",
    )
    command.upgrade(alembic_cfg, "head")

    ws_id = uuid.uuid4()
    user_id = uuid.uuid4()
    conn_id = uuid.uuid4()
    repo_id = uuid.uuid4()
    with mgr.session() as db:
        db.add(Workspace(id=ws_id, name="skeleton-ws"))
        db.add(User(id=user_id, github_subject="skeleton-eng"))
        db.flush()
        member = Membership(
            workspace_id=ws_id,
            user_id=user_id,
            roles=["ENGINEER", "OPERATOR"],
            active=True,
        )
        db.add(member)
        db.add(
            SourceConnection(
                id=conn_id, workspace_id=ws_id, provider="GITHUB", status="ACTIVE"
            )
        )
        db.flush()
        db.add(
            Repository(
                id=repo_id,
                workspace_id=ws_id,
                connection_id=conn_id,
                name="org/skeleton",
            )
        )
        db.flush()
        db.add(
            RepositoryGrant(
                workspace_id=ws_id,
                repository_id=repo_id,
                membership_id=member.id,
                active=True,
            )
        )
        db.commit()

    store = _SyntheticArtifactStore()
    config = APIConfig.from_environment(
        {
            "LIBOTIX_API_MODE": "local_control_plane",
            "LIBOTIX_DATABASE_URL": owned.db_url,
            "LIBOTIX_SESSION_SECRET": "x" * 40,
            "LIBOTIX_GITHUB_WEBHOOK_SECRET": "y" * 40,
            "LIBOTIX_COOKIE_SECURE": "false",
            "LIBOTIX_ENABLE_LOCAL_TEST_AUTH": "true",
        }
    )
    app = create_app(config, db_manager=mgr, artifact_store=store)

    try:
        with TestClient(app) as client:
            start = client.get("/api/v1/auth/github/start", follow_redirects=False)
            state = start.headers["location"].split("state=", 1)[1]
            client.get(
                "/api/v1/auth/github/callback",
                params={"code": "test-subject:skeleton-eng", "state": state},
                follow_redirects=False,
            )
            csrf = client.get("/api/v1/session").json()["csrf_token"]

            now_iso = datetime.now(UTC).isoformat()
            f1 = client.post(
                f"/api/v1/workspaces/{ws_id}/failures/import",
                json={
                    "repository_id": str(repo_id),
                    "job_id": "skeleton-job-1",
                    "run_attempt": 1,
                    "commit_sha": "1111aaaa",
                    "observed_at": now_iso,
                },
                headers={"X-CSRF-Token": csrf},
            ).json()["id"]
            f2 = client.post(
                f"/api/v1/workspaces/{ws_id}/failures/import",
                json={
                    "repository_id": str(repo_id),
                    "job_id": "skeleton-job-2",
                    "run_attempt": 1,
                    "commit_sha": "2222bbbb",
                    "observed_at": now_iso,
                },
                headers={"X-CSRF-Token": csrf},
            ).json()["id"]

            created = client.post(
                f"/api/v1/workspaces/{ws_id}/cases",
                json={"failure_ids": [f1, f2]},
                headers={
                    "X-CSRF-Token": csrf,
                    "Idempotency-Key": "skeleton-case-key-0001",
                },
            )
            assert created.status_code == 202
            case_id = uuid.UUID(created.json()["id"])

            # Simulated CT-03 durable queue worker handoff + private artifact write
            with mgr.session() as db:
                queue = OperationQueueService()
                claim = queue.claim_next_operation(db, worker_id="ct03-skeleton-worker")
                assert claim is not None
                art = ArtifactService(store).store_artifact(
                    db,
                    workspace_id=ws_id,
                    case_id=case_id,
                    data=b"synthetic-skeleton-report-evidence",
                    actor_user_id=user_id,
                    request_id=uuid.uuid4(),
                )
                queue.complete_operation(
                    db,
                    operation_id=claim.operation_id,
                    lease_token=claim.lease_token,
                    fence_generation=claim.fence_generation,
                )
                db.commit()

            # Read final status, SSE stream, honest unresolved report, and private artifact bytes
            status = client.get(
                f"/api/v1/workspaces/{ws_id}/cases/{case_id}/status"
            ).json()
            assert status["status"] == "REPORT_READY"
            assert status["coverage"] == "UNRESOLVED"

            report = client.get(
                f"/api/v1/workspaces/{ws_id}/cases/{case_id}/report"
            ).json()
            assert report["freshness"] == "UNKNOWN"
            assert len(report["entries"]) == 2
            assert report["shared_findings"] == []

            blob_res = client.get(
                f"/api/v1/workspaces/{ws_id}/cases/{case_id}/artifacts/{art.id}/content"
            )
            assert blob_res.status_code == 200
            assert blob_res.content == b"synthetic-skeleton-report-evidence"

            audit = client.get(f"/api/v1/workspaces/{ws_id}/audit-events").json()
            assert any(
                item["action"] == "ARTIFACT_DOWNLOADED" for item in audit["items"]
            )
    finally:
        mgr.dispose()

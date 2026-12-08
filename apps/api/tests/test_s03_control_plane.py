"""S03 control-plane tests: auth, CSRF, RBAC, webhooks, idempotency, ETag, SSE, and OpenAPI parity."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import uuid
from datetime import UTC, datetime
from pathlib import Path

import httpx
import pytest
import yaml
from alembic import command
from disposable_db import DisposableDatabaseManager, OwnedDisposableDatabase
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "apps" / "api"))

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
from libotix_api.services.artifacts import ArtifactStore
from libotix_api.services.github import GitHubReadOnlyClient
from libotix_api.services.queue import OperationQueueService

SESSION_SECRET = "s" * 40
WEBHOOK_SECRET = "w" * 40
OPENAPI_SPEC = yaml.safe_load(
    (ROOT / "reference" / "api" / "contracts" / "openapi.yaml").read_text()
)


class _MemoryArtifactStore(ArtifactStore):
    def __init__(self) -> None:
        self._blobs: dict[str, bytes] = {}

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
        self._blobs[object_key] = data
        return digest, len(data)

    def get_bytes(self, *, object_key: str, expected_digest: str) -> bytes:
        data = self._blobs[object_key]
        assert hashlib.sha256(data).hexdigest() == expected_digest
        return data


def _validate_contract(schema_name: str, payload: object) -> None:
    schema = dict(OPENAPI_SPEC["components"]["schemas"][schema_name])
    schema["components"] = OPENAPI_SPEC["components"]
    Draft202012Validator(schema, format_checker=FormatChecker()).validate(payload)


def _run_migrations(disp: DisposableDatabaseManager, owned: OwnedDisposableDatabase) -> None:
    cfg = disp.alembic_config(
        owned,
        ini_path=ROOT / "apps" / "api" / "alembic.ini",
        script_location=ROOT / "apps" / "api" / "migrations",
    )
    command.upgrade(cfg, "head")


def _sign_webhook(secret: str, body: bytes) -> str:
    return "sha256=" + hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


def _login_client(client: TestClient, subject: str) -> str:
    start = client.get("/api/v1/auth/github/start", follow_redirects=False)
    assert start.status_code == 303
    state = start.headers["location"].split("state=", 1)[1]
    cb = client.get(
        "/api/v1/auth/github/callback",
        params={"code": f"test-subject:{subject}", "state": state},
        follow_redirects=False,
    )
    assert cb.status_code == 303
    sess = client.get("/api/v1/session")
    assert sess.status_code == 200
    body = sess.json()
    _validate_contract("Session", body)
    return str(body["csrf_token"])


def test_github_readonly_client_ssrf_and_redirect_guards() -> None:
    with pytest.raises(ValueError):
        GitHubReadOnlyClient(base_url="http://169.254.169.254/latest")

    def _handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "GET"
        assert request.url.host == "api.github.com"
        return httpx.Response(
            200,
            json={"repositories": [{"id": 101, "full_name": "org/synthetic-repo"}]},
        )

    client = GitHubReadOnlyClient(transport=httpx.MockTransport(_handler))
    try:
        repos = client.fetch_installation_repositories(installation_token="tok")
        assert repos == [{"provider_repo_id": 101, "full_name": "org/synthetic-repo"}]
    finally:
        client.close()


def test_control_plane_auth_csrf_rbac_webhooks_idempotency_etag_and_sse() -> None:
    disp = DisposableDatabaseManager(environment=os.environ)
    if not disp.can_connect_maintenance():
        pytest.skip("PostgreSQL 16 maintenance connection unreachable")

    with disp.disposable_database() as owned:
        disp.verify_owned_database(db_url=owned.db_url, expected_handle=owned)
        _run_migrations(disp, owned)
        _exercise_control_plane(owned.db_url)


def _exercise_control_plane(db_url: str) -> None:

    mgr = DatabaseManager(db_url)
    ws_a = uuid.uuid4()
    ws_b = uuid.uuid4()
    u_eng = uuid.uuid4()
    u_op = uuid.uuid4()
    u_other = uuid.uuid4()
    conn_id = uuid.uuid4()
    repo_id = uuid.uuid4()

    with mgr.session() as db:
        db.add_all([Workspace(id=ws_a, name="ws-alpha"), Workspace(id=ws_b, name="ws-beta")])
        db.add_all(
            [
                User(id=u_eng, github_subject="eng-a"),
                User(id=u_op, github_subject="op-a"),
                User(id=u_other, github_subject="eng-b"),
            ]
        )
        db.flush()
        m_eng = Membership(workspace_id=ws_a, user_id=u_eng, roles=["ENGINEER"], active=True)
        m_op = Membership(workspace_id=ws_a, user_id=u_op, roles=["OPERATOR"], active=True)
        m_other = Membership(workspace_id=ws_b, user_id=u_other, roles=["ENGINEER"], active=True)
        db.add_all([m_eng, m_op, m_other])
        db.add(
            SourceConnection(
                id=conn_id,
                workspace_id=ws_a,
                provider="GITHUB",
                status="ACTIVE",
                installation_id=777,
            )
        )
        db.flush()
        db.add(Repository(id=repo_id, workspace_id=ws_a, connection_id=conn_id, name="org/app-one"))
        db.flush()
        db.add(
            RepositoryGrant(
                workspace_id=ws_a, repository_id=repo_id, membership_id=m_eng.id, active=True
            )
        )
        db.commit()

    config = APIConfig.from_environment(
        {
            "LIBOTIX_API_MODE": "local_control_plane",
            "LIBOTIX_DATABASE_URL": db_url,
            "LIBOTIX_SESSION_SECRET": SESSION_SECRET,
            "LIBOTIX_GITHUB_WEBHOOK_SECRET": WEBHOOK_SECRET,
            "LIBOTIX_COOKIE_SECURE": "false",
            "LIBOTIX_ENABLE_LOCAL_TEST_AUTH": "true",
        }
    )
    app = create_app(config, db_manager=mgr, artifact_store=_MemoryArtifactStore())

    try:
        with (
            TestClient(app) as client_eng,
            TestClient(app) as client_op,
            TestClient(app) as client_other,
        ):
            # Disallowed redirect rejected
            bad_redir = client_eng.get(
                "/api/v1/auth/github/start",
                params={"redirect_uri": "https://evil.example/steal"},
                follow_redirects=False,
            )
            assert bad_redir.status_code == 400

            csrf_eng = _login_client(client_eng, "eng-a")
            csrf_op = _login_client(client_op, "op-a")
            _login_client(client_other, "eng-b")

            # Engineer denied operator-only health endpoint (403); cross-workspace denied (404)
            assert client_eng.get(f"/api/v1/workspaces/{ws_a}/operations-health").status_code == 403
            assert (
                client_other.get(f"/api/v1/workspaces/{ws_a}/operations-health").status_code == 404
            )

            health_res = client_op.get(f"/api/v1/workspaces/{ws_a}/operations-health")
            assert health_res.status_code == 200
            _validate_contract("Health", health_res.json())
            assert health_res.json()["status"] == "OK"

            # Webhook HMAC signature verification & deduplication
            wh_payload = json.dumps(
                {
                    "installation": {"id": 777},
                    "repository": {"full_name": "org/app-one"},
                    "workflow_job": {
                        "id": 9001,
                        "run_attempt": 1,
                        "conclusion": "failure",
                        "head_sha": "abc1234",
                    },
                }
            ).encode("utf-8")
            bad_sig = client_eng.post(
                "/api/v1/webhooks/github",
                content=wh_payload,
                headers={
                    "X-GitHub-Delivery": "deliv-1",
                    "X-GitHub-Event": "workflow_job",
                    "X-Hub-Signature-256": "sha256=deadbeef",
                },
            )
            assert bad_sig.status_code == 401

            good_sig = client_eng.post(
                "/api/v1/webhooks/github",
                content=wh_payload,
                headers={
                    "X-GitHub-Delivery": "deliv-1",
                    "X-GitHub-Event": "workflow_job",
                    "X-Hub-Signature-256": _sign_webhook(WEBHOOK_SECRET, wh_payload),
                },
            )
            assert good_sig.status_code == 202
            _validate_contract("Receipt", good_sig.json())
            assert good_sig.json()["status"] == "ACCEPTED"

            dup_sig = client_eng.post(
                "/api/v1/webhooks/github",
                content=wh_payload,
                headers={
                    "X-GitHub-Delivery": "deliv-1",
                    "X-GitHub-Event": "workflow_job",
                    "X-Hub-Signature-256": _sign_webhook(WEBHOOK_SECRET, wh_payload),
                },
            )
            assert dup_sig.status_code == 202
            assert dup_sig.json()["status"] == "DUPLICATE"

            # CSRF enforced on import_failure
            import_body = {
                "repository_id": str(repo_id),
                "job_id": "job-manual-2",
                "run_attempt": 1,
                "commit_sha": "def5678",
                "observed_at": datetime.now(UTC).isoformat(),
                "logs": "synthetic test log output",
            }
            no_csrf = client_eng.post(
                f"/api/v1/workspaces/{ws_a}/failures/import", json=import_body
            )
            assert no_csrf.status_code == 403

            imp = client_eng.post(
                f"/api/v1/workspaces/{ws_a}/failures/import",
                json=import_body,
                headers={"X-CSRF-Token": csrf_eng},
            )
            assert imp.status_code == 201
            f_manual = imp.json()
            _validate_contract("Failure", f_manual)
            assert len(f_manual["evidence_ids"]) == 1

            failures_res = client_eng.get(f"/api/v1/workspaces/{ws_a}/failures")
            assert failures_res.status_code == 200
            _validate_contract("FailurePage", failures_res.json())
            failure_ids = [item["id"] for item in failures_res.json()["items"]]
            assert len(failure_ids) == 2

            # Idempotent case creation & conflict check
            idem_key = "case-create-idem-key-0001"
            c1 = client_eng.post(
                f"/api/v1/workspaces/{ws_a}/cases",
                json={"failure_ids": failure_ids},
                headers={"X-CSRF-Token": csrf_eng, "Idempotency-Key": idem_key},
            )
            assert c1.status_code == 202
            case_data = c1.json()
            _validate_contract("Case", case_data)

            c_replay = client_eng.post(
                f"/api/v1/workspaces/{ws_a}/cases",
                json={"failure_ids": failure_ids},
                headers={"X-CSRF-Token": csrf_eng, "Idempotency-Key": idem_key},
            )
            assert c_replay.status_code == 202
            assert c_replay.json()["id"] == case_data["id"]

            c_conflict = client_eng.post(
                f"/api/v1/workspaces/{ws_a}/cases",
                json={"failure_ids": list(reversed(failure_ids))},
                headers={"X-CSRF-Token": csrf_eng, "Idempotency-Key": idem_key},
            )
            assert c_conflict.status_code == 409

            # Private artifact download with integrity verification
            art_id = f_manual["evidence_ids"][0]
            # Link artifact check scoped under case returns 404 when artifact belongs to another scope
            assert (
                client_eng.get(
                    f"/api/v1/workspaces/{ws_a}/cases/{case_data['id']}/artifacts/{art_id}/content"
                ).status_code
                == 404
            )

            # Worker claims & checkpoints one step, then SSE replay checks
            with mgr.session() as db:
                queue = OperationQueueService()
                claim = queue.claim_next_operation(db, worker_id="test-worker")
                assert claim is not None
                queue.checkpoint_progress(
                    db,
                    operation_id=claim.operation_id,
                    lease_token=claim.lease_token,
                    fence_generation=claim.fence_generation,
                    event_kind="CASE_PROGRESS",
                    message_code="CONTROL_PLANE_STEP",
                )
                db.commit()

            sse_res = client_eng.get(
                f"/api/v1/workspaces/{ws_a}/cases/{case_data['id']}/events",
                headers={"Last-Event-ID": "1"},
            )
            assert sse_res.status_code == 200
            assert "event: case-progress" in sse_res.text
            assert '"sequence": 2' in sse_res.text
            assert '"sequence": 3' in sse_res.text

            sse_caught = client_eng.get(
                f"/api/v1/workspaces/{ws_a}/cases/{case_data['id']}/events",
                headers={"Last-Event-ID": "3"},
            )
            assert sse_caught.status_code == 204

            sse_bad = client_eng.get(
                f"/api/v1/workspaces/{ws_a}/cases/{case_data['id']}/events",
                headers={"Last-Event-ID": "99"},
            )
            assert sse_bad.status_code == 409

            # ETag / If-Match cancel
            status_res = client_eng.get(f"/api/v1/workspaces/{ws_a}/cases/{case_data['id']}/status")
            assert status_res.status_code == 200
            etag = status_res.headers["ETag"]
            assert (
                client_eng.post(
                    f"/api/v1/workspaces/{ws_a}/cases/{case_data['id']}/cancel",
                    json={"reason": "stop"},
                    headers={"X-CSRF-Token": csrf_eng},
                ).status_code
                == 428
            )
            assert (
                client_eng.post(
                    f"/api/v1/workspaces/{ws_a}/cases/{case_data['id']}/cancel",
                    json={"reason": "stop"},
                    headers={"X-CSRF-Token": csrf_eng, "If-Match": '"999"'},
                ).status_code
                == 412
            )
            cancelled = client_eng.post(
                f"/api/v1/workspaces/{ws_a}/cases/{case_data['id']}/cancel",
                json={"reason": "stop"},
                headers={"X-CSRF-Token": csrf_eng, "If-Match": etag},
            )
            assert cancelled.status_code == 200
            assert cancelled.json()["status"] == "FINALIZING"

            # Revoke membership denies subsequent idempotency replay (SEC-11)
            client_op.patch(
                f"/api/v1/workspaces/{ws_a}/memberships/{m_eng.id}",
                json={"active": False},
                headers={"X-CSRF-Token": csrf_op},
            )
            revoked_replay = client_eng.post(
                f"/api/v1/workspaces/{ws_a}/cases",
                json={"failure_ids": failure_ids},
                headers={"X-CSRF-Token": csrf_eng, "Idempotency-Key": idem_key},
            )
            assert revoked_replay.status_code == 404
    finally:
        mgr.dispose()

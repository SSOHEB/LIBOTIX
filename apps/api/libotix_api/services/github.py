"""Read-only GitHub webhook signature/dedupe intake and NF-15 safe API client."""

from __future__ import annotations

import hashlib
import hmac
import json
import uuid
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlparse

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db.models import (
    AuditEvent,
    Failure,
    Repository,
    Revision,
    SourceConnection,
    WebhookDelivery,
)
from ..errors import ProblemDetailError


def verify_github_signature(*, secret: str, raw_body: bytes, signature_header: str | None) -> bool:
    """Verify GitHub HMAC-SHA256 webhook signature using constant-time comparison."""
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    provided_digest = signature_header[len("sha256=") :]
    expected_digest = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(provided_digest, expected_digest)


class GitHubReadOnlyClient:
    """NF-15 allowlisted HTTPS-only read-only GitHub App metadata client (no writes/redirects)."""

    def __init__(
        self,
        *,
        base_url: str = "https://api.github.com",
        timeout_seconds: float = 5.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        parsed = urlparse(base_url)
        if parsed.scheme != "https" or parsed.netloc != "api.github.com":
            raise ValueError("NF-15 restricts GitHub API calls to https://api.github.com")
        self._client = httpx.Client(
            base_url=base_url.rstrip("/"),
            timeout=timeout_seconds,
            follow_redirects=False,
            transport=transport,
            headers={
                "Accept": "application/vnd.github+json",
                "X-GitHub-Api-Version": "2022-11-28",
            },
        )

    def fetch_installation_repositories(self, *, installation_token: str) -> list[dict[str, Any]]:
        """Read-only list of repositories accessible to a GitHub App installation."""
        res = self._client.get(
            "/installation/repositories",
            headers={"Authorization": f"Bearer {installation_token}"},
        )
        if res.status_code != 200:
            raise ProblemDetailError(
                status_code=503,
                slug="github-upstream-unavailable",
                title="GitHub installation metadata unavailable",
            )
        payload = res.json()
        repos = payload.get("repositories")
        if not isinstance(repos, list):
            raise ProblemDetailError(
                status_code=503,
                slug="github-upstream-invalid",
                title="Unexpected GitHub installation payload",
            )
        return [
            {
                "provider_repo_id": int(r["id"]),
                "full_name": str(r["full_name"]),
            }
            for r in repos
            if isinstance(r, dict) and "id" in r and "full_name" in r
        ]

    def close(self) -> None:
        self._client.close()


class GitHubWebhookService:
    """Validate, deduplicate, and persist read-only CI failure deliveries."""

    def process_delivery(
        self,
        db: Session,
        *,
        webhook_secret: str,
        delivery_id: str,
        event_type: str,
        signature_header: str | None,
        raw_body: bytes,
        request_id: uuid.UUID,
    ) -> tuple[uuid.UUID, str]:
        if not verify_github_signature(
            secret=webhook_secret,
            raw_body=raw_body,
            signature_header=signature_header,
        ):
            raise ProblemDetailError(
                status_code=401,
                slug="invalid-webhook-signature",
                title="GitHub webhook signature verification failed",
            )

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProblemDetailError(
                status_code=400,
                slug="malformed-request",
                title="Malformed GitHub webhook payload",
            ) from exc

        if not isinstance(payload, dict):
            raise ProblemDetailError(
                status_code=422,
                slug="invalid-request",
                title="GitHub webhook body must be a JSON object",
            )

        existing_delivery = db.scalars(
            select(WebhookDelivery).where(WebhookDelivery.delivery_id == delivery_id)
        ).first()
        if existing_delivery is not None:
            return existing_delivery.receipt_id, "DUPLICATE"

        installation_raw = (payload.get("installation") or {}).get("id")
        installation_id = int(installation_raw) if isinstance(installation_raw, int) else None
        receipt_id = uuid.uuid4()
        now = datetime.now(UTC)

        if event_type not in ("workflow_job", "check_run") or installation_id is None:
            db.add(
                WebhookDelivery(
                    delivery_id=delivery_id,
                    event_type=event_type,
                    installation_id=installation_id,
                    receipt_id=receipt_id,
                    status="IGNORED",
                    received_at=now,
                )
            )
            db.flush()
            return receipt_id, "IGNORED"

        conn = db.scalars(
            select(SourceConnection).where(
                SourceConnection.installation_id == installation_id,
                SourceConnection.status == "ACTIVE",
            )
        ).first()
        repo_data = payload.get("repository") or {}
        repo_name = repo_data.get("full_name") if isinstance(repo_data, dict) else None
        if conn is None or not isinstance(repo_name, str) or not repo_name:
            db.add(
                WebhookDelivery(
                    delivery_id=delivery_id,
                    event_type=event_type,
                    installation_id=installation_id,
                    receipt_id=receipt_id,
                    status="IGNORED",
                    received_at=now,
                )
            )
            db.flush()
            return receipt_id, "IGNORED"

        repo = db.scalars(
            select(Repository).where(
                Repository.workspace_id == conn.workspace_id,
                Repository.connection_id == conn.id,
                Repository.name == repo_name,
            )
        ).first()
        if repo is None:
            db.add(
                WebhookDelivery(
                    delivery_id=delivery_id,
                    event_type=event_type,
                    installation_id=installation_id,
                    receipt_id=receipt_id,
                    status="IGNORED",
                    received_at=now,
                )
            )
            db.flush()
            return receipt_id, "IGNORED"

        raw_job = payload.get(event_type)
        job_obj = raw_job if isinstance(raw_job, dict) else {}
        conclusion = job_obj.get("conclusion")
        if conclusion not in ("failure", "timed_out"):
            db.add(
                WebhookDelivery(
                    delivery_id=delivery_id,
                    event_type=event_type,
                    installation_id=installation_id,
                    receipt_id=receipt_id,
                    status="IGNORED",
                    received_at=now,
                )
            )
            db.flush()
            return receipt_id, "IGNORED"

        job_id = str(job_obj.get("id") or "")
        run_attempt = int(job_obj.get("run_attempt") or 1)
        head_sha = str(job_obj.get("head_sha") or "")
        if not job_id or not head_sha:
            raise ProblemDetailError(
                status_code=422,
                slug="invalid-request",
                title="Missing job_id or head_sha in failure event",
            )

        existing_failure = db.scalars(
            select(Failure).where(
                Failure.repository_id == repo.id,
                Failure.job_id == job_id,
                Failure.run_attempt == run_attempt,
            )
        ).first()
        if existing_failure is not None:
            db.add(
                WebhookDelivery(
                    delivery_id=delivery_id,
                    event_type=event_type,
                    installation_id=installation_id,
                    receipt_id=receipt_id,
                    status="DUPLICATE",
                    received_at=now,
                )
            )
            db.flush()
            return receipt_id, "DUPLICATE"

        revision = db.scalars(
            select(Revision).where(
                Revision.repository_id == repo.id,
                Revision.commit_sha == head_sha,
            )
        ).first()
        if revision is None:
            revision = Revision(
                workspace_id=conn.workspace_id,
                repository_id=repo.id,
                commit_sha=head_sha,
                observed_at=now,
            )
            db.add(revision)
            db.flush()

        failure = Failure(
            workspace_id=conn.workspace_id,
            repository_id=repo.id,
            revision_id=revision.id,
            commit_sha=head_sha,
            job_id=job_id,
            run_attempt=run_attempt,
            observed_at=now,
            evidence_ids=[],
            missing_inputs=["raw_ci_log_pending"],
            priority="NORMAL",
            created_at=now,
        )
        db.add(failure)
        db.add(
            WebhookDelivery(
                delivery_id=delivery_id,
                event_type=event_type,
                installation_id=installation_id,
                receipt_id=receipt_id,
                status="ACCEPTED",
                received_at=now,
            )
        )
        db.add(
            AuditEvent(
                workspace_id=conn.workspace_id,
                actor_user_id=None,
                action="WEBHOOK_FAILURE_ACCEPTED",
                resource_type="failure",
                resource_id=str(failure.id),
                request_id=request_id,
                outcome="ALLOWED",
                occurred_at=now,
            )
        )
        db.flush()
        return receipt_id, "ACCEPTED"

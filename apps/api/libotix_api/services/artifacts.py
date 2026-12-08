"""CT-05 private artifact storage adapter (boto3 S3-compatible) and metadata custody."""

from __future__ import annotations

import hashlib
import importlib
import re
import uuid
from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import APIConfig
from ..db.models import Artifact, AuditEvent

_SHA256_RE = re.compile(r"^[a-f0-9]{64}$")


class ArtifactError(Exception):
    """Base error for CT-05 artifact operations."""


class StorageUnavailableError(ArtifactError):
    """Raised when boto3 or private S3 configuration is unavailable (fail-closed)."""


class ArtifactValidationError(ArtifactError):
    """Raised on unsafe key segments, symlink/traversal indicators, or byte-ceiling violation."""


class ArtifactIntegrityError(ArtifactError):
    """Raised when actual bytes do not match recorded SHA-256 digest."""


class ArtifactNotFoundError(ArtifactError):
    """Raised when artifact does not exist in authorized workspace/case scope."""


def build_opaque_object_key(
    *,
    workspace_id: uuid.UUID,
    digest: str,
    artifact_id: uuid.UUID,
) -> str:
    """Construct opaque, workspace-scoped, content-addressed S3 key without user path segments."""
    if not _SHA256_RE.fullmatch(digest):
        raise ArtifactValidationError("Artifact digest must be 64 lowercase hex characters.")
    return f"workspaces/{workspace_id}/artifacts/{digest}/{artifact_id}"


def validate_object_key(object_key: str) -> None:
    """Reject traversal, control characters, empty segments, and backslashes."""
    if not object_key or "\\" in object_key or "\x00" in object_key:
        raise ArtifactValidationError("Unsafe artifact object key.")
    segments = object_key.split("/")
    if any(seg in ("", ".", "..") for seg in segments):
        raise ArtifactValidationError("Path traversal segment rejected in artifact key.")


class ArtifactStore(Protocol):
    """Abstract storage interface for CT-05 private blobs."""

    def health_check(self) -> bool: ...

    def put_bytes(
        self,
        *,
        object_key: str,
        data: bytes,
        content_type: str,
        expected_digest: str | None = None,
    ) -> tuple[str, int]: ...

    def get_bytes(self, *, object_key: str, expected_digest: str) -> bytes: ...


class Boto3S3ArtifactStore:
    """Approved boto3 S3-compatible client for SeaweedFS / private object storage."""

    def __init__(
        self,
        *,
        endpoint_url: str | None,
        bucket: str | None,
        access_key: str | None,
        secret_key: str | None,
        region: str = "us-east-1",
        max_bytes: int = 10 * 1024 * 1024,
        client_factory=None,
    ) -> None:
        self._endpoint_url = endpoint_url
        self._bucket = bucket
        self._access_key = access_key
        self._secret_key = secret_key
        self._region = region
        self._max_bytes = max_bytes
        self._client_factory = client_factory
        self._client = None

    @classmethod
    def from_config(cls, config: APIConfig) -> Boto3S3ArtifactStore:
        return cls(
            endpoint_url=config.s3_endpoint_url,
            bucket=config.s3_bucket,
            access_key=config.s3_access_key,
            secret_key=config.s3_secret_key,
            region=config.s3_region,
            max_bytes=config.s3_max_object_bytes,
        )

    def _is_configured(self) -> bool:
        return bool(self._endpoint_url and self._bucket and self._access_key and self._secret_key)

    def _get_client(self):
        if not self._is_configured():
            raise StorageUnavailableError("CT-05 S3 endpoint/bucket/credentials are unconfigured.")
        if self._client is not None:
            return self._client
        if self._client_factory is not None:
            self._client = self._client_factory()
            return self._client
        try:
            boto3 = importlib.import_module("boto3")
        except ImportError as exc:
            raise StorageUnavailableError(
                "boto3 is not installed in this Python environment."
            ) from exc
        self._client = boto3.client(
            "s3",
            endpoint_url=self._endpoint_url,
            aws_access_key_id=self._access_key,
            aws_secret_access_key=self._secret_key,
            region_name=self._region,
        )
        return self._client

    def health_check(self) -> bool:
        """Return exact boolean True only when boto3 & configured private bucket respond."""
        if not self._is_configured():
            return False
        try:
            client = self._get_client()
            client.head_bucket(Bucket=self._bucket)
            return True
        except Exception:  # noqa: BLE001 — fail-closed readiness probe must return False on any S3 driver error
            return False

    def put_bytes(
        self,
        *,
        object_key: str,
        data: bytes,
        content_type: str,
        expected_digest: str | None = None,
    ) -> tuple[str, int]:
        validate_object_key(object_key)
        if len(data) > self._max_bytes:
            raise ArtifactValidationError("Artifact exceeds maximum allowed byte ceiling.")
        actual_digest = hashlib.sha256(data).hexdigest()
        if expected_digest is not None and actual_digest != expected_digest:
            raise ArtifactIntegrityError("Artifact SHA-256 digest does not match uploaded bytes.")
        client = self._get_client()
        client.put_object(
            Bucket=self._bucket,
            Key=object_key,
            Body=data,
            ContentType=content_type,
        )
        return actual_digest, len(data)

    def get_bytes(self, *, object_key: str, expected_digest: str) -> bytes:
        validate_object_key(object_key)
        if not _SHA256_RE.fullmatch(expected_digest):
            raise ArtifactValidationError("Invalid expected SHA-256 digest.")
        client = self._get_client()
        response = client.get_object(Bucket=self._bucket, Key=object_key)
        body = response["Body"].read(self._max_bytes + 1)
        if len(body) > self._max_bytes:
            raise ArtifactValidationError("Stored artifact exceeds byte ceiling.")
        actual_digest = hashlib.sha256(body).hexdigest()
        if actual_digest != expected_digest:
            raise ArtifactIntegrityError("Stored artifact bytes failed SHA-256 verification.")
        return body


class ArtifactService:
    """Persist artifact metadata in PostgreSQL and enforce workspace-scoped retrieval."""

    def __init__(self, store: ArtifactStore) -> None:
        self._store = store

    def store_artifact(
        self,
        db: Session,
        *,
        workspace_id: uuid.UUID,
        case_id: uuid.UUID | None,
        data: bytes,
        content_type: str = "application/octet-stream",
        classification: str = "INTERNAL",
        actor_user_id: uuid.UUID | None = None,
        request_id: uuid.UUID | None = None,
    ) -> Artifact:
        artifact_id = uuid.uuid4()
        digest = hashlib.sha256(data).hexdigest()
        object_key = build_opaque_object_key(
            workspace_id=workspace_id,
            digest=digest,
            artifact_id=artifact_id,
        )
        verified_digest, size_bytes = self._store.put_bytes(
            object_key=object_key,
            data=data,
            content_type=content_type,
            expected_digest=digest,
        )
        now = datetime.now(UTC)
        artifact = Artifact(
            id=artifact_id,
            workspace_id=workspace_id,
            case_id=case_id,
            digest=verified_digest,
            size_bytes=size_bytes,
            object_key=object_key,
            content_type=content_type,
            classification=classification,
            availability="AVAILABLE",
            created_at=now,
        )
        db.add(artifact)
        if request_id is not None:
            db.add(
                AuditEvent(
                    workspace_id=workspace_id,
                    actor_user_id=actor_user_id,
                    action="ARTIFACT_STORED",
                    resource_type="artifact",
                    resource_id=str(artifact_id),
                    request_id=request_id,
                    outcome="ALLOWED",
                    occurred_at=now,
                )
            )
        db.flush()
        return artifact

    def read_artifact_bytes(
        self,
        db: Session,
        *,
        workspace_id: uuid.UUID,
        case_id: uuid.UUID,
        artifact_id: uuid.UUID,
        actor_user_id: uuid.UUID,
        request_id: uuid.UUID,
    ) -> tuple[Artifact, bytes]:
        artifact = db.scalars(
            select(Artifact).where(
                Artifact.id == artifact_id,
                Artifact.workspace_id == workspace_id,
                Artifact.case_id == case_id,
            )
        ).first()
        if artifact is None or artifact.availability != "AVAILABLE":
            raise ArtifactNotFoundError("Artifact unavailable in authorized case scope.")
        content = self._store.get_bytes(
            object_key=artifact.object_key,
            expected_digest=artifact.digest,
        )
        db.add(
            AuditEvent(
                workspace_id=workspace_id,
                actor_user_id=actor_user_id,
                action="ARTIFACT_DOWNLOADED",
                resource_type="artifact",
                resource_id=str(artifact.id),
                request_id=request_id,
                outcome="ALLOWED",
                occurred_at=datetime.now(UTC),
            )
        )
        db.flush()
        return artifact, content

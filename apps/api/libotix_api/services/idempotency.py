"""R1-04 / SEC-11 atomic idempotency service with canonical request-body fingerprinting."""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..db.models import IdempotencyRecord
from ..errors import ProblemDetailError


def canonical_body_fingerprint(payload: Any) -> str:
    """Compute SHA-256 over canonical RFC 8785-style sorted JSON representation."""
    encoded = json.dumps(
        payload,
        separators=(",", ":"),
        sort_keys=True,
        ensure_ascii=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


@dataclass(frozen=True)
class IdempotencyHit:
    status_code: int
    response_body: dict[str, Any]
    response_headers: dict[str, str]


class IdempotencyService:
    """Lookup and atomically record idempotent responses per actor/workspace/route/key."""

    def lookup(
        self,
        db: Session,
        *,
        actor_user_id: uuid.UUID,
        workspace_id: uuid.UUID,
        method: str,
        normalized_path: str,
        idempotency_key: str,
        body_fingerprint: str,
    ) -> IdempotencyHit | None:
        existing = db.scalars(
            select(IdempotencyRecord).where(
                IdempotencyRecord.actor_user_id == actor_user_id,
                IdempotencyRecord.workspace_id == workspace_id,
                IdempotencyRecord.method == method.upper(),
                IdempotencyRecord.normalized_path == normalized_path,
                IdempotencyRecord.idempotency_key == idempotency_key,
            )
        ).first()
        if existing is None:
            return None
        if existing.body_fingerprint != body_fingerprint:
            raise ProblemDetailError(
                status_code=409,
                slug="idempotency-conflict",
                title="Idempotency key reused with a different request payload",
            )
        return IdempotencyHit(
            status_code=existing.status_code,
            response_body=dict(existing.response_body),
            response_headers=dict(existing.response_headers),
        )

    def store(
        self,
        db: Session,
        *,
        actor_user_id: uuid.UUID,
        workspace_id: uuid.UUID,
        method: str,
        normalized_path: str,
        idempotency_key: str,
        body_fingerprint: str,
        status_code: int,
        response_body: Mapping[str, Any],
        response_headers: Mapping[str, str],
    ) -> None:
        record = IdempotencyRecord(
            actor_user_id=actor_user_id,
            workspace_id=workspace_id,
            method=method.upper(),
            normalized_path=normalized_path,
            idempotency_key=idempotency_key,
            body_fingerprint=body_fingerprint,
            status_code=status_code,
            response_body=dict(response_body),
            response_headers=dict(response_headers),
        )
        try:
            with db.begin_nested():
                db.add(record)
                db.flush()
        except IntegrityError as exc:
            existing = self.lookup(
                db,
                actor_user_id=actor_user_id,
                workspace_id=workspace_id,
                method=method,
                normalized_path=normalized_path,
                idempotency_key=idempotency_key,
                body_fingerprint=body_fingerprint,
            )
            if existing is None:
                raise ProblemDetailError(
                    status_code=409,
                    slug="idempotency-conflict",
                    title="Idempotency reservation conflict",
                ) from exc

"""Fail-closed liveness and readiness calculation for CT-02 Application API."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal

REQUIRED_API_DEPENDENCIES = frozenset({"database", "storage"})
HealthStatus = Literal["OK", "DEGRADED", "UNAVAILABLE"]


@dataclass(frozen=True)
class ReadinessSnapshot:
    """Strictly typed readiness state; unknown or non-boolean values fail closed."""

    live: bool
    ready: bool
    database_ready: bool
    storage_ready: bool
    reason_codes: tuple[str, ...]

    @property
    def contract_status(self) -> HealthStatus:
        """Map readiness state to OpenAPI Health.status without fabricating readiness."""
        if not self.live:
            return "UNAVAILABLE"
        if self.ready:
            return "OK"
        return "DEGRADED"


def readiness_snapshot(*, running: bool, dependencies: Mapping[str, object]) -> ReadinessSnapshot:
    """Evaluate readiness fail-closed: only exact boolean True satisfies each dependency."""
    live = running is True
    db_raw = dependencies.get("database")
    storage_raw = dependencies.get("storage")
    db_ok = db_raw is True
    storage_ok = storage_raw is True

    reasons: list[str] = []
    if not live:
        reasons.append("API_NOT_RUNNING")
    if not REQUIRED_API_DEPENDENCIES.issubset(dependencies):
        missing = sorted(REQUIRED_API_DEPENDENCIES - set(dependencies.keys()))
        for name in missing:
            reasons.append(f"MISSING_DEPENDENCY_{name.upper()}")
    if "database" in dependencies and not db_ok:
        reasons.append("DATABASE_UNREADY")
    if "storage" in dependencies and not storage_ok:
        reasons.append("STORAGE_UNREADY")

    ready = live and REQUIRED_API_DEPENDENCIES.issubset(dependencies) and db_ok and storage_ok
    return ReadinessSnapshot(
        live=live,
        ready=ready,
        database_ready=db_ok,
        storage_ready=storage_ok,
        reason_codes=tuple(reasons),
    )

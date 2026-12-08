"""Pure worker health calculations; callers own actual dependency checks."""

from dataclasses import dataclass
from typing import Mapping

REQUIRED_DEPENDENCIES = frozenset({"queue", "storage", "gateway"})


@dataclass(frozen=True)
class HealthSnapshot:
    live: bool
    ready: bool


def health_snapshot(
    *, running: bool, dependencies: Mapping[str, object]
) -> HealthSnapshot:
    """Unknown dependencies and non-boolean results never satisfy readiness."""
    live = running is True
    ready = (
        live
        and REQUIRED_DEPENDENCIES.issubset(dependencies)
        and all(value is True for value in dependencies.values())
    )
    return HealthSnapshot(live=live, ready=ready)

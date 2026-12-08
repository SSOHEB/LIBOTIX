"""Configuration for the disabled S01 execution supervisor foundation."""

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class SupervisorConfig:
    """Reject all modes other than disabled until a boundary is qualified."""

    mode: str = "disabled"

    def __post_init__(self) -> None:
        if self.mode != "disabled":
            raise ValueError("supervisor mode is unavailable")

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> "SupervisorConfig":
        return cls(mode=environment.get("LIBOTIX_SUPERVISOR_MODE", "disabled"))

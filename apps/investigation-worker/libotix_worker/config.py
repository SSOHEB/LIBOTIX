"""Worker configuration for the inert, offline S01 foundation."""

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True)
class WorkerConfig:
    """Only disabled operation is available until integrations are qualified."""

    mode: str = "disabled"

    def __post_init__(self) -> None:
        if self.mode != "disabled":
            raise ValueError("worker mode is unavailable")

    @classmethod
    def from_environment(cls, environment: Mapping[str, str]) -> "WorkerConfig":
        return cls(mode=environment.get("LIBOTIX_WORKER_MODE", "disabled"))

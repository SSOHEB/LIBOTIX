"""Fail-closed local state for the unqualified execution supervisor."""

from dataclasses import dataclass
from threading import Event, Lock


class ExecutionDisabled(RuntimeError):
    """Attempt admission is unavailable until the execution boundary is qualified."""


@dataclass(frozen=True)
class SupervisorHealth:
    live: bool
    ready: bool


class SupervisorFoundation:
    """In-memory state only: no transport, sandbox, staging or execution."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._stop = Event()
        self._live = False

    def start(self) -> None:
        with self._lock:
            if self._stop.is_set() or self._live:
                raise RuntimeError("supervisor cannot be started")
            self._live = True

    def run(self, *, started: Event | None = None) -> None:
        self.start()
        try:
            if started is not None:
                started.set()
            self._stop.wait()
        finally:
            self.stop()

    def stop(self) -> None:
        with self._lock:
            self._live = False
            self._stop.set()

    def snapshot(self) -> SupervisorHealth:
        with self._lock:
            return SupervisorHealth(live=self._live, ready=False)

    def admit_attempt(self, _attempt: object) -> None:
        raise ExecutionDisabled("target execution is disabled")

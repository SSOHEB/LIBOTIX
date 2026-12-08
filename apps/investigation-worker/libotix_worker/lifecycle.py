"""Idle S01 worker lifecycle; no queue, provider, storage or execution access."""

from threading import Event, Lock

from .health import HealthSnapshot, health_snapshot


class WorkerLifecycle:
    """Keep an idle worker alive without claiming unimplemented capabilities."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._stop = Event()
        self._running = False

    def snapshot(self) -> HealthSnapshot:
        with self._lock:
            return health_snapshot(running=self._running, dependencies={})

    def run(self, *, started: Event | None = None) -> None:
        with self._lock:
            if self._running or self._stop.is_set():
                raise RuntimeError("worker cannot be started")
            self._running = True
        try:
            if started is not None:
                started.set()
            self._stop.wait()
        finally:
            with self._lock:
                self._running = False
                self._stop.set()

    def stop(self) -> None:
        with self._lock:
            self._stop.set()

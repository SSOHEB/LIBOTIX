"""S01: an idle foundation must never imply unavailable integrations are ready."""

import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from libotix_worker.lifecycle import WorkerLifecycle


class WorkerLifecycleTests(unittest.TestCase):
    def test_initial_and_stopped_state_fail_closed(self):
        worker = WorkerLifecycle()
        self.assertFalse(worker.snapshot().live)
        self.assertFalse(worker.snapshot().ready)
        worker.stop()
        self.assertFalse(worker.snapshot().ready)

    def test_running_foundation_is_live_but_never_ready(self):
        worker = WorkerLifecycle()
        started = threading.Event()
        thread = threading.Thread(target=worker.run, kwargs={"started": started})
        thread.start()
        try:
            self.assertTrue(started.wait(2))
            snapshot = worker.snapshot()
            self.assertTrue(snapshot.live)
            self.assertFalse(snapshot.ready)
        finally:
            worker.stop()
            thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertFalse(worker.snapshot().live)
        self.assertFalse(worker.snapshot().ready)

    def test_stopped_worker_cannot_restart(self):
        worker = WorkerLifecycle()
        worker.stop()
        with self.assertRaises(RuntimeError):
            worker.run()

    def test_running_worker_cannot_start_twice(self):
        worker = WorkerLifecycle()
        started = threading.Event()
        thread = threading.Thread(target=worker.run, kwargs={"started": started})
        thread.start()
        try:
            self.assertTrue(started.wait(2))
            with self.assertRaises(RuntimeError):
                worker.run()
        finally:
            worker.stop()
            thread.join(2)
        self.assertFalse(thread.is_alive())


if __name__ == "__main__":
    unittest.main()

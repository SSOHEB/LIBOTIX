"""S01: worker health must not claim readiness without known prerequisites."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from libotix_worker.health import health_snapshot


class HealthTests(unittest.TestCase):
    def test_running_but_unconfigured_is_live_and_not_ready(self):
        snapshot = health_snapshot(running=True, dependencies={})
        self.assertTrue(snapshot.live)
        self.assertFalse(snapshot.ready)

    def test_all_required_dependencies_must_be_true(self):
        self.assertTrue(
            health_snapshot(
                running=True,
                dependencies={"queue": True, "storage": True, "gateway": True},
            ).ready
        )
        self.assertFalse(
            health_snapshot(
                running=True,
                dependencies={"queue": True, "storage": False, "gateway": True},
            ).ready
        )
        self.assertFalse(
            health_snapshot(
                running=True, dependencies={"queue": True, "storage": True}
            ).ready
        )

    def test_stopped_worker_is_neither_live_nor_ready(self):
        snapshot = health_snapshot(
            running=False,
            dependencies={"queue": True, "storage": True, "gateway": True},
        )
        self.assertFalse(snapshot.live)
        self.assertFalse(snapshot.ready)

    def test_unknown_and_non_boolean_checks_fail_closed(self):
        for value in (None, 1, "ready"):
            self.assertFalse(
                health_snapshot(
                    running=True,
                    dependencies={"queue": value, "storage": True, "gateway": True},
                ).ready
            )


if __name__ == "__main__":
    unittest.main()

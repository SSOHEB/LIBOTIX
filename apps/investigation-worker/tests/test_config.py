"""S01 / SEC-08, SEC-12: configuration must not enable live work."""

import sys
import unittest
from unittest.mock import patch
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from libotix_worker.config import WorkerConfig
from libotix_worker.__main__ import main


class WorkerConfigTests(unittest.TestCase):
    def test_default_mode_is_disabled(self):
        config = WorkerConfig.from_environment({})
        self.assertEqual(config.mode, "disabled")

    def test_explicit_disabled_mode_is_accepted(self):
        config = WorkerConfig.from_environment({"LIBOTIX_WORKER_MODE": "disabled"})
        self.assertEqual(config.mode, "disabled")

    def test_unqualified_or_invalid_modes_fail_closed(self):
        for mode in ("enabled", "live", "", "DISABLED", "disabled "):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                WorkerConfig.from_environment({"LIBOTIX_WORKER_MODE": mode})

    def test_invalid_type_fails_without_echoing_value(self):
        with self.assertRaises(ValueError) as error:
            WorkerConfig.from_environment({"LIBOTIX_WORKER_MODE": "private-value"})
        self.assertNotIn("private-value", str(error.exception))

    def test_constructor_cannot_bypass_disabled_mode(self):
        with self.assertRaises(ValueError):
            WorkerConfig(mode="live")

    def test_entrypoint_rejects_live_mode_before_starting_worker(self):
        with (
            patch.dict("os.environ", {"LIBOTIX_WORKER_MODE": "live"}),
            patch("libotix_worker.__main__.WorkerLifecycle") as lifecycle,
            self.assertRaises(ValueError),
        ):
            main()
        lifecycle.assert_not_called()


if __name__ == "__main__":
    unittest.main()

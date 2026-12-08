"""S01 / SEC-13: this foundation must never admit a target attempt."""

import sys
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from libotix_supervisor.config import SupervisorConfig
from libotix_supervisor.foundation import ExecutionDisabled, SupervisorFoundation
from libotix_supervisor.__main__ import main


class SupervisorFoundationTests(unittest.TestCase):
    def test_configuration_cannot_enable_execution(self):
        self.assertEqual(SupervisorConfig.from_environment({}).mode, "disabled")
        for mode in ("enabled", "live", "", "DISABLED"):
            with self.subTest(mode=mode), self.assertRaises(ValueError):
                SupervisorConfig.from_environment({"LIBOTIX_SUPERVISOR_MODE": mode})
        with self.assertRaises(ValueError):
            SupervisorConfig(mode="enabled")

    def test_entrypoint_rejects_live_mode_before_starting_supervisor(self):
        with (
            patch.dict("os.environ", {"LIBOTIX_SUPERVISOR_MODE": "live"}),
            patch("libotix_supervisor.__main__.SupervisorFoundation") as foundation,
            self.assertRaises(ValueError),
        ):
            main()
        foundation.assert_not_called()

    def test_readiness_is_false_while_live(self):
        supervisor = SupervisorFoundation()
        self.assertFalse(supervisor.snapshot().live)
        supervisor.start()
        self.assertTrue(supervisor.snapshot().live)
        self.assertFalse(supervisor.snapshot().ready)

    def test_attempt_admission_is_always_denied(self):
        supervisor = SupervisorFoundation()
        for attempt in (None, {}, {"command": "example"}, object()):
            with self.subTest(attempt=type(attempt).__name__):
                with self.assertRaises(ExecutionDisabled):
                    supervisor.admit_attempt(attempt)

    def test_denial_does_not_inspect_or_echo_untrusted_input(self):
        class UntrustedAttempt:
            def __str__(self):
                raise AssertionError("untrusted attempt was inspected")

            def __repr__(self):
                raise AssertionError("untrusted attempt was inspected")

        with self.assertRaises(ExecutionDisabled) as error:
            SupervisorFoundation().admit_attempt(UntrustedAttempt())
        self.assertEqual(str(error.exception), "target execution is disabled")

    def test_shutdown_is_idempotent_and_remains_disabled(self):
        supervisor = SupervisorFoundation()
        supervisor.stop()
        supervisor.stop()
        self.assertFalse(supervisor.snapshot().live)
        self.assertFalse(supervisor.snapshot().ready)
        with self.assertRaises(ExecutionDisabled):
            supervisor.admit_attempt(None)
        with self.assertRaises(RuntimeError):
            supervisor.start()

    def test_idle_run_stops_without_enabling_admission(self):
        supervisor = SupervisorFoundation()
        started = threading.Event()
        thread = threading.Thread(target=supervisor.run, kwargs={"started": started})
        thread.start()
        try:
            self.assertTrue(started.wait(2))
            self.assertTrue(supervisor.snapshot().live)
            self.assertFalse(supervisor.snapshot().ready)
            with self.assertRaises(ExecutionDisabled):
                supervisor.admit_attempt(None)
        finally:
            supervisor.stop()
            thread.join(2)
        self.assertFalse(thread.is_alive())
        self.assertFalse(supervisor.snapshot().live)


if __name__ == "__main__":
    unittest.main()

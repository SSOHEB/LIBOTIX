"""Synthetic checks; no real credentials or provider calls."""
import os
import subprocess
import sys
import unittest
from pathlib import Path

from secret_indicator_scan import has_indicator

ROOT = Path(__file__).resolve().parents[1]


class SecretSafeguardsTests(unittest.TestCase):
    def test_synthetic_indicators_and_clean_input(self):
        self.assertTrue(has_indicator(b"gsk_" + b"A" * 40))
        self.assertTrue(has_indicator(b"ghp_" + b"B" * 36))
        self.assertFalse(has_indicator(b"ordinary public sample"))

    def test_presence_and_missing_are_redacted_and_provider_scoped(self):
        env = {key: os.environ[key] for key in ("SYSTEMROOT", "WINDIR", "PATH") if key in os.environ}
        fake = "synthetic-private-value"
        env["GROQ_API_KEY"] = fake
        script = str(ROOT / "scripts/check_provider_env.py")
        for provider, expected in (("groq", 0), ("cloudflare", 1)):
            result = subprocess.run([sys.executable, script, provider], env=env,
                                    capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, expected)
            self.assertNotIn(fake, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()

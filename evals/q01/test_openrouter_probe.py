"""Offline checks for the bounded OpenRouter request and quota parser."""
import json
import unittest
from unittest.mock import patch

import openrouter_probe as probe
import openrouter_quota as quota


class OpenRouterTests(unittest.TestCase):
    def test_routing_and_budgeted_inputs(self):
        for model, (model_id, provider) in probe.MODELS.items():
            for role in probe.ROLES:
                request = probe.payload(model, role)
                self.assertEqual(request["model"], model_id)
                self.assertTrue(model_id.endswith(":free"))
                self.assertEqual(request["provider"]["only"], [provider])
                self.assertIs(request["provider"]["allow_fallbacks"], False)
                self.assertEqual(request["provider"]["max_price"], {"prompt": 0, "completion": 0, "request": 0})
                self.assertEqual(request["max_tokens"], 4096 if model == "nemotron" else 1024)
                if model == "nemotron":
                    self.assertEqual(request["reasoning"], {"effort": "medium"})
                self.assertNotIn("models", request)
                self.assertEqual("response_format" in request, model == "particle")

    def test_repeat_uses_original_investigator_prompt(self):
        self.assertEqual(probe.payload("nemotron", "investigator_repeat")["messages"],
                         probe.payload("nemotron", "investigator")["messages"])

    def test_quota_allowlist(self):
        raw = {"data": {"is_free_tier": True, "free_model_daily_requests": {"used": 0, "limit": 50, "remaining": 50},
                        "usage": 0, "usage_daily": 0, "label": "secret-value"}}
        result = quota.sanitize(json.dumps(raw))
        self.assertEqual(result["remaining"], 50)
        self.assertNotIn("secret-value", json.dumps(result))

    def test_halted_budget_rejects_new_attempt(self):
        with patch.object(probe.HALT.__class__, "exists", return_value=True):
            with self.assertRaises(ValueError):
                probe.reserve("nemotron", "recovery")

    def test_particle_is_suspended(self):
        with self.assertRaises(ValueError):
            probe.reserve("particle", "recovery")

    def test_rate_limit_metadata_is_allowlisted(self):
        class Response:
            def getheader(self, name):
                return {"Retry-After": "12", "X-RateLimit-Reset": "1792448640000"}.get(name)
        body = json.dumps({"error": {"metadata": {"limit_source": "upstream_provider_shared_pool",
                          "retry_after_seconds": 59, "raw": "synthetic-secret"}}})
        result = probe.error_metadata(body, Response())
        self.assertEqual(result["limit_source"], "upstream_provider_shared_pool")
        self.assertEqual(result["retry_after_seconds"], 59)
        self.assertEqual(result["retry_after_header_seconds"], 12)
        self.assertEqual(result["x_ratelimit_reset_unix_ms"], 1792448640000)
        self.assertNotIn("synthetic-secret", json.dumps(result))

    def test_rate_limit_metadata_rejects_untrusted_values(self):
        class Response:
            def getheader(self, name):
                return "synthetic-secret"
        body = json.dumps({"error": {"metadata": {"limit_source": "synthetic-secret", "retry_after_seconds": "synthetic-secret"}}})
        self.assertEqual(set(probe.error_metadata(body, Response()).values()), {None})


if __name__ == "__main__":
    unittest.main()

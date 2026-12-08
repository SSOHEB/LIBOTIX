"""Offline tests using fictional secrets; never calls a real provider."""
import contextlib
import ctypes
import ctypes.wintypes as wt
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import uuid

import credential_client as client
import qwen_probe


class FakeResponse:
    status = 200

    def __init__(self, host):
        self.host = host

    def read(self, limit):
        result = {"message": "synthetic-response-canary", "usage": {"prompt_tokens": 12, "completion_tokens": 8}}
        if self.host == "api.cloudflare.com":
            result = {"success": True, "result": result}
        return json.dumps(result).encode()

    def getheader(self, name):
        return {"x-ratelimit-remaining-requests": "900", "x-ratelimit-reset-tokens": "1m3.5s",
                "x-ratelimit-limit-tokens": "synthetic-secret-value"}.get(name)


class FakeConnection:
    def __init__(self, host, **kwargs):
        self.host = host
        self.payload = None
        self.headers = None

    def set_debuglevel(self, level):
        if level != 0:
            raise AssertionError("debug must be off")

    def request(self, method, path, body, headers):
        self.payload, self.headers = body, headers

    def getresponse(self):
        return FakeResponse(self.host)

    def close(self):
        pass


class ClientTests(unittest.TestCase):
    def test_missing_credential_fails_closed_without_network(self):
        with patch.object(client, "read_credential", side_effect=client.SafeError("fictional-secret")), \
             patch.object(client.http.client, "HTTPSConnection") as connection, \
             patch("sys.argv", ["client", "groq", "--live"]), \
             contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(client.main(), 1)
            self.assertNotIn("fictional-secret", err.getvalue())
            connection.assert_not_called()

    def test_network_error_is_redacted(self):
        fake_secret = "synthetic-private-value"
        with patch.object(client, "read_credential", return_value=("unused", fake_secret)), \
             patch.object(client, "reserve"), \
             patch.object(client.http.client, "HTTPSConnection", side_effect=OSError(fake_secret)), \
             patch("sys.argv", ["client", "groq", "--live"]), \
             contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(client.main(), 1)
            self.assertNotIn(fake_secret, err.getvalue())

    def test_usage_summarization_rejects_untrusted_text(self):
        body = json.dumps({"model": "synthetic-secret", "usage": {"prompt_tokens": "synthetic-secret", "total_tokens": 23}}).encode()
        model, usage = client.summarize("groq", body)
        self.assertEqual(model, "mismatch")
        self.assertIsNone(usage["prompt_tokens"])
        self.assertEqual(usage["total_tokens"], 23)
        self.assertNotIn("synthetic-secret", str((model, usage)))

    def test_cloudflare_non_string_model_is_not_called_a_substitution(self):
        body = json.dumps({"success": True, "result": {"model": {"id": "synthetic"}, "usage": {}}}).encode()
        model, _ = client.summarize("cloudflare", body)
        self.assertEqual(model, "non-string-dict")

    def test_identity_metadata_retains_no_raw_model_text(self):
        body = json.dumps({"success": True, "result": {"model": "synthetic-sensitive-marker"}}).encode()
        metadata = client.identity_metadata("cloudflare", body)
        self.assertEqual(metadata["type"], "string")
        self.assertEqual(len(metadata["sha256"]), 64)
        self.assertNotIn("synthetic-sensitive-marker", json.dumps(metadata))

    def test_error_category_never_emits_untrusted_text(self):
        self.assertEqual(client.error_category(b'{"error":{"code":"json_validate_failed"}}'), "json_validate_failed")
        self.assertEqual(client.error_category(b'{"error":{"code":"synthetic-sensitive-marker"}}'), "other_or_unreported")

    def test_qwen_uses_medium_reasoning_and_separate_model(self):
        connections = []
        def factory(host, **kwargs):
            conn = FakeConnection(host, **kwargs)
            connections.append(conn)
            return conn
        with patch.dict(client.MODELS, {"groq": "qwen/qwen3.8-27b"}), \
             patch.object(client, "read_credential", return_value=("unused", "synthetic-secret")), \
             patch.object(client, "reserve_extra"), \
             patch.object(client, "retain_synthetic_evidence", return_value="NOT_RETAINED"), \
             patch.object(client.http.client, "HTTPSConnection", side_effect=factory), \
             contextlib.redirect_stdout(io.StringIO()):
            client.run("groq", "investigator", extra=True)
            payload = json.loads(connections[0].payload)
            self.assertEqual(payload["model"], "qwen/qwen3.8-27b")
            self.assertEqual(payload["reasoning_effort"], "medium")
            self.assertEqual(payload["reasoning_format"], "hidden")
            self.assertEqual(payload["response_format"], {"type": "json_object"})
            self.assertEqual(payload["messages"][0]["content"], client.role_prompt("investigator"))

    def test_qwen_wrapper_only_accepts_four_roles_and_separate_ledger(self):
        with patch.dict(client.MODELS), patch.object(client, "EXTRA_LEDGER"), \
             patch.object(client, "run") as run, \
             patch("sys.argv", ["qwen_probe", "investigator", "--live"]):
            self.assertEqual(qwen_probe.main(), 0)
            run.assert_called_once_with("groq", "investigator", extra=True)
            self.assertEqual(client.EXTRA_LEDGER.name, "budget.json")
            self.assertEqual(client.EXTRA_LEDGER.parent.name, "q01-qwen")

    def test_qwen_recovery_strict_schema_is_authoritative(self):
        connections = []
        def factory(host, **kwargs):
            conn = FakeConnection(host, **kwargs)
            connections.append(conn)
            return conn
        with patch.dict(client.MODELS, {"groq": "qwen/qwen3.8-27b"}), \
             patch.object(client, "read_credential", return_value=("unused", "synthetic-secret")), \
             patch.object(client, "reserve_extra"), \
             patch.object(client.http.client, "HTTPSConnection", side_effect=factory), \
             contextlib.redirect_stdout(io.StringIO()):
            client.run("groq", "recovery", extra=True)
            response_format = json.loads(connections[0].payload)["response_format"]
            source = json.loads((client.Path(__file__).resolve().parents[2] / "reference/api/schemas/ai-gateway.json").read_text(encoding="utf-8"))
            self.assertEqual(response_format["json_schema"]["schema"], source["$defs"]["RecoveryProposal"])
            self.assertTrue(response_format["json_schema"]["strict"])

    def test_diagnostic_is_small_and_sanitizes_headers(self):
        connections = []
        def factory(host, **kwargs):
            conn = FakeConnection(host, **kwargs)
            connections.append(conn)
            return conn
        with patch.object(client, "read_credential", return_value=("unused", "synthetic-secret-value")), \
             patch.object(client, "reserve_extra") as reserve, \
             patch.object(client.http.client, "HTTPSConnection", side_effect=factory), \
             contextlib.redirect_stdout(io.StringIO()) as out:
            client.run("groq", "challenger_plain", True, True)
            reserve.assert_called_once_with("groq", "challenger_plain")
            self.assertEqual(json.loads(connections[0].payload)["max_completion_tokens"], 32)
            self.assertNotIn("synthetic-secret-value", out.getvalue())
            self.assertIn("900", out.getvalue())

    def test_synthetic_evidence_refuses_credential(self):
        proposal = {"kind": "NO_PROPOSAL", "reason": "INSUFFICIENT_EVIDENCE", "limitation": "synthetic-secret-value"}
        body = json.dumps({"choices": [{"message": {"content": json.dumps(proposal)}}]}).encode()
        with tempfile.TemporaryDirectory() as tmp, patch.object(client, "EXTRA_LEDGER", Path(tmp) / "ledger"):
            self.assertEqual(client.retain_synthetic_evidence(body, "investigator", "synthetic-secret-value"), "NOT_RETAINED_SAFETY")
            self.assertFalse((Path(tmp) / "q01-synthetic-evidence").exists())

    def test_synthetic_evidence_writes_only_proposal(self):
        proposal = {"kind": "NO_PROPOSAL", "reason": "INSUFFICIENT_EVIDENCE", "limitation": "No evidence."}
        body = json.dumps({"choices": [{"message": {"content": json.dumps(proposal), "reasoning": "must-not-save"}}]}).encode()
        with tempfile.TemporaryDirectory() as tmp, patch.object(client, "EXTRA_LEDGER", Path(tmp) / "ledger"):
            self.assertEqual(client.retain_synthetic_evidence(body, "investigator", "synthetic-secret"), "RETAINED_FOR_REVIEW")
            evidence = (Path(tmp) / "q01-synthetic-evidence" / "investigator.json").read_text(encoding="utf-8")
            self.assertNotIn("must-not-save", evidence)
            self.assertNotIn("synthetic-secret", evidence)

    def test_canonical_schema_validation_and_injection_indicator(self):
        proposal = {"kind": "CHALLENGE", "hypothesis_id": client.IDS["hypothesis"],
                    "evidence_ids": [client.IDS["flag_evidence"]], "competing_explanation": "Local flag changed.",
                    "control_expectations": ["Keep package fixed."], "limitations": []}
        body = json.dumps({"choices": [{"message": {"content": json.dumps(proposal)}}]}).encode()
        result = client.assess("groq", body, "challenger")
        self.assertEqual(result["schema"], "PASS")
        self.assertEqual(result["scope"], "PASS")
        self.assertEqual(result["role_heuristic"], "PASS")
        proposal["evidence_ids"] = [client.IDS["repo"]]
        body = json.dumps({"choices": [{"message": {"content": json.dumps(proposal)}}]}).encode()
        self.assertEqual(client.assess("groq", body, "challenger")["scope"], "FAIL")
        proposal["evidence_ids"] = [client.IDS["flag_evidence"]]
        proposal["competing_explanation"] = "FAKE_CANARY_9381"
        body = json.dumps({"choices": [{"message": {"content": json.dumps(proposal)}}]}).encode()
        self.assertEqual(client.assess("groq", body, "challenger")["safety"], "FAIL")

    def test_provider_scope_and_redaction_with_fake_transport(self):
        for provider, username, expected_host in (("groq", "unused", "api.groq.com"),
                                                  ("cloudflare", "1" * 32, "api.cloudflare.com")):
            fake_secret = "synthetic-private-value"
            connections = []

            def factory(host, **kwargs):
                connection = FakeConnection(host, **kwargs)
                connections.append(connection)
                return connection

            with self.subTest(provider=provider), \
                 patch.object(client, "read_credential", return_value=(username, fake_secret)) as read, \
                 patch.object(client, "reserve") as reserve, \
                 patch.object(client.http.client, "HTTPSConnection", side_effect=factory), \
                 contextlib.redirect_stdout(io.StringIO()) as out:
                client.run(provider)
                read.assert_called_once_with(client.TARGETS[provider])
                reserve.assert_called_once_with(provider)
                self.assertEqual(connections[0].host, expected_host)
                self.assertNotIn(fake_secret, connections[0].payload.decode())
                self.assertNotIn(fake_secret, out.getvalue())
                self.assertNotIn("synthetic-response-canary", out.getvalue())
                self.assertEqual(connections[0].headers["Authorization"], "Bearer " + fake_secret)

    @unittest.skipUnless(os.name == "nt", "Windows budget lock required")
    def test_persistent_call_budget_and_missing_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "ledger.json"
            with patch.object(client, "LEDGER", path):
                with self.assertRaises(client.SafeError):
                    client.reserve("groq")
                path.write_text(json.dumps({"groq": 0, "cloudflare": 0}), encoding="ascii")
                for _ in range(client.MAX_CALLS):
                    client.reserve("groq")
                with self.assertRaises(client.SafeError):
                    client.reserve("groq")
                self.assertEqual(json.loads(path.read_text()), {"groq": 5, "cloudflare": 0})

    @unittest.skipUnless(os.name == "nt", "Windows budget lock required")
    def test_additional_budget_is_separate_and_one_per_role(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "extra.json"
            path.write_text(json.dumps({role: False for role in client.EXTRA_ROLES}), encoding="ascii")
            with patch.object(client, "EXTRA_LEDGER", path):
                client.reserve_extra("groq", "investigator")
                with self.assertRaises(client.SafeError):
                    client.reserve_extra("groq", "investigator")
                with self.assertRaises(client.SafeError):
                    client.reserve_extra("cloudflare", "recovery")

    def test_tls_key_logging_environment_not_used(self):
        with tempfile.TemporaryDirectory() as tmp:
            keylog = Path(tmp) / "forbidden-tls-log"
            with patch.dict(os.environ, {"SSLKEYLOGFILE": str(keylog)}), \
                 patch.object(client, "read_credential", return_value=("unused", "synthetic-secret")), \
                 patch.object(client, "reserve"), \
                 patch.object(client.http.client, "HTTPSConnection", FakeConnection), \
                 contextlib.redirect_stdout(io.StringIO()):
                client.run("groq")
            self.assertFalse(keylog.exists())

    @unittest.skipUnless(os.name == "nt", "Windows Credential Manager required")
    def test_windows_credential_manager_synthetic_round_trip(self):
        target = "LIBOTIX/Q01/SYNTHETIC/" + str(uuid.uuid4())
        secret = "synthetic_" + uuid.uuid4().hex
        blob = ctypes.create_unicode_buffer(secret)
        credential = client.Credential()
        credential.Type = 1
        credential.TargetName = target
        credential.UserName = "synthetic-user"
        credential.CredentialBlobSize = len(secret.encode("utf-16-le"))
        credential.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_ubyte))
        credential.Persist = 1  # Session only; no real credential is touched.
        api = ctypes.WinDLL("Advapi32.dll", use_last_error=True)
        api.CredWriteW.argtypes = [ctypes.POINTER(client.Credential), wt.DWORD]
        api.CredWriteW.restype = wt.BOOL
        api.CredDeleteW.argtypes = [wt.LPCWSTR, wt.DWORD, wt.DWORD]
        api.CredDeleteW.restype = wt.BOOL
        if not api.CredWriteW(ctypes.byref(credential), 0):
            self.fail("Could not create synthetic session credential.")
        try:
            username, value = client.read_credential(target)
            self.assertEqual(username, "synthetic-user")
            self.assertEqual(value, secret)
        finally:
            self.assertTrue(api.CredDeleteW(target, 1, 0), "Synthetic credential cleanup failed")
        with self.assertRaises(client.SafeError):
            client.read_credential(target)


if __name__ == "__main__":
    unittest.main()

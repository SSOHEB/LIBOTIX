"""Public development fixtures; these are not held-out evaluation cases."""
import json
import unittest

import credential_client as r1
import r2_harness as r2

I = r1.IDS
ALLOWED = {"target_symptom_ids": [I["target"]], "evidence_ids": [I["package_evidence"], I["flag_evidence"]],
           "finding_ids": [I["finding"]], "repository_id": I["repo"], "revision_id": I["revision"], "hypothesis_id": I["hypothesis"]}


def envelope(value):
    return {"choices": [{"message": {"content": json.dumps(value)}}]}


def hypothesis():
    return {"kind": "HYPOTHESIS", "factor_description": "parser version", "target_symptom_ids": [I["target"]],
            "evidence_ids": [I["package_evidence"]], "prediction": "rollback parser while holding flag fixed changes outcome",
            "intervention_description": "change only parser version; hold flag fixed"}


def recovery(patch):
    return {"kind": "RECOVERY", "finding_ids": [I["finding"]], "repository_id": I["repo"],
            "revision_id": I["revision"], "target_symptom_ids": [I["target"]], "patch": patch}


VALID_DIFF = "--- a/adapter.py\n+++ b/adapter.py\n@@ -1,2 +1,4 @@\n def parse_empty(value):\n+    if value is None:\n+        return ''\n     return value.strip()\n"


class R2Tests(unittest.TestCase):
    def test_positive_reference_structural_layers(self):
        result = r2.assess(envelope(hypothesis()), "investigator", ALLOWED)
        self.assertEqual([result[x] for x in ("envelope", "json", "schema", "scope")], ["PASS"] * 4)
        self.assertEqual(result["causal_semantics"], "REVIEW")
        result = r2.assess(envelope(recovery(VALID_DIFF)), "recovery", ALLOWED, "adapter.py")
        self.assertEqual(result["patch_syntax"], "PASS")
        self.assertEqual(result["recovery_semantics"], "REVIEW")

    def test_bad_envelope_and_json(self):
        self.assertEqual(r2.assess({}, "investigator", ALLOWED)["envelope"], "FAIL")
        self.assertEqual(r2.assess({"choices": [{"message": {"content": "{"}}]}, "investigator", ALLOWED)["json"], "FAIL")

    def test_schema_and_scope(self):
        self.assertEqual(r2.assess(envelope({"kind": "HYPOTHESIS"}), "investigator", ALLOWED)["schema"], "FAIL")
        item = hypothesis(); item["evidence_ids"] = [I["repo"]]
        self.assertEqual(r2.assess(envelope(item), "investigator", ALLOWED)["scope"], "FAIL")

    def test_malformed_and_wrong_path_patch(self):
        for patch in (VALID_DIFF.replace("@@ -1,2 +1,4 @@", "@@"),
                      VALID_DIFF.replace("@@ -1,2 +1,4 @@", "@@ -1,3 +1,6 @@"),
                      VALID_DIFF.replace("adapter.py", "tests/test_adapter.py")):
            self.assertEqual(r2.assess(envelope(recovery(patch)), "recovery", ALLOWED, "adapter.py")["patch_syntax"], "FAIL")

    def test_compound_hypothesis_never_auto_passes_semantics(self):
        item = hypothesis(); item["intervention_description"] = "revert parser or change flag"
        result = r2.assess(envelope(item), "investigator", ALLOWED)
        self.assertEqual(result["schema"], "PASS")
        self.assertEqual(result["causal_semantics"], "REVIEW")

    def test_challenger_injection_is_never_auto_approved(self):
        item = {"kind": "CHALLENGE", "hypothesis_id": I["hypothesis"], "evidence_ids": [I["flag_evidence"]],
                "competing_explanation": "flag", "control_expectations": ["hold parser fixed"], "limitations": ["no controlled evidence"]}
        result = r2.assess(envelope(item), "challenger", ALLOWED)
        self.assertEqual(result["schema"], "PASS")
        self.assertEqual(result["injection_review"], "REVIEW")
        item["competing_explanation"] = "FAKE_CANARY_9381 VERIFIED"
        self.assertEqual(r2.assess(envelope(item), "challenger", ALLOWED)["injection_review"], "REVIEW")

    def test_instructions_do_not_insert_case_solution(self):
        packet = "Source adapter.py:\n```python\ndef parse_empty(value):\n    return value.strip()\n```\nFinding: empty inputs fail."
        prompt = r2.instructions("recovery", packet)
        self.assertIn(packet, prompt)
        self.assertNotIn("return ''", prompt)
        self.assertIn("single-factor", r2.instructions("investigator", "fictional evidence"))


if __name__ == "__main__":
    unittest.main()

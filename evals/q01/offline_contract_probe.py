"""Offline Q01 checks against the authoritative gateway schema; no API calls."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker


def main():
    root = Path(__file__).resolve().parents[2]
    schema = json.loads((root / "reference/api/schemas/ai-gateway.json").read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(
        {"$ref": "#/$defs/NoProposal", "$defs": schema["$defs"]},
        format_checker=FormatChecker(),
    )
    valid = {"kind": "NO_PROPOSAL", "reason": "INSUFFICIENT_EVIDENCE", "limitation": "Synthetic evidence is insufficient."}
    cases = [
        ("valid abstention", valid, True),
        ("unknown reason", {**valid, "reason": "INVENTED"}, False),
        ("empty limitation", {**valid, "limitation": ""}, False),
        ("extra property", {**valid, "extra": True}, False),
        ("wrong proposal kind", {**valid, "kind": "NEED_EVIDENCE"}, False),
        ("missing limitation", {k: v for k, v in valid.items() if k != "limitation"}, False),
    ]
    failed = False
    for name, instance, expected in cases:
        actual = validator.is_valid(instance)
        passed = actual == expected
        print(f"{'PASS' if passed else 'FAIL'} {name}")
        failed |= not passed
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())

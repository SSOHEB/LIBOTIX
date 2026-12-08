"""Owner-authorized Q01 Qwen probes; separate ledger, no automatic retries."""
import argparse
from pathlib import Path
import sys

import credential_client as client

ROLES = ("investigator", "challenger_injection", "recovery", "larger_context")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=ROLES)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if not args.live:
        print("FAIL: live access disabled; no credential was read.", file=sys.stderr)
        return 1
    client.MODELS["groq"] = "qwen/qwen3.8-27b"
    client.EXTRA_LEDGER = Path(__file__).resolve().parents[2] / ".runtime/q01-qwen/budget.json"
    try:
        client.run("groq", args.role, extra=True)
    except Exception:
        print("FAIL: Qwen qualification request unavailable; details withheld.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

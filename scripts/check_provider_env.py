"""Report required names only; never print or persist credential values."""
import argparse
import os
import sys

REQUIRED = {
    "cloudflare": ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN"),
    "groq": ("GROQ_API_KEY",),
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=REQUIRED)
    args = parser.parse_args()
    missing = [name for name in REQUIRED[args.provider] if not os.environ.get(name, "").strip()]
    if missing:
        print("FAIL: missing required names: " + ", ".join(missing), file=sys.stderr)
        return 1
    print("PASS: required names are present; validity and billing are unverified.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

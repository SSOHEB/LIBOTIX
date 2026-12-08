"""Limited redacted Git scan; not a replacement for a maintained secret scanner."""
import argparse
import re
import subprocess
import sys
from pathlib import Path

from readiness_guard import SECRET

ROOT = Path(__file__).resolve().parents[1]
GROQ = re.compile(rb"gsk_[A-Za-z0-9]{40,}")


def has_indicator(data):
    return bool(SECRET.search(data) or GROQ.search(data))


def git(*args):
    return subprocess.run(["git", *args], cwd=ROOT, check=True, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, timeout=120).stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=("staged", "tracked", "history"))
    args = parser.parse_args()
    try:
        if args.scope == "staged":
            data = git("diff", "--cached", "--no-ext-diff", "--no-textconv", "--no-color")
            matched = has_indicator(data)
        elif args.scope == "history":
            data = git("log", "--all", "-p", "--no-ext-diff", "--no-textconv", "--no-color", "--format=")
            matched = has_indicator(data)
        else:
            matched = False
            paths = git("ls-files", "-z").split(b"\0")
            for raw in paths:
                if not raw:
                    continue
                path = ROOT / raw.decode("utf-8", "surrogateescape")
                if path.is_symlink() or not path.is_file() or path.stat().st_size > 5 * 1024 * 1024:
                    raise ValueError("tracked file requires manual review")
                matched |= has_indicator(path.read_bytes())
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"FAIL: scan unavailable ({type(exc).__name__}); manual review required.", file=sys.stderr)
        return 2
    if matched:
        print("FAIL: possible secret indicator; review privately without printing values.", file=sys.stderr)
        return 1
    print(f"PASS: no configured indicators in {args.scope}; binary/archives, other patterns and ignored files require separate review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

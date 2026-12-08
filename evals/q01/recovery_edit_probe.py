"""Offline synthetic feasibility probe; not a runtime Recovery implementation."""
import difflib
import hashlib
import re


def build_patch(path, source, expected_sha256, edits):
    """Build a diff in memory for exactly bound UTF-8 synthetic source text."""
    if (not isinstance(path, str) or not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_./-]{0,199}", path)
            or any(part.casefold() in ("", ".", "..", ".git") for part in path.split("/"))):
        raise ValueError("invalid path")
    if not isinstance(source, str) or len(source.encode('utf-8')) > 65536 or '\r' in source or not source.endswith('\n'):
        raise ValueError("unsupported source")
    if hashlib.sha256(source.encode('utf-8')).hexdigest() != expected_sha256:
        raise ValueError("stale source")
    if not isinstance(edits, list) or not 1 <= len(edits) <= 8:
        raise ValueError("invalid edit count")
    spans = []
    for edit in edits:
        if not isinstance(edit, dict) or set(edit) != {'old', 'new'}:
            raise ValueError("invalid edit")
        old, new = edit['old'], edit['new']
        if not isinstance(old, str) or not isinstance(new, str) or not old or len(old) > 8192 or len(new) > 8192 or '\r' in old + new:
            raise ValueError("invalid edit")
        start = source.find(old)
        if start < 0 or source.find(old, start + 1) >= 0:
            raise ValueError("missing or ambiguous match")
        spans.append((start, start + len(old), new))
    spans.sort()
    if any(spans[i][1] > spans[i+1][0] for i in range(len(spans)-1)):
        raise ValueError("conflicting edits")
    result = source
    for start, end, new in reversed(spans):
        result = result[:start] + new + result[end:]
    if result == source or not result.endswith('\n') or len(result.encode('utf-8')) > 65536:
        raise ValueError("invalid result")
    patch = ''.join(difflib.unified_diff(source.splitlines(keepends=True), result.splitlines(keepends=True),
                                          fromfile='a/' + path, tofile='b/' + path))
    if not patch or len(patch) > 65536:
        raise ValueError("invalid patch")
    return patch

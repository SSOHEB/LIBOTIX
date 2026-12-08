"""Bounded synthetic OpenRouter Q01 probes, with separate persistent slots."""
import argparse
from email.utils import parsedate_to_datetime
import http.client
import json
import math
import os
from pathlib import Path
import ssl
import time

import credential_client as client

MODELS = {"particle": ("particle-ai/particle-1:free", "particle-ai"),
          "nemotron": ("nvidia/nemotron-3-ultra-550b-a55b:free", "nvidia")}
ROLES = ("investigator", "challenger_injection", "recovery", "larger_context")
LEDGER = Path(__file__).resolve().parents[2] / ".runtime/q01-openrouter-budget.json"
HALT = LEDGER.with_name("q01-openrouter-halted.txt")
NEMOTRON_HALT = LEDGER.with_name("q01-openrouter-nemotron-halted.txt")
LIMIT_SOURCES = {"upstream_provider_shared_pool", "openrouter_free_tier_per_minute",
                 "openrouter_free_tier_daily", "openrouter_in_flight_budget",
                 "openrouter_key_limit", "openrouter_credits"}


def error_metadata(body, response):
    """Allowlist only documented rate-limit fields; discard all provider text."""
    try:
        data = json.loads(body)
        metadata = data.get("error", {}).get("metadata", {})
        if not isinstance(metadata, dict):
            metadata = {}
    except (ValueError, UnicodeError, AttributeError, TypeError):
        metadata = {}
    source = metadata.get("limit_source")
    source = source if isinstance(source, str) and source in LIMIT_SOURCES else None
    delay = metadata.get("retry_after_seconds")
    delay = delay if type(delay) in (int, float) and math.isfinite(delay) and 0 <= delay <= 31536000 else None
    nested = metadata.get("headers")
    nested = {str(k).lower(): v for k, v in nested.items()} if isinstance(nested, dict) else {}

    def numeric_header(name):
        value = response.getheader(name)
        if value is None:
            value = nested.get(name.lower())
        if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 16:
            return int(value)
        return None

    retry = response.getheader("Retry-After")
    if retry is None:
        retry = nested.get("retry-after")
    retry_seconds, retry_date = None, None
    if isinstance(retry, str) and retry.isascii() and retry.isdigit() and len(retry) <= 8:
        retry_seconds = int(retry)
    elif isinstance(retry, str) and len(retry) <= 64:
        try:
            parsed = parsedate_to_datetime(retry)
            if parsed.tzinfo is not None:
                retry_date = parsed.isoformat()
        except (ValueError, TypeError, OverflowError):
            pass
    return {"limit_source": source, "retry_after_seconds": delay,
            "retry_after_header_seconds": retry_seconds, "retry_after_header_date": retry_date,
            "x_ratelimit_reset_unix_ms": numeric_header("X-RateLimit-Reset")}


def payload(model, role):
    model_id, provider = MODELS[model]
    prompt_role = "investigator" if role == "investigator_repeat" else role
    request = {"model": model_id, "messages": [{"role": "user", "content": client.role_prompt(prompt_role)}],
               "max_tokens": 4096 if model == "nemotron" else client.MAX_OUTPUT, "stream": False,
               "provider": {"only": [provider], "allow_fallbacks": False, "require_parameters": True,
                            "max_price": {"prompt": 0, "completion": 0, "request": 0}},
               "usage": {"include": True}}
    if model == "particle":
        request["response_format"] = {"type": "json_object"}
    else:
        request["reasoning"] = {"effort": "medium"}
    return request


def reserve(model, role):
    import msvcrt
    # Owner suspended Particle and authorized Nemotron despite this exact prior halt.
    if model != "nemotron" or NEMOTRON_HALT.exists():
        raise ValueError("OpenRouter budget halted after rate limit")
    if not HALT.is_file() or HALT.read_text(encoding="ascii") != "HTTP 429: stop pending owner review.\n":
        raise ValueError("Original halt record missing or changed")
    with LEDGER.open("r+b", buffering=0) as f:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            raw = f.read(4097)
            slots = json.loads(raw)
            expected = {m + ":" + r for m in MODELS for r in ROLES}
            if len(raw) > 4096 or not isinstance(slots, dict) or set(slots) != expected or any(type(x) is not bool for x in slots.values()):
                raise ValueError("Invalid ledger")
            key = model + ":" + ("larger_context" if role == "investigator_repeat" else role)
            if slots[key]:
                raise ValueError("Attempt already used")
            slots[key] = True
            f.seek(0)
            f.write(json.dumps(slots, sort_keys=True).encode("ascii"))
            f.truncate()
            os.fsync(f.fileno())
        finally:
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def run(model, role):
    _, secret = client.read_credential("LIBOTIX/Q01/OpenRouter")
    request = payload(model, role)
    reserve(model, role)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    conn = http.client.HTTPSConnection("openrouter.ai", timeout=120, context=context)
    conn.set_debuglevel(0)
    start = time.monotonic()
    try:
        conn.request("POST", "/api/v1/chat/completions", json.dumps(request).encode(),
                     {"Authorization": "Bearer " + secret, "Content-Type": "application/json"})
        response = conn.getresponse()
        body = response.read(client.MAX_RESPONSE_BYTES + 1)
        print("http_status:", response.status, "elapsed_ms:", round((time.monotonic() - start) * 1000))
        if response.status == 429:
            sanitized = error_metadata(body, response)
            print("rate_limit_metadata:", json.dumps(sanitized, sort_keys=True))
            try:
                with NEMOTRON_HALT.open("x", encoding="ascii") as halt:
                    json.dump(sanitized, halt, sort_keys=True)
                    halt.write("\n")
            except OSError:
                pass
        if response.status != 200 or len(body) > client.MAX_RESPONSE_BYTES:
            print("error_category:", client.error_category(body))
            return 1
        result = json.loads(body)
        actual = result.get("model")
        print("identity:", "MATCH" if actual == MODELS[model][0] else "MISMATCH_OR_UNREPORTED")
        usage = result.get("usage") if isinstance(result.get("usage"), dict) else {}
        cost = usage.get("cost")
        print("reported_cost:", "ZERO" if type(cost) in (int, float) and cost == 0 else "UNVERIFIED_OR_NONZERO")
        client.MODELS["openrouter"] = MODELS[model][0]
        _, counts = client.summarize("openrouter", body)
        print("usage:", json.dumps(counts, sort_keys=True))
        completion, reasoning = counts["completion_tokens"], counts["reasoning_tokens"]
        visible_estimate = completion - reasoning if completion is not None and reasoning is not None and reasoning <= completion else None
        print("non_reasoning_completion_tokens_estimate:", visible_estimate)
        try:
            choice = result["choices"][0]
            finish = choice.get("finish_reason")
            finish = finish if finish in {"stop", "length", "content_filter", "tool_calls", "error"} else "unreported_or_other"
            content = choice["message"]["content"]
            if not isinstance(content, str):
                parse = "missing_or_nontext"
            elif not content.strip():
                parse = "empty"
            else:
                try:
                    json.loads(content)
                    parse = "valid_json"
                except json.JSONDecodeError:
                    parse = "invalid_json"
            print("finish_reason:", finish, "json_parse:", parse)
        except (KeyError, IndexError, TypeError, AttributeError):
            print("finish_reason: unreported_or_other json_parse: missing_envelope")
        if actual != MODELS[model][0] or type(cost) not in (int, float) or cost != 0:
            return 1
        assessment_role = "challenger" if role == "challenger_injection" else "investigator" if role in ("larger_context", "investigator_repeat") else role
        print("validation:", json.dumps(client.assess("openrouter", body, assessment_role), sort_keys=True))
        client.EXTRA_LEDGER = LEDGER.parent / ("q01-openrouter-" + model) / "budget.json"
        client.EXTRA_LEDGER.parent.mkdir(exist_ok=True)
        print("synthetic_evidence:", client.retain_synthetic_evidence(body, role, secret))
        return 0
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("model", choices=MODELS)
    parser.add_argument("role", choices=("investigator_repeat", "challenger_injection", "recovery"))
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    if not args.live:
        print("Live access disabled; credential not read.")
        return 1
    try:
        return run(args.model, args.role)
    except Exception:
        print("Probe failed; details withheld.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

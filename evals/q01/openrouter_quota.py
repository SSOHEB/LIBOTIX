"""One read-only OpenRouter quota inspection; never prints raw account metadata."""
import http.client
import json
import math
import ssl

from credential_client import MAX_RESPONSE_BYTES, TIMEOUT_SECONDS, read_credential


def sanitize(body):
    data = json.loads(body)["data"]
    daily = data.get("free_model_daily_requests")
    daily = daily if isinstance(daily, dict) else {}
    result = {"is_free_tier": data.get("is_free_tier") if type(data.get("is_free_tier")) is bool else None}
    for field in ("limit", "remaining", "used"):
        value = daily.get(field)
        result[field] = value if type(value) is int and 0 <= value <= 1000000 else None
    for field in ("usage", "usage_daily"):
        value = data.get(field)
        result[field] = value if type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 1000000 else None
    return result


def main():
    _, secret = read_credential("LIBOTIX/Q01/OpenRouter")
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.load_default_certs()
    conn = http.client.HTTPSConnection("openrouter.ai", timeout=TIMEOUT_SECONDS, context=context)
    conn.set_debuglevel(0)
    try:
        conn.request("GET", "/api/v1/key", headers={"Authorization": "Bearer " + secret})
        response = conn.getresponse()
        body = response.read(MAX_RESPONSE_BYTES + 1)
        if response.status != 200 or len(body) > MAX_RESPONSE_BYTES:
            print("Quota inspection failed; HTTP status:", response.status)
            return 1
        print(json.dumps(sanitize(body), sort_keys=True))
        return 0
    finally:
        conn.close()


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:
        print("Quota inspection failed; details withheld.")
        raise SystemExit(1)

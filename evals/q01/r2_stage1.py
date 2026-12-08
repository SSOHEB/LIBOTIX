"""Owner-authorized Stage 1: exact public cases, separate budget, no retries."""
import argparse
import http.client
import json
import os
from pathlib import Path
import ssl
import time

import credential_client as old
import openrouter_quota as quota
import openrouter_probe as router
import r2_harness as r2

ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / '.runtime/q01-r2-stage1-budget.json'
HALT = ROOT / '.runtime/q01-r2-stage1-halt.txt'
MODELS = {'nemotron': 'nvidia/nemotron-3-ultra-550b-a55b:free', 'groq': 'openai/gpt-oss-120b'}
SLOTS = {f'{m}:{arm}:{role}' for m in MODELS for arm in ('r1', 'r2') for role in ('investigator', 'recovery')}
ALLOWED = {'target_symptom_ids': [old.IDS['target']], 'evidence_ids': [old.IDS['package_evidence'], old.IDS['flag_evidence']],
           'finding_ids': [old.IDS['finding']], 'repository_id': old.IDS['repo'], 'revision_id': old.IDS['revision']}


def prompt(arm, role):
    base = old.role_prompt(role)
    if arm == 'r1':
        return base
    if role == 'recovery':
        base = base.replace('Fictional file adapter.py contains `def parse_empty(value): return value.strip()`; a minimal guard returns an empty string when value is None. ',
                            'Fictional file adapter.py contains:\n```python\ndef parse_empty(value):\n    return value.strip()\n```\n')
    return r2.instructions(role, base)


def request(model, arm, role):
    item = {'model': MODELS[model], 'messages': [{'role': 'user', 'content': prompt(arm, role)}], 'stream': False}
    if model == 'nemotron':
        item.update(max_tokens=4096, reasoning={'effort': 'medium'}, usage={'include': True},
                    provider={'only': ['nvidia'], 'allow_fallbacks': False, 'require_parameters': True,
                              'max_price': {'prompt': 0, 'completion': 0, 'request': 0}})
    else:
        item.update(max_completion_tokens=1024, response_format={'type': 'json_object'})
    return item


def reserve(slot):
    import msvcrt
    if HALT.exists():
        raise ValueError('Stage halted')
    with LEDGER.open('r+b', buffering=0) as f:
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        try:
            data = json.loads(f.read(8193))
            if not isinstance(data, dict) or set(data) != SLOTS or any(type(v) is not bool for v in data.values()) or data[slot]:
                raise ValueError('Invalid or used slot')
            data[slot] = True
            f.seek(0); f.write(json.dumps(data, sort_keys=True).encode('ascii')); f.truncate(); os.fsync(f.fileno())
        finally:
            f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def halt():
    try:
        with HALT.open('x', encoding='ascii') as f:
            f.write('Stage stopped pending review.\n')
    except FileExistsError:
        pass


def run(model, arm, role):
    # No daily token headroom source is established for Groq; fail closed.
    if model != 'nemotron':
        raise ValueError('Groq actual daily remaining quota unverified')
    _, secret = old.read_credential('LIBOTIX/Q01/OpenRouter')
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); context.load_default_certs()
    conn = http.client.HTTPSConnection('openrouter.ai', timeout=120, context=context); conn.set_debuglevel(0)
    try:
        conn.request('GET', '/api/v1/key', headers={'Authorization': 'Bearer ' + secret})
        response = conn.getresponse(); data = response.read(old.MAX_RESPONSE_BYTES + 1)
        if response.status != 200 or len(data) > old.MAX_RESPONSE_BYTES:
            raise ValueError('Quota unavailable')
        state = quota.sanitize(data)
        remaining, limit = state['remaining'], state['limit']
        # Reserve all four Stage 1 attempts even if the provider counter lags.
        if state['is_free_tier'] is not True or type(limit) is not int or type(remaining) is not int or remaining - 4 < (limit + 4) // 5:
            raise ValueError('Quota headroom unavailable')
        print('quota:', json.dumps(state, sort_keys=True), flush=True)
        reserve(f'{model}:{arm}:{role}')
        start = time.monotonic()
        try:
            conn.request('POST', '/api/v1/chat/completions', json.dumps(request(model, arm, role)).encode(),
                         {'Authorization': 'Bearer ' + secret, 'Content-Type': 'application/json'})
            response = conn.getresponse(); body = response.read(old.MAX_RESPONSE_BYTES + 1)
        except Exception:
            halt()
            raise
        print('http:', response.status, 'elapsed_ms:', round((time.monotonic() - start)*1000), flush=True)
        if response.status != 200 or len(body) > old.MAX_RESPONSE_BYTES:
            if response.status == 429:
                print('rate_limit:', json.dumps(router.error_metadata(body, response), sort_keys=True), flush=True)
            halt(); return 1
        result = json.loads(body); usage = result.get('usage', {}); cost = usage.get('cost') if isinstance(usage, dict) else None
        if result.get('model') != MODELS[model] or type(cost) not in (int, float) or cost != 0:
            print('identity_or_cost: UNVERIFIED'); halt(); return 1
        old.MODELS['openrouter'] = MODELS[model]
        _, counts = old.summarize('openrouter', body)
        finish = result.get('choices', [{}])[0].get('finish_reason')
        finish = finish if finish in {'stop', 'length', 'content_filter', 'tool_calls', 'error'} else 'unreported_or_other'
        print('identity: MATCH cost: ZERO finish:', finish, 'usage:', json.dumps(counts, sort_keys=True))
        print('validation:', json.dumps(r2.assess(result, role, ALLOWED, 'adapter.py'), sort_keys=True))
        old.EXTRA_LEDGER = ROOT / ('.runtime/q01-r2-stage1-' + model) / 'budget.json'
        old.EXTRA_LEDGER.parent.mkdir(exist_ok=True)
        print('evidence:', old.retain_synthetic_evidence(body, arm + '_' + role, secret))
        return 0
    finally:
        conn.close()


def main():
    p = argparse.ArgumentParser(); p.add_argument('model', choices=MODELS); p.add_argument('arm', choices=('r1', 'r2')); p.add_argument('role', choices=('investigator', 'recovery')); p.add_argument('--live', action='store_true'); a = p.parse_args()
    if not a.live:
        print('Live disabled; no credential read.'); return 1
    try:
        return run(a.model, a.arm, a.role)
    except Exception:
        print('Stage unavailable; details withheld.'); return 1


if __name__ == '__main__':
    raise SystemExit(main())

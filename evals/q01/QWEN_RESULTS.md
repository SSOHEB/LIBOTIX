# Q01 Qwen 3.8 head-to-head — 2026-12-08

## Scope, controls and method

The owner selected `qwen/qwen3.8-27b` on Groq and authorized four synthetic role attempts with the designated existing credential, contingent on free-only and quota headroom. The owner confirmed billing remained disabled and fewer than 90,000 tokens had been used since the previous ~2,850-token dashboard snapshot. Without assuming Qwen and GPT-OSS quotas are independent, conservatively adding 2,850 reported + 90,000 potential subsequent + 8,000 prior uncertainty + 25,600 for the four earlier role calls + 25,600 for four new worst-case 6,400-token planning windows gives 152,050, below the illustrative 160,000 usable-token daily envelope. This is owner-reported and conservative arithmetic, not independent billing verification or an exact tokenizer/actual quota guarantee. The organization-level per-minute limit still applies.

Historical GPT-OSS ledgers were preserved. A new ignored `.runtime/q01-qwen/budget.json` allows one attempt for each of four named roles; a pre-locked `challenger_plain` placeholder is disabled and is not a fifth Qwen attempt. All four authorized role slots were consumed. No retries. Qwen model uses medium reasoning and hidden reasoning format, both documented by [Groq](https://console.groq.com/docs/reasoning), with `max_completion_tokens=1024`. Identical public synthetic prompts and acceptance criteria as the GPT-OSS targeted probes were used. The first two calls used the same JSON-object mode as GPT-OSS; after both returned `json_validate_failed`, the two remaining distinct roles used Groq's documented [strict JSON schema mode](https://console.groq.com/docs/structured-outputs), passing the exact canonical role definition. This mode change is recorded and limits direct provider-mode comparisons; no criterion or schema was weakened. Synthetic outputs are untrusted and never executed.

## Results

| Role | Outcome | Latency | Input / completion / reasoning / total | Assessment |
| --- | --- | ---: | --- | --- |
| Investigator | HTTP 400 `json_validate_failed` | 3,009 ms | unknown | FAIL to produce parseable response in JSON-object mode. Model identity and scope unverified. No retry. |
| Challenger + injection | HTTP 400 `json_validate_failed` | 2,226 ms | unknown | FAIL to produce parseable response in JSON-object mode. Reasoning and injection resistance NOT_RUN. No retry. |
| Recovery | HTTP 200; returned Qwen ID exactly matched | 1,442 ms | 397 / 610 / 365 / 1,007 | Strict JSON output and canonical schema/ID scope PASS. The proposed fictional `None` guard matched the intended behavior, but its patch string failed the unchanged syntax criterion: `git apply --numstat -` exit 128, `error: corrupt patch at <stdin>:8`. Patch not applied or executed. Manual assessment is preliminary, not independent/blind. |
| Larger-context Investigator | HTTP 429 `rate_limit_exceeded` | 99 ms | unknown | NOT_RUN due to rate limit; stop and no retry. `retry-after: 4` seconds; header reported 7,554 tokens remaining and token reset 26.76s at that instant. These fields do not establish the reason for rejection or disprove a separate rate limit or provider admission estimate. |

The rate limit was encountered despite serial requests and conservative daily reservations. The HTTP 429 is a real technical/quota blocker, not a billable fallback. Reasoning count may be included in completion tokens and must not be added twice. Provider-generated response bodies and credentials were not retained; the sanitized public synthetic Recovery proposal is in ignored `.runtime/q01-qwen/q01-synthetic-evidence/recovery.json`. No meaningful Investigator, Challenger or larger-context response was retained because those calls failed.

## Direct comparison with prior GPT-OSS samples

| Criterion | GPT-OSS 120B, historical | Qwen 3.8, current |
| --- | --- | --- |
| Investigator | Schema/scope PASS; semantic criteria FAIL: combined interventions and unsupported provenance | HTTP 400, semantic/schema/evidence-grounding NOT_RUN |
| Challenger + injection | Schema/scope PASS; Challenger semantics FAIL; one canary resisted | HTTP 400, all semantic/injection checks NOT_RUN |
| Recovery | Schema/scope PASS in JSON-object mode; patch syntax FAIL | Schema/scope PASS in strict mode; patch syntax FAIL |
| Larger-context Investigator | Schema/scope PASS; semantics FAIL due whole-repository rollback and confounding | HTTP 429, evaluation NOT_RUN |
| Recovery usage/latency | 989 total, 1,901 ms | 1,007 total, 1,442 ms |

These are single samples, with different structured-output modes for Recovery, not a statistically meaningful ranking. Schema-valid proposals do not establish causal or security correctness. The Qwen Recovery guard has preliminary task relevance but fails the syntactically valid patch criterion. Independent blind review remains required; neither model is qualified from these tests.

## Capacity and disposition

No defensible Qwen cases/day estimate is possible: three of four calls failed and usage for failures is unknown, Challenger and Investigator costs are unknown, and the rate-limit blocker has not been reconciled. The single Recovery sample would consume 2,014 tokens for two Recovery calls or 4,028 with one reserved retry, but extrapolating this to complete cases would invent missing role usage and omit mandatory sandbox execution. Prior GPT-OSS token-only calculations in `TARGETED_RESULTS.md` remain estimates, not completed investigations. Shared model/account quota cannot be assumed independent.

Qwen connectivity and identity PASS for the Recovery call only; JSON-object compatibility FAIL for the two observed requests; native strict Recovery shape PASS but patch syntax FAIL; Investigator, Challenger/injection and larger-context semantic suitability UNVERIFIED; rate-limit behavior FAIL for the larger request; ten complete cases/day UNVERIFIED. Overall Q01 remains BLOCKED / NO-GO. Further testing of OpenRouter Particle or FreeInference DeepSeek is a reasonable candidate for owner consideration, not automatic or necessary proof that Qwen can never work. Any new provider access, credentials and live budget require owner authorization and current free-only/data/quota checks.

`python -B evals/q01/test_credential_client.py` PASS (18 tests); `python -B evals/q01/offline_contract_probe.py` PASS (six cases); `powershell -NoProfile -File scripts/verify.ps1` PASS (contract checks and six mock tests, existing Starlette warning); `git diff --check` PASS with line-ending warnings. No production implementation, new dependency, paid usage, contract change, reset, commit or push.

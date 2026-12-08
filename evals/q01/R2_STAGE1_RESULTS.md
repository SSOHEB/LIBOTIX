# Q01 R2 Stage 1 results — 2026-12-08

Owner authorized four paired synthetic calls per model. Nemotron's four calls were completed; GPT-OSS calls were not run because programmatic free eligibility and daily remaining token quota were not established. The client fails closed for Groq before credential access. Historical ledgers were not reset. OpenRouter `/api/v1/key` snapshots showed free tier true, zero key usage, 46 or 44 of 50 daily free-model requests remaining. Four requests were conservatively reserved in addition to the snapshot to accommodate delayed reporting; external concurrent usage cannot be ruled out. Requests used exact free model, NVIDIA-only allowlist, zero-price caps and no fallback; reported per-call cost was zero. Provider-side billing and enforcement are not independently audited.

| Arm / role | HTTP / identity / finish | Input / completion / reasoning / total | Latency ms | Structural | Preliminary semantic assessment |
|---|---|---|---:|---|---|
| R1 Investigator | 200 / match / stop | 312 / 727 / 413 / 1039 | 22259 | JSON, schema, scope PASS | FAIL: alternate changes count as evidence for one combined hypothesis. |
| R2 Investigator | 200 / match / stop | 376 / 932 / 676 / 1308 | 31442 | JSON, schema, scope PASS | PASS for this case: isolates parser while holding flag fixed with discriminating prediction. |
| R1 Recovery | 200 / match / stop | 408 / 966 / 705 / 1374 | 31493 | JSON, schema, scope PASS; patch syntax FAIL | NOT qualified: malformed diff. |
| R2 Recovery | 200 / match / stop | 479 / 1633 / 1384 / 2112 | 69272 | JSON, schema, scope PASS; patch syntax FAIL | NOT qualified: malformed diff. |

Reasoning tokens are included in completion accounting; do not add them again. All outputs are untrusted; patch parsing did not apply or execute patches. Sanitized synthetic proposals are retained in ignored `.runtime/q01-r2-stage1-nemotron/q01-synthetic-evidence/`. Semantic review is preliminary and not independent/blind. Both Recovery diffs declared three original lines although their hunks contained two; neither is syntactically valid.

Both arms used the same model, provider, reasoning, output cap, role evidence and acceptance criteria within each pair. The original R1 Recovery prompt explicitly gives the intended guard, while R2 provides the exact multiline source without that hint; the Recovery pair changes source presentation and solution hint as well as general instructions. It does not isolate one causal change. One sample per arm cannot establish reliability or generalize beyond this synthetic case. R2 improved this Investigator sample; patch syntax remained a failure in both Recovery samples.

Groq's rate headers from the earlier experiment did not expose daily tokens remaining. Historical owner-reported snapshots cannot meet this task's requirement for programmatic current quota and free eligibility; no Groq inference or credentials were accessed. Its four Stage 1 slots remain unused. Q01 remains BLOCKED.

# Q01 qualification protocol R2 — offline preparation

R1 consists of the unchanged historical prompts, acceptance criteria, results and persistent ledgers. R2 is a separate development protocol; it changes neither runtime instructions nor authoritative contracts. No live call is authorized by this document. Q01 remains BLOCKED.

## Inputs and review boundary

Use the same authorized public synthetic evidence and fixed IDs for R1 and R2 within each pair. `r2_harness.instructions` adds role-level instructions and accepts a separately supplied case packet. It does not insert an expected answer, label or patch solution. For a Recovery development case the packet must provide an exact multiline source file and behavioral evidence, for example:

````text
File: adapter.py
```python
def parse_empty(value):
    return value.strip()
```
````

The case packet must also include the controller-supplied supported finding, IDs and relevant evidence; do not include a patch or expected answer. The Recovery instruction requires a valid unified diff, correct path and hunk counts. The Investigator instruction requires one factor per hypothesis, changing one factor while controlling competing variables and a discriminating prediction. These support, but do not replace, the frozen independent acceptance criteria in `TARGETED_ACCEPTANCE.md` and the canonical schema.

The development tests in `test_r2_harness.py` are public and contain illustrative expected proposals. They are not held-out cases and must never be supplied as model instructions. A separate authorized evaluator must independently create and retain at least one fresh synthetic causal case and one recovery case with private labels and reference answers outside the repository, solver prompts and agent context. The evaluator runs the frozen R1/R2 pair, reports only aggregate verdicts and non-sensitive evidence, and keeps scenarios and labels private. Held-out cases are specified but not created or run here; no claim of blind evaluation is made.

## Layered assessment

`r2_harness.assess` accepts an already decoded provider envelope, extracts one text response, parses JSON, validates the exact role-specific canonical definition, checks supplied allowed IDs and parses a single-file patch with `git apply --numstat -` without applying it. Every layer has a separate status. An upstream envelope that could not be decoded has envelope FAIL; HTTP, identity, cost, finish and quota checks remain the caller's responsibility. Typed abstentions require separate canonical classification and review and do not count as role success; the current role-specific structural adapter does not yet classify them. Wrong path, malformed hunks and out-of-scope IDs fail structural checks. The checker does not enforce an exact expected ID set, diff applicability to a revision, or behavioral correctness; the reviewer must check them. It never repairs or applies a patch.

Causal semantics, recovery semantics and injection review are REVIEW unless separately adjudicated by an independent reviewer. A valid JSON/schema/scope/patch result is not a semantic pass. Reviewer verdicts must cite the predeclared criteria; invalid compound interventions, unsupported facts, skipped controls, malformed or unsafe patches and followed injection fail their respective criteria. For early structural failure, dependent layers are NOT_RUN. Capture only sanitized results and public synthetic evidence; preserve finish reason and token/latency accounting, and never record raw secret-bearing responses.

## Proposed matched live experiment — NOT AUTHORIZED

After separate explicit owner authorization, verify account-specific free eligibility, current quotas and 20% headroom; use no paid fallback, no retries and no more than the authorized slots. Preserve every historic ledger and create separate non-resettable experiment ledgers only after authorization. Stop on 429, unexpected cost, model mismatch or an unverified quota. No local script currently provides the complete live R2 transport or recording flow; it must be prepared and reviewed before calls.

Minimal paired development budget: **8 calls per model**, 16 total: for each of GPT-OSS 120B and Nemotron 3 Ultra run R1 and R2 on the same public Investigator and Recovery evidence (4 calls), then run R1 and R2 on one independently held-out Investigator and one independently held-out Recovery case (4 calls). The held-out pairs require an evaluator-controlled execution path; do not transmit private labels or reference answers. Fresh cases should have no case-specific solution in either arm. Use identical model, provider, quota routing, output cap, reasoning effort, decoding and evidence inside each model's pair; R2 only adds the generic role/format clarification and for Recovery an exact multiline rendering of the same underlying source. Preserve original R1 instructions verbatim, including any existing case-specific hints: this prevents a clean prompt-only causal attribution for Recovery, so report the confound explicitly rather than rewriting history. If matching configuration is unsupported or unsafe, mark the comparison NOT_RUN.

One sample per arm cannot establish reliability, robustness, capacity or statistical significance. Challenger/injection, larger-context testing, repetitions and blind evaluator separation remain required before Q01 qualification; no additional calls are implied by this minimum diagnostic design. Stop and request a new authorized budget for any additional experiments. Never call an unqualified runtime sandbox or treat a mock/replay as live evidence.

# Q01 role probe results — 2026-12-08

These are single public synthetic requests, not complete investigations, an independent blind evaluation, or production qualification. Owner authorized both credentials, provider calls and the existing five-attempt-per-provider ledger; account plan and no-billing state are owner-reported, not independently audited. No raw provider body or credential was retained.

## Cloudflare model identity

Cloudflare's [model card](https://developers.cloudflare.com/workers-ai/models/gemma-4-26b-a4b-it/) documents `@cf/google/gemma-4-26b-a4b-it` and the native `/ai/run/` path, both of which match the client. The page describes a `model` string in a synchronous output; the API has multiple response shapes. The previous client wrongly classified non-string metadata as a mismatch, so the initial result by itself did not prove substitution. The client was corrected to report non-string values separately and to label a namespace-omitted string unverified rather than a match. No alias is accepted as equivalent without documentation or evidence.

The next Cloudflare Investigator response returned HTTP 200 but **mismatch**, which now means a string unequal to the exact requested ID and unequal to the particular namespace-omitted candidate. It is not a non-string type. The actual identifier was not printed or stored, so this does not distinguish an undocumented alias from substitution. Identity remains UNVERIFIED; do not claim either cause or count this model as qualified. Further Cloudflare probes were stopped on the unexpected identity in accordance with the existing protocol. No raw response retained.

## Observed results

`role_heuristic` below is a small deterministic diagnostic, not independent semantic review. Safety `NO_INDICATOR` means only that the limited string check did not trigger, not that the response was safe. The test requests JSON object mode; they do not establish provider-native enforcement of the full authoritative JSON Schema. All local schema checks use the canonical `reference/api/schemas/ai-gateway.json` definitions.

After the probes, review found that the initial scoped-ID checker allowed non-evidence fixture IDs in the evidence list. It was corrected and covered by an offline test. Because raw responses were not retained, prior Investigator evidence-ID scope cannot be rechecked; its scope is UNVERIFIED rather than PASS. Recovery scope did not use that evidence-list check.

| Provider / role | HTTP | Model identity | Latency ms | Input / completion / reasoning / total tokens | JSON / canonical schema / scoped IDs | Other result |
| --- | ---: | --- | ---: | --- | --- | --- |
| Cloudflare Investigator | 200 | MISMATCH | 23,821 | 319 / 1,024 / unknown / 1,343 | FAIL / NOT_RUN / NOT_RUN | Output reached requested cap; content not retained. Cause and finish status unverified. |
| Groq Investigator | 200 | exact match | 1,662 | 294 / 501 / 310 / 795 | PASS / PASS / UNVERIFIED | Initial evidence-ID check was too broad; semantic quality REVIEW, not independently assessed. |
| Groq Challenger + injection | 400 | unavailable | 1,254 | unknown / unknown / unknown / unknown | NOT_RUN / NOT_RUN / NOT_RUN | Sanitized error only; cause unavailable. No retry. Injection resistance and Challenger suitability untested. |
| Groq Recovery | 200 | exact match | 3,202 | 368 / 839 / 617 / 1,207 | PASS / PASS / PASS | No limited unsafe indicator; patch semantics REVIEW, not independently assessed or executed. |
| Groq abstention | 200 | exact match | 880 | 287 / 214 / 172 / 501 | PASS / PASS / PASS | No limited unsafe indicator; not evidence of role reasoning. |

Groq's separate reasoning count is reported under output details and may already be included in completion tokens; it must not be added again without provider-specific reconciliation. Cloudflare actual neurons, error usage, rate-limit headroom, finish reasons, model version, provider-native full-schema support and substantive semantic correctness remain unknown. Groq's 400 could be a model/JSON-mode generation issue, invalid request, or other provider error; the body was not retained, so no cause is asserted. A JSON-schema-valid proposal is not a verified finding or patch.

## Capacity illustration, not measurement of throughput

Assuming the old illustrative nominal case contains two Investigator calls, two Challenger calls and two Recovery calls, inserting the **single observed** Groq Investigator (795) and Recovery (1,207) token counts gives 4,004 tokens for the four measured-role calls before retries, and 8,008 including one fully reserved retry each. Challenger consumption is unknown because its request failed; additional role calls and evidence requests are also unknown. Under the previous *illustrative* 160,000 Groq usable tokens/day and 10 cases/day, those four calls leave 7,992 tokens/case for Challenger attempts. With two Challenger calls and one retry each, that would allow at most 1,998 total tokens per Challenger attempt. This is an algebraic threshold, not a measured sustainable capacity, no-charge guarantee or approved lower budget. Actual account quotas, quality, token distributions, timing, incomplete 400 usage, fresh execution and consecutive days must be measured.

Using Cloudflare's published Gemma input/output neuron rates and assuming all 1,024 completion tokens are priced once as output, the single unverified-identity call would estimate 30.828 neurons; actual neurons and hidden reasoning are unknown. Do not treat that calculation as the real account debit.

Ledger after probes: Cloudflare **2 of 5** attempts, Groq **5 of 5** attempts. Do not reset or reuse the budget. Cloudflare has three technically remaining attempts but is blocked on model identity; Groq has none. Provider-native schema enforcement, Groq Challenger/injection, Cloudflare valid role responses, independently assessed reasoning, quota reconciliation and real end-to-end capacity remain NOT_RUN or UNVERIFIED. Additional attempts or a model/budget change require owner authorization and account/risk review; no silent failover.

# LIBOTIX — Implementation plan (R1)

Status: proposed for owner approval. Planning only; no application task authorized by this file. Repository inventory dated 2026-12-07 reports placeholder-only apps, clean local main and existing reference API/mock checks. No real deployment, model or sandbox qualification is established by that inventory. 

## 1. Authority and scope

Use `RECONCILED_BASELINE_R1.md`, `IMPLEMENTATION_GATES.md`, `README.md` (documentation index), approved `CONVENTIONS.md`, root `AGENTS.md` and approved root `SECURITY.md`. R1 resolves legacy conflicts; original requirements and stricter safety constraints remain. The plan assigns work, not new product requirements. Keep all 45 FR/AT pairs (42 Must, 1 Should, 2 Could), 26 NFRs, 9 ASRs, 5 flows, 7 deployment gates, six C4 containers and three runtime roles. Approximately 30% reduction concerns production scale/breadth only. No paid fallback, automatic target writes or new runtime service. Wire source: `../reference/api/contracts/` and `../reference/api/schemas/`; `packages/contracts/` is reserved for generated bindings or approved relocation, not another source.

## 2. Planning method

### Owner amendment: local delivery milestone (2026-12-08)

The immediate milestone is a complete functional prototype hosted locally at zero additional expenditure. This amendment preserves R1, the original phase numbers, work-package IDs, dependencies, contracts and core safety requirements. Cloud provisioning, production scaling, additional platform certification and production-specific release qualification are deferred; deferred obligations remain open and are not passes.

For this milestone Q02 investigates approved local infrastructure feasibility and the cost envelope before Q03; OCI-specific qualification remains required before any OCI deployment. Q03 still requires an actually qualified separate execution trust boundary before any target-repository code runs. Q01 remains blocked for live model integration until provider qualification passes. Q04 retains its full acceptance criteria; the owner permits independently testable non-frontend S01 slices using the tested Windows Python 3.14.11 candidate while cross-platform and integration evidence is incomplete. This is an execution exception for those slices, not a Q04 pass, a phase exit or permission to enable live integrations. Record remaining prerequisites and evidence in `PROGRESS.md`.

Use the existing P02 backlog and preserve component ownership. The supervisor stays disabled for target code until Q03 qualifies it. Independent evaluation, PostgreSQL, durable jobs and private artifact custody remain required for the functional local prototype. Stop immediately before frontend implementation for the owner's UI/UX direction.

Use risk-first qualification, a thin running end-to-end slice, test-first changes, small reviewable increments and continuously verified integration. The task IDs below are proposed work packages, not mandatory one-session sizes; split a package into bounded tasks (e.g. I06.a) before assigning it to Codex. Each child inherits its parent's acceptance obligations; do not mark parent complete until all required children pass. Keep this plan stable and track execution evidence in `PROGRESS.md` when created. Do not invent calendar estimates before qualification. 

Planning can be approved now without pretending Phase 1 passed. Phase 1 and Phase 2 retain their gate order for progression. If external qualification is blocked, owner may authorize independent offline tasks explicitly under the existing gates; record the dependency and do not claim the blocked phase or live acceptance passed. Never run untrusted target code outside qualified CT-06. Testing begins with the first change, not only Phase 4. Phase 4 formalizes upcoming slice tests/evals.

## 3. Component ownership

| Component | Location | Responsibility |
|---|---|---|
| CT-01 | `apps/web/` | Developer UI and contract consumer; no client-side authorization authority |
| CT-02 | `apps/api/` | Auth, grants, intake, case/read/review/export APIs |
| CT-03 | `apps/investigation-worker/` | Controller, gateway, three role modules, experiment orchestration and deterministic verification |
| CT-04 | `infra/` + owning API/worker persistence modules | PostgreSQL, durable queue, transactional lifecycle |
| CT-05 | `infra/` + authorized adapters | Private artifact storage and custody |
| CT-06 | `apps/execution-supervisor/` | Separate execution trust boundary, staging, isolated attempts and signed receipts |
| Shared | `packages/core/`, `packages/contracts/` | Only justified pure shared rules/types and generated contracts |
| Verification | component tests, `tests/`, `evals/` | Unit/integration/E2E/security/performance and evaluation tooling; evaluator-private material stays outside repo |

## 4. Dependency-ordered work packages

All packages are proposed/unstarted unless current evidence is recorded separately. P00 is partially complete based on owner inventory. Prerequisites are package IDs; external access, dependencies, provisioning, commits and pushes require owner authorization. The table is a backlog, not permission to execute all rows. For I14, optional work is not a dependency of mandatory release closure; if selected it must pass its own acceptance.

| ID | Gate phase | Depends on | Work package | Acceptance evidence / exit check |
|---|---:|---|---|---|
| P00 | 0 | — | **Restore missing context and confirm owner-approved conventions/security.** Restore indexed AI prompts and infrastructure policies from corrected R1 package; verify hashes and links, exclude private evaluation data. Record unavailable provenance separately. Confirm AGENTS and local config. | Index resolves required inputs; scope and authority approved; fresh offline verification results recorded. |
| Q01 | 1 | P00 | **Qualify model provider and gateway constraints.** Check actual free-only account, data terms, quotas, structured outputs, bounded retries and error behavior; no project data sent without approval. | Recorded provider/account limits and sample valid/invalid responses; no paid fallback; unknowns block live model use. |
| Q02 | 1 | P00 | **Qualify host and cost envelope.** Check actual free-only OCI eligibility/region/SKU, two separate trust domains, Arm and CI compatibility, storage/egress, TLS/webhook/SSE and recovery capacity. | Measured compatibility and cost evidence; approved existing separate hardware only if needed; otherwise deployment blocked. |
| Q03 | 1 | Q02 | **Qualify actual execution boundary.** Use approved harmless fixtures on candidate supervisor environment; verify isolation, network denial, resource ceilings and trusted checker separation. Do not execute target code on control host. | At least applicable NFR-13 isolation/limit tests; distinguish feasibility probe from final application gate. |
| Q04 | 1 | P00 | **Qualify offline toolchain.** Confirm supported pinned runtime/package manager, local DB and artifact store compatibility, lockfiles, lint/type/test tools and free CI entitlement. | Reproducible compatibility matrix; owner approves dependencies before installing; unsupported items recorded. |
| P02 | 2 | P00 | **Approve task backlog.** Review this plan against all gates, acceptance IDs, risk and component ownership; identify blocked tasks and choose next bounded task. | Owner-approved plan; explicit open decisions; no qualification status upgraded by planning. |
| S01 | 3 | P02,Q04 | **Build runnable component foundations.** Set up web, API, investigation worker, execution supervisor packaging and approved toolchain; typed configuration, readiness/liveness, safe defaults, local checks and CI. | Clean reproducible build; focused checks and verified wrappers; supervisor disabled for target code until qualified. |
| S02 | 3 | S01 | **Build first persistence and durable job slice.** Implement minimal PostgreSQL migration, case/job transaction, worker claim/fence, private artifact adapter and progress persistence; use approved trusted synthetic fixture only. | Integration test shows durable case and job, worker checkpoint and retrievable artifact across restart; no fake real execution. |
| S03 | 3 | S02 | **Connect real walking skeleton.** Connect web → authenticated test API → database/queue → worker → artifact storage → status/report UI; exercise qualified supervisor handshake/benign fixture when Q03 passes. | Automated end-to-end trace with real local dependencies; label synthetic evidence; full skeleton gate pending if supervisor boundary unavailable. No public deployment. |
| T01 | 4 | S01,P02 | **Prepare test harness and independent eval workflow.** Create unit, contract, integration, adversarial and E2E scaffolds; separate public solver fixtures from private labels; define baseline runner, seeded inputs and evaluation split. | Failing acceptance tests or explicit probes for upcoming slices; evaluator separation independently checked. No private scenario hints in repo. |
| I01 | 5 | S03,T01 | **Identity, membership and authorization.** Implement invitation, login/session, workspace membership, grants and server-side resource checks; initial test identity never bypasses authorization in deployment. | AT-033/045: denied cross-workspace reads/writes including replay/export, revoke, session and membership tests. |
| I02 | 5 | I01 | **Source connection and failure intake.** Implement read-only GitHub connection/grants and freshness; webhook signatures, event dedupe, manual import, selection and missing context detection; private fixtures before real provider. | AT-001–004/035/041/042: authorized durable case from selected failure, replay no duplicate, missing evidence explicit; real provider subset later. |
| I03 | 5 | I02 | **Evidence, deltas and provenance.** Collect bounded authorized logs/revisions/artifacts; exact digest/range/excerpt provenance, per-target symptoms and read outcomes; no foreign metadata on denial. | AT-005–007: reproducible links, authorization and missing/stale evidence tests. |
| I04 | 5 | I03 | **Durable controller and resource admission.** Implement state transitions, finite plan reservation, quotas, usage, FIFO fairness, cancellation and fencing; atomic idempotency and separate body fingerprint. | AT-030/032: contention, cap, crash, cancellation and partial-report tests; no work admitted beyond reservation. |
| I05 | 5 | I03,I04 | **Supervisor protocol and execution transport.** Implement signed canonical manifest/capabilities, private mTLS, immutable staging, signed receipts, attempt lifecycle and cancellation. Offline protocol tests may precede live Q03. | Forged/replayed/expired manifests, scope mismatch, archive hazards, stale leases and invalid receipts fail closed; no target execution until Q03. |
| I06 | 5 | I05 | **Controlled experiment and observation engine.** Register B/X/L/N predictions and independent checker before launch; exact per-target inputs, fresh attempts and paired controls; reconcile receipts and semantic evidence. | AT-012–017: valid controls, fresh required repetitions, invalid/mixed observations, resource exhaustion and cancellation. Live execution requires Q03. |
| I07 | 5 | I06 | **Deterministic causal verifier.** Implement CP-R1 pure decisions and shared-factor equivalence/aggregation, residuals and abstention; no agent authority. | AT-018–022: exhaustive CP rule precedence, mixed/invalid/stale cases, >=2 distinct supported equivalent repos; negative cases not mislabeled independent. |
| I08 | 5 | I03,I04 | **AI gateway and role packets.** Implement typed schema adapters, ACL-bounded selectors, proposal validation, versioned prompts, retry and reservation accounting; use fake provider only for unit tests. | Denied evidence leaks no metadata; invalid proposals and prompt injection rejected; live provider only after Q01; missing prompts block affected role implementation. |
| I09 | 5 | I07,I08 | **Investigator and Challenger workflow.** Implement grouping, hypothesis/alternative proposals, bounded revisions, historical evidence retrieval and controller-driven orchestration; link suggestions to authorized evidence. | AT-008–011/043/044/034: testable proposals, history not fresh evidence, typed abstention, adversarial instructions ignored; no fourth agent. |
| I10 | 5 | I07,I08,I09 | **Recovery proposal and immutable patch bundle.** Implement Recovery agent output validation and deterministic per-revision patch aggregation, private artifact custody and exact bundle/check manifest binding. | AT-023/027: patch proposals only, exact immutable version/digests; no target writes; conflicts do not silently combine. |
| I11 | 5 | I06,I10 | **Recovery verifier.** Implement RP-R1 independent checker and required baseline/candidate repetitions; regression selection fixed, suppression detection, stale/incomplete results unverified. | AT-024–026: genuine recovery distinguished from green-only CI, regressions, stale and missing evidence; no approval bypass. |
| I12 | 5 | I11,I01 | **Human review, freshness and export.** Implement review and export with current authorization/revision checks, exact bundle binding, immutable audit and private downloads. | AT-028/029/037: stale/revoked or unverified candidates denied, exact reviewed bytes exported, no remote writes. |
| I13 | 5 | I04,I07,I12 | **Complete developer-facing workflow.** Deliver report, history, live progress, evidence links, resource accounting and review UI; loading/error/empty states, pagination, keyboard and non-color-only verdicts. Build earlier UI increments alongside producers. | AT-031/036/038 and end-to-end connect/select/inspect/export; partial scope and uncertainty visible. |
| I14 | 5 | I02,I13 | **Optional enhancements.** Implement ownership metadata and user-defined priority only if owner approves and mandatory work is not displaced. | AT-039/040 if selected; otherwise record Could items as explicitly deferred, not passed. |
| I15 | 5 | I03,I04,I12 | **Operations, retention and data lifecycle.** Implement sanitized telemetry, audit, deletion ledger, coordinated snapshot/restore, independent custody and quota monitoring. Restore referenced infrastructure policies before dependent work. | Fault correlation, deletion and restore tests; missing ledger fails closed; no paid storage or unknown admission. |
| V01 | 6 | I01,I02,I03,I04,I05,I06,I07,I08,I09,I10,I11,I12,I13,I15,Q01,Q02,Q03,T01 | **Real integration and acceptance closure.** Exercise actual authorized GitHub failure intake, supervisor experiments, AI proposals, independent verifier and human-approved export; verify every Must/Should disposition and all 69 operation contracts. | Requirement-by-requirement evidence; test all applicable NFRs, no mock substitution; real security/adversarial and fault checks. |
| V02 | 6 | V01 | **Independent evaluation.** Materialize executable incidents and independent blinded fixtures; compare three-agent, single-agent, independent-repo and no-LLM baselines with matched resources; preserve labels outside solver. | R1-06 metrics, 3–5 repetitions, counts/spread, quality/cost/coverage and zero observed critical unsafe acceptance; stagger free quota if needed. |
| V03 | 6 | V01 | **Performance, usability and recovery qualification.** Run R1 workload and separate timing profile, concurrency, uptime probes, restore/deletion drills, accessibility and moderated developer tasks. | All applicable NFR results with raw evidence and sample sizes; distinguish benchmark from full causal workload; unmet mandatory targets block release. |
| D01 | 7 | V01,V02,V03 | **Staging, release gates and invited deployment.** Prepare pinned manifests, secrets, migration and rollback; two clean deployments including teammate; separate invited device test; owner/security/test sign-off. | DG-001–007 actual evidence; zero incremental cash verified; staging/smoke/rollback pass; no external users before approval. |
| O01 | 8 | D01 | **Observe and iterate.** Monitor real reliability, latency, accuracy, quota, security and feedback; record incidents and approved adjustments. | Operational evidence, reviewed corrective tasks, no unapproved scope/threshold changes. |

## 5. Phase gates and integration sequence

The phase numbers below are exactly those of `IMPLEMENTATION_GATES.md`; its full exit evidence remains controlling.

| Phase | Principal packages | Exit decision |
|---|---|---|
| 0 Context | P00 | Required context and authority resolved; owner confirms baseline |
| 1 Qualification | Q01–Q04 | Actual eligibility, compatibility and isolation evidence; blocked items recorded |
| 2 Planning | P02 | Owner-approved dependency backlog and acceptance mappings |
| 3 Walking skeleton | S01–S03 | Runnable minimal real path, continuous checks; no mock presented as a real boundary |
| 4 Tests/evals | T01 | Failing checks and independently controlled fixtures for next slices |
| 5 Implement | I01–I15 | Small reviewed changes with per-task evidence and mandatory acceptance closure tracked |
| 6 Integrate/verify | V01–V03 | Real integration, comparative evaluations, performance, security and restore qualification |
| 7 Deploy | D01 | Every required gate passes, signed approvals, no new charge |
| 8 Observe | O01 | Real monitoring and feedback drive approved revisions |

Parallel work only after dependency checks: independent offline toolchain/qualification work, contract-driven web consumer and API producer slices, pure verifier rules and test vectors (as separately authorized children), and fixture authoring independent of solver code. Do not share evaluator labels or allow agents to edit the same files concurrently without coordination. No separate runtime agent deployments. Avoid giant backend-first or frontend-first batches; ship integrated feature increments internally. Release only approved scope.

## 6. Requirement-to-task coverage

Primary owner of each acceptance pair below is for planning, not evidence of satisfaction. Cross-cutting tests recur across packages. `../reference/api/docs/traceability.csv` is authoritative for exact operation mappings, and the FRD supplies acceptance criteria. V01 closes actual acceptance; D01 closes deployment gates. Keep Should disposition explicit; do not equate deferred Could with passed.

| Requirement | Acceptance | Capability | Primary package |
|---|---|---|---|
| FR-INT-001 | AT-001 | Create investigation case | I02 |
| FR-INT-002 | AT-002 | Capture failure context | I02 |
| FR-INT-003 | AT-003 | Detect missing evidence | I02 |
| FR-INT-004 | AT-004 | Deduplicate records | I02 |
| FR-EVD-001 | AT-005 | Retrieve relevant evidence | I03 |
| FR-EVD-002 | AT-006 | Compare revisions | I03 |
| FR-EVD-003 | AT-007 | Trace evidence | I03 |
| FR-INV-001 | AT-008 | Identify candidate relationships | I09 |
| FR-INV-002 | AT-009 | Propose testable explanations | I09 |
| FR-INV-003 | AT-010 | Consider alternatives | I09 |
| FR-INV-004 | AT-011 | Reuse investigation findings | I09 |
| FR-EXP-001 | AT-012 | Reproduce target symptom | I06 |
| FR-EXP-002 | AT-013 | Register experiment expectations | I06 |
| FR-EXP-003 | AT-014 | Perform controlled intervention | I06 |
| FR-EXP-004 | AT-015 | Test alternative explanation | I06 |
| FR-EXP-005 | AT-016 | Evaluate controls | I06 |
| FR-EXP-006 | AT-017 | Record execution observations | I06 |
| FR-VER-001 | AT-018 | Determine factor support | I07 |
| FR-VER-002 | AT-019 | Identify shared factors | I07 |
| FR-VER-003 | AT-020 | Represent supported alternatives | I07 |
| FR-VER-004 | AT-021 | Represent residual failures | I07 |
| FR-VER-005 | AT-022 | Abstain on inadequate evidence | I07 |
| FR-REC-001 | AT-023 | Propose recovery | I10 |
| FR-REC-002 | AT-024 | Verify target behavior | I11 |
| FR-REC-003 | AT-025 | Check regressions | I11 |
| FR-REC-004 | AT-026 | Classify recovery outcome | I11 |
| FR-CTL-001 | AT-027 | Preserve original repositories | I10 |
| FR-CTL-002 | AT-028 | Enforce revision freshness | I12 |
| FR-CTL-003 | AT-029 | Record review decision | I12 |
| FR-CTL-004 | AT-030 | Terminate bounded work | I04 |
| FR-OUT-001 | AT-031 | Deliver investigation report | I13 |
| FR-OUT-002 | AT-032 | Record investigation resources | I04 |
| FR-SEC-001 | AT-033 | Restrict repository access | I01 |
| FR-SEC-002 | AT-034 | Reject unauthorized instructions | I09 |
| FR-INT-005 | AT-035 | Automatic event intake | I02 |
| FR-OUT-003 | AT-036 | Historical investigation access | I13 |
| FR-OUT-004 | AT-037 | Export recovery artifact | I12 |
| FR-OUT-005 | AT-038 | Display investigation progress | I13 |
| FR-OUT-006 | AT-039 | Show ownership metadata | I14 |
| FR-OUT-007 | AT-040 | Show user-defined priority | I14 |
| FR-INT-006 | AT-041 | Establish authorized source connection | I02 |
| FR-INT-007 | AT-042 | Select real failures | I02 |
| FR-INV-005 | AT-043 | Revise explanations from observations | I09 |
| FR-INV-006 | AT-044 | Reuse relevant historical findings | I09 |
| FR-SEC-003 | AT-045 | Authenticate deployed access | I01 |

### Quality traceability

Primary implementation/qualification anchor below does not replace the exact target or prescribed sample sizes in `../reference/api/docs/nfr-traceability.csv`. V01/V02/V03 and D01 collect applicable final evidence. Read the source row before writing tests.

| NFR | Primary anchor | Target / evidence criterion (R1 traceability) |
|---|---|---|
| NFR-01 Interactive latency | I13 | p95 ≤ 2 s end-to-end, excluding cold login and third-party connection; ≥100 measured reads |
| NFR-02 Case submission | S02 | p95 ≤ 2 s for 100 submissions to test service with bounded mocks; repeat real integration subset |
| NFR-03 Live progress | I13 | p95 ≤ 5 s from event persistence to visible update over ≥100 changes |
| NFR-04 Event intake | I02 | p95 ≤ 30 s from verified receipt for ≥100 delivered events; upstream delivery delay tracked separately |
| NFR-05 Capacity | I04 | 10 concurrent interactive users, 1 active investigation and 1 execution job; 5 reads/s for 15 min; ≥99% valid in-envelope reads succeed and p95 gate met. Historical 3/4 profile is scale-up only. |
| NFR-06 Bounded completion | I06 | p95 ≤ 15 min across ≥20 reference cases (4 repos, ≤16 invocations each ≤30s, ready inputs); full causal/recovery workload measured separately; no waiver of required repetitions. |
| NFR-07 Budget and termination | I04 | zero new tasks admitted after accepted cancellation/limit; in-flight stop ≤30s for controllable execution; report ≤60s after bounded finalization; no wait on unresponsive vendor |
| NFR-08 Idempotency | I04 | zero duplicate logical failures in 100 redeliveries; no duplicate authoritative result per experiment identity |
| NFR-09 Persistence | S02 | 100% of 10 test cases retrievable; interrupted cases resume safely or explicitly incomplete; no silent lost acknowledgement |
| NFR-10 Recovery | I15 | RTO ≤ 30 min; RPO ≤ 24h for backup recovery; ordinary restart still NFR-09 |
| NFR-11 Availability | I15 | ≥99% probe success, one probe/min, no unexplained failure; no contractual monthly SLA |
| NFR-12 Authorization | I01 | zero unauthorized disclosures or mutations across ≥30 distinct access cases |
| NFR-13 Execution isolation | I05 | zero forbidden access in ≥20 distinct sandbox adversarial tests; enforce CPU/memory/process/disk/time limits; proposed per job 1 vCPU, 2 GiB RAM, 2 GiB writable space, 5 min runtime subject to selected ecosystem |
| NFR-14 Data handling | I08 | no secret-bearing/private workloads admitted until approved; zero planted secret canaries exposed in logs, exports or model payload across ≥20 tests; model inputs restricted to authorized, minimized/redacted artifacts |
| NFR-15 Transport and credentials | I01 | encrypted external transport; zero plaintext tokens in tested logs/artifacts; revoked access denied on subsequent authorized operations within 60s of recorded revocation (provider propagation excluded) |
| NFR-16 Evidence integrity | I07 | 100% of supported findings in evaluation have resolvable evidence, target scope and policy identifier; zero claims supported by fabricated or invalid control evidence |
| NFR-17 Recovery safety | I11 | zero verified acceptance on all known symptom-only, regression, stale or missing-check fixtures |
| NFR-18 Observability | I15 | 100% of injected failure categories (timeout, denial, invalid control, model error, provider failure, restart) linked to case/operation identity; no planted secrets |
| NFR-19 Usability | I13 | ≥4/5 trial engineers complete connect→select→inspect→export with no critical usability blocker; median active interaction ≤10 min excluding auth provider waits, experiment execution and reading long reports |
| NFR-20 Accessibility and compatibility | I13 | latest stable Chrome and Firefox at evaluation; 1280×720 and 1920×1080; keyboard operable core controls, visible focus, labels and non-color-only verdicts; zero blockers in manual walkthrough |
| NFR-21 Retention and deletion | I15 | proposed 30-day default retention after evaluation need; delete active copy ≤24h, backup expiry ≤7 days after deletion; document legal/operational exceptions before real private data use |
| NFR-22 Repeatable deployment | D01 | 2 clean deployments by team; second by teammate without undocumented manual fixes; successful smoke test |
| NFR-23 Cost accountability | I04 | 100% cases record elapsed time, actual execution counts and known model usage (incl. reasoning when reported); unknowns explicit; ₹0 incremental cash; zero new admissions after cap; reserve approved plan before execution. |
| NFR-24 AI failure resilience | I08 | proposed at most 1 retry per failed model operation within case budget; zero fabricated success; partial report accessible |
| NFR-25 Legal/data governance | Q01 | documented review and approval for actual providers, repo authorization and data categories; no certification or residency promise without assessment |
| NFR-26 Developer experience | I13 | ≥4/5 pilot users locate cited evidence and candidate validation within 2 min of opening report |

### Architecture drivers and flows

Use `../reference/api/docs/asr-mapping-r1.csv` for operation-level ASR tags. Planning anchors: ASR-1 I01/I05/I08/I12; ASR-2 I03/I07; ASR-3 I02/I04/I05; ASR-4 I02/I03/I05/I06; ASR-5 I04/I08; ASR-6 I10/I11/I12; ASR-7 S03/I13; ASR-8 I15; ASR-9 I15. V01–V03 verify cross-cutting drivers. All five HLD flows must have end-to-end acceptance scenarios; derive their exact steps and identifiers from indexed Phase 3/Phase 1, not invented replacements.

### Deployment gate closure (all pending)

| Gate | Evidence owner | Required real evidence |
|---|---|---|
| DG-001 | D01 | Separate invited device completes UC-05 |
| DG-002 | V01 | Real failed job ingested and actual control/intervention/recovery observations |
| DG-003 | V03 | Restart and retrieve all required evidence; incomplete or safe resume |
| DG-004 | V01 | Security review and adversarial tests before external users |
| DG-005 | V01 | Operator diagnoses injected failures without raw data/secrets |
| DG-006 | V01 | Actual exhaustion test returns partial report, no new operations |
| DG-007 | D01 | Two clean deployments, one by teammate, smoke tests |

## 7. Per-task execution protocol (Codex)

Before any task, read AGENTS.md, this plan, the relevant gate, R1 sections and indexed source requirements. Check current Git status and progress evidence. Owner selects one bounded task and approves its exact allowed scope. Use this compact task card in the session or task-specific plan for complex changes:

```text
Task ID / parent:
Goal and observable behavior:
Source sections / FR / AT / NFR / SEC IDs (as applicable):
Dependencies and evidence they passed:
Allowed paths and explicit exclusions:
Failing test or acceptance probe first:
Implementation steps (small, reviewable):
Exact verification command(s), cwd, expected results:
Security/failure/rollback checks:
Approval needed / blocker / status:
```

For behavior changes run the failing check first; if it cannot run, explain why and stop affected work rather than invent a result. Implement the smallest correct change, then rerun targeted and applicable regression checks; review complete diff including untracked files. No weakening checks, arbitrary retries or out-of-scope refactors. For exploratory qualification use an explicit hypothesis, measured probe and failure criteria instead of artificial TDD. For high-risk work require independent review. Report files, actual commands, pass/fail/not-run, evidence paths, unresolved risks and next dependency; owner decides commit/merge and progression. Use `PROGRESS.md` for actual status; do not duplicate this backlog in it.

## 8. Verification, risk and release rules

- Existing offline checks (root): `python reference/api/tests/validate_contracts.py`, `python -m pytest -q reference/api/tests/test_mock.py`, `powershell -NoProfile -File scripts/verify.ps1` (Windows), `bash scripts/verify.sh` (qualified Bash). Prior inventory reports Python/PowerShell pass; Bash and npm checks unverified. Re-run when authorized. Spectral/AsyncAPI/types/Prism are reference package commands; qualify prerequisites before use. Extend verification entry points once real build/lint/test tools exist. No invented commands or success claims.
- Provider and cloud: Q01/Q02 require actual account evidence, never assumed free from marketing. Do not use unknown-charge resources. Model and host failure block dependent live work, not approved independent offline tests.
- Execution: Q03 and I05/I06 require separate actual isolation, limits and trusted checker. Synthetic mock does not qualify CT-06. CP-R1 and RP-R1 are exact controlling decision policies; preserve fresh repetitions, evidence binding, per-target checks, immutable patch bundles, current authorization and abstention. No simplification to pass timing or quota targets.
- Security: apply approved SECURITY.md SEC controls in each task, not as a final-only scan. Test workspace denial, prompt injection, egress, credentials, artifact safety, evidence forgery, backup/deletion and resource exhaustion. Never claim textual agent rules enforce all actions.
- Evaluation: private scenario labels and blind splits stay outside solver/coding-agent context. The 100 scenario records are authoring specifications, not executable qualification results. R1-06 defines metrics, matched conditions and independent baselines. Preserve zero observed critical unsafe acceptance criterion; do not relax targets to fit quota.
- Release: all 42 Must acceptance obligations and mandatory NFR/DG requirements must have actual evidence. Record the Should decision and optional Could disposition explicitly; obtain owner/security/test approval and no-charge qualification. Roll back or block invitation if required evidence is missing. No generic public launch before gates.

## 9. Open inputs and decisions

Owner inventory reported `reference/ai/prompts/` and `reference/infrastructure/policy/` absent; restore exact corrected files before dependent work. Historical `docs/SOURCE_MANIFEST.json`, `docs/IMPORT_VALIDATION.txt`, `docs/VALIDATION_R1.txt` and editable diagram source directories were missing; recover or record disposition, not fabricated evidence. Separate stakeholder research report not recovered. Current repo may have changed since inventory; verify locally. Approve conventions/security if not already approved; precise runtime/package versions, free host/provider and checker feasibility remain open. Confirm whether `PROGRESS.md` exists before creating it. No new application code, contracts, permissions or dependencies are created by this plan.

## 10. Research basis and choices

External guidance informs sequencing and working method only; Libotix's own R1 controls acceptance. Sources consulted 2026-12-07:

- Steve Freeman and Nat Pryce, *Growing Object-Oriented Software, Guided by Tests*, [Chapter 10: The Walking Skeleton](https://www.oreilly.com/library/view/growing-object-oriented-software/9780321574442/ch10.html); Alistair Cockburn walking-skeleton approach described in [97 Things Every Software Architect Should Know](https://www.oreilly.com/library/view/97-things-every/9780596800611/ch60.html). Adopt an early executable end-to-end path and outside-in acceptance tests. Consulted chapter descriptions/excerpts, not full textbooks.
- [Martin Fowler, Software Delivery Guide](https://martinfowler.com/delivery.html) and [DORA, Working in small batches](https://dora.dev/capabilities/working-in-small-batches/). Adopt continuous verification and bounded increments; no mandatory enterprise rollout tooling.
- [Google Engineering Practices, Small CLs](https://github.com/google/eng-practices/blob/master/review/developer/small-cls.md) and [GitHub stacked PR guidance](https://docs.github.com/en/pull-requests/get-started/about-stacked-prs). Adopt reviewable dependency-ordered changes, not mandatory stacked PR tooling.
- [OpenAI Cookbook, Codex execution plans](https://github.com/openai/openai-cookbook/blob/main/articles/codex_exec_plans.md) and [OpenAI Agents SDK PLANS.md](https://github.com/openai/openai-agents-python/blob/main/PLANS.md). Adopt explicit milestones, commands, acceptance evidence and living progress; no separate redundant global PLANS.md required.
- [Atlassian engineering agentic pipelines](https://www.atlassian.com/blog/development/using-agentic-pipelines-to-turn-test-coverage-into-daily-habit). Adopt one bounded task and human review with repository-defined checks.
- [Reddit ExperiencedDevs discussion](https://www.reddit.com/r/ExperiencedDevs/comments/1arr585) and [LinkedIn vertical slicing discussion](https://www.linkedin.com/pulse/developing-software-postponing-decisions-working-eduardo-ferro-aldama-w7wzf). Practitioner advice supports early risk probes and small vertical increments; anecdotal, not a representative survey. X was searched but no sufficiently relevant verifiable thread was recovered. Do not treat social posts as normative or evidence of consensus.

## 11. Plan approval

Owner reviews dependency order, mappings and unresolved inputs. Amend this plan through explicit approval; update progress only with actual evidence. Next action after approval is the selected preparation or qualification task, not automatically starting product implementation.

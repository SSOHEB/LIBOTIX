# LIBOTIX — P02 Joint Review & Approval Document (`D1`–`D8`)

Owner approval source: [owner comment on PR #4](https://github.com/SSOHEB/LIBOTIX/pull/4#issuecomment-7530804416). The owner approves the previously communicated planning decisions subject to their technical verification conditions. This contributor-authored consolidation records those decisions; its commit alone is not independent proof of their provenance.

The same owner comment permits preparation of the Q02 PR before Q01 reconciliation; the D7 sequence below is a historical plan, not a requirement to undo that preparation. PR #3 was subsequently merged, preserving Q01 as BLOCKED.

- **Work package / Phase:** `P02` (Phase 2 — Planning, Local Delivery Milestone)
- **Status:** **OWNER REVIEWED — P02 DIRECTION APPROVED; TECHNICAL VERIFICATION / IMPLEMENTATION PENDING** *(see Section 6 for the consolidated owner decisions; approvals do not imply qualification or implementation has passed)*
- **Date:** 2026-12-08
- **Upstream baseline:** `SSOHEB/LIBOTIX` `main` at `ff30a3859c0053ee434353a7f0b6dd4092ae82b8` (PR `#1` and PR `#2` merged)
- **Governing authority:** `AGENTS.md`, `docs/RECONCILED_BASELINE_R1.md` (R1), `docs/IMPLEMENTATION_GATES.md`, `docs/IMPLEMENTATION_PLAN.md`, `docs/CONVENTIONS.md`, `SECURITY.md`, and `reference/api/` authoritative wire contracts.

> **Evidence classification used in this document:**
> - **VERIFIED:** Directly observed in `SSOHEB/LIBOTIX` Git/GitHub state or executed locally (`Developer B` Mac `arm64` / `upstream` CI).
> - **REPORTED:** Stated by Developer A (in open Draft `PR #3` `docs/PROGRESS.md` or coordination notes) and **not yet independently verified** in `upstream` Git or by Developer B.
> - **PROPOSED / PENDING:** Requires explicit joint agreement from Developer A and approval from the project owner.

---

## 1. Authoritative Scope & Governance Anchors (Unchanged)

Under the owner's revised local-delivery milestone, the immediate goal is a complete, functional **local** LIBOTIX application while cloud deployment is **deferred** (not passed). All core product, architectural, and security mandates remain intact:

- **Original work-package IDs & phase gates preserved:** All 30 IDs (`P00`, `Q01`–`Q04`, `P02`, `S01`–`S03`, `T01`, `I01`–`I15`, `V01`–`V03`, `D01`, `O01`) and `IMPLEMENTATION_GATES.md` progression rules remain authoritative.
- **Product & architecture invariants preserved:** 45 FR/AT pairs (`42` Must, `1` Should, `2` Could), `26` NFRs, `7` DGs, six C4 containers (`CT-01`–`CT-06`), three runtime reasoning roles (`Investigator`, `Challenger`, `Recovery`), deterministic `CP-R1` / `RP-R1` verifiers, read-only GitHub integration, human review before any recovery export (no remote repo writes), evaluator separation, `₹0` incremental spend, and **no target-repository execution on control hosts**.
- **Git workflow preserved:** Short-lived branches off `upstream/main`, hard maximum of **5 commits per branch**, no force-push/rewrite, no pushing to `upstream` or `main`, and no stacking new work on unmerged branches without owner agreement.
- **Explicit A/B ownership preserved:**
  - **Developer B:** `CT-02` API & auth (`apps/api/`), read-only GitHub integration, `CT-04` PostgreSQL & durable queue persistence, `CT-05` private S3 artifact custody, wire contracts/bindings (`reference/api/`, `packages/contracts/`), `infra/` local Compose, backend workflows, and local control-plane release (`D01`).
  - **Developer A:** `CT-01` web UI (`apps/web/`), `CT-03` worker, agents, AI gateway & causal/recovery verifiers (`apps/investigation-worker/`), `CT-06` execution supervisor & Linux/`gVisor` sandbox (`Q03`, `apps/execution-supervisor/`), and AI evaluation (`evals/`).

---

## 2. Current Verified vs Reported Baseline (Read-Only Snapshot)

### Directly Verified (`upstream` `ff30a38` & Developer B Local Host)
- **Git / PRs on `SSOHEB/LIBOTIX`:**
  - `main`: `ff30a3859c0053ee434353a7f0b6dd4092ae82b8` (`PR #1` Mac Q04 record merged `7c45e55`; `PR #2` `q04-trusted-ci.yml` merged `ff30a38`).
  - `PR #3` (`open`, `draft=True`, `0` comments/reviews): `SSOHEB:integration/q01-main` (`705ce6f`), adding `evals/q01/*`, `.env.example`, `.dockerignore`, `.githooks/pre-commit`, `.github/workflows/secret-indicators.yml`, `docs/SECRETS_MANAGEMENT.md`, and `docs/PROGRESS.md` (`CP-007`–`CP-023`).
  - Developer B branch `chore/b-Q02-hosting-feasibility` (`5988adf`, `3` commits ahead of `ff30a38`, pushed to `MohdGhouse04/LIBOTIX`, no PR created yet): records Q02 OCI account block (`BLOCKED — DESIGNATED ACCOUNT ACCESS UNAVAILABLE`), local DB/S3/TLS/SSE checks, and Q03 handoff.
  - `apps/`, `packages/`, `infra/`, and `tests/` remain `.gitkeep`-only on both `upstream/main` (`ff30a38`) and `upstream/integration/q01-main` (`705ce6f`).
- **Developer B Local Environment (`arm64` macOS `26.6.2`):**
  - `Python 3.12.4` (`.venv/`), `pip 26.3`, `pip check` PASS, `pip-audit` `0` CVEs, `alembic 1.20.1`, `SQLAlchemy 2.1.10`, `psycopg 3.3.9`, `fastapi 0.165.2`, `ruff 0.17.6`, `pyright 1.1.414`, `pytest 9.2.0`.
  - `Node v22.23.5` / `npm 10.9.9` (`.local/node22/`), `Docker 29.9.3` / `Compose v5.7.0`, `PostgreSQL 16.16` (Homebrew & Compose `postgres:16`), `chrislusf/seaweedfs 4.57` (`linux/arm64`) Compose S3 roundtrip PASS, `sh scripts/verify.sh` PASS (`1,215` contract validations, `6/6` mock tests).
  - Mac Docker Desktop runs `Linux 7.0.14-linuxkit aarch64`, `CgroupVersion=2`, `runc` only (`runsc` absent) — **NOT** a qualified `CT-06` sandbox.

### Reported by Developer A (Unpushed / Outside `upstream` — Not Independently Verified)
- **Python `3.14.11` candidate:** Developer A reports `Python 3.14.11` passed initial Windows offline checks and proposes it as a shared-runtime candidate (superseding `PR #3`'s `3.13.14` candidate). Not yet tested on Developer B's macOS `arm64`, Linux CI, or full Phase 4 wheel matrix.
- **Local `S01` worker foundation (`CP-016`–`CP-022` in `PR #3`):** Reported on unpushed local branch `integration/s01-main` (`5a4c3d3`, retaining `feat/s01-worker-foundation` `c824d74`): `apps/investigation-worker/libotix_worker/{__init__.py,health.py}` + `tests/test_health.py` (`4` `unittest` tests + `ruff` reported passing). Not yet pushed to `SSOHEB/LIBOTIX`.
- **Frontend redesign (`apps/web/`):** Developer A reports frontend design and implementation have been initiated under the local-delivery amendment and will be shared via a reviewable `S01` branch after reconciling existing local work. Exact files, `package.json`, and tests are not yet visible on `SSOHEB/LIBOTIX`.

---

## 3. Original Joint Decisions Submitted for Review (Historical Snapshot — Superseded by Section 6)

### `D1` — Python Runtime & Shared Lockfile Strategy (**PENDING**)
- **Options on the table:**
  - **Candidate 1 (`Python 3.12.x`):** **VERIFIED** on Developer B Mac `arm64` (`3.12.4`), `PR #2` Ubuntu `24.04` smoke (`3.12.3`), and specified in `reference/api/ci/contract-checks.yml` (`python-version: '3.12'`).
  - **Candidate 2 (`Python 3.14.11`):** **REPORTED** by Developer A as passing initial Windows offline checks (not yet approved; not yet verified on macOS `arm64`, Linux `x64`/`arm64` containers, or against all Phase 4 packages such as `psycopg`, `SQLAlchemy`, `alembic`, `pyright`, `ruff`, `langgraph`).
- **Required Decision:**
  1. Select one shared Python `major.minor` (either confirm `3.12.x`, or qualify `3.14.11` across macOS `arm64`, Windows `x64`, Linux containers, and CI — updating `reference/api/ci/contract-checks.yml` if `3.14` is chosen).
  2. Approve root `pyproject.toml` + reproducible lockfile mechanism (`uv.lock` or per-OS hashed locks for `darwin-arm64`, `win-amd64`, `linux-x64`, `linux-arm64`) per `CONVENTIONS.md` §1.
- **Ownership:** Joint (`Dev B`: API/DB/infra dependencies; `Dev A`: worker/eval dependencies).
- **Pre-`S01` Blocking:** **YES** (`Q04` prerequisite for `S01.a`).

### `D2` — Python Dependency Security & Version Alignment (**PENDING**)
- **Findings (`PR #3` `CP-023` & Mac `Q04`):**
  - `PR #3` OSV batch check flagged `pip 26.1.2` (`GHSA-qwm4-qh6w-59xr` / `PYSEC-2026-3721`, fixed in `26.2`) and `langgraph 1.2.9` (`GHSA-3fx2-cqw9-xr3c`, advisory recommends `>= 1.2.14` when using RemoteGraph).
  - Developer A (`CP-016`) and Developer B (`Q04`) also had minor version differences across `FastAPI`, `Pydantic`, `SQLAlchemy` (`2.0.51` vs `2.1.10`), `Alembic`, `psycopg`, `Uvicorn`, `Ruff`, and `pytest`.
- **Proposed Decision:**
  1. Enforce **`pip >= 26.2`** (`26.3` verified on Mac) and **`langgraph >= 1.2.14`** (with LangSmith tracing explicitly disabled; no managed SaaS).
  2. Agree one aligned pin set for `FastAPI`, `Pydantic`, `SQLAlchemy`, `Alembic`, `psycopg[binary]`, `uvicorn`, `ruff`, `pyright`, `pytest`, `pytest-asyncio` (with explicit `asyncio_default_fixture_loop_scope`), and `pip-audit`, compatible with the `D1` Python runtime across all target OSes.
- **Ownership:** Joint (`Dev A` & `Dev B`).
- **Pre-`S01` Blocking:** **YES** (`Q04` + `SEC-16` gate for `S01.a`).

### `D3` — Node.js & Frontend (`apps/web`) Baseline (**PENDING**)
- **Current state:** Developer B verified `Node v22.23.5` / `npm 10.9.9` (matching `reference/api/ci/contract-checks.yml` `'22'`). Developer A's Windows inventory recorded global `Node 24.18.0` / `npm 11.16.0`, and Developer A is actively redesigning `apps/web/`.
- **Proposed Decision:**
  1. Standardize on **`Node 22.x` LTS** (or obtain explicit owner/A/B baseline change if `Node 24` is requested).
  2. Developer A shares the redesigned `apps/web/` `package.json` and `package-lock.json` pinning `React`, `TypeScript` (strict mode), `Vite`, `ESLint`, `Prettier`, and `Playwright` (`P4-ADR-01`, `CONVENTIONS.md` §1) with zero client-side auth authority (`CT-01`).
- **Ownership:** `Developer A` owns `apps/web/`; `Developer B` reviews contract/CI/build compatibility.
- **Pre-`S01` Blocking:** **YES** (for `S01.a` / `S01.e`; backend `S01.b`/`S01.c` require `D1`/`D2`/`D4`/`D7` and contract alignment).

### `D4` — PostgreSQL `16` & Private S3-Compatible Artifact Storage (`CT-04` / `CT-05`) (**PENDING**)
- **Current state:**
  - `PostgreSQL 16.16` + `Alembic 1.20.1` + `SQLAlchemy` + `psycopg 3` verified on Developer B Mac (Homebrew & Compose `postgres:16`), including `pg_dump -Fc` / `pg_restore` and `SKIP LOCKED`. Local PostgreSQL ran `ssl=off`. Developer A's Windows lacked local `postgresql*` service and had `com.docker.service` stopped (`CP-018`).
  - `chrislusf/seaweedfs 4.57` (`linux/arm64` digest `sha256:ac75168c58bd25cb9a01ae7e41647373c53a20894ed5696f3aa2d17f12a29e6f`) passed Compose healthcheck and S3 PUT/HEAD/GET+SHA-256/DELETE roundtrip on Developer B Mac.
- **Proposed Decision:**
  1. Confirm **`PostgreSQL 16`** (`postgres:16`) and **`SeaweedFS S3`** (`chrislusf/seaweedfs`) with pinned multi-arch (`linux/arm64` + `linux/amd64`) digests in `infra/compose.yaml` (loopback-bound, healthchecks, non-owner runtime DB roles / `FORCE RLS` evaluation per `SEC-03`, `pg_dump`/`pg_restore` backup/restore support, `NF-07` TLS test path).
  2. Select the `CT-05` Python S3 client SDK (`boto3` vs `httpx` + SigV4) for workspace-scoped private artifact storage (`SEC-09`).
- **Ownership:** `Developer B` owns `infra/compose.yaml`, `CT-04` schema/migrations/queue, and `CT-05` S3 adapter; `Developer A` validates Windows Compose parity and worker queue/storage port usage.
- **Pre-`S01` Blocking:** **YES** (for `S01.b` / `S02`).

### `D5` — `reference/api` Spectral & `npm audit` Disposition (**PENDING**)
- **Verified Findings:**
  - `npm --prefix reference/api run lint` fails on `reference/api/contracts/openapi.yaml:6185:35` (`ExperimentArm.allOf[0].else.properties.registered_predicates` has `maxItems: 0` without `items`) + `72` warnings.
  - Scratch `npm audit` for `reference/api/package.json` (`1,652` packages) reports `87 vulnerabilities` (`4 low, 54 moderate, 19 high, 10 critical`); `@asyncapi/bundler@1.0.1` emits `EBADENGINE` (`requires node >= 24`) under `Node v22.23.5`.
  - Pre-existing `ruff` (`7` check, `3` format) and `pyright` (`2` in `mock/app.py:77`) findings exist in `reference/api/` Python scripts.
- **Proposed Decision:** Keep `reference/api/` unchanged during `P02`/`S01` (`DEC-Q04-01`, keeping `apps/web` dependencies isolated in `apps/web/package.json`), and schedule a dedicated approved PR to fix `openapi.yaml:6185:35`, remediate `reference/api/package.json` advisories/engine mismatch, and commit `reference/api/package-lock.json` before enabling npm checks in CI.
- **Ownership:** `Developer B` proposes fix PR; `Developer A` & `Owner` approve contract/dependency changes.
- **Pre-`S01` Blocking:** **NO** (deferrable to a separate PR if `apps/web` is isolated; **YES** before turning on `reference/api/ci/contract-checks.yml` npm gates).

### `D6` — `Q03` Separate Linux / `gVisor` Host Ownership & Environment (**PENDING**)
- **Verified / Reported Constraints:**
  - Neither Developer B's Mac Docker Desktop (`Linux 7.0.14-linuxkit`, `runc` only, `runsc` absent) nor Developer A's Windows WSL (rejected by auto-review, Docker pipe stopped) currently provides a qualified `CT-06` sandbox.
  - R1 requirements remain strict: separate isolated Linux host/VM (`kernel >= 5.6` + `gVisor runsc`), `NF-09` private mTLS (`CT-03` → `CT-06`) with RFC 8785 Ed25519 signed manifests & short-lived capabilities, `NF-10`/`NF-14` zero-egress/no-DNS/no-metadata, no host mounts/Docker socket, `cgroup v2` resource limits (`<= 1 vCPU, 2 GiB RAM, 2 GiB scratch, 300s`), and `SEC-13` / `NFR-13` (`>= 20` adversarial tests).
- **Proposed Decision:** Affirm **Developer A** owns `Q03` and `CT-06` (`apps/execution-supervisor/`), designate the exact isolated Linux/`gVisor` host or local VM environment (`Option A`: dedicated local Linux box/VM on LAN/host; `Option B`: isolated Linux VM with `kernel >= 5.6` + `runsc`), and enforce fail-closed supervisor stubs until `Q03` passes.
- **Ownership:** `Developer A` (primary `Q03` / `CT-06`); `Developer B` (`NF-09` interface & control-plane compatibility).
- **Pre-`S01` Blocking:** Target architecture choice needed before `S01.d`; full `Q03` PASS mandatory before `S03` real target execution (independent `S01`/`S02` synthetic work is not blocked by `Q03`).

### `D7` — Git Reconciliation (`Q02`, `PR #3`, and Developer A's Reviewable `S01` Branch) (**PENDING**)
- **Current branches/PRs:**
  1. Open Draft `PR #3` (`SSOHEB:integration/q01-main`, `705ce6f`): `Q01` evidence + `.env.example`, `.dockerignore`, `.githooks/pre-commit`, `.github/workflows/secret-indicators.yml`, `docs/SECRETS_MANAGEMENT.md`, `docs/PROGRESS.md`.
  2. Unmerged `chore/b-Q02-hosting-feasibility` (`5988adf`, `3` commits): `Q02` OCI account block + local DB/S3/TLS/SSE evidence (`docs/Q02_HOSTING_PLATFORM_FEASIBILITY.md`, `docs/PROGRESS.md`).
  3. Developer A's upcoming reviewable `S01` branch (reconciling local `integration/s01-main` `health.py` + redesigned frontend `apps/web/`).
- **Proposed Decision:** Agree exact merge/reconciliation sequence onto `upstream/main` (including shared `.env.example`, `.dockerignore`, `docs/SECRETS_MANAGEMENT.md`, and `docs/PROGRESS.md`), and establish a clean `main` base before Developer B creates any `S01` branch (no stacking on unmerged branches, `<= 5` commits/PR).
- **Ownership:** Joint (`Dev A` + `Dev B` + `Owner`).
- **Pre-`S01` Blocking:** **YES** (clean base required before Developer B branches for `S01`).

### `D8` — Local `D01` Release Acceptance Scope & Deferred Cloud Gates (**PENDING**)
- **Context:** Cloud OCI provisioning (`VM.Standard.A1.Flex`, OCI Object Storage, Let's Encrypt 6-day IP certs, public webhook edge, `AL-13` tuning) is **DEFERRED** (not passed).
- **Proposed Decision:** Owner defines local `D01` release criteria matching R1 safety/verification at `₹0` spend:
  - Two clean reproducible local deployments (Developer A + Developer B) using pinned Compose (`PostgreSQL 16` + `SeaweedFS` + `CT-01`/`CT-02`/`CT-03`) and the separately qualified Linux `CT-06` host (`Q03`).
  - Passing `DG-001`–`DG-007` local equivalents (auth/CSRF/grants, real isolated experiment & recovery verification via `CT-06`, persistence across restart, adversarial isolation, sanitized diagnostics, budget/cap exhaustion, smoke/teammate deploy).
  - Executed local `pg_dump -Fc` / `pg_restore` + `SeaweedFS` inventory + deletion-ledger drill (`NFR-10`, `NFR-21`).
  - Explicit register marking cloud-only hosting/TLS/public-webhook items **DEFERRED**.
- **Ownership:** `Owner` approves scope; `Dev B` owns local release mechanics (`D01`); `Dev A` owns `CT-01`/`CT-03`/`CT-06`/`V02` verification inputs.
- **Pre-`S01` Blocking:** Recommended during `P02` so `S01`–`S03` align with `D01` targets (hard blocker before `V01`/`D01`).

---

## 4. Consistency Check Against Authoritative Documents

- **Conflict / Divergence Check (`AGENTS.md` rule):**
  1. **Python version divergence (`D1`):** `reference/api/ci/contract-checks.yml` specifies `python-version: '3.12'`, Developer B qualified `3.12.4` on Mac `arm64`, and `PR #2` CI smoke ran `3.12.3` on Ubuntu `24.04`, whereas Developer A reports `Python 3.14.11` passed initial Windows offline checks as a candidate. This is an unresolved tooling choice (not an R1 requirement conflict) and **must be explicitly decided in `D1`** before locking `pyproject.toml` and updating CI templates.
  2. **OpenAPI Spectral error (`D5`):** `reference/api/contracts/openapi.yaml:6185:35` (`registered_predicates` `maxItems: 0` without `items`) passes `validate_contracts.py` and `openapi-spec-validator` but fails `spectral:oas` `array-items`. Recorded in `D5`; no contract edited without owner approval.
  3. **No R1 / Security / Architecture conflicts:** All 45 FR/AT pairs, 26 NFRs, 7 DGs, six C4 containers, three reasoning roles, `CP-R1`/`RP-R1` determinism, `SEC-01`–`SEC-20`, and `Q03` Linux/`gVisor` isolation remain fully preserved.

---

## 5. Original Joint Approval Checklist (Historical Snapshot — Superseded by Section 6)

### Developer A Review & Sign-Off
- [ ] **D1:** Confirm shared Python minor (`3.12.x` vs `3.14.11` — if proposing `3.14.11`, supply Windows wheel/dependency compatibility evidence and coordinate Mac `arm64` + Linux CI checks) and lockfile format.
- [ ] **D2:** Confirm `pip >= 26.2`, `langgraph >= 1.2.14` (tracing off), and aligned backend/worker dependency pins.
- [ ] **D3:** Share `apps/web/` redesigned `package.json` + lockfile pins and confirm `Node 22.x` LTS baseline.
- [ ] **D4:** Confirm `SeaweedFS` S3 client SDK (`boto3` vs `httpx` SigV4) and multi-arch Compose `postgres:16` / `chrislusf/seaweedfs` pins.
- [ ] **D5:** Confirm deferring `reference/api` Spectral (`openapi.yaml:6185:35`) and `npm audit` (`87` advisories) to a dedicated PR.
- [ ] **D6:** Confirm `Q03` (`CT-06`) ownership and specify the isolated Linux + `gVisor runsc` host/VM environment.
- [ ] **D7:** Share reconciled reviewable `S01` branch and confirm merge/branch order with `PR #3` and `chore/b-Q02-hosting-feasibility`.

### Project Owner Review & Sign-Off
- [ ] **P02 Scope & Deferrals:** Approve `P02` local-delivery backlog, A/B ownership split, and explicit deferral of cloud OCI `Q02` gates (without marking deferred items passed).
- [ ] **D1–D4:** Approve final `Python` runtime, `Node 22.x`, `PostgreSQL 16`, `SeaweedFS`, S3 SDK, and Compose dependency pins before `S01` installation/scaffolding.
- [ ] **D5:** Approve deferring `reference/api` Spectral/`npm audit` cleanup to a separate contract/tooling PR.
- [ ] **D6:** Approve designated `Q03` Linux/`gVisor` execution environment plan (preserving zero target execution on control hosts).
- [ ] **D7 & D8:** Approve Git branch reconciliation onto `main`, local `D01` release criteria, and `P02` closure / `S01` backend authorization for Developer B.

---

## 6. Consolidated Owner Decisions — 2026-12-08

**Decision status:** The project owner has reviewed the complete D1–D8 document and accepted the P02 planning direction, ownership split, local-delivery direction, and implementation backlog, subject to the corrections and conditions recorded below. This approval is not evidence that any pending technical qualification, implementation, security gate, PR review, or acceptance test has passed.

### Decision register

| Decision | Owner decision | Still pending / implementation gate |
|---|---|---|
| **D1 — Python runtime** | **APPROVED AS PREFERRED CANDIDATE:** Python `3.14.11`. Use one shared root dependency specification and reproducible hash-pinned locks. Do not repeat completed checks without a technical reason. | Developer B must perform targeted macOS `arm64` compatibility verification using Developer A's Windows evidence; required Linux runtime verification remains. Do not call `3.14.11` a fully qualified shared runtime until all required checks pass. Update the existing `3.12` contract-check CI pin only through the agreed compatibility change. |
| **D2 — Dependency alignment** | **APPROVED WITH CONDITIONS:** `pip >= 26.2`; `langgraph >= 1.2.14`; LangSmith tracing and external telemetry disabled; exact versions aligned across API, worker and shared components. | Verify current advisories, package compatibility and security; agree exact pins and generate/validate hash-pinned locks. Minimum versions are not themselves a completed security qualification. |
| **D3 — Node.js** | **APPROVED WITH CONDITION:** Node `22` LTS shared baseline, provided Developer A's redesigned frontend and application tooling support it. | Developer A must provide `apps/web/package.json` and `package-lock.json`. Resolve engine-incompatible packages explicitly; do not suppress engine requirements. |
| **D4 — PostgreSQL / artifact storage** | **APPROVED:** PostgreSQL `16`, private SeaweedFS S3-compatible storage, and `boto3` as the standard Python S3 client. Developer B owns implementation. | Verify and pin multi-architecture image digests; implement and test workspace isolation, private access, restricted DB privileges, backup/restore and integrity verification. Preserve required TLS/security test paths. |
| **D5 — Contract tooling / security remediation** | **APPROVED:** Separate the existing Spectral error, npm advisories and engine incompatibility into a dedicated remediation PR. Keep frontend dependencies isolated. Any contract correction must preserve wire semantics and pass existing contract validation. | Remediation PR, risk assessment before running affected tooling, and existing contract-suite validation remain pending. Do not enable affected npm CI gates before their disposition is complete. |
| **D6 — Q03 sandbox** | **APPROVED:** Developer A owns Q03 and CT-06; target architecture is a separate isolated Linux VM using gVisor `runsc`. No target-repository code execution before Q03 security/isolation requirements pass. | Exact host remains unselected/unqualified. Q03 qualification remains mandatory before S03 real target execution. Developer B may continue eligible synthetic backend work subject to applicable interface and security gates. |
| **D7 — Git reconciliation** | **APPROVED SEQUENCE:** (1) review/reconcile Q01 Draft PR #3; (2) Developer B prepares Q02/local-infrastructure documentation PR against updated upstream; (3) Developer A publishes reviewable S01 worker/frontend work; (4) reconcile shared files and progress records; (5) record P02 decisions; (6) establish agreed clean upstream baseline before Developer B's S01 branch. | Exact current upstream SHA, PR #3 disposition, branch contents and shared-file conflicts must be verified at execution time with Developer A. No unreviewed merge, force-push, upstream push, or branch stacking. Maximum five commits per branch remains in force. |
| **D8 — Local D01 acceptance** | **APPROVED SCOPE:** Local release must demonstrate three GitHub demonstration repositories, real CI failure evidence, Investigator/Challenger/Recovery operations, controlled CP-R1 sandbox experiments, evidence-supported independent/shared causal findings, recovery proposals and RP-R1 verification, human review and authorized patch export, full frontend/API/DB/worker/artifact/supervisor integration, independent evaluation, reproducible local deployment, and zero incremental spend. Cloud provisioning, production-scale capacity and sustained production throughput are deferred, not passed. | Every listed capability and acceptance gate remains to be implemented, tested and evidenced. Cloud/production deferrals must be recorded as deferred, never passed. |

### Implementation authorization and boundaries

- P02 planning direction and A/B ownership split are **APPROVED**, subject to the technical conditions and pending evidence above.
- Developer B is authorized to prepare the Q02 reviewable PR and coordinate the exact upstream baseline with Developer A.
- Developer B is authorized to begin the first bounded S01 backend task **after** the clean baseline and that task's applicable prerequisites are established and recorded. Do not infer authorization for an unbounded S01 scope or bypass D1/D2/D4/D7 and relevant security/interface gates.
- Independent offline/synthetic S01 backend foundations need not wait for unrelated frontend work, live AI-provider qualification, or full Q03 qualification, provided the specific task does not depend on those components and remains within the approved security boundaries.
- No target-repository code execution is allowed before Q03 passes. No automatic target-repository modifications or remote writes are introduced; human review remains mandatory.
- No further broad planning or repeated qualification cycles are required. Perform only targeted verification tied to a named technical dependency or gate.

### Updated approval checklist

- [x] **Owner:** P02 planning direction, local-delivery direction, backlog and A/B ownership split accepted.
- [x] **D1:** Python `3.14.11` accepted as preferred candidate; qualification remains pending.
- [x] **D2:** Dependency minimums, telemetry-off direction and alignment requirement accepted; advisory and compatibility verification remain pending.
- [x] **D3:** Node `22` LTS accepted conditionally; Developer A frontend package manifest/lockfile remains pending.
- [x] **D4:** PostgreSQL `16`, SeaweedFS S3 and `boto3` accepted; multi-arch pins and implementation remain pending.
- [x] **D5:** Dedicated remediation PR disposition accepted; remediation and risk assessment remain pending.
- [x] **D6:** Developer A ownership and isolated Linux/gVisor architecture accepted; exact host and Q03 qualification remain pending.
- [x] **D7:** Reconciliation sequence accepted; execution and exact baseline remain pending.
- [x] **D8:** Local D01 acceptance scope and cloud/production deferrals accepted; implementation and evidence remain pending.
- [ ] **P02 closure:** Record completion of document updates and required coordination artifacts; do not mark P02 fully closed until its remaining administrative/reconciliation criteria are satisfied under the authoritative gates.
- [ ] **Q02 PR:** Prepare, review, push to Developer B fork and open PR against `SSOHEB/LIBOTIX:main` only after confirming the updated upstream base and reviewing the complete diff.
- [ ] **S01 first task:** Record exact task ID, clean base SHA, scope/non-scope, prerequisites, tests and five-commit budget before implementation.

---

## 7. Change Log

- **2026-12-08 — Owner consolidated review:** Replaced the prior all-pending joint-review status with the owner decisions above. Original qualification evidence and historical baseline are retained as historical snapshots; all new approvals are explicitly separated from pending technical verification and implementation.

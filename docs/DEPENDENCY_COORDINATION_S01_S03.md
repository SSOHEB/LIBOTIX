# LIBOTIX — S01–S03 Dependency Lock Coordination & Python `3.14.11` Verification Plan

- **Scope:** PR `#5` (`feat/b-s01-s03-local-control-plane`), addressing Developer A review `6248216910` (parts **B3** and **B4**).
- **Q04 Disposition:** **UNQUALIFIED / BLOCKED** — Neither a shared cross-platform runtime lockfile nor `Python 3.14.11` API integration verification exists yet. Do **not** infer `Q04` pass or cross-platform runtime qualification from local `Python 3.12.4` API tests.

---

## 1. Existing Manifest Inventory (Inspected `2026-12-09`)

| Artifact | Location / Branch | Runtime / Lock Contents | Status |
|---|---|---|---|
| **Build lock (`Dev A`)** | `apps/s01-build-requirements.lock` (`upstream/feat/s01-reconciled`) | `setuptools==84.2.1` (`sha256:ca140b45...`) | Preserved untouched; `apps/api/pyproject.toml` aligned to `setuptools==84.2.1` |
| **Worker (`CT-03`)** | `apps/investigation-worker/pyproject.toml` (`upstream/feat/s01-reconciled`) | `requires-python = ">=3.12,<3.15"`, `dependencies = []` | Preserved untouched |
| **Supervisor (`CT-06`)** | `apps/execution-supervisor/pyproject.toml` (`upstream/feat/s01-reconciled`) | `requires-python = ">=3.12,<3.15"`, `dependencies = []` | Preserved untouched |
| **Reference API dev** | `reference/api/requirements-dev.txt` | Unpinned lower bounds (`PyYAML>=6,<7`, `jsonschema>=4,<5`, `fastapi>=0.115,<1`, `uvicorn>=0.30,<1`, `httpx>=0.27,<1`, `pytest>=8,<10`) | Preserved untouched; lacks `sqlalchemy`, `alembic`, `psycopg`, `boto3` |
| **API (`CT-02`)** | `apps/api/pyproject.toml` (`feat/b-s01-s03-local-control-plane`) | `requires-python = ">=3.12,<3.15"`, open range runtime deps (`alembic`, `fastapi`, `httpx`, `psycopg[binary]`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `uvicorn`), optional `[s3]` (`boto3>=1.35,<2`) | **Unqualified open ranges** until joint hash-pinned `Python 3.14.11` lock is generated |

---

## 2. Observed Local `.venv` Versions (`Python 3.12.4`, macOS `arm64`)

Observed in Developer B's `.venv/` (not promoted as `Python 3.14.11` evidence):

- `Python 3.12.4`, `pip 26.3` (`>= 26.2` satisfied)
- `alembic==1.20.1`, `fastapi==0.165.2`, `httpx==0.29.0`, `psycopg==3.3.9`, `psycopg-binary==3.3.9`, `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `SQLAlchemy==2.1.10`, `starlette==1.10.0`, `uvicorn==0.56.0`
- Dev/validation tools: `jsonschema==4.26.0`, `PyYAML==6.0.4`, `pytest==9.2.0`, `pytest-asyncio==1.5.0`, `ruff==0.17.6`, `pyright==1.1.414`
- **Absent from `.venv/`:** `boto3` (not installed; `Boto3S3ArtifactStore` tested fail-closed + via synthetic S3 stub), `langgraph` (`Q01`-blocked, omitted), `setuptools`/`wheel`.

---

## 3. Proposed Shared Hash-Pinned Lock Strategy (Requires Joint A/B + Owner Agreement)

1. Preserve Developer A's `apps/s01-build-requirements.lock` (`setuptools==84.2.1`) and zero-dependency `worker`/`supervisor` foundations untouched; do **not** create a competing root dependency manifest without merging `feat/s01-reconciled` and `feat/b-s01-s03-local-control-plane`.
2. Keep one shared build lock (`apps/s01-build-requirements.lock`) and adopt a shared runtime lock (e.g. `apps/runtime-requirements.lock` or per-platform hash locks `requirements-{win-amd64,darwin-arm64,linux-x64}.lock` generated via `pip-compile --generate-hashes` or `pip download` + `pip hash` on `pip >= 26.2`) covering:
   - API/DB runtime: `fastapi`, `starlette`, `uvicorn`, `pydantic`, `pydantic-settings`, `sqlalchemy`, `alembic`, `psycopg[binary]`, `httpx`, `boto3` (plus `botocore`/`jmespath`/`s3transfer`/`urllib3` transitive hashes).
   - Shared validation/test tooling: `PyYAML`, `jsonschema`, `pytest`, `pytest-asyncio`, `ruff`, `pyright`.
   - Deferred until `Q01`: `langgraph >= 1.2.14` (only after advisory review, with LangSmith/external telemetry strictly disabled).
3. **Developer A-owned change needed on joint merge:** Add `apps/api` + PostgreSQL/S3 runtime dependencies to the shared CI workflow (`.github/workflows/q04-trusted-ci.yml` currently runs stdlib `json.tool` only on Ubuntu `Python 3.12.3`) once the `Python 3.14.11` hash lock is reviewed.

---

## 4. Python `3.14.11` Local Check & Reproducible Developer A Verification Command

- **Local Mac check (`2026-12-09`):** `which python3.14` → **`python3.14 not found`** (installed local binaries: `3.10`, `3.11`, `3.12`, `3.15`). `Python 3.14.11` is **NOT** substituted with `3.12.4` or `3.15`; `Python 3.14.11` compatibility for `apps/api` remains **`NOT RUN / BLOCKED`**.
- **Reproducible verification commands for Developer A on the isolated `Python 3.14.11` environment (after installing agreed pinned wheels + `boto3`):**

```powershell
# PowerShell (Windows Python 3.14.11 candidate environment, no Q01/Q03 activation)
py -3.14 -m venv .runtime\venv-api-314
.runtime\venv-api-314\Scripts\python -I -m pip check
.runtime\venv-api-314\Scripts\python -V
.runtime\venv-api-314\Scripts\python -m pip list --format=freeze
.runtime\venv-api-314\Scripts\python -m pytest -v apps/api/tests tests/integration/test_s03_walking_skeleton.py
sh scripts/verify.sh
```

> **Note:** `apps/api/tests` automatically skips PostgreSQL-dependent tests if `LIBOTIX_PG_MAINTENANCE_URL` (default `postgresql+psycopg://127.0.0.1:5432/postgres`) is unreachable; run with local PostgreSQL 16 running to execute Alembic migration, `SKIP LOCKED`, and disposable-DB lifecycle tests. Do not run `test_s02`/`test_s03` without verifying `LIBOTIX_PG_MAINTENANCE_URL` points to an authorized local PostgreSQL 16 instance.

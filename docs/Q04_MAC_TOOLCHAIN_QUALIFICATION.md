# Q04 — MacBook ARM64 Toolchain Qualification Record (Developer B)

> Historical record: this assessment describes revision `8e91af9` and the project state known then. Phase 0 was subsequently closed by the owner on `main`; current status is governed by `docs/PROGRESS.md`. Local results below are contributor-reported and do not establish a phase gate.

- **Work package:** `Q04` (Phase 1 — Qualification, authorized independently while Phase 0 formal closure remains pending)
- **Date:** 2026-12-08
- **Base revision:** `upstream/main` (`8e91af9b4ca7d21386df639bfb838d6ca2829d0e`)
- **Branch:** `chore/Q04-mac-toolchain-qualification`
- **Verdict:** **PARTIALLY QUALIFIED** (local Python 3.12, Node 22, PostgreSQL 16, Docker ARM64, live SeaweedFS S3 ARM64 container smoke test, contract validation, and synthetic mock tests verified; pinned lockfiles/version agreement with Developer A, Spectral contract error / `npm audit` disposition, and owner CI billing/settings confirmation remain open)

## 1. Host & Runtime Inventory (Global Defaults Preserved)

| Component | Baseline Target | Verified Local Environment | Isolation Method | Status |
|---|---|---|---|---|
| OS & CPU | Native Apple Silicon ARM64 | `macOS 26.6.2` (`Build 25G83`), Darwin `25.6.0`, Apple M4 (`arm64`), Rosetta 2 installed | Native `arm64` | PASS |
| Shell & Git | POSIX `sh` / `zsh`, Git | `/bin/zsh` (`zsh 5.9`), `git 2.50.1 (Apple Git-155)`; `pwsh` and `gh` not installed | `origin` = `MohdGhouse04/LIBOTIX.git`, `upstream` = `SSOHEB/LIBOTIX.git` | PASS |
| Python | `3.12.x` | `Python 3.12.4` (`/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12`, `arm64`); Miniconda `3.13.12` untouched | Project-local `.venv/` (gitignored) | PASS |
| Node.js | `22.x` | `Node v22.23.5` / `npm 10.9.9` (`node-v22.23.5-darwin-arm64.tar.gz`, SHA-256 `e7131995759b61a0170b646010d2ad35a5d37b4cb0d471f3e8317eac6f742f3d`); global Node `v26.13.1` untouched | Project-local `.local/node22/` (gitignored) | PASS (with `EBADENGINE` note below) |
| PostgreSQL (`CT-04`) | `16.x` | `PostgreSQL 16.16 (Homebrew)` on `aarch64-apple-darwin25.6.0`, `127.0.0.1:5432` | Isolated DB `libotix_dev` | PASS |
| Docker (`CT-04`/`CT-05` dev) | Docker Desktop ARM64 | Docker Engine `29.9.3`, Docker Compose `v5.7.0`, Buildx `v0.38.1`, `OSType=linux`, `Arch=aarch64`, `Driver=overlayfs` | `desktop-linux` context | PASS (dev only; **not** `CT-06` sandbox qualification) |
| Artifact Store (`CT-05`) | S3-compatible dev store | `chrislusf/seaweedfs@sha256:ac75168c58bd25cb9a01ae7e41647373c53a20894ed5696f3aa2d17f12a29e6f` (`30GB 4.57 7ccf7eddd linux arm64`) | Ephemeral container (`--rm`) on `127.0.0.1:18333` | PASS (live S3 smoke test) |

## 2. Installed Python `.venv` Dependencies

Installed into `.venv/` (`Python 3.12.4`, `pip 26.3`; `.venv/bin/pip check` reports `No broken requirements found`) from `reference/api/requirements-dev.txt` plus Phase 4 control-plane/lint/type/audit packages:

- **Core / API / Test:** `fastapi==0.165.2`, `starlette==1.10.0`, `uvicorn==0.56.0`, `pydantic==2.14.4`, `pydantic-settings==2.16.4`, `httpx==0.29.0`, `PyYAML==6.0.4`, `jsonschema==4.26.0`, `pytest==9.2.0`, `pytest-asyncio==1.5.0`, `openapi-spec-validator==0.9.0`, `opentelemetry-api==1.46.1`
- **PostgreSQL (`CT-04`):** `SQLAlchemy==2.1.10`, `alembic==1.20.1` (`alembic 1.20.1` CLI verified), `psycopg==3.3.9`, `psycopg-binary==3.3.9`
- **Lint / Type / Security:** `ruff==0.17.6`, `pyright==1.1.414`, `pip-audit==2.10.1` (`No known vulnerabilities found`)

<details>
<summary>Full `.venv/bin/pip freeze` (70 packages, excluding pip)</summary>

```text
alembic==1.20.1
annotated-doc==0.0.7
annotated-types==0.8.0
anyio==4.16.0
attrs==26.1.0
boolean.py==5.0
CacheControl==0.15.0
certifi==2026.11.20
charset-normalizer==3.5.3
click==8.5.1
cyclonedx-python-lib==11.14.0
defusedxml==0.7.1
fastapi==0.165.2
filelock==4.3.3
h11==0.16.0
httpcore==1.0.9
httpx==0.29.0
idna==3.21
iniconfig==2.3.1
jsonschema==4.26.0
jsonschema-path==0.5.0
jsonschema-specifications==2025.9.1
lazy-object-proxy==1.13.0
license-expression==30.4.4
Mako==1.4.3
markdown-it-py==4.3.0
MarkupSafe==3.0.4
mdurl==0.1.2
msgpack==1.2.4
nodeenv==1.12.0
openapi-schema-validator==0.9.0
openapi-spec-validator==0.9.0
opentelemetry-api==1.46.1
packageurl-python==0.17.6
packaging==26.4
pathable==0.6.0
pip-requirements-parser==32.0.1
pip_api==0.0.35
pip_audit==2.10.1
platformdirs==4.14.9
pluggy==1.7.0
psycopg==3.3.9
psycopg-binary==3.3.9
py-serializable==2.2.0
pydantic==2.14.4
pydantic-settings==2.16.4
pydantic_core==2.50.5
Pygments==2.21.0
pyparsing==3.3.3
pyright==1.1.414
pytest==9.2.0
pytest-asyncio==1.5.0
python-dotenv==1.2.4
PyYAML==6.0.4
referencing==0.37.0
requests==2.34.2
rfc3339-validator==0.1.4
rich==15.0.0
rpds-py==2026.9.1
ruff==0.17.6
six==1.17.0
sortedcontainers==2.4.0
SQLAlchemy==2.1.10
starlette==1.10.0
tomli==2.5.0
tomli_w==1.2.0
typing-inspection==0.4.5
typing_extensions==4.16.0
urllib3==2.8.0
uvicorn==0.56.0
```

</details>

## 3. Commands Executed & Observed Results

| Check / Area | Command (cwd: repo root) | Exit | Result & Observations |
|---|---|---:|---|
| Structural contract validation | `.venv/bin/python reference/api/tests/validate_contracts.py` | `0` | **PASS**: 64 `openapi.yaml` + 5 `supervisor.openapi.yaml` ops (69 unique HTTP ops), 45 FR/AT mappings, auth matrix parity, 9 event schemas + AsyncAPI parity, `ai-gateway.json` (15 defs), `domain-contracts.json` (90 defs), negative checks, 1,215 example validations |
| OpenAPI 3.1 spec validation | `.venv/bin/openapi-spec-validator reference/api/contracts/openapi.yaml` & `supervisor.openapi.yaml` | `0` | **PASS**: Both specs `OK` |
| Synthetic mock tests | `.venv/bin/python -m pytest -q reference/api/tests/test_mock.py` | `0` | **PASS**: `6 passed` in `0.42s` (synthetic-only; `StarletteDeprecationWarning` on `httpx` and `pytest-asyncio` unset loop-scope warning) |
| Shell wrapper (`.venv` active or unactivated) | `sh scripts/verify.sh`, `bash scripts/verify.sh`, `zsh scripts/verify.sh`, `env -i PATH="/usr/bin:/bin" sh scripts/verify.sh`, and `source .venv/bin/activate && sh scripts/verify.sh` | `0` | **PASS**: Updated `scripts/verify.sh` resolves `$VIRTUAL_ENV`, `.venv/bin/python`, `.venv/Scripts/python.exe`, `python`, or `python3` cleanly without requiring manual activation |
| Python dependency & CLI checks | `.venv/bin/pip check && .venv/bin/alembic --version` | `0` | **PASS**: `No broken requirements found`; `alembic 1.20.1` |
| Python lint (`ruff`) | `.venv/bin/ruff check reference/api` | `1` | Tool works (`ruff 0.17.6`); flags 7 pre-existing style/lint issues (`I001`, `BLE001`, `FURB167`, `F401`) in existing `reference/api` scripts (not modified in Q04) |
| Python format (`ruff`) | `.venv/bin/ruff format --check reference/api` | `1` | Tool works (`ruff 0.17.6`); flags 3 pre-existing unformatted files (`app.py`, `test_mock.py`, `validate_contracts.py`; 4 files already formatted) |
| Python types (`pyright`) | `.venv/bin/pyright reference/api/mock/app.py reference/api/tests/validate_contracts.py reference/api/tests/test_mock.py` | `1` | Tool works (`pyright 1.1.414`); flags 2 `reportOptionalSubscript` errors in `reference/api/mock/app.py:77` (`validate_contracts.py` & `test_mock.py`: 0 errors) |
| Python CVE scan | `.venv/bin/pip-audit --path .venv/lib/python3.12/site-packages --skip-editable` | `0` | **PASS**: `No known vulnerabilities found` |
| Node 22 `npm install` | `PATH="$PWD/.local/node22/bin:$PATH" npm --prefix reference/api install` | `0` | Installed in `reference/api/node_modules/` (lockfile not committed pending audit review); `npm warn EBADENGINE`: `@asyncapi/bundler@1.0.1` declares `node >= 24` under `v22.23.5` |
| Spectral lint (`npm run lint`) | `PATH="$PWD/.local/node22/bin:$PATH" npm --prefix reference/api run lint` | `1` | **FAIL**: 73 problems (`1 error, 72 warnings`). Error: `array-items` at `reference/api/contracts/openapi.yaml:6185:35` (`ExperimentArm.allOf[0].else.properties.registered_predicates` has `maxItems: 0` without `items`) |
| AsyncAPI validate | `PATH="$PWD/.local/node22/bin:$PATH" npm --prefix reference/api run async:validate` | `0` | **PASS**: 0 errors, 0 warnings, 1 info (`asyncapi-latest-version` 3.0.0 vs 3.1.0) |
| OpenAPI TS types | `PATH="$PWD/.local/node22/bin:$PATH" npm --prefix reference/api run types` | `0` | **PASS**: `openapi-typescript 7.13.0` generated types in `84.1ms` (generated file cleaned up) |
| Node dependency audit | Scratch `package-lock.json` (`npm install --package-lock-only` + `npm audit --audit-level=moderate`) | `1` | Reports `87 vulnerabilities (4 low, 54 moderate, 19 high, 10 critical)` across `1,652` packages in `@stoplight/*`/`@asyncapi/cli` devDependencies (`reference/api` directly returns `ENOLOCK` while lockfile is withheld) |
| PostgreSQL 16 connectivity & TX | `.venv/bin/python` via `SQLAlchemy 2.1.10` + `psycopg 3.3.9` on `127.0.0.1:5432/libotix_dev` | `0` | **PASS**: `PostgreSQL 16.16` accepting connections; verified commit, exception rollback, and concurrent `SELECT ... FOR UPDATE SKIP LOCKED` across two sessions (`c1=1, c2=2, count=2`); temporary table dropped |
| Docker ARM64 containers | `docker run --rm --platform linux/arm64 alpine:3.21 uname -a` & `postgres:16 postgres --version` | `0` | **PASS**: `aarch64 Linux` (`7.0.14-linuxkit`), `PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1)` (`arm64` digest `sha256:ce81150802644ddfac1db4da9e63be6f2a3818aa6ee98a7a28838aeea65dc37a`) |
| SeaweedFS S3 ARM64 smoke test (`CT-05`) | `docker run -d --rm --platform linux/arm64 -p 127.0.0.1:18333:8333 chrislusf/seaweedfs:latest server -filer -s3 -s3.port=8333 -ip.bind=0.0.0.0` + `httpx` smoke check | `0` | **PASS**: `chrislusf/seaweedfs@sha256:ac75168c58bd25cb9a01ae7e41647373c53a20894ed5696f3aa2d17f12a29e6f` (`30GB 4.57 linux arm64`): bucket create (`200`), object PUT (`200`), HEAD (`200`), GET (`200`) + SHA-256 match, DELETE object (`204`), DELETE bucket (`204`), post-delete `404`; container stopped & removed cleanly |
| GitHub repo & Actions API | `curl -sS https://api.github.com/repos/{SSOHEB,MohdGhouse04}/LIBOTIX` & `.../SSOHEB/LIBOTIX/actions/workflows` | `0` | Both repos `HTTP 200`, `private: False`, `visibility: 'public'`, `default_branch: 'main'`; `actions/workflows` `total_count: 0` (no active workflow in `.github/workflows/`); `pulls`: `[]` |

## 4. Cross-Platform Compatibility & CI Entitlement

- **MacBook (`arm64`) vs Windows (`scripts/verify.sh` vs `scripts/verify.ps1`):**
  - `scripts/verify.sh` (`ASCII text`, LF line endings, mode `0644`) now checks `$VIRTUAL_ENV`, `.venv/bin/python`, `.venv/Scripts/python.exe`, `python`, and `python3` in order, so it passes on macOS under POSIX `sh`, `bash`, and `zsh` both with and without `.venv` activated (as well as with a minimal `PATH=/usr/bin:/bin`).
  - `scripts/verify.ps1` (`ASCII text`, LF line endings) requires PowerShell (`pwsh` is not installed on B’s Mac).
  - Neither wrapper yet invokes `ruff`, `pyright`, `openapi-spec-validator`, or `reference/api` npm scripts.
- **CI vs Local Version Alignment:**
  - `reference/api/ci/contract-checks.yml` (template only; `.github/workflows/` has `0` active workflows) targets `ubuntu-latest` (`x86_64`), `python-version: '3.12'`, and `node-version: '22'`.
  - Docker containers for OCI Always Free Ampere A1 (`arm64`) match B’s `arm64` Mac natively; multi-arch (`linux/amd64` + `linux/arm64`) digests are needed for Windows/CI `x86_64` parity.
- **GitHub Actions Free Entitlement:**
  - Public visibility is verified for both `SSOHEB/LIBOTIX` and `MohdGhouse04/LIBOTIX`, which makes standard `ubuntu-latest` runners eligible for GitHub’s free public-repo tier (`actions/workflows` currently `total_count: 0`).
  - **Owner verification still required:** billing settings, `$0` spending limit confirmation, Actions enablement, and branch protection on `SSOHEB/LIBOTIX` are not accessible via unauthenticated API.

## 5. Offline Reproduction Steps (Developer B Mac)

```sh
cd /Users/mohdghouse/LIBOTIX
# 1. Python 3.12 isolated environment
/Library/Frameworks/Python.framework/Versions/3.12/bin/python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r reference/api/requirements-dev.txt openapi-spec-validator sqlalchemy alembic "psycopg[binary]" pytest-asyncio ruff pyright pip-audit

# 2. Run repository contract & synthetic mock checks
sh scripts/verify.sh
openapi-spec-validator reference/api/contracts/openapi.yaml
openapi-spec-validator reference/api/contracts/supervisor.openapi.yaml

# 3. Project-local Node 22 contract checks (using SHA-256 verified .local/node22)
PATH="$PWD/.local/node22/bin:$PATH" npm --prefix reference/api run async:validate
PATH="$PWD/.local/node22/bin:$PATH" npm --prefix reference/api run types
# Note: `npm run lint` currently fails on openapi.yaml:6185:35 (`array-items`)
```

## 6. Open Decisions Needed with Developer A & Owner to Close Q04

1. Agree exact pinned Python lockfile (`requirements-dev.txt` / `pyproject.toml`) and CI/local Python `3.12` target (plus Phase 4 app/web package pins such as `langgraph`, `boto3`, `react`, `vite`, `eslint`, `prettier`, `playwright`).
2. Per owner/Developer B decision (2026-12-08), keep Node `22.23.5` and `reference/api/package.json` unchanged on this branch; resolve `reference/api/package.json` (`@asyncapi/bundler` `node >= 24` warning under Node `22`, `npm audit` 87 advisories), `openapi.yaml:6185:35` Spectral `array-items` error, and `reference/api/package-lock.json` in a separate approved PR with Developer A.
3. Owner confirmation of GitHub Actions settings / `$0` spend cap on `SSOHEB/LIBOTIX` and formal Phase 0 closure (`B01`–`B04`), plus Windows `scripts/verify.ps1` parity check with Developer A.

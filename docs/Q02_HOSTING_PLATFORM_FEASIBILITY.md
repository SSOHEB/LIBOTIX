# Q02 — Zero-Cost Hosting and Platform Feasibility Record (Developer B)

- **Work package:** `Q02` (Phase 1 — Qualification, authorized after Phase 0 owner closure)
- **Date:** 2026-12-08
- **Base revision:** `upstream/main` (`ff30a3859c0053ee434353a7f0b6dd4092ae82b8`, PR `#2` merge commit; synced via `git merge --ff-only` from `7c45e55`)
- **Branch:** `chore/b-q02-local-delivery` (preserving `chore/b-Q02-hosting-feasibility` `5988adf` as historical OCI qualification record)
- **Verdict:** **PARTIAL (`PARTIALLY QUALIFIED — LOCAL INFRASTRUCTURE ONLY / CLOUD DEFERRED`)** — Under the owner-reviewed P02 direction recorded in [P02_JOINT_REVIEW_D1_D8.md](P02_JOINT_REVIEW_D1_D8.md) (§6), `PostgreSQL 16`, `SeaweedFS` private S3-compatible storage, and `boto3` are selected for local control-plane delivery under Developer B ownership; cloud OCI qualification and cloud deployment remain **DEFERRED (NOT PASSED)**; and `Q03` separate Linux/`gVisor` execution isolation remains an unverified **Developer A-owned** prerequisite. Planning approval is **not** technical qualification evidence; historical OCI account-block evidence (`BLOCKED — DESIGNATED ACCOUNT ACCESS UNAVAILABLE`) is preserved unchanged in Sections 1–4.

> **Evidence boundary:** This record strictly separates **actual account/live-host evidence** (none authorized or executed in this session), **public vendor documentation** (desk-checked 2026-12-08), **local development-host checks** (MacBook M4 `arm64`, PostgreSQL `16.16`, Docker Desktop `29.9.3`), and **design assumptions/estimates** (`docs/04-technology/`, `docs/07-infrastructure/`, `reference/infrastructure/policy/`). Mac Docker Desktop (`Linux 7.0.14-linuxkit`, `runc`-only) does **not** qualify `CT-06` or replace Developer A's `Q03` Linux/gVisor isolation tests.

---

## 1. Compatibility Matrix Summary

| # | Capability | Primary Candidate | Verdict | Key Constraint / Gap |
|---:|---|---|---|---|
| 1 | Actual account eligibility | OCI Always Free / existing Linux hardware / GitHub free public repo | **BLOCKED** | **`BLOCKED — DESIGNATED ACCOUNT ACCESS UNAVAILABLE`**: `~/.oci`, `oci` CLI, `OCI_*` env vars, and authenticated Chrome DevTools session (`DevToolsActivePort` `ENOENT`) all absent; GitHub `public` & Actions runs (`48090890146`, `48092845292`, `48092900119`) verified |
| 2 | Region & SKU availability | OCI `VM.Standard.A1.Flex` (home region) | **NOT VERIFIED** | Public docs confirm A1 in home region only; actual regional A1 capacity/allocation shortage unverified without account access |
| 3 | CPU architecture compatibility | `aarch64` (`arm64`) pilot vs `x86_64` CI | **PARTIALLY QUALIFIED** | Dev B Mac (`arm64` + Rosetta `amd64`) & Docker multi-arch verified locally; OCI A1 vs `ubuntu-latest` (`x86_64`) wheel/sandbox parity awaits `Q03` Linux host |
| 4 | Capacity & resource limits | 2 × `1 OCPU / 6 GB` (`1,500 OCPU-h`, `9,000 GB-h/mo`), `200 GB` block | **PARTIALLY QUALIFIED** | `capacity.py` `base` (`1,488 OCPU-h`, `8,928 GB-h`, `150 GB` block, `14 GB` obj) fits; `12 OCPU-h` / `72 GB-h` headroom only; 7-day idle reclaim risk; `high`/`spike` exceed limits |
| 5 | PostgreSQL hosting & compatibility | Self-hosted PostgreSQL `16` on VM1 (`CT-04`) | **PARTIALLY QUALIFIED** | Local `16.16` (`SQLAlchemy 2.1.10`, `psycopg 3.3.9`) passes; local `ssl=off` (deployed `NF-07` requires TLS 5432 + `FORCE RLS`/non-owner roles + VM1 RAM contention unmeasured) |
| 6 | Private S3-compatible artifact storage | OCI Object Storage Always Free (SeaweedFS local/existing HW fallback) | **PARTIALLY QUALIFIED** | Local `chrislusf/seaweedfs` `4.57` (`linux/arm64`) S3 smoke test passes; OCI Always Free `20 GB` combined (`10 GB`/tier in trial/paid) & `50,000 req/mo` unverified on real account |
| 7 | Network egress restrictions & limits | OCI VCN + `NF-01`–`NF-15` default deny (`10 TB/mo` free egress) | **PARTIALLY QUALIFIED** | Public docs list `10 TB/mo` outbound; live outbound DNS+TLS 1.3 to `api.github.com`, `github.com`, `pypi.org`, `acme-v02.api.letsencrypt.org` verified; OCI VCN rules & `NF-14` sandbox egress denial require live `Q03` Linux host |
| 8 | TLS feasibility | Reverse proxy + Let's Encrypt `shortlived` 6-day IP cert (or free DNS) | **PARTIALLY QUALIFIED** | Live ACME v2 `/directory` (`200`) confirms `"shortlived"` profile; `nginx:alpine` TLS 1.3 local termination verified; `caddy`/`certbot` & live port 80/443 ACME challenge not tested |
| 9 | GitHub webhook delivery feasibility | `CT-02` `HTTPS 443` receiver (`NF-02`) + durable intake | **PARTIALLY QUALIFIED** | TLS 1.3 Nginx → `mock/app.py` webhook (`POST /api/v1/webhooks/github`) responded `202` in `2.3 ms` (`< 10s` limit); real GitHub → public endpoint delivery not tested |
| 10 | Server-Sent Events (SSE) compatibility | REST + SSE (`Last-Event-ID` replay) + polling fallback | **PARTIALLY QUALIFIED** | TLS 1.3 Nginx (`proxy_buffering off`) → Uvicorn SSE (`200`, `15.3 ms`, `Last-Event-ID: 2` → `id: 3, 4`) verified locally; Cloudflare Quick Tunnels **disqualified** (no SSE); ngrok Free limited |
| 11 | Backup & restore feasibility | Daily `pg_dump -Fc` + encrypted bundle + independent offline copy | **PARTIALLY QUALIFIED** | Local `pg_dump -Fc`/`pg_restore` + AES-256-CBC PBKDF2 encrypt/decrypt + SHA-256 (`18.7 ms`) verified; independent backup hardware, key custody, deletion-ledger replay, and 30m RTO drill unverified |

---

## 2. Detailed Evidence per Capability (Items 1–11)

### 1. Actual Account Eligibility
- **Provider & Service:** Oracle Cloud Infrastructure (OCI) Free Tier / Always Free-only; candidate fallback: owner/team existing separate Linux hardware; CI: GitHub public-repo free tier (`SSOHEB/LIBOTIX`).
- **Free-Tier Eligibility & Limitations:** Hard constraint is `₹0` incremental cash (`R1-01`). OCI signup requires mandatory credit/debit card verification (temporary authorization hold, not a charge, dropped in 3–5 business days per OCI public docs; no automatic billing unless upgraded to Pay As You Go). Paying/upgrading or relying on expiring Free Trial credits is prohibited (`P4-ADR-10`). GitHub Actions free public runner eligibility applies only to public repos (`SSOHEB/LIBOTIX` confirmed `public`).
- **Region & SKU:** Tenancy home region required for Always Free compute/block; account not created/verified.
- **Supported Architecture:** OCI Ampere A1 (`aarch64`) / existing team hardware (`arm64` or `x86_64`).
- **Capacity & Quotas:** `pilot-profile.json` records `free_only_account_verified: false`, `network_and_provider_terms_verified: false`, `incremental_cash_cap: 0`.
- **Relevant Technical Compatibility:** Without an active verified account, `oci` CLI checks, home-region selection, and zero-charge guardrails cannot be verified.
- **Evidence Source & Verification Date:** OCI Free Tier Signup FAQ, Budgets, & Free Tier docs (`docs.oracle.com` via web search, 2026-12-08 — **documentation-only**); `reference/infrastructure/policy/pilot-profile.json`; local host & browser-session checks (`2026-12-08`); `curl -sS https://api.github.com/repos/SSOHEB/LIBOTIX` (`2026-12-08`).
- **Billing Safeguards & Upgrade Risks (Documentation-Only vs Account-Specific):**
  - Public OCI documentation confirms Free Trial promotional credits ($300 / 30 days) vs permanent Always Free resources vs Pay As You Go (PAYG). Upgrading to PAYG enables automatic billing above Always Free thresholds (and trial-created resources exceeding free caps incur PAYG charges).
  - **OCI Budgets are NOT hard spending limits:** `Billing & Cost Management > Budgets` only emit monitoring alerts; physical provisioning caps require **Compartment Quotas** and **Service Limits** alongside keeping the tenancy strictly **Always Free-only** (never PAYG).
  - Account-specific status (`Always Free-only` vs `Free Trial` vs `PAYG`), card-verification state, Compartment Quotas, Service Limits, and Budget alert configuration are **NOT VERIFIED** because no OCI account session/CLI is available.
- **Exact Commands & Results:**
  - `test -d ~/.oci && echo "OCI_CONFIG_DIR_PRESENT" || echo "OCI_CONFIG_DIR_ABSENT"; which oci || echo "OCI_CLI_ABSENT"` → `OCI_CONFIG_DIR_ABSENT`, `oci not found`, `OCI_CLI_ABSENT` (2026-12-08).
  - `env | grep -i '^OCI_' | cut -d= -f1` → empty (zero `OCI_*` env vars configured).
  - `which oci tofu terraform` → `oci not found`, `tofu not found`, `terraform not found` (2026-12-08).
  - Chrome DevTools session check (`browser` subagent, `2026-12-08T15:51Z`) → `CHROME_UNAVAILABLE` (`DevToolsActivePort` `ENOENT` at `/Users/mohdghouse/Library/Application Support/Google/Chrome/DevToolsActivePort`).
  - `curl -sS https://api.github.com/repos/SSOHEB/LIBOTIX` → `HTTP 200`, `"private": false`, `"visibility": "public"`, `"default_branch": "main"`.
  - `curl -sS https://api.github.com/repos/SSOHEB/LIBOTIX/actions/workflows` & `.../runs` → `2` active workflows (`q04-trusted-ci.yml`, `secret-indicators.yml`); `3` completed `success` runs (`48092900119`, `48092845292`, `48090890146`).
- **Status:** **`BLOCKED — DESIGNATED ACCOUNT ACCESS UNAVAILABLE`** (GitHub repo public visibility and live Actions runner execution **VERIFIED**; GitHub billing/`$0` cap requires owner console confirmation; OCI account eligibility, billing safeguards, home-region tenancy verification, and owner card-hold/existing-hardware decision **BLOCKED** — requires owner to configure an authenticated `oci` CLI profile / authorized session or grant read-only OCI Console inspection without exposing secrets in chat/Git).

### 2. Region and SKU Availability
- **Provider & Service:** OCI Compute (`VM.Standard.A1.Flex`), OCI Block Volume, OCI Object Storage.
- **Free-Tier Eligibility & Limitations:** Always Free `VM.Standard.A1.Flex` and Always Free block storage are strictly scoped to the tenancy's designated **home region**. Community/phase-4 desk notes flag periodic `Out of host capacity` / allocation shortages in popular regions for Always Free A1 shapes.
- **Region & SKU:** Proposed SKU: `VM.Standard.A1.Flex` (`2` OCPUs, `12 GB` RAM split across two `1 OCPU / 6 GB` VMs); home region **TBD** (not selected or verified).
- **Supported Architecture:** Ampere Altra `aarch64` (`arm64`).
- **Capacity & Quotas:** Two `1 OCPU / 6 GB` VMs consume all `2` OCPUs and `12 GB` RAM Always Free allocation (zero cloud headroom for a third staging VM).
- **Relevant Technical Compatibility:** Single-region pilot only; loss of region has no failover (`NFR-10` excludes region-wide disaster).
- **Evidence Source & Verification Date:** OCI Always Free Resources docs (`docs.oracle.com` via web search, 2026-12-08); `docs/04-technology/LIBOTIX_Phase4_Technology_Selection_and_ADRs_v0.1.md` §3.
- **Exact Commands & Results:** No OCI API/CLI availability query executed (external account access not authorized).
- **Status:** **NOT VERIFIED** (public SKU rules reviewed; actual home-region A1 availability unverified).

### 3. CPU Architecture Compatibility
- **Provider & Service:** Local Dev (`Apple M4 arm64`), CI (`GitHub Actions ubuntu-latest x86_64`), Candidate Pilot (`OCI Ampere A1 arm64`).
- **Free-Tier Eligibility & Limitations:** GitHub standard public runners are `x86_64` free for public repos; OCI Always Free A1 is `arm64`; OCI Always Free `VM.Standard.E2.1.Micro` (`x86_64`, `1 GB` RAM) is insufficient for Libotix's `1 vCPU / 2 GiB` sandbox job + control plane.
- **Region & SKU:** Local Mac (`Apple M4`, 10 cores, 16 GiB RAM, `macOS 26.6.2`); Docker Desktop `29.9.3` (`Linux 7.0.14-linuxkit aarch64`); OCI candidate `VM.Standard.A1.Flex` (`aarch64`).
- **Supported Architecture:** `arm64` / `aarch64` native (Mac & OCI A1) and `x86_64` via Rosetta/QEMU emulation on Mac Docker Desktop (`linux/amd64`) and native `x86_64` in CI.
- **Capacity & Quotas:** Local Mac has `10` CPU / `16 GiB` RAM; OCI VM1 and VM2 each have `1` OCPU / `6 GB` RAM.
- **Relevant Technical Compatibility:** Python `3.12.4`, Node `v22.23.5`, PostgreSQL `16.16`, `alpine:3.21`, `postgres:16`, and `chrislusf/seaweedfs:4.57` all run natively on `linux/arm64` / `darwin-arm64`. Multi-arch OCI container digests (`linux/arm64` + `linux/amd64`) and wheel compatibility checks are required for CI (`x86_64`) vs pilot (`arm64`) parity (`R1-05`).
- **Evidence Source & Verification Date:** Local host inspection (2026-12-08).
- **Exact Commands & Results:**
  - `sw_vers && sysctl -n hw.memsize machdep.cpu.brand_string hw.ncpu` → `macOS 26.6.2 (25G83)`, `17179869184` (`16 GiB`), `Apple M4`, `10`.
  - `docker run --rm --platform linux/arm64 alpine:3.21 sh -c 'uname -srm && stat -fc %T /sys/fs/cgroup'` → `Linux 7.0.14-linuxkit aarch64` (cgroup v2 verified via `docker info`: `CgroupVersion=2`).
  - `docker run --rm --platform linux/amd64 alpine:3.21 uname -srm` → `Linux 7.0.14-linuxkit x86_64` (emulation functional on Mac; not pilot hardware).
- **Status:** **PARTIALLY QUALIFIED** (Mac `arm64` + Docker multi-arch **VERIFIED**; real OCI `VM.Standard.A1.Flex` Linux runtime and `x86_64` target-repo equivalence **NOT VERIFIED**).

### 4. Capacity and Resource Limits
- **Provider & Service:** OCI Always Free Compute (`VM.Standard.A1.Flex`), Block Volume, Object Storage, and Pilot Admission Envelope (`R1-01`).
- **Free-Tier Eligibility & Limitations:**
  - Compute: `2` A1 OCPUs, `12 GB` RAM total; `1,500 OCPU-hours` and `9,000 GB-hours` per month. Two always-on `1 OCPU / 6 GB` VMs in a 31-day month consume `1,488 OCPU-hours` (`99.2%`, `12` OCPU-h margin) and `8,928 GB-hours` (`99.2%`, `72` GB-h margin).
  - **Idle Reclamation Risk:** OCI public docs state Always Free compute instances may be stopped and reclaimed if **all three** occur concurrently over a **7-day period**: 95th-percentile CPU `< 20%`, network `< 20%`, and (for A1) memory `< 20%`. R1 prohibits manufacturing fake load to evade reclamation.
  - Block Volume: `200 GB` total combined Boot + Block (`50 GB` VM1 boot + `50 GB` VM1 data + `50 GB` VM2 boot = `150 GB`, leaving `50 GB` unallocated). Max `5` volume backups.
  - Admission limits (`R1-01` / `pilot-profile.json`): `1` active investigation, `1` execution job globally, `10` pending cases max, `10` concurrent interactive users.
- **Region & SKU:** Home region, `VM.Standard.A1.Flex` + OCI Block Volume.
- **Supported Architecture:** `aarch64` (`arm64`).
- **Capacity & Quotas:** Offline arithmetic check in `reference/infrastructure/policy/capacity.py`:
  - `base` (`4` cases/day, `34k` tokens/case, `14 GB` objects, `20,000` reqs/mo): `within_estimated_limits: true`, `violations: []`.
  - `high` (`6` cases/day, `18 GB` objects, `40,000` reqs/mo): `within_estimated_limits: false`, `violations: ["model_tokens_day_planning"]` (`204,000 > 160,000`).
  - `spike` (`10` cases/day, `44k` tokens/case, `24 GB` objects, `60,000` reqs/mo): `within_estimated_limits: false`, `violations: ["object_gb", "object_requests_month", "model_tokens_day_planning"]`.
- **Relevant Technical Compatibility:** Note discrepancy between `capacity.py` and historical `reference/infrastructure/policy/scenario-results.txt` (latter includes `model_tokens_case_illustrative`, while `capacity.py` evaluates `model_tokens_day_planning` only); `capacity.py` explicitly reports `account_checks_recorded: false` and `release_authorized: false`.
- **Evidence Source & Verification Date:** `docs.oracle.com` Always Free & Idle Reclamation docs (2026-12-08); `reference/infrastructure/policy/capacity.py` executed 2026-12-08.
- **Exact Commands & Results:** `.venv/bin/python reference/infrastructure/policy/capacity.py` → exit `0` (`base` within limits; `high` and `spike` violate limits as above).
- **Status:** **PARTIALLY QUALIFIED** (offline arithmetic **VERIFIED**; real VM1/VM2 memory/CPU saturation and idle-reclamation exposure **NOT VERIFIED**).

### 5. PostgreSQL Hosting and Compatibility
- **Provider & Service:** Self-hosted PostgreSQL `16` (`CT-04`) on trusted control-plane VM1 (`1 OCPU / 6 GB` RAM, `50 GB` data block volume). Managed free DBs (Supabase/Neon) rejected by `P4-ADR-05` unless restore/retention/pause gates pass.
- **Free-Tier Eligibility & Limitations:** OSS PostgreSQL (`$0` license), running inside VM1's free compute/block envelope.
- **Region & SKU:** Co-located on VM1 (`VM.Standard.A1.Flex`, `1 OCPU / 6 GB`), sharing RAM/CPU with `CT-01` static assets, `CT-02` FastAPI/Uvicorn, `CT-03` investigation worker, reverse proxy, and OSS telemetry (`5 GB` cap).
- **Supported Architecture:** `aarch64` (`linux/arm64` official `postgres:16` digest verified in `Q04`; Homebrew `aarch64-apple-darwin25.6.0` `16.16` local).
- **Capacity & Quotas:** `50 GB` additional block volume (`150 GB` total used of `200 GB`); VM1 `6 GB` RAM must bound PostgreSQL `shared_buffers` / `work_mem` / connection pool sizes (`NFR-05`: `5 reads/s`, `10` interactive users, durable `SKIP LOCKED` queue).
- **Relevant Technical Compatibility:**
  - `SQLAlchemy 2.1.10`, `alembic 1.20.1`, `psycopg 3.3.9` compatible with PostgreSQL `16.16`.
  - **TLS gap (`NF-07`):** Local Homebrew PostgreSQL `16.16` reports `ssl=off`. Deployed `NF-07` requires PostgreSQL TLS (`5432`) on private network plus separate non-owner/non-superuser runtime DB roles (`NO BYPASSRLS`, `FORCE RLS` evaluation per `SEC-03`).
- **Evidence Source & Verification Date:** Local PostgreSQL `16.16` probe (2026-12-08); `Q04` records.
- **Exact Commands & Results:** Python probe on `127.0.0.1:5432/libotix_dev` → `ssl=off | ... | version=PostgreSQL 16.16 (Homebrew) on aarch64-apple-darwin25.6.0...` (exit `0`).
- **Status:** **PARTIALLY QUALIFIED** (local engine/driver/transaction compatibility **VERIFIED**; `NF-07` PostgreSQL TLS, non-owner RLS roles, and VM1 `6 GB` RAM co-tenancy load **NOT VERIFIED**).

### 6. Private S3-Compatible Artifact Storage
- **Provider & Service:** Primary candidate: OCI Object Storage (S3-compatible API); fallback: self-hosted SeaweedFS S3 on approved existing hardware (`P4-ADR-07`).
- **Free-Tier Eligibility & Limitations:** OCI public docs distinguish:
  - **Always Free-only accounts:** **20 GB total** combined across Standard, Infrequent Access, and Archive tiers + **50,000 Object Storage API requests/month**.
  - **Free Trial / paid accounts:** **10 GB** Standard + **10 GB** Infrequent Access + **10 GB** Archive + **50,000 API requests/month**.
  - Public buckets prohibited (`SEC-09`); no cross-workspace deduplication (`TH-07`); object versioning conditional on hard purge compliance (`NFR-21` `<= 7d`).
- **Region & SKU:** OCI Regional Object Storage (home region); or SeaweedFS (`chrislusf/seaweedfs` OSS Apache-2.0).
- **Supported Architecture:** OCI managed regional service (arch-independent HTTP S3); SeaweedFS `linux/arm64` verified locally.
- **Capacity & Quotas:** Planning assumptions in `pilot-profile.json`: `8 GB` retained artifacts + `4 GB` backup objects + `2 GB` other = `14 GB` (`20,000` reqs/mo) fits `20 GB / 50,000` Always Free limit, **but exceeds `10 GB` Standard tier** if only Standard is used during trial or if `backup_object_gb` shares the same bucket! `spike` (`24 GB`, `60,000` reqs/mo) breaches both caps.
- **Relevant Technical Compatibility:** Live local `chrislusf/seaweedfs@sha256:ac75168c58bd25cb9a01ae7e41647373c53a20894ed5696f3aa2d17f12a29e6f` (`30GB 4.57 linux arm64`) S3 API smoke test passed in `Q04`. OCI Object Storage requires Customer Secret Keys (S3 compatibility credentials) scoped separately from control credentials (`R1-06`).
- **Evidence Source & Verification Date:** `docs.oracle.com` Object Storage Always Free docs (2026-12-08); `Q04` live SeaweedFS S3 test (`2026-12-08`).
- **Exact Commands & Results:** `Q04` SeaweedFS S3 test: `create=200, put=200, head=200, get=200, del_obj=204, del_bkt=204, gone=404` (exit `0`). OCI Object Storage S3 endpoint and Customer Secret Keys not tested.
- **Status:** **PARTIALLY QUALIFIED** (local SeaweedFS S3 `arm64` **VERIFIED**; OCI Object Storage S3 credentials, `10 GB` Standard vs `20 GB` combined tiering, and `50k req/mo` actual telemetry **NOT VERIFIED**).

### 7. Network Egress Restrictions and Limits
- **Provider & Service:** OCI VCN (Public Subnet + Internet Gateway + Security Lists/NSGs + host `nftables`/`iptables` + egress proxy) enforcing `reference/infrastructure/policy/network-flows.csv` (`NF-01`–`NF-15`).
- **Free-Tier Eligibility & Limitations:** OCI Always Free includes **10 TB/month** free outbound data transfer across tenancy, `1` Always Free Flexible Load Balancer (`10 Mbps` cap) / `1` Flexible NLB, and standard ephemeral/reserved public IPv4 addresses at `$0` (subject to regional tenancy IP quota). Paid NAT Gateways or excess reserved IPs must be avoided.
- **Region & SKU:** Tenancy VCN in home region.
- **Supported Architecture:** Cloud network fabric + Linux kernel `netfilter` (`aarch64` / `x86_64`).
- **Capacity & Quotas:** `10 TB/month` outbound egress; `10 Mbps` if using Always Free Flexible LB (or direct VM1 reverse proxy on Reserved Public IPv4 without LB bottleneck).
- **Relevant Technical Compatibility:**
  - `NF-01`–`NF-08`, `NF-15`: Control plane (`CT-02`/`CT-03`) allowed HTTPS `443` only to GitHub (`OAuth`, read-only App API, no arbitrary redirects), approved PyPI/package registry (`NF-05`), approved model provider (`NF-06`), private PostgreSQL (`NF-07`), private S3 (`NF-08`), and private mTLS `CT-06` (`NF-09`).
  - `NF-14`: Default-deny all unlisted flows; `CT-06` per-attempt sandbox (`NF-10`) has **zero network, zero DNS, zero cloud metadata (`169.254.169.254`)**.
- **Evidence Source & Verification Date:** `docs.oracle.com` VCN/Load Balancer/Outbound Data Transfer docs (2026-12-08); `reference/infrastructure/policy/network-flows.csv`; bounded live DNS/TLS 1.3 egress probe (`2026-12-08T15:36:19Z`).
- **Exact Commands & Results:**
  - Bounded outbound DNS + TLS 1.3 + HTTPS HEAD (`2026-12-08T15:36:19Z`):
    - `api.github.com:443` → `TLSv1.3 TLS_AES_128_GCM_SHA256 (135.1 ms)`, `HEAD https://api.github.com/zen` → `200 (140.4 ms)` (`NF-04`/`NF-15`).
    - `github.com:443` → `TLSv1.3 TLS_AES_128_GCM_SHA256 (81.2 ms)`, `HEAD https://github.com/login/oauth/authorize` → `302 (392.6 ms)` (`NF-03`).
    - `pypi.org:443` → `TLSv1.3 TLS_AES_128_GCM_SHA256 (160.8 ms)`, `HEAD https://pypi.org/simple/` → `200 (167.1 ms)` (`NF-05`).
- **Status:** **PARTIALLY QUALIFIED** (outbound DNS + TLS 1.3 reachability to `NF-03`/`NF-04`/`NF-05`/`NF-15` targets **VERIFIED**; live OCI VCN Security Lists/NSGs and `NF-14` sandbox metadata/DNS block tests require `Q03` Linux host and are **NOT VERIFIED**).

### 8. TLS Feasibility
- **Provider & Service:** Reverse proxy on VM1 (`Nginx` or `Caddy` + `Certbot`) + Let's Encrypt ACME (`shortlived` 6-day IP certificate profile or free subdomain), plus internal private mTLS (`NF-09` between `CT-03` and `CT-06`).
- **Free-Tier Eligibility & Limitations:** `$0` domain constraint (`P4-ADR-11` prohibits purchased domains). Let's Encrypt issues free public IPv4/IPv6 certificates exclusively under the **`shortlived` (160-hour / ~6-day) profile** (`letsencrypt.org`, 2026). Only `http-01` (port 80) or `tls-alpn-01` (port 443) validation is allowed for IP SANs (`dns-01` prohibited; private RFC 1918 IPs prohibited). Automated renewal every ~3 days is mandatory (`Certbot >= 5.3/5.4` or ACME client supporting ACME Profiles).
- **Region & SKU:** VM1 Reserved Public IPv4 (persistent across instance stop/start/recreation within quota) or qualified free DNS name.
- **Supported Architecture:** `arm64` / `x86_64`.
- **Capacity & Quotas:** Let's Encrypt standard rate limits apply; `AL-13` alerts on cert expiry `< 14d` (note: **160-hour 6-day IP certs will constantly trigger `< 14d` if `AL-13` threshold is not adjusted to `< 48h` or renewal-failure alerting for short-lived IP certs!**).
- **Relevant Technical Compatibility:**
  - Live query to Let's Encrypt production ACME v2 directory (`https://acme-v02.api.letsencrypt.org/directory`, `2026-12-08T15:36:19Z`) returned HTTP `200` and actively advertised `"shortlived": "https://letsencrypt.org/docs/profiles#shortlived"` in `meta.profiles`.
  - GitHub OAuth / App remote callback URLs **require `https://`** (`docs.github.com`); verify during OAuth App registration that raw `https://<public-ip>/auth/github/callback` is accepted cleanly alongside Let's Encrypt IP cert chain, or select an eligible free DNS name.
  - Local `OpenSSL 4.1.0` present and `nginx:alpine` (`linux/arm64`) TLS 1.3 termination verified locally with ephemeral self-signed IP-SAN cert; `caddy`/`certbot` not tested locally.
- **Evidence Source & Verification Date:** Live `acme-v02.api.letsencrypt.org/directory` probe (`2026-12-08T15:36:19Z`); `letsencrypt.org` & `docs.github.com` docs (2026-12-08); local `openssl version` & `nginx:alpine` TLS probe.
- **Exact Commands & Results:**
  - `DNS+TLS acme-v02.api.letsencrypt.org:443 -> TLSv1.3 TLS_AES_256_GCM_SHA384 (695.1 ms)` and `GET .../directory -> 200`, `meta.profiles: {"classic": ..., "shortlived": ..., "tlsserver": ...}`.
  - `openssl version` → `OpenSSL 4.1.0 23 Oct 2026`; `which caddy nginx` → `not found` natively (`nginx:alpine` `sha256:7fc0fb4af7bf006aeb31aea88069976060f8f0a0a86b667126742cc17f4e31ae` `linux/arm64` tested via Docker).
- **Status:** **PARTIALLY QUALIFIED** (live ACME `shortlived` profile availability and local TLS 1.3 Nginx termination **VERIFIED**; automated 6-day IP renewal, `AL-13` threshold update, and live public port 80/443 challenge **NOT VERIFIED**).

### 9. GitHub Webhook Delivery Feasibility
- **Provider & Service:** GitHub App webhooks → `CT-02` edge (`HTTPS 443`, `NF-02`).
- **Free-Tier Eligibility & Limitations:** Included free with GitHub Apps on public/authorized repos (`R1-04`).
- **Region & SKU:** Public `HTTPS 443` edge on VM1 (or approved separate ingress).
- **Supported Architecture:** HTTP/TLS endpoint (`arm64` / `x86_64`).
- **Capacity & Quotas:** Pilot target: `50` failure events/day, `20` events/60s burst (`R1-01`). **Strict GitHub limit:** endpoint must complete TLS handshake and return `2XX` within **10 seconds**; GitHub **does not auto-retry** timed-out deliveries (manual/API redelivery within 3 days).
- **Relevant Technical Compatibility:** `CT-02` must read bounded raw body, verify `X-Hub-Signature-256` in constant time (`SEC-06`), persist durable intake receipt before returning `202`/`200`, and offload processing to PostgreSQL queue (`CT-04`) to fit well under `10s` (`NFR-04` target `<= 30s` receipt-to-selectable). Local end-to-end TLS Nginx (`linux/arm64`) → Uvicorn `POST /api/v1/webhooks/github` mock completed in `2.3 ms` (`202`).
- **Evidence Source & Verification Date:** `docs.github.com` Webhook best practices & delivery docs (2026-12-08); `SECURITY.md` `SEC-06`; local TLS Nginx proxy probe (`2026-12-08`).
- **Exact Commands & Results:** `.venv/bin/python .../proxy_sse_probe.py` (`POST https://127.0.0.1:18446/api/v1/webhooks/github` through `nginx:alpine` TLS 1.3 to `uvicorn mock.app:app`) → `TLS+Nginx Webhook mock probe: status=202 dt=2.3ms (<10000ms limit)` (exit `0`). Real GitHub → public endpoint delivery not tested.
- **Status:** **PARTIALLY QUALIFIED** (TLS reverse-proxy webhook hop latency `2.3 ms` **VERIFIED** locally on mock; real GitHub → public HTTPS delivery **NOT VERIFIED**).

### 10. Server-Sent Events (SSE) Compatibility
- **Provider & Service:** `CT-02` FastAPI/Uvicorn REST + SSE (`text/event-stream`) with `Last-Event-ID` replay and polling fallback (`P4-ADR-15`).
- **Free-Tier Eligibility & Limitations:**
  - **Direct VM1 reverse proxy (Nginx/Caddy):** Free OSS; supports SSE when response buffering is explicitly disabled (`proxy_buffering off;`, `proxy_cache off;`, `proxy_http_version 1.1;`, `proxy_set_header Connection "";`, `proxy_read_timeout 300s`).
  - **Cloudflare Quick Tunnels (`trycloudflare.com`):** **DISQUALIFIED** — Cloudflare docs explicitly state Quick Tunnels **do not support SSE**, drop ephemeral URLs on restart, and cap at `200` in-flight requests with no SLA.
  - **ngrok Free:** `1` static dev domain, **`1 GB/month` bandwidth**, **`20,000` HTTP requests/month**, **`4,000` req/min**, and **HTML browser interstitial** on first browser visit (`ngrok.com`, 2026); unsuitable as primary multi-user pilot ingress, fallback dev/emergency only if terms accepted.
- **Region & SKU:** VM1 edge proxy + `CT-02` Uvicorn (`1 OCPU / 6 GB`).
- **Supported Architecture:** `arm64` / `x86_64`.
- **Capacity & Quotas:** `10` concurrent interactive users (`NFR-03`: commit-to-visible progress `p95 <= 5s`). Bounded SSE connection lifetime/caps required (`TH-26`).
- **Relevant Technical Compatibility:** Verified locally both directly (`uvicorn` HTTP/1.1 loopback) and **through a TLS 1.3 Nginx `linux/arm64` reverse proxy** (`nginx:alpine` with `proxy_buffering off`): returns `200`, `text/event-stream; charset=utf-8`, `X-Proxy-Test: nginx-arm64`, and replays `id: 3`, `id: 4` on `Last-Event-ID: 2` in `15.3 ms`.
- **Evidence Source & Verification Date:** Local loopback & TLS Nginx SSE tests (2026-12-08); `developers.cloudflare.com` & `ngrok.com` docs (2026-12-08).
- **Exact Commands & Results:**
  - Direct loopback: `.venv/bin/python .../sse_loopback_check.py` → `status=200 content_type='text/event-stream; charset=utf-8' cache_control='no-store'`, `events: ['id: 3', 'event: case-progress', 'id: 4', 'event: case-progress']` (exit `0`).
  - TLS Nginx `linux/arm64` reverse proxy: `.venv/bin/python .../proxy_sse_probe.py` → `TLS+Nginx SSE PASS: status=200 dt=15.3ms events=['id: 3', 'event: case-progress', 'id: 4', 'event: case-progress']` (exit `0`).
- **Status:** **PARTIALLY QUALIFIED** (local HTTP/1.1 & TLS Nginx reverse-proxy SSE + `Last-Event-ID` replay **VERIFIED**; Cloudflare Quick Tunnels **NOT APPLICABLE / DISQUALIFIED**; live multi-user `10`-client public SSE soak **NOT VERIFIED**).

### 11. Backup and Restore Feasibility
- **Provider & Service:** Daily consistent `pg_dump -Fc` + immutable artifact-version manifest + encrypted independent copy + separate minimal deletion ledger (`P7-ADR-04`, `R1-06`).
- **Free-Tier Eligibility & Limitations:** OCI Always Free permits up to **5** volume backups within the `200 GB` total block cap (volume snapshots risk retaining deleted records past `NFR-21`'s `<= 7d` backup expiry unless managed carefully). Independent encrypted copy **must not** share delete credentials with the running control plane (`R1-06`), requiring approved existing offline hardware/storage or a separately scoped zero-cost repository/storage account.
- **Region & SKU:** VM1 local staging + independent offline/separate storage target (TBD).
- **Supported Architecture:** `pg_dump` custom format (`-Fc`) is architecture-portable across `arm64` and `x86_64` PostgreSQL `16`.
- **Capacity & Quotas:** `pilot-profile.json` estimates `4 GB` backup objects within `20 GB` Object Storage (`14 GB` total) — **note:** keeping backups inside the same OCI bucket/credentials violates `R1-06` credential independence unless separate identity/custody is enforced, and consumes `10 GB` Standard tier headroom. Targets: `NFR-10` RTO `<= 30 min`, RPO `<= 24 h`; `NFR-21` active purge `<= 24 h`, backup expiry `<= 7 d`.
- **Relevant Technical Compatibility:** Local `pg_dump` (`PostgreSQL 16.16`) custom-format dump + SHA-256 verification + `pg_restore` verified (`1.56 s`), and `openssl enc -aes-256-cbc -pbkdf2 -salt` encrypt/decrypt + SHA-256 roundtrip verified (`18.7 ms`, `1745` → `1776` bytes).
- **Evidence Source & Verification Date:** Local `pg_dump`/`pg_restore` and `openssl enc` probes (2026-12-08); `docs/RECONCILED_BASELINE_R1.md` `R1-06`.
- **Exact Commands & Results:**
  - `pg_dump -Fc` & `pg_restore` on `127.0.0.1:5432/libotix_dev` → `dump_bytes=1735 | dump_sha256=b1197b1b24d665531cf9003bb1370942ae21ff3f36ad3a77250a4df2d527ac89 | dump_s=0.981 | restore_s=0.582 | restored_rows=[(1, 'alpha'), (2, 'beta')]` (exit `0`).
  - `.venv/bin/python .../backup_enc_probe.py` → `Encrypted backup roundtrip PASS: plain_bytes=1745 enc_bytes=1776 sha_match=True sha256=7a00af440e30c3d6f8e04b2efda9c0c06ae99be843076232ccd0fa81530a3093 enc_sha256=d991cf60509832676bd4ad9e76e235fff3bee9d2a3f8e2012baf62782014b93c dt=18.7ms` (exit `0`).
- **Status:** **PARTIALLY QUALIFIED** (PostgreSQL `16` `pg_dump -Fc`/`pg_restore` + AES-256-CBC encryption mechanics **VERIFIED** locally; independent backup custody hardware, separate transfer/custody credentials, deletion-ledger replay, and 30-min full-dataset RTO drill **NOT VERIFIED**).

---

## 3. Separate Trust Domains & Developer A `Q03` Handoff

This section provides the host compatibility baseline Developer A needs for `Q01`/`Q03`:

1. **Two-Host Trust Separation (`TB2` vs `TB4`/`TB5`):**
   - **VM1 (`CT-01`–`CT-05`, edge proxy, telemetry):** `1 OCPU / 6 GB RAM`, `50 GB` boot + `50 GB` data block volume. Holds DB, S3 credentials, GitHub OAuth/App secrets, and AI Gateway keys.
   - **VM2 (`CT-06` Execution Supervisor + `TB5` per-attempt sandbox):** `1 OCPU / 6 GB RAM`, `50 GB` boot volume (`0 GB` additional block). Holds **only** `CT-06` pinned public key(s) for verifying `CT-03` manifests/capabilities and mTLS leaf identity (`R1-05`); **zero** DB/S3/GitHub/LLM credentials.
   - **Communication & Credential Separation (`NF-09` / `R1-05`):** `CT-03` → `CT-06` private mTLS HTTPS only (signed canonical RFC 8785 manifest + short-lived attempt capability). `CT-06` cannot initiate connections to VM1 DB/S3/API; separate leaf mTLS keys and pinned `CT-03` public verification keys only.
2. **OCI Provider OS Images, Kernel & `gVisor runsc` Prerequisites (`Q03` Target Requirements):**
   - **OCI `VM.Standard.A1.Flex` Platform Images (Documentation-Only, `docs.oracle.com` / `ubuntu.com`, 2026-12-08):**
     - **Oracle Linux ARM64 (`Oracle-Linux-9.x-aarch64-*`, `Oracle-Linux-8.x-aarch64-*`):** uses Oracle UEK (`5.15.0` series on UEK R7 or `6.12.0` series on UEK 8; OL 7 Arm reached EOS `2025-01-01`).
     - **Canonical Ubuntu ARM64 (`Ubuntu 24.04 LTS`, `Ubuntu 22.04 LTS`):** uses OCI-optimized `linux-oracle` rolling/HWE kernel (`>= 5.15`).
     - **Paravirtualized Networking Required:** `VM.Standard.A1.Flex` supports **paravirtualized networking only** (hardware SR-IOV is unsupported and causes launch/validation failures).
   - **gVisor Compatibility:** `gVisor runsc` supports `aarch64` (`arm64`) natively using user-space **Systrap** on **Linux kernel `>= 5.6`** without requiring `/dev/kvm` nested virtualization (`gvisor.dev` docs, 2026-12-08). All documented OCI A1 platform kernels (`>= 5.15`) satisfy `>= 5.6`, **but actual VM2 provisioning and runtime qualification remain `NOT VERIFIED` (`Q02` account blocked; `Q03` owned by Developer A)**.
   - **Two-VM Feasibility Verdict:** Public docs + `capacity.py` arithmetic show two `1 OCPU / 6 GB` VMs fit within `2` OCPUs / `12 GB` RAM (`1,488` / `1,500` OCPU-h, `8,928` / `9,000` GB-h), leaving minimal monthly headroom (`12` OCPU-h / `72` GB-h) and zero cloud staging VM. **Actual tenancy feasibility is `NOT VERIFIED` until owner provides OCI account access.**
   - **Mac Docker Desktop Warning:** Developer B's MacBook runs Docker Engine `29.9.3` on `Linux 7.0.14-linuxkit aarch64` with `CgroupVersion=2` (`cgroupfs`) and runtimes `io.containerd.runc.v2 runc` only (`runsc` absent). It is **dev-only** and **cannot** qualify `CT-06` isolation (`Q03`).
   - **`cgroup v2` & Per-Attempt Resource Envelope:** Each attempt targets `<= 1 vCPU`, `<= 2 GiB RAM`, `<= 2 GiB scratch`, `<= 300s` (`R1-01`). On a `1 OCPU / 6 GB` VM2, only **one concurrent attempt** (`execution_jobs: 1`) fits safely alongside the OS, Docker Engine, and supervisor process; enforce `cgroup v2` memory/CPU/PIDs/disk caps and explicit `tmpfs`/scratch cleanup so `50 GB` boot disk never fills.
   - **Multi-Arch Parity:** Developer A must verify target Python package wheels (`linux/arm64` on OCI A1 vs `x86_64` in CI) during `Q03` harmless-fixture tests; if an `x86_64`-only wheel or runtime incompatibility breaks target reproducibility, record it rather than claiming `arm64`/`x86_64` equivalence (`R1-05`).
   - **Sandbox Network, DNS, Metadata & Host Mount/Socket Isolation (`NF-10` / `NF-14`):** `Q03` must empirically prove `--network=none` (or equivalent gVisor zero-egress configuration) blocks outbound TCP/UDP, DNS resolution, cloud metadata (`169.254.169.254`), host sockets (e.g., `/var/run/docker.sock`), host mounts, and control-plane reachability (`VM1` private/public endpoints).

---

## 4. Historical OCI Work and Approvals

This section records the earlier OCI proposal. Its account, cloud-network and provisioning items are deferred for the local-delivery milestone described in section 5; they are not prerequisites to completing local Q02. The owner's [approval comment](https://github.com/SSOHEB/LIBOTIX/pull/4#issuecomment-7530804416) records local delivery, deferred OCI and Q02 partial status. Actual local qualification and applicable security evidence remain required.

- **Independent offline work possible while cloud account access is blocked:**
  - Validate/lint OpenTofu (`infra/`) module structure and policy JSON checks once Phase 2/3 scaffolding is authorized (no apply).
  - Reconcile `capacity.py` vs `scenario-results.txt` discrepancy (`model_tokens_case_illustrative`) and `AL-13` `< 14d` alert threshold vs 6-day Let's Encrypt IP certificate lifecycle during Phase 2 planning (`P02`).
  - Prepare mTLS / signed-manifest / capability schema test vectors offline (`I05` prep, after `P02` approval).
- **Historical OCI approvals and evidence, required before applicable cloud deployment:**
  1. **Account & Spending Authorization:** Confirm whether an OCI Always Free account (with card verification hold) will be created/verified by the owner, or designate approved existing separate Linux hardware (`VM1` + `VM2`) and independent backup hardware.
  2. **Live Account & Network Evidence:** Authorize read-only inspection of OCI tenancy limits, home region, `VM.Standard.A1.Flex` capacity, `20 GB` vs `10 GB`/tier Object Storage configuration, Reserved Public IPv4 quota, VCN security lists, and port 80/443 reachability for Let's Encrypt ACME + GitHub webhook delivery + SSE reverse-proxy behavior.
  3. **GitHub Actions `$0` Cap & Workflow Enablement:** Owner confirmation of `SSOHEB/LIBOTIX` Actions settings and `$0` spend cap.
  4. **Git Workflow Authorization:** Explicit owner authorization to commit, push `chore/b-Q02-hosting-feasibility` to `origin`, and open a PR to `SSOHEB/LIBOTIX:main`.

---

## 5. Approved Local-Delivery Q02 Direction & Qualification Disposition (`2026-12-08`)

Following the owner-reviewed P02 `D1`–`D8` decisions documented in [P02_JOINT_REVIEW_D1_D8.md](P02_JOINT_REVIEW_D1_D8.md) (§6), cloud OCI provisioning and cloud deployment are **DEFERRED (NOT PASSED)** and `Q02` prioritizes qualifying local control-plane infrastructure under Developer B ownership (`CT-02`, `CT-04`, `CT-05`, `infra/`). **P02 planning/direction approval is not technical qualification evidence**; the disposition below strictly separates approved decisions, completed local checks, pending qualifications, and deferred cloud requirements:

### A. Decisions Approved by Owner / Developer A ([P02_JOINT_REVIEW_D1_D8.md](P02_JOINT_REVIEW_D1_D8.md) §6)
- **`D1`–`D2` Runtime & pins:** `Python 3.14.11` approved **as preferred candidate only** (cross-platform verification pending); `pip >= 26.2`, `langgraph >= 1.2.14`, LangSmith/external telemetry disabled, shared root/aligned lock strategy pending joint verification.
- **`D3` Frontend baseline:** `Node 22` LTS conditionally approved pending compatibility with Developer A's redesigned `apps/web/`.
- **`D4` Control-plane data stores:** `PostgreSQL 16`, private `SeaweedFS` S3-compatible storage, and `boto3` approved for local delivery under Developer B ownership.
- **`D6` Execution boundary (`Q03`):** Developer A owns `Q03` and `CT-06` on a separate isolated Linux VM with `gVisor runsc` (zero target-repository execution on developer/control hosts).
- **`D8` Release & deferrals:** Local `D01` release scope accepted; cloud OCI provisioning, production-scale throughput, and external cloud ingress remain **DEFERRED (NOT PASSED)**.

### B. Technical Qualifications Completed & Evidenced (`Q02` Local Checks)
| Local Area | Verified Evidence (`2026-12-08`, Mac `arm64`) | Status |
|---|---|---|
| **PostgreSQL 16 engine (`CT-04`)** | Local Homebrew `16.16` & Compose `postgres:16` (`16.16`, `linux/arm64`, `Healthy` in `2.2s`) verified with `SQLAlchemy 2.1.10`, `psycopg 3.3.9`, `alembic 1.20.1`, commit/rollback/`SKIP LOCKED` | **VERIFIED (local engine only)** |
| **SeaweedFS S3 smoke (`CT-05`)** | `chrislusf/seaweedfs@sha256:ac75168c58bd25cb9a01ae7e41647373c53a20894ed5696f3aa2d17f12a29e6f` (`4.57 linux/arm64`) via `docker compose up -d --wait` (`Healthy` in `4.7s`): bucket create (`200`), PUT (`200`), HEAD (`200`), GET (`200`) + SHA-256 (`44b1b966...`), DELETE (`204`), post-delete `404` | **VERIFIED (Compose `arm64` smoke via HTTP)** |
| **Local backup/encryption mechanics** | Local `pg_dump -Fc` (`0.981s`) / `pg_restore` (`0.582s`) and `openssl enc -aes-256-cbc -pbkdf2` roundtrip (`18.7 ms`, SHA-256 match) on `libotix_dev` | **PARTIAL (mechanics only)** |

### C. Qualifications Still Pending (Not Yet Satisfied)
- **`boto3` & multi-arch S3 adapter (`CT-05`):** `boto3` is approved in `D4` but **not yet installed** in `.venv/` (Compose S3 probe used raw HTTP/httpx); `boto3` integration tests and pinned `linux/amd64` SeaweedFS digest verification remain **PENDING**.
- **Security & isolation controls (`CT-04` / `CT-05`):** Non-owner/non-superuser runtime DB roles (`NO BYPASSRLS`, `FORCE RLS` evaluation per `SEC-03`), `NF-07` TLS `5432` (local Homebrew PG runs `ssl=off`), private API artifact proxy/RBAC (`SEC-09`), and independent `R1-06` deletion-ledger replay remain **PENDING**.
- **Separate `Q03` Linux/`gVisor` boundary (Developer A):** Mac Docker (`Linux 7.0.14-linuxkit`, `CgroupVersion=2`, `runc`-only, `runsc` absent) is confirmed **NOT** a `CT-06` sandbox; Developer A's separate Linux host selection and `Q03` isolation tests remain **BLOCKED / PENDING DEV A**.
- **Shared runtime & locks (`Q04`):** `Python 3.14.11` macOS/Linux verification and cross-platform dependency lock alignment remain **PENDING**.

### D. Requirements Explicitly Deferred (**NOT PASSED**)
- OCI Always Free account/tenancy verification, home-region `VM.Standard.A1.Flex` capacity, OCI Object Storage/Block/Reserved IPv4 quotas, OCI Budgets vs Compartment Quotas, Let's Encrypt 6-day IP ACME certs, `AL-13` threshold tuning, public GitHub webhook ingress edge, external cloud backup hardware custody, and production-scale capacity remain **DEFERRED (NOT PASSED)**. Historical OCI desk and local probes are preserved unchanged in Sections 1–4.

### Compose Verification Evidence (`2026-12-08`, Local Mac `arm64`)
- `docker compose version` → `Docker Compose version v5.7.0` (`Docker 29.9.3`).
- Ephemeral local Compose (`postgres:16` on `127.0.0.1:15432` + `chrislusf/seaweedfs:latest` on `127.0.0.1:18334`) via `docker compose up -d --wait`:
  - `scratch-postgres-1` (`Healthy`, `2.2s`), `scratch-seaweedfs-1` (`Healthy`, `4.7s`).
  - `Compose PG16 PASS: db=libotix_compose_probe version=PostgreSQL 16.16 (Debian 16.16-1.pgdg13+1) on aarch64-unknown-linux-gnu...`
  - `Compose S3 PASS: create=200 put=200 head=200 get=200 sha256=44b1b9663065fdbefd4725bedbe2cda34c1bd8850f1cc9787c4eddf6cb09a517 del_obj=204 del_bkt=204 gone=404`
  - `docker compose down -v` removed containers and network cleanly (`3.1s`).

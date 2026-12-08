# Documentation index — R1

All 23 documents, spreadsheets and rendered diagrams from the owner's latest archive are copied unchanged. Only paths and two URL-encoded filenames are normalized. The supplemental source files are copied unchanged from the separate implementation-support ZIP. No historical ZIP package is an active specification.

Read [R1 governing decisions](RECONCILED_BASELINE_R1.md) first. It supersedes conflicting legacy figures and rules, including original fixed invocation ceilings. The owner's priority remains last 1, then last 2, through last 9; the mapping below preserves that order. Stricter mandatory safety/product requirements remain in force. Use machine contracts in `../reference/api/` for wire definitions; resolve semantic conflicts before implementation. No release gate is claimed passed by this import.

| Original priority | Repository folder | Purpose |
|---|---|---|
| last 1 | [07-infrastructure/](07-infrastructure/) | Infrastructure, security, operations |
| last 2 | [06-ai-components/](06-ai-components/) | AI components, prompts and evaluation |
| last 3 | [05-interfaces/](05-interfaces/) | Interfaces, contracts and traceability |
| last 4 | [04-technology/](04-technology/) | Technology and ADRs |
| last 5 | [03-c4-diagrams/](03-c4-diagrams/) | C4 context and containers |
| last 6 | [03-high-level-architecture/](03-high-level-architecture/) | Research-informed high-level architecture |
| last 7 | [02-domain-model/](02-domain-model/) | Domain and data model |
| last 8 | [01-quality-requirements/](01-quality-requirements/) | NFRs and architectural readiness |
| last 9 | [00-functional-requirements/](00-functional-requirements/) | FRD and acceptance requirements |

## Artifact navigation

- [P02 D1–D8 decision record](P02_JOINT_REVIEW_D1_D8.md): owner-approved planning direction and outstanding verification conditions.
- [Q02 hosting feasibility](Q02_HOSTING_PLATFORM_FEASIBILITY.md): historical OCI analysis and partial local-delivery qualification evidence.
- [Secrets management](SECRETS_MANAGEMENT.md): Q01 credential handling, publication safeguards and remaining qualification limits.
- `../reference/api/contracts/` and `../reference/api/schemas/`: authoritative R1 wire contracts; original embedded examples may be historical. `../reference/api/docs/` contains the original traceability mappings and access matrix.
- `../reference/ai/prompts/`: proposed role prompts; read R1 for controlling semantics. Evaluation authoring records, labels, splits and fixture qualification records are in the separate evaluator-private bundle, not this repo.
- `../reference/infrastructure/policy/`: proposed pilot envelope, network allowlist and capacity calculations; qualification pending.
- `../reference/c4-diagrams/`, `../reference/architecture-diagrams/`, `../reference/domain-diagrams/`: editable sources as supplied. Older HLD context/container renderings are retained for reference; prefer the last 5 C4 renderings. Some editable sources predate R1 annotations (including infrastructure builder); do not regenerate final diagrams from them without applying R1 and checking visual parity. Paths inside copied reference text may refer to original source layouts; use this index, not an instruction to reconstruct old artifacts.
- [R1 historical validation record](VALIDATION_R1.txt) records earlier checks, not new runtime evidence.

Stakeholder/business research report was not recovered in R1. Do not infer that it was imported. If available, owner can add it after checking confidentiality.

This package is a Phase 0 import. All documents and supporting drafts are treated as read-only input for subsequent tasks until an approved change is recorded.

## Individual document index

The priority order above governs these files. R1 overrides conflicting legacy rules; mandatory safety and product behavior cannot be weakened by omissions. If a semantic conflict remains, stop the affected task and seek owner resolution before editing. Do not treat a drawing, example or passing mock as evidence of a real implementation.

### 07-infrastructure

- [LIBOTIX_Phase7_Combined_Document.docx](07-infrastructure/LIBOTIX_Phase7_Combined_Document.docx): Infrastructure, operations, trust boundaries, deployment and security design.
- [LIBOTIX_Phase7_All_Tables.xlsx](07-infrastructure/LIBOTIX_Phase7_All_Tables.xlsx): Infrastructure traceability, policies and operational tables.
- [deployment (1).png](07-infrastructure/deployment%20%281%29.png): Deployment topology.
- [release (1).png](07-infrastructure/release%20%281%29.png): Release and rollback flow.
- [trust-dfd.png](07-infrastructure/trust-dfd.png): Trust boundaries and data flows.

### 06-ai-components

- [LIBOTIX_Phase6_Combined_Document.docx](06-ai-components/LIBOTIX_Phase6_Combined_Document.docx): AI roles, orchestration, evidence, guardrails and evaluation design.
- [LIBOTIX_Phase6_All_Tables.xlsx](06-ai-components/LIBOTIX_Phase6_All_Tables.xlsx): AI design mappings, controls and evaluation planning.
- [ai-components (1).png](06-ai-components/ai-components%20%281%29.png): AI component relationships.
- [investigation-flow (1).png](06-ai-components/investigation-flow%20%281%29.png): Investigation flow.

### 05-interfaces

- [LIBOTIX_Combined_Documents.docx](05-interfaces/LIBOTIX_Combined_Documents.docx): Interface and API design narrative; defer wire shapes to the standalone contracts.
- [LIBOTIX_Traceability_Workbook.xlsx](05-interfaces/LIBOTIX_Traceability_Workbook.xlsx): Interface traceability and authorization mappings.

### 04-technology

- [LIBOTIX_Phase4_Technology_Selection_and_ADRs_v0.1.md](04-technology/LIBOTIX_Phase4_Technology_Selection_and_ADRs_v0.1.md): Technology selection, rationale, ADRs and proposed free-pilot assumptions.

### 03-c4-diagrams

- [LIBOTIX_C4_Combined_Documents.docx](03-c4-diagrams/LIBOTIX_C4_Combined_Documents.docx): Governing C4 context and container design.
- [LIBOTIX_C4_L1_Context.png](03-c4-diagrams/LIBOTIX_C4_L1_Context.png): Preferred system context diagram.
- [LIBOTIX_C4_L2_Containers.png](03-c4-diagrams/LIBOTIX_C4_L2_Containers.png): Preferred six-container diagram.

### 03-high-level-architecture

- [LIBOTIX_Phase3_Combined_Documents.docx](03-high-level-architecture/LIBOTIX_Phase3_Combined_Documents.docx): High-level architecture and core flows.
- [LIBOTIX_C4_L1_Context_1.png](03-high-level-architecture/LIBOTIX_C4_L1_Context_1.png): Earlier HLD context rendering; use preferred C4 diagram for conflicts.
- [LIBOTIX_C4_L2_Containers_1.png](03-high-level-architecture/LIBOTIX_C4_L2_Containers_1.png): Earlier HLD container rendering; use preferred C4 diagram for conflicts.
- [LIBOTIX_Cross_Repository_Evidence.png](03-high-level-architecture/LIBOTIX_Cross_Repository_Evidence.png): Cross-repository evidence relationships.
- [LIBOTIX_Execution_Boundary.png](03-high-level-architecture/LIBOTIX_Execution_Boundary.png): Execution boundary design; R1 governs security semantics.

### 02-domain-model

- [LIBOTIX_Phase2_Domain_and_Data_Modeling_v0.1.md](02-domain-model/LIBOTIX_Phase2_Domain_and_Data_Modeling_v0.1.md): Logical domain entities, relationships, state and persistence rules.

### 01-quality-requirements

- [LIBOTIX_Phase1_Requirements_and_Architecture_Readiness_v0.1.md](01-quality-requirements/LIBOTIX_Phase1_Requirements_and_Architecture_Readiness_v0.1.md): NFRs, ASRs, quality thresholds and readiness criteria.

### 00-functional-requirements

- [LIBOTIX_Prototype_FRD_v0.10 (1).md](00-functional-requirements/LIBOTIX_Prototype_FRD_v0.10%20%281%29.md): Product scope, 45 FRs and acceptance criteria.

## Root-level control and evidence files

- [CONVENTIONS.md](CONVENTIONS.md): approved coding and engineering conventions.
- [SECURITY.md](../SECURITY.md): security controls, verification evidence and vulnerability reporting.
- [IMPLEMENTATION_PLAN.md](IMPLEMENTATION_PLAN.md): dependency-ordered tasks and acceptance criteria.
- [PROGRESS.md](PROGRESS.md): work-package status, verification evidence and handover.
- [RECONCILED_BASELINE_R1.md](RECONCILED_BASELINE_R1.md): governing design decisions and qualification constraints.
- [IMPLEMENTATION_GATES.md](IMPLEMENTATION_GATES.md): implementation sequence and required phase-exit evidence; not a substitute for requirements.
- `SOURCE_MANIFEST.json`: historical import provenance and hashes; not recovered from the available sources.
- `IMPORT_VALIDATION.txt`: historical import checks; not recovered from the available sources.
- [SOURCE_INTEGRITY_AUDIT_2026-12-08.md](SOURCE_INTEGRITY_AUDIT_2026-12-08.md): fresh, limited archive-to-workspace hash comparison; not a replacement historical record.
- [VALIDATION_R1.txt](VALIDATION_R1.txt): historical structural and synthetic checks; no runtime qualification.

## Authoritative wire files and test entry points

- [contracts/openapi.yaml](../reference/api/contracts/openapi.yaml): Application HTTP contract (64 operations).
- [contracts/supervisor.openapi.yaml](../reference/api/contracts/supervisor.openapi.yaml): Supervisor HTTP contract (5 operations).
- [contracts/asyncapi.yaml](../reference/api/contracts/asyncapi.yaml): Asynchronous event contract.
- [schemas/events.json](../reference/api/schemas/events.json): Event payload schemas.
- [schemas/ai-gateway.json](../reference/api/schemas/ai-gateway.json): AI role request/response schemas.
- [schemas/domain-contracts.json](../reference/api/schemas/domain-contracts.json): Shared domain schema definitions.
- [tests/validate_contracts.py](../reference/api/tests/validate_contracts.py): Structural and example checks.
- [tests/test_mock.py](../reference/api/tests/test_mock.py): Synthetic API smoke and behavior checks.
- [requirements-dev.txt](../reference/api/requirements-dev.txt): Existing development dependency manifest.
- [README.md](../reference/api/README.md): Reference API usage and limitations.

From the repository root in an approved environment with existing dependencies:

```sh
python reference/api/tests/validate_contracts.py
python -m pytest -q reference/api/tests/test_mock.py
```

These checks do not establish live security, isolation, authorization enforcement, provider eligibility, causal correctness or release readiness.

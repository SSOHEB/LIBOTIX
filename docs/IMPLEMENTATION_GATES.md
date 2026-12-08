# Implementation phase gates — proposed execution sequence

| Phase | Exit evidence | Status |
|---|---|---|
| 0 Context | Source integrity, authority index, AGENTS.md, owner-approved Git repository initialization and visibility | Context prepared; exit requires evidence and owner approval |
| 1 Qualification | Verified free-only provider/account, real structured output, host/architecture equivalence, separate execution boundary and sandbox checks; offline component compatibility | Pending |
| 2 Planning | Requirement-linked dependency-ordered tasks with acceptance IDs and review gates | Pending |
| 3 Walking skeleton | Repo scaffold, lint, test and CI setup, one real minimal end-to-end path | Pending |
| 4 Tests and evals | Failing acceptance tests and independent fixtures per upcoming slice, evaluator separation | Pending |
| 5 Implement | One reviewed bounded task at a time, relevant tests and security checks | Pending |
| 6 Integrate/verify | Real repo integration, causal/recovery correctness, model baselines, performance, isolation and restore tests | Pending |
| 7 Deploy | Approved release gates, staging/smoke/rollback, zero-charge resources, owner/security/test sign-off | Pending |
| 8 Observe | Monitor real reliability, quality, cost and feedback; approved spec updates | Pending |

Use the exact R1 requirements and contracts. Testing is continuous, not a separate late stage. Do not block all offline work on a cloud shortage: record the blocker and proceed only on independent, authorized tasks. No production release before qualification. This is a phase checklist, not a task backlog or replacement for ADRs.

## Owner amendment: local delivery milestone (2026-12-08)

The immediate milestone is a functional local prototype. Phase numbers, package dependencies, R1 safety controls and all original exit criteria remain intact. OCI provisioning, production scaling, extra platform certification and production release qualification are deferred rather than passed; OCI evidence remains necessary before OCI deployment.

For Q02, assess the approved local environment and zero-cost feasibility; Q03 remains dependent on Q02 and must qualify the actual separate supervisor boundary before running target-repository code. Q01 remains a live-provider integration gate. The owner authorizes independently testable non-frontend S01 slices on the tested Python 3.14.11 Windows candidate before full Q04 completion; record this exception and the outstanding Q04 acceptance evidence. This exception does not qualify the environment, waive security or pass phase 1 or S01. Stop before frontend implementation for owner direction.

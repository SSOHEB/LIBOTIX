# LIBOTIX interface inventory and wireframes

This is a design specification, not an assertion that the API, execution supervisor, AI agents or any later work package is implemented. The S01 foundation shows unavailable states. Future example data must be labeled synthetic and never presented as actual evidence.

## Shared interaction contract

Every protected screen requires a current session, workspace membership and server-side authorization. Loading uses labeled skeletons; empty means a successful empty response; unauthorized, expired, offline and stale are distinct. Error messages avoid foreign resource metadata. Data and model output render as text, not HTML. Every control has a visible label, keyboard focus and a status announcement when asynchronous work finishes. Navigate with links; use buttons for actions. Confirmation dialogs return focus to the invoking control. Destructive actions require confirmation. API adapters must be generated from the authoritative contract before real integration; operation names below are design mappings, not implemented calls.

## Navigation and screen inventory

| Screen / purpose | Entry and exit | Layout and hierarchy | Controls and availability | Contract / data | States and access |
|---|---|---|---|---|---|
| Sign in / recover access | Initial entry; exits to workspaces | Brand, short explanation, session status | Connect GitHub only when authentication is implemented; retry on failure | `beginLogin`, `finishLogin`, `getSession` | Loading, denied, expired; anonymous |
| Workspace selection and onboarding | Sign-in to workspace | Selectable workspace list and setup steps | Select authorized workspace; connect source when permitted | `listWorkspaces`, `listConnections`, `startConnection` | Empty, denied, offline; membership required |
| Overview / investigation history | Workspace entry; opens case, failure or settings | Sidebar, title and status, filterable case table, detail panel | Search/filter/sort only on loaded authorized data; new investigation requires selected permitted failures | `listCases`, `listFailures`, `listRepositories`, `getOperationalHealth` | Skeleton, empty, offline, forbidden; workspace grant |
| Repositories and failure selection | Overview to new case; exits to case | Repository list, workflow failures, selected failures summary | Connect, inspect, select, clear, start only when all prerequisites and admission are satisfied | `listConnections`, `listRepositories`, `listFailures`, `getFailure`, `createCase` | Missing evidence, access revoked, duplicate, quota and API errors; repository grants |
| Investigation workspace | Case list to selected case; exits to report | Lifecycle strip, repository/symptom list, hypotheses, evidence and progress pane | Open hypothesis/evidence, navigate sections, cancel with confirmation if permitted | `getCase`, `getCaseStatus`, `streamCaseEvents`, `listHypotheses`, `listEvidence`, `cancelCase` | Partial, reconnecting, cancelled, stale and denied; case and repository access |
| Causal relationships | Workspace tab to evidence | Nodes grouped by repository, failure and factor; evidence detail | Select node and inspect evidence; grouping requires validated shared finding; never imply a verified edge from similarity | `listCandidateGroups`, `listFactors`, `listFindings`, `listSharedFindings`, `listEvidenceLinks` | Unknown, contradicted, unresolved, verified with textual state; case access |
| Agent activity | Workspace tab | Investigator, Challenger and Recovery activity with proposal/result distinction | Inspect proposal, revision and references where returned; no private reasoning | `listHypotheses`, `listCandidates`, `streamCaseEvents` | Unavailable and partial; scope-checked data |
| Experiments and attempts | Workspace tab to receipt/evidence | B/X/L/N matrix with each actual attempt and independently evaluated observations | Select arm/attempt, inspect receipt and evidence; no fake run action | `listExperiments`, `listAttempts`, `listEvidence`, supervisor contract as mediated by API | Five fresh valid repeats per applicable arm, invalid/incomplete/cancelled distinct; case access |
| Evidence explorer | Finding, hypothesis or experiment to source | Tree/table, safe text viewer and provenance pane | Navigate artifact, revision, lines and evidence references; download only authorized artifact | `listEvidence`, `getEvidence`, `listChangeDeltas`, `downloadArtifact` | Denied contains no foreign metadata; missing, stale, large text and offline |
| Findings and report | Case to report; links to evidence | Coverage and per-target findings, limitations, resource usage | Filter findings, inspect evidence and policy, open history | `listFindings`, `listSharedFindings`, `getReport`, `getUsage`, `findHistoricalEvidence` | Supported, not supported and unresolved are textual, scope-bound states; no inference of uniqueness |
| Recovery and review | Case/report to candidate; exits via export | Patch navigation, unified/side-by-side text, baseline and candidate checks | Compare; review only eligible current verified candidate; export requires authorization and freshness | `listCandidates`, `getCandidate`, `listReviews`, `recordReview`, `createExport`, `getExport`, `downloadExport` | Stale, rejected, unverified, missing checks, denied; no remote write |
| Settings and operations | Workspace navigation | Connections, membership, limits, lifecycle information | Manage grants, disconnect with confirmation, change budget only if authorized | `listConnections`, `listGrants`, `updateGrant`, `revokeConnection`, `listMemberships`, `getBudget`, `updateBudget`, `getOperationalHealth` | Loading, access denied, unknown provider status, errors; no credential display |
| Data and usage information | Settings | Plain language on actual controls and explicit unknowns | Navigate back; no fabricated legal commitments | `listAudit`, `requestDeletion`, `getDeletion`; governing SECURITY and R1 | Restricted by access policy; retention implementation unverified |
| Evaluation | Authorized navigation only | Runs, status and counts; never expose private labels | Start/inspect only with separately authorized evaluator workflow | `listEvaluationExamples`, `createEvaluationExample`, `startEvaluation`, `getEvaluationRun` | Not available in S01; evaluator authorization and separation required |

## Low-fidelity layouts

```text
OVERVIEW                        INVESTIGATION
┌──────┬────────────────────┐  ┌──────┬─────────────────────────────────┐
│ nav  │ title / connection │  │ nav  │ case / status / cancel          │
│      ├────────────────────┤  │      ├───────────────┬─────────────────┤
│      │ status strip       │  │      │ scope & roles │ evidence detail │
│      ├────────────────────┤  │      │ hypotheses    │ provenance      │
│      │ investigation list│  │      ├───────────────┴─────────────────┤
│      │ / unavailable      │  │      │ attempts, limits, partial state │
└──────┴────────────────────┘  └──────┴─────────────────────────────────┘

EXPERIMENTS                      RECOVERY
┌──────┬────────────────────┐  ┌──────┬─────────────────────────────────┐
│ nav  │ B / X / L / N      │  │ nav  │ candidate / current status      │
│      ├────────┬───────────┤  │      ├─────────┬───────────────────────┤
│      │attempts│ receipt   │  │      │ files   │ safe diff text        │
│      │validity│ evidence  │  │      │         ├───────────────────────┤
│      │limits  │           │  │      │         │ baseline / regression │
└──────┴────────┴───────────┘  └──────┴─────────┴───────────────────────┘
```

Causal map: select a repository or factor from a keyboard-operable list, then inspect its linked evidence in the detail pane. Candidate links are explicitly unverified; a shared causal relationship appears only when the backend provides a current supported shared finding.

Additional low-fidelity page structures, with controls gated as specified in the inventory above:

```text
SIGN IN                 WORKSPACES / ONBOARDING
[brand]                 [workspace list] [selected workspace details]
[session explanation]   [connection state] [authorized setup action]
[sign in / unavailable] [session error / access denied]

REPOSITORIES / FAILURE SELECTION
[repository filter] [authorized repository list] [selected failures]
[workflow and failed-job table] [missing evidence / revision details]
[cancel] [start only if admission and authorization permit]

CAUSAL MAP                    AGENT ACTIVITY
[repository/failure list]     [Investigator] [Challenger] [Recovery]
[candidate / finding map]     [activity list and proposal state]
[evidence detail]             [selected evidence / revision history]

EVIDENCE                      FINDINGS / REPORT
[artifact navigation]         [coverage / status / usage]
[safe text or diff viewer]    [per-target findings and limitations]
[digest / revision / range]   [supporting or contradicting evidence]

SETTINGS / OPERATIONS         DATA HANDLING
[connections / memberships]   [available controls / actual retention]
[limits / status]             [deletion request state / access policy]
[permitted actions]           [unknown implementation clearly marked]

EVALUATION
[authorized run list] [status and aggregate counts]
[separate evaluator-only controls, no private labels in solver view]
```

## High-fidelity direction

An ink-colored navigation rail, warm off-white work surface, fine neutral separators and a muted teal brand accent create a serious, evidence-first workspace. Use IBM Plex Sans or local system sans fallback, and JetBrains Mono or local monospace fallback. No third-party font request. Dense but readable rows, strong section headings and a context pane make uncertainty visible without decorative dashboard cards. Light/dark tokens, fixed-width technical identifiers, keyboard focus and responsive stacking are shared across pages. The S01 implementation uses a clearly labeled disconnected state; it does not fabricate repositories or results.

## S01 scope

Implement the application shell, local theme control, accessible navigation, honest unavailable/empty/loading treatments and a purely illustrative workflow explainer. No login, case, experiment, provider, approval, export or API operation is presented as working. Screens above describe future dependency-ordered work, not completed features.

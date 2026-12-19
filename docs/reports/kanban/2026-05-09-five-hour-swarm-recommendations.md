# Five-Hour Hermes Swarm Recommendations
Generated from `2026-05-09-tier1-gh-issue-kanban-data.json` and refreshed with targeted live `gh issue view` checks for referenced issues.
## Decision summary

Recommended immediate sequence:

1. **Do not launch implementation from the full `status:plan-approved` pool yet.** The board already shows 83 approval-drift issues, and the targeted live checks caught at least one board-vs-live label drift case (`digitalmodel#598`).
2. **Run a short live-state / approval-state audit window first** for `status:working`, approval-marker gaps, stale plan-review labels, and board drift. This avoids duplicate swarms and false execution readiness.
3. **Use 5-hour windows by lane**, not by repo alone: governance repair batches, approval-decision batches, one-issue execution windows, planning factory windows, and status-audit windows.
4. **Prefer control-plane and machine-readiness issues first** because they increase throughput for every later repo-specific swarm.

## Proposed 5-hour window queue

### W0 — Live-state and approval-state audit

**Objective:** Audit, no implementation. Verify `status:working` branches/PRs, update board drift, and classify approved-label issues as executable vs governance repair. Output should be a short durable audit report before launch.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |
| [workspace-hub#2402 — feat(doc-intel): build embeddings index L2+L3 + query CLI (single authoritative tier)](https://github.com/vamseeachanta/workspace-hub/issues/2402) | In Progress / Status Working | priority:high | plan=True marker=True | enhancement, priority:high, cat:data-pipeline, domain:document-intelligence, status:working, agent:codex, status:plan-approved | Working-state audit: active doc-intel embeddings issue; avoid duplicate launch. |
| [workspace-hub#2269 — feat(openfoam): standardize ESI v2312 baseline workflow and validation](https://github.com/vamseeachanta/workspace-hub/issues/2269) | In Progress / Status Working | priority:high | plan=True marker=True | enhancement, priority:high, cat:engineering, cat:documentation, status:working, machine:dev-secondary, agent:codex, status:plan-approved | Working-state audit: active OpenFOAM dev-secondary issue; verify PR/branch state. |
| [workspace-hub#2129 — chore(harness): automate issue-state drift and redundancy audit across GitHub + analysis artifacts](https://github.com/vamseeachanta/workspace-hub/issues/2129) | In Progress / Status Working | priority:medium | plan=True marker=True | enhancement, priority:medium, cat:ai-orchestration, cat:harness, status:working, agent:claude, agent:codex, status:plan-approved | Working-state audit: active drift/redundancy audit issue; verify current worker state. |
| [digitalmodel#598 — feat(naval-architecture): proj-a current-heading/rudder force component chart set](https://github.com/vamseeachanta/digitalmodel/issues/598) | Plan Review / Needs Approval | priority:high | plan=True marker=False | enhancement, cat:engineering, priority:high, cat:engineering-calculations, domain:naval-architecture, status:plan-approved | Plan-review/live-drift candidate: generated board says plan-review, live issue may now be approved; refresh before routing. |

### W1 — Approval-drift repair batch

**Objective:** Repair governance only: canonical plan artifacts, approval markers, label conflicts, and final approval comments. Do not code.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |
| [workspace-hub#2656 — chore(repo-structure): normalize workspace-hub folder/file structure](https://github.com/vamseeachanta/workspace-hub/issues/2656) | Approved Label Drift / Repair Before Execution | priority:high | plan=True marker=False | enhancement, priority:high, cat:engineering, cat:harness, domain:repo-organization, status:plan-approved | Approval drift repair: plan exists, marker missing; repair governance before execution. |
| [workspace-hub#2628 — epic(digitalmodel-ci): domain-divided CI architecture replacing maxfail-masking pattern](https://github.com/vamseeachanta/workspace-hub/issues/2628) | Approved Label Drift / Repair Before Execution | priority:high | plan=True marker=False | enhancement, priority:high, cat:engineering, cat:harness, domain:testing, status:plan-approved | Approval drift repair: major CI architecture issue; repair governance before execution. |
| [workspace-hub#2552 — docs(security): external contributor and unsolicited paid-help response runbook](https://github.com/vamseeachanta/workspace-hub/issues/2552) | Approved Label Drift / Repair Before Execution | priority:medium | plan=True marker=False | documentation, priority:medium, cat:documentation, domain:security, status:plan-approved | Approval drift repair: external contributor runbook; security/doc governance. |
| [workspace-hub#2550 — chore(security): codify public repo interaction-limit renewal in scheduled tasks](https://github.com/vamseeachanta/workspace-hub/issues/2550) | Approved Label Drift / Repair Before Execution | priority:medium | plan=True marker=False | enhancement, priority:medium, cat:operations, domain:automation, domain:security, status:plan-approved | Approval drift repair: public repo interaction-limit scheduled task. |
| [workspace-hub#2112 — data(field-dev): backfill SubseaIQ equipment counts to unblock cost benchmarking](https://github.com/vamseeachanta/workspace-hub/issues/2112) | Approved Label Drift / Repair Before Execution | priority:high | plan=False marker=True | enhancement, priority:high, cat:engineering, agent:claude, status:plan-approved | Approval drift repair: approval marker exists but plan artifact missing; recreate/verify canonical plan. |

### W2 — Control-plane execution window A

**Objective:** One issue/window. Execute with TDD, evidence, same-window commit/push/closeout.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |
| [workspace-hub#2523 — feat(workstations): add reusable Hermes preflight readiness checker](https://github.com/vamseeachanta/workspace-hub/issues/2523) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, priority:high, cat:ai-orchestration, cat:harness, domain:ai-orchestration, domain:workstations, domain:agent-cost-tracking, status:plan-approved | Execute now candidate: reusable Hermes preflight readiness checker; improves future swarm readiness. |

### W3 — Control-plane execution window B

**Objective:** One issue/window. Execute with TDD, evidence, same-window commit/push/closeout.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |
| [workspace-hub#2657 — chore(provider-session): remediate Hermes llm-wiki spinout path drift](https://github.com/vamseeachanta/workspace-hub/issues/2657) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, priority:high, cat:documentation, cat:harness, status:plan-approved | Execute now candidate: provider/session path drift remediation; control-plane leverage. |

### W4 — Digitalmodel engineering execution window

**Objective:** Pick exactly one large issue or a proven non-overlapping small test-fix batch after preflight. Avoid mixing repo-structure with marine_ops tests in one window.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |
| [digitalmodel#596 — chore(repo-structure): normalize digitalmodel folder/file structure](https://github.com/vamseeachanta/digitalmodel/issues/596) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, cat:engineering, priority:high, status:plan-approved | Execute now candidate: repo-structure normalization; large but high-leverage, one full window. |
| [digitalmodel#574 — Wiki standards-page family for FOWT (IEC 61400-3-2, DNV-ST-0119, DNV-RP-0286, DNV-ST-0126, DNV-ST-0358, DNV-RP-0360, API RP 2SIM)](https://github.com/vamseeachanta/digitalmodel/issues/574) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, cat:engineering, priority:high, status:plan-approved | Execute now candidate: FOWT standards wiki family; documentation/engineering leverage. |
| [digitalmodel#573 — fix(marine_ops): DNV-RP-F103 calibration drift in test_cathodic_protection_dnv.py — clears 16 of 77 marine_ops failures](https://github.com/vamseeachanta/digitalmodel/issues/573) | Ready / Plan Approved | priority:unspecified | plan=True marker=True | bug, cat:engineering, domain:naval-architecture, status:plan-approved | Possible small-batch with related marine_ops test-fix work if file ownership is non-overlapping. |
| [digitalmodel#566 — fix(marine_ops): batched residue clusters R1+R5+R7+R8 — clears ~10 of 77 marine_ops failures](https://github.com/vamseeachanta/digitalmodel/issues/566) | Ready / Plan Approved | priority:unspecified | plan=True marker=True | bug, domain:naval-architecture, status:plan-approved | Possible small-batch with related marine_ops test-fix work if file ownership is non-overlapping. |

### W5 — Plan-review approval packet batch

**Objective:** No implementation. Produce approval/revision packet for user decision; if any MAJOR/stale review artifact is found, repair before asking approval.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |
| [workspace-hub#2643 — feat(llm-wiki): plan metadata-only /mnt/ace-data raw-like source coverage triage](https://github.com/vamseeachanta/workspace-hub/issues/2643) | Plan Review / Needs Approval | priority:high | plan=True marker=False | priority:high, cat:data-pipeline, cat:documentation, domain:document-intelligence, domain:knowledge-management, status:plan-review, llm-wiki | Plan-review candidate: metadata-only /mnt/ace-data coverage triage. |
| [workspace-hub#2632 — META: rebind 3 llm-wiki plan-approved issues stuck on missing approval markers (#2368/#2124/#2125)](https://github.com/vamseeachanta/workspace-hub/issues/2632) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | priority:medium, cat:knowledge-domain, domain:knowledge-management, status:plan-review | Plan-review candidate: rebind llm-wiki plan-approved issues stuck on missing markers. |
| [workspace-hub#2626 — fix(security): narrow #2552 external-contributor runbook tests + scenario 3 — drop privacy-leaking test, define ingestion vector, resolve interaction-limit contradiction](https://github.com/vamseeachanta/workspace-hub/issues/2626) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | priority:medium, cat:documentation, domain:security, status:plan-review | Plan-review candidate: narrow security runbook tests; likely bounded doc/test work. |
| [workspace-hub#2551 — audit(security): verify branch/ruleset protections across public repos after collaborator-only lockdown](https://github.com/vamseeachanta/workspace-hub/issues/2551) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | enhancement, priority:medium, cat:operations, domain:security, domain:repo-health, status:plan-review | Plan-review candidate: branch/ruleset protections audit. |
| [workspace-hub#2528 — chore(skills): retire 6 deprecated email skills + update gmail-triage to queue model](https://github.com/vamseeachanta/workspace-hub/issues/2528) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | enhancement, priority:medium, cat:infrastructure, domain:skill-curation, maintenance, status:plan-review | Plan-review candidate: retire deprecated email skills; infrastructure cleanup. |
| [workspace-hub#2510 — feat(cad): build Python layout/CAD automation demo for chip/package geometries](https://github.com/vamseeachanta/workspace-hub/issues/2510) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | priority:medium, cat:engineering, cat:tooling, status:plan-review, domain:semiconductor, domain:chip-design | Plan-review candidate: CAD automation demo for chip/package geometries. |

### W6 — llm-wiki clearance plan-review batch

> Issues in a non-public repository are withheld from this public report (workspace-hub#3770).

**Objective:** No implementation. Batch because issues share domain and governance shape; produce one concise approval packet with per-issue links and exact approval commands.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |

### W7 — ace-linux-2 / multi-machine planning factory

**Objective:** Planning only. This should precede any overflow-machine delegation because memory says ace-linux-2 needs repo/tool/auth checks before delegation.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |
| [workspace-hub#2646 — feat(workstations): package ace-linux-2 direct-work SSH/VNC handoff runbook](https://github.com/vamseeachanta/workspace-hub/issues/2646) | Planning Needed / Future Backlog | priority:high | plan=False marker=False | enhancement, priority:high, cat:ai-orchestration, cat:harness, domain:workstations, machine:dev-secondary, machine:multi, agent:claude | Planning-needed: ace-linux-2 SSH/VNC handoff runbook; high readiness value. |
| [workspace-hub#2645 — fix(workstations): normalize ace-linux-2 repo, mount, and path readiness](https://github.com/vamseeachanta/workspace-hub/issues/2645) | Planning Needed / Future Backlog | priority:high | plan=False marker=False | enhancement, priority:high, cat:operations, domain:workstations, machine:dev-secondary, agent:claude | Planning-needed: ace-linux-2 repo/mount/path readiness; prerequisite for overflow machine. |
| [workspace-hub#2641 — feat(solver-queue): hands-off multi-machine inbox ingestion for OrcaWave, OrcaFlex, and AQWA](https://github.com/vamseeachanta/workspace-hub/issues/2641) | Planning Needed / Future Backlog | priority:high | plan=True marker=False | enhancement, priority:high, cat:engineering, domain:marine, machine:multi | Planning-needed: hands-off multi-machine solver inbox ingestion; engineering ops leverage. |

### W8 — digitalmodel broken-test planning factory

**Objective:** Planning only unless already approved after audit. Cluster related test-failure issues into child/sequence plan; avoid launching multiple workers into same test files.

| Issue | Board lane | Priority | Evidence state | Live labels | Why this is in the window |
| --- | --- | --- | --- | --- | --- |
| [workspace-hub#2625 — investigate(digitalmodel-tests): Cluster E — marine-engineering domain regressions (~60 failures across catenary/wave/ocimf/RAO)](https://github.com/vamseeachanta/workspace-hub/issues/2625) | Planning Needed / Future Backlog | priority:medium | plan=False marker=False | enhancement, priority:medium, cat:engineering, domain:marine, domain:mooring | Planning-needed: digitalmodel Cluster E marine regressions. |
| [workspace-hub#2624 — policy(digitalmodel-tests): Cluster D — decide whether redis/psycopg2/motor belong in QG suite (51 errors)](https://github.com/vamseeachanta/workspace-hub/issues/2624) | Planning Needed / Future Backlog | priority:medium | plan=False marker=False | enhancement, priority:medium, cat:engineering, domain:testing | Planning-needed: digitalmodel Cluster D dependency policy. |
| [workspace-hub#2623 — fix(digitalmodel-tests): Cluster A — sys.modules pollution leaking MagicMock into tests/contracts/ (2 failures)](https://github.com/vamseeachanta/workspace-hub/issues/2623) | Planning Needed / Future Backlog | priority:medium | plan=False marker=False | enhancement, priority:medium, cat:engineering, domain:testing | Planning-needed: digitalmodel Cluster A sys.modules pollution. |

## Swarm packaging rules

For each 5-hour execution window, create a self-contained prompt with:

- issue URL and approved plan path
- allowed write paths and forbidden paths
- exact tests/verification commands
- GitHub authority split: worker may report evidence; orchestrator owns labels/closeout unless explicitly delegated
- required same-window sequence: resource preflight → RED test/evidence → implementation → verification → commit/push → issue comment/closeout or blocker comment
- future-issue capture rule for adjacent scope

## Other methodology recommendations

1. **Make GitHub Projects the presentation layer, not the source of truth.** Continue deriving boards from issues/labels/plan artifacts, then optionally sync selected fields to Projects v2.
2. **Add computed readiness fields** in generated JSON/HTML: `executable_candidate`, `governance_drift_reason`, `working_audit_required`, `recommended_window_type`, and `file_contention_risk`.
3. **Introduce weekly portfolio WIP caps:** 2 execution issues, 1 governance/approval batch, 1 planning batch, and 1 working-state audit batch active at once.
4. **Treat unlabeled-domain as a first-class gap.** There are 373 unlabeled-domain issues; schedule labeling/planning factory windows before creating more broad issue trees.
5. **Separate approval repair from implementation.** Approval drift is a throughput blocker, but implementing during drift repair violates the gate.
6. **Use batchable lanes for low-contention work only:** plan-review, governance repair, label/domain cleanup, and closed-issue duplicate mining. Implementation remains one issue/window unless file ownership is provably non-overlapping.
7. **Refresh live state before every launch.** The targeted check for this report found live board drift, so each window should begin with `gh issue view` for its issue set.
8. **Keep closeout transactional.** Every execution window must include commit, push, branch/worktree disposition, clean-state proof, and issue update/closure in the same window.

## Targeted live-check evidence

Targeted issues checked with `gh issue view`: **35 / 35**.

| Issue | Board lane | Priority | Evidence state | Live labels | Rationale |
| --- | --- | --- | --- | --- | --- |
| [workspace-hub#2657 — chore(provider-session): remediate Hermes llm-wiki spinout path drift](https://github.com/vamseeachanta/workspace-hub/issues/2657) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, priority:high, cat:documentation, cat:harness, status:plan-approved | Execute now candidate: provider/session path drift remediation; control-plane leverage. |
| [workspace-hub#2523 — feat(workstations): add reusable Hermes preflight readiness checker](https://github.com/vamseeachanta/workspace-hub/issues/2523) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, priority:high, cat:ai-orchestration, cat:harness, domain:ai-orchestration, domain:workstations, domain:agent-cost-tracking, status:plan-approved | Execute now candidate: reusable Hermes preflight readiness checker; improves future swarm readiness. |
| [workspace-hub#2533 — feat(repo-portfolio): review and revise mission/objective statements across active repos](https://github.com/vamseeachanta/workspace-hub/issues/2533) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, priority:high, cat:documentation, domain:repo-organization, status:plan-approved | Execute now candidate: repo mission/objective revision; portfolio clarity. |
| [workspace-hub#2563 — Set up Telegram mobile access for Hermes AI control](https://github.com/vamseeachanta/workspace-hub/issues/2563) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, priority:high, cat:ai-orchestration, cat:operations, domain:integrations, domain:notification, status:plan-approved | Execute now candidate: Telegram mobile access; control-plane ops value, but confirm side-effect scope before credentials. |
| [digitalmodel#596 — chore(repo-structure): normalize digitalmodel folder/file structure](https://github.com/vamseeachanta/digitalmodel/issues/596) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, cat:engineering, priority:high, status:plan-approved | Execute now candidate: repo-structure normalization; large but high-leverage, one full window. |
| [digitalmodel#574 — Wiki standards-page family for FOWT (IEC 61400-3-2, DNV-ST-0119, DNV-RP-0286, DNV-ST-0126, DNV-ST-0358, DNV-RP-0360, API RP 2SIM)](https://github.com/vamseeachanta/digitalmodel/issues/574) | Ready / Plan Approved | priority:high | plan=True marker=True | enhancement, cat:engineering, priority:high, status:plan-approved | Execute now candidate: FOWT standards wiki family; documentation/engineering leverage. |
| [digitalmodel#573 — fix(marine_ops): DNV-RP-F103 calibration drift in test_cathodic_protection_dnv.py — clears 16 of 77 marine_ops failures](https://github.com/vamseeachanta/digitalmodel/issues/573) | Ready / Plan Approved | priority:unspecified | plan=True marker=True | bug, cat:engineering, domain:naval-architecture, status:plan-approved | Possible small-batch with related marine_ops test-fix work if file ownership is non-overlapping. |
| [digitalmodel#566 — fix(marine_ops): batched residue clusters R1+R5+R7+R8 — clears ~10 of 77 marine_ops failures](https://github.com/vamseeachanta/digitalmodel/issues/566) | Ready / Plan Approved | priority:unspecified | plan=True marker=True | bug, domain:naval-architecture, status:plan-approved | Possible small-batch with related marine_ops test-fix work if file ownership is non-overlapping. |
| [workspace-hub#2656 — chore(repo-structure): normalize workspace-hub folder/file structure](https://github.com/vamseeachanta/workspace-hub/issues/2656) | Approved Label Drift / Repair Before Execution | priority:high | plan=True marker=False | enhancement, priority:high, cat:engineering, cat:harness, domain:repo-organization, status:plan-approved | Approval drift repair: plan exists, marker missing; repair governance before execution. |
| [workspace-hub#2628 — epic(digitalmodel-ci): domain-divided CI architecture replacing maxfail-masking pattern](https://github.com/vamseeachanta/workspace-hub/issues/2628) | Approved Label Drift / Repair Before Execution | priority:high | plan=True marker=False | enhancement, priority:high, cat:engineering, cat:harness, domain:testing, status:plan-approved | Approval drift repair: major CI architecture issue; repair governance before execution. |
| [workspace-hub#2552 — docs(security): external contributor and unsolicited paid-help response runbook](https://github.com/vamseeachanta/workspace-hub/issues/2552) | Approved Label Drift / Repair Before Execution | priority:medium | plan=True marker=False | documentation, priority:medium, cat:documentation, domain:security, status:plan-approved | Approval drift repair: external contributor runbook; security/doc governance. |
| [workspace-hub#2550 — chore(security): codify public repo interaction-limit renewal in scheduled tasks](https://github.com/vamseeachanta/workspace-hub/issues/2550) | Approved Label Drift / Repair Before Execution | priority:medium | plan=True marker=False | enhancement, priority:medium, cat:operations, domain:automation, domain:security, status:plan-approved | Approval drift repair: public repo interaction-limit scheduled task. |
| [workspace-hub#2112 — data(field-dev): backfill SubseaIQ equipment counts to unblock cost benchmarking](https://github.com/vamseeachanta/workspace-hub/issues/2112) | Approved Label Drift / Repair Before Execution | priority:high | plan=False marker=True | enhancement, priority:high, cat:engineering, agent:claude, status:plan-approved | Approval drift repair: approval marker exists but plan artifact missing; recreate/verify canonical plan. |
| [workspace-hub#2643 — feat(llm-wiki): plan metadata-only /mnt/ace-data raw-like source coverage triage](https://github.com/vamseeachanta/workspace-hub/issues/2643) | Plan Review / Needs Approval | priority:high | plan=True marker=False | priority:high, cat:data-pipeline, cat:documentation, domain:document-intelligence, domain:knowledge-management, status:plan-review, llm-wiki | Plan-review candidate: metadata-only /mnt/ace-data coverage triage. |
| [workspace-hub#2632 — META: rebind 3 llm-wiki plan-approved issues stuck on missing approval markers (#2368/#2124/#2125)](https://github.com/vamseeachanta/workspace-hub/issues/2632) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | priority:medium, cat:knowledge-domain, domain:knowledge-management, status:plan-review | Plan-review candidate: rebind llm-wiki plan-approved issues stuck on missing markers. |
| [workspace-hub#2626 — fix(security): narrow #2552 external-contributor runbook tests + scenario 3 — drop privacy-leaking test, define ingestion vector, resolve interaction-limit contradiction](https://github.com/vamseeachanta/workspace-hub/issues/2626) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | priority:medium, cat:documentation, domain:security, status:plan-review | Plan-review candidate: narrow security runbook tests; likely bounded doc/test work. |
| [workspace-hub#2551 — audit(security): verify branch/ruleset protections across public repos after collaborator-only lockdown](https://github.com/vamseeachanta/workspace-hub/issues/2551) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | enhancement, priority:medium, cat:operations, domain:security, domain:repo-health, status:plan-review | Plan-review candidate: branch/ruleset protections audit. |
| [workspace-hub#2528 — chore(skills): retire 6 deprecated email skills + update gmail-triage to queue model](https://github.com/vamseeachanta/workspace-hub/issues/2528) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | enhancement, priority:medium, cat:infrastructure, domain:skill-curation, maintenance, status:plan-review | Plan-review candidate: retire deprecated email skills; infrastructure cleanup. |
| [workspace-hub#2510 — feat(cad): build Python layout/CAD automation demo for chip/package geometries](https://github.com/vamseeachanta/workspace-hub/issues/2510) | Plan Review / Needs Approval | priority:medium | plan=True marker=False | priority:medium, cat:engineering, cat:tooling, status:plan-review, domain:semiconductor, domain:chip-design | Plan-review candidate: CAD automation demo for chip/package geometries. |
| [digitalmodel#598 — feat(naval-architecture): proj-a current-heading/rudder force component chart set](https://github.com/vamseeachanta/digitalmodel/issues/598) | Plan Review / Needs Approval | priority:high | plan=True marker=False | enhancement, cat:engineering, priority:high, cat:engineering-calculations, domain:naval-architecture, status:plan-approved | Plan-review/live-drift candidate: generated board says plan-review, live issue may now be approved; refresh before routing. |
| [workspace-hub#2402 — feat(doc-intel): build embeddings index L2+L3 + query CLI (single authoritative tier)](https://github.com/vamseeachanta/workspace-hub/issues/2402) | In Progress / Status Working | priority:high | plan=True marker=True | enhancement, priority:high, cat:data-pipeline, domain:document-intelligence, status:working, agent:codex, status:plan-approved | Working-state audit: active doc-intel embeddings issue; avoid duplicate launch. |
| [workspace-hub#2269 — feat(openfoam): standardize ESI v2312 baseline workflow and validation](https://github.com/vamseeachanta/workspace-hub/issues/2269) | In Progress / Status Working | priority:high | plan=True marker=True | enhancement, priority:high, cat:engineering, cat:documentation, status:working, machine:dev-secondary, agent:codex, status:plan-approved | Working-state audit: active OpenFOAM dev-secondary issue; verify PR/branch state. |
| [workspace-hub#2129 — chore(harness): automate issue-state drift and redundancy audit across GitHub + analysis artifacts](https://github.com/vamseeachanta/workspace-hub/issues/2129) | In Progress / Status Working | priority:medium | plan=True marker=True | enhancement, priority:medium, cat:ai-orchestration, cat:harness, status:working, agent:claude, agent:codex, status:plan-approved | Working-state audit: active drift/redundancy audit issue; verify current worker state. |
| [workspace-hub#2646 — feat(workstations): package ace-linux-2 direct-work SSH/VNC handoff runbook](https://github.com/vamseeachanta/workspace-hub/issues/2646) | Planning Needed / Future Backlog | priority:high | plan=False marker=False | enhancement, priority:high, cat:ai-orchestration, cat:harness, domain:workstations, machine:dev-secondary, machine:multi, agent:claude | Planning-needed: ace-linux-2 SSH/VNC handoff runbook; high readiness value. |
| [workspace-hub#2645 — fix(workstations): normalize ace-linux-2 repo, mount, and path readiness](https://github.com/vamseeachanta/workspace-hub/issues/2645) | Planning Needed / Future Backlog | priority:high | plan=False marker=False | enhancement, priority:high, cat:operations, domain:workstations, machine:dev-secondary, agent:claude | Planning-needed: ace-linux-2 repo/mount/path readiness; prerequisite for overflow machine. |
| [workspace-hub#2641 — feat(solver-queue): hands-off multi-machine inbox ingestion for OrcaWave, OrcaFlex, and AQWA](https://github.com/vamseeachanta/workspace-hub/issues/2641) | Planning Needed / Future Backlog | priority:high | plan=True marker=False | enhancement, priority:high, cat:engineering, domain:marine, machine:multi | Planning-needed: hands-off multi-machine solver inbox ingestion; engineering ops leverage. |
| [workspace-hub#2634 — Compliance alert: W19 — 35% (high)](https://github.com/vamseeachanta/workspace-hub/issues/2634) | Planning Needed / Future Backlog | priority:critical | plan=False marker=False | priority:high, priority:critical, compliance-alert | Planning-needed critical alert: validate whether live issue is actionable/noisy. |
| [workspace-hub#2625 — investigate(digitalmodel-tests): Cluster E — marine-engineering domain regressions (~60 failures across catenary/wave/ocimf/RAO)](https://github.com/vamseeachanta/workspace-hub/issues/2625) | Planning Needed / Future Backlog | priority:medium | plan=False marker=False | enhancement, priority:medium, cat:engineering, domain:marine, domain:mooring | Planning-needed: digitalmodel Cluster E marine regressions. |
| [workspace-hub#2624 — policy(digitalmodel-tests): Cluster D — decide whether redis/psycopg2/motor belong in QG suite (51 errors)](https://github.com/vamseeachanta/workspace-hub/issues/2624) | Planning Needed / Future Backlog | priority:medium | plan=False marker=False | enhancement, priority:medium, cat:engineering, domain:testing | Planning-needed: digitalmodel Cluster D dependency policy. |
| [workspace-hub#2623 — fix(digitalmodel-tests): Cluster A — sys.modules pollution leaking MagicMock into tests/contracts/ (2 failures)](https://github.com/vamseeachanta/workspace-hub/issues/2623) | Planning Needed / Future Backlog | priority:medium | plan=False marker=False | enhancement, priority:medium, cat:engineering, domain:testing | Planning-needed: digitalmodel Cluster A sys.modules pollution. |

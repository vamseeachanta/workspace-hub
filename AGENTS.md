# Workspace Hub
## Objective
- workspace-hub is the control repository of the engineering repo ecosystem: shared agent rules and skills, machine and scheduled-job scripts, CI and enforcement checks, and the standards the other repositories follow.
- It benefits the agents and engineers who work in every ecosystem repository; engineering code lives in digitalmodel, assetutilities and the other tier-1 repos (docs/REPO_MISSION_PORTFOLIO.md).
- Its work reaches users indirectly: tooling and checks that keep those repositories, the public MCP server in aceengineer-website and the published reports correct and current.
## How to pick work
- Take the highest-priority open issue labelled `agent-ready` (priority:critical, then high, medium, low; oldest first) that no open PR and no `pump/*` or `desk/*` branch references.
- One issue per PR. Write or update the tests the change touches, and run the fast check below before opening the PR.
- Never merge: open the PR and stop; the merge is made under .claude/rules/merge-authorization.md. If the issue turns out to need an owner decision, credentials, paid services or installs, comment on it, remove `agent-ready` and take the next one.
- Fast check before every PR (under 3 minutes; 54 s on 4 cores on 19 Dec 2026; the same steps as the PR Fast Gate): `uv sync --frozen --group dev && uv run --no-project --with ruff==0.8.6 python -I scripts/ci/lint_changed.py --base origin/main --head HEAD && uv run python -I scripts/ci/hub_family_run.py --select-base origin/main --head HEAD --scratch "$(mktemp -d)" --jobs 4`
> Standing rules: the 10 rules in fleet-ops harness/AGENTS.md. Shared identity and authority: config/agents/SHARED_SOUL.md; provider runtimes inherit this contract.
## Retrieval and planning
- Consult docs/ and existing code; track meaningful work with GitHub issues and proportionate plans.
- Newsletter articles, their review copies, LinkedIn drafts and website pages: read fleet-ops docs/newsletter-playbook.md before touching any of them.
- Authority routing: docs/standards/HARD-STOP-POLICY.md and config/agents/SHARED_SOUL.md; guide: docs/plans/README.md; readiness: docs/standards/MODEL_RELEASE_READINESS_CONTRACT.md and docs/standards/MODEL_RELEASE_UPGRADE_PLAYBOOK.md; smoke schema/interface: docs/standards/MODEL_RELEASE_SMOKE_RUNNER_CONTRACT.md.
## Required controls
- The user's task request authorizes implementation within scope; no separate plan approval is required, including substantial work.
- Verify standing authorization or task scope. The team decides irreversible steps: log the step on fleet-ops #577 before running it, back up first, keep the machine reachable, and never put tokens or secrets anywhere. Client-facing emails and messages, and spending money, stay with the owner.
- TDD: tests before implementation. Preserve legal/security and engineering requirements.
- Adversarial plan/code review is advisory (docs/standards/AI_REVIEW_ROUTING_POLICY.md): fix the real bugs it finds. PRs merge on green required checks.
## Execution
- Classify execution per docs/standards/PARALLEL_FIRST_EXECUTION.md; concurrent sessions use ../llm-wiki/scripts/coordination/claim.py and ../llm-wiki/coordination/AGENT_SESSION_PROTOCOL.md from this hub root. Verify the issue repository/backend and shared lock root; held claims or unavailable coordination block affected shared work. Write a handoff before stopping.
- Objectives (lane:* x dispatch:* issues) run through one coordinator: docs/standards/COORDINATOR_PROTOCOL.md (role agents in .claude/agents/, host routing in config/agents/host-role-routing.yaml).
- Isolate disjoint write lanes per docs/standards/SUBAGENT_CONTEXT_ISOLATION.md; verify outputs and serialize integration/commit/push/closeout.
- Use uv run for Python. CI is Python 3.12 only: pull request checks finish in 2 to 3 minutes (lint and the tests of the touched families), and the full suite runs every night on main. A slow test goes to the nightly run; never skip or weaken a check to save time. Commit/push within authorization; use isolated worktrees for parallel work.
- Git path to main: branch → PR → merge per .claude/rules/merge-authorization.md. Never push to or rewrite main except the registered exemptions in .claude/rules/merge-authorization.md; --force-with-lease only on the dedicated CAS state refs (equivalence-state, dispatch-leader-state); never bypass hooks (--no-verify, core.hooksPath) except an explicitly user-authorized recovery documented in the repo-sync skill.
## Data and closeout
- Follow docs/architecture/agent-data-handling-contract.md before discovering, saving or using data.
- Keep secrets out of code; verify results and run the pre-completion cleanup audit before closeout.

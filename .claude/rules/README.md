# Rules
Universal constraints only; each file states when it applies. Stage-specific rules live in micro-skills (`.claude/skills/workspace-hub/stages/`). The standing instruction set is the 10 rules in fleet-ops `harness/AGENTS.md`; these files add detail for one kind of work.

| File | Applies when |
|---|---|
| `calc-citation-contract.md` | a calc uses a standards-derived constant: emit a citation sidecar |
| `codes-standards-data-routing.md` | reading, quoting or storing codes and standards (no internal gates; public limits) |
| `coding-style.md` | editing code or harness files (edit safety, paths, AGENTS.md size cap) |
| `completeness-before-close.md` | closing an issue enrolled in the completeness gate |
| `engineering-register.md` | writing anything: one register for all output |
| `goal-invocation.md` | invoking `/goal` |
| `human-decision-boards.md` | an owner decision needs more than one card of context |
| `licensed-solver-dispatch.md` | dispatching OrcaFlex, OrcaWave, AQWA or ANSYS to a Windows host |
| `mechanism-before-publication.md` | publishing why a tool misbehaved |
| `merge-authorization.md` | merging: the team merges on green required checks, pinned squash, no branch delete |
| `merge-cleanup.md` | after a merge: remove the worktree, keep the branch |
| `model-routing.md` | choosing the model or provider for a session or lane |
| `patterns.md` | promoting a rule from prose to script to hook |
| `report-audience-and-surface.md` | writing or publishing a report |
| `reproducibility-is-not-correctness.md` | testing a generated artifact that encodes a calculation |
| `scheduler-mutation-safety.md` | changing cron, systemd or Task Scheduler state |
| `shell-test-helper-guards.md` | writing a shell test harness |
| `soul-deployment-drift.md` | checking that a machine loads what origin holds |
| `svg-pdf-portability.md` | an SVG goes into a PDF, and every logo |
| `verify-ci-lint-toolchain.md` | pushing to a PR gated on lint |
| `wiki-sibling-routing.md` | reading or writing `llm-wiki` or `llm-wiki-<client>` |
| `windows-junction-restore-safety.md` | restoring or deleting a shared-skill link path on Windows |
| `workstation-hygiene.md` | worktrees, clean-up, bulky output, parallel sessions |

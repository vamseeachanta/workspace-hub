# Rules
The standing instruction set is the 10 rules in fleet-ops `harness/AGENTS.md`; where any file here or in `docs/rules/` disagrees, the 10 rules win.
Loaded in every session: this index, `coding-style.md`, `engineering-register.md`, `patterns.md`.
Read a `docs/rules/` file only when its line applies:

| docs/rules/ | Read when |
|---|---|
| `calc-citation-contract.md` | a calc uses a standards-derived constant |
| `codes-standards-data-routing.md` | reading, quoting or storing codes and standards |
| `completeness-before-close.md` | closing an issue enrolled in the completeness gate |
| `goal-invocation.md` | invoking `/goal` |
| `human-decision-boards.md` | an owner decision under rule 4 or 9 needs a board |
| `licensed-solver-dispatch.md` | dispatching OrcaFlex, OrcaWave, AQWA or ANSYS to a Windows host |
| `mechanism-before-publication.md` | publishing why a tool misbehaved |
| `merge-authorization.md` | merging: green required checks, pinned squash, no branch delete |
| `merge-cleanup.md` | after a merge: remove the worktree, keep the branch |
| `model-routing.md` | choosing the model or provider for a session or lane |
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

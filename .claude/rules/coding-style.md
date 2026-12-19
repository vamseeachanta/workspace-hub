# Coding Style Rules — Universal

## Edit Safety
- Prefer targeted single-site edits over bulk find-replace — verify each change site
- After edits: confirm imports not mangled, no duplicate definitions, no deleted adjacent code
- Multi-file refactors: edit one file at a time, run tests between files

## Path Handling
- In scripts: use relative paths or `$(git rev-parse --show-toplevel)` / `${REPO_ROOT}` for portability. Identifier/path-name gates are retired; inspect portability during code review.
- Absolute paths permitted only when a tool call explicitly requires them (e.g., `file_path` parameter)

## Agent Harness Files
AGENTS.md is the canonical contract. AGENTS.md must not exceed 60 lines: it opens with the repository objective, how to pick work and the fast check (owner, 19 Dec 2026). MEMORY.md and GEMINI.md must not exceed 20 lines. Migrate excess to a skill or doc. (enforced: `scripts/enforcement/check-harness-file-size.sh`)

CLAUDE.md is retired **as a repo file** (2026-08-01) — do not reintroduce one. The cap still applies to sibling repos that carry one.

Claude uses repository `AGENTS.md` through native discovery. The user-level standing set is the 10 rules in fleet-ops `harness/AGENTS.md`, installed into `~/.claude/CLAUDE.md`, `~/.codex/AGENTS.md` and `~/.gemini/GEMINI.md` by fleet-ops `harness/deploy_harness.sh`. `config/agents/SHARED_SOUL.md` and the `SOUL.runtime.md` files are reference only (19 Dec 2026, #4645): they are not loaded or deployed, and `install-soul-runtime.sh` deploys nothing.

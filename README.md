# workspace-hub

workspace-hub is the control repository of the engineering repo ecosystem. It holds the shared agent rules and skills, the scripts that run the machines and their scheduled jobs, the CI and enforcement checks, and the standards that the other repositories follow. Engineering code lives in its own repositories (digitalmodel, assetutilities and others); [docs/REPO_MISSION_PORTFOLIO.md](docs/REPO_MISSION_PORTFOLIO.md) says which.

The standing instruction set for every AI session is the 10 rules in fleet-ops `harness/AGENTS.md`. Repository-specific rules are in [AGENTS.md](AGENTS.md).

## Layout

| Path | Contents |
| --- | --- |
| `.claude/rules/` | Agent rules that apply across the ecosystem |
| `.claude/skills/` | Agent skills (canonical copy); `.agents/skills/` is the copy read by Codex |
| `.claude/agents/` | Role agents used by the coordinator (scout, builder, verifier, reporter and others) |
| `.github/workflows/` | CI: the PR fast gate, nightly full run, enforcement and security checks |
| `config/` | Fleet, agent, scheduled-task and workstation configuration |
| `docs/` | Standards, plans, reports and runbooks; index in [docs/README.md](docs/README.md) |
| `scripts/` | Operations, CI, enforcement, cron and fleet scripts |
| `src/` | Python package code (`workspace_hub` and supporting modules) |
| `tests/` | Pytest suite, grouped into test families |

[docs/STRUCTURE.md](docs/STRUCTURE.md) lists every top-level folder.

## Set up and test

Python 3.12 with [uv](https://docs.astral.sh/uv/):

```bash
uv sync --frozen --group dev
```

The PR check runs two steps, lint on changed Python files and the tests of the families a change touches. It finishes in a few minutes. Run the same steps locally before pushing:

```bash
uv run --no-project --with ruff==0.8.6 python -I scripts/ci/lint_changed.py --base origin/main --head HEAD
uv run python -I scripts/ci/hub_family_run.py --select-base origin/main --head HEAD --scratch "$(mktemp -d)" --jobs 4
```

To see which families a change selects, without running them:

```bash
python3 -I scripts/ci/hub_test_select.py explain --base origin/main --head HEAD
```

The full suite runs every night on `main`. Families and their health are described in [docs/ci/hub-test-families.md](docs/ci/hub-test-families.md).

## Working rules

- Every change goes branch, PR, merge. PRs merge on green checks ([.claude/rules/merge-authorization.md](.claude/rules/merge-authorization.md)).
- The repository is public. No client names, host names, private paths or secrets go into it. The public-surface guard checks every PR for IP addresses, host names and secrets.
- Bulky data and solver output stay out of Git ([docs/standards/DATA_PLACEMENT.md](docs/standards/DATA_PLACEMENT.md)).

## Golden provenance

Committed golden and baseline directories must name a comparator class. The [golden provenance checker](scripts/enforcement/check-golden-provenance.py) fails on a missing or invalid class and warns on `archived-run` and `none`. The [declaration contract](docs/standards/golden-provenance.md) has a worked example.

## Licence

MIT, as declared in `pyproject.toml`.

# Advisory hub test families

The inventory, selector and collection report make Python test coverage
inspectable by directory. The advisory workflow runs only selected families
with successful collection evidence and an evaluated test-body policy.
Existing checks and branch protection are unchanged.

## Revision history

| Revision | Date | Change and reason |
|---|---|---|
| 1 | 2026-10-22 | Add directory inventory, explanations and conservative advisory execution. |
| 2 | 2026-10-28 | Owner ruling: the family selection becomes the required PR fast gate; the full run moves to a daily main run; failing-on-main tests are quarantined. |
| 4 | 2026-12-18 | Tests marked `nightly` run in the daily run only; the PR checks use four hosted runners instead of twelve. |
| 3 | 2026-12-18 | Families run four at a time, slow families are split into shards, and the fast gate checks the inventory. |
| 5 | 2026-12-19 | Units start longest first and shards are balanced by recorded per-file seconds; the daily run records a fresh map. |

## Fast gate, daily full run and quarantine (revision 2)

Owner ruling 2026-10-28: the required pull-request check is the fast gate only,
and the full suite runs once a day on main.

- `.github/workflows/pr-fast-gate.yml` (check `Fast Gate`) runs in one job:
  `scripts/ci/lint_changed.py` (ruff fatal rules `E9,F63,F7,F82` on changed
  Python files; findings already present at the merge base are reported, new
  ones fail) and `scripts/ci/hub_family_run.py --select-base`, which runs the
  families selected by the rules below in the project environment, one pytest
  process per family. A changed path that no rule maps (`unmapped-code`) adds
  the core families in `config/ci/fast-gate.json` rather than all families,
  which take about 30 minutes; every family still runs daily. It replaces the
  advisory `hub-tests-by-family.yml`. The
  body-review allowlist in `config/ci/hub-test-policy.json` gated that advisory
  matrix only; the fast gate runs every selected family on our runners, the
  same exposure the daily full run already has.
- `.github/workflows/main-full-run.yml` is `workflow_dispatch` only. Our cron
  starts it once every 24 h with
  `gh workflow run main-full-run.yml --repo vamseeachanta/workspace-hub --ref main`;
  there is no GitHub `schedule:` trigger. It runs every family (`--all`), the
  generated-artifact currency checks (this inventory, cron identity inventory,
  scheduler registry and audit HTML, schedule catalog, skill index, SKILL.md
  frontmatter) and marker-label parity plus retired queue paths over the
  commits of the last 25 h.
- `tests/quarantine.txt` lists tests that fail on main, one node id per line
  with its reason and tracking issue. The root `conftest.py` marks each one
  `xfail(strict=False)`; a listed file that fails to import is reported as
  skipped. A node id without `[parameter]` covers every parametrization.
  Fixing a test means removing its line and ticking it on the tracking issue.

### Parallel runs and shards (revision 3)

The fast gate passes `--jobs 4` and the daily run `--jobs 6`, so up to four or six
pytest processes run at a time. The daily run uses more processes than its 4 vCPU
because about a third of its time is spent waiting on subprocesses and real
timeouts. Measured 2026-12-19 on 4 vCPU (wall time, CPU busy): `--jobs 4` 228 s,
67 %; `--jobs 6` 205 s, 68 %; `--jobs 6` with units started longest first (PR
4633) 149 s, 92 %. The same tests failed at every setting.
`shards` in `config/ci/fast-gate.json` splits a slow family by file into that
many processes; `tests/enforcement` took 172 s in one process and set the
length of the whole gate. Every test still runs once. Output is printed per
family in a fixed order, and JUnit files are named per shard.

The daily run sets `UV_PYTHON_PREFERENCE=system`. Without it uv uses its own
bundled Python on the self-hosted runners, which lacks the `fcntl.F_SEAL_*`
constants; `tests/security/test_seal_constants.py` reports that directly.

The inventory is regenerated in memory by `hub_family_run.py`, so a new test
file is covered on its first PR. The fast gate and the daily run both check that
the committed inventory is current.

### Nightly tests and runner slots (revision 4)

Mark a test `@pytest.mark.nightly` when it has to wait out a real production
timeout (10 s or more) and the wait cannot be shortened without changing what it
proves. The fast gate runs `-m "not nightly"`; the daily run includes them. If a
PR changes a test file that holds a nightly test, the fast gate runs that file
in full, as its own process. Mark single tests, never a whole file, and do not
use the marker for a test that is merely slow: make that one faster.

### Longest first (revision 5)

Tracking issue: #4636 (full suite to 2 minutes on 4 vCPU), which holds the
baseline measurements.

`config/ci/hub-test-durations.json` records the seconds each test file took in
one full run (files under 0.5 s are left out and count as 0.1 s).
`hub_family_run.py` starts the units with the most recorded seconds first and
deals a sharded family's files heaviest first into the lightest shard. Before
this, units started in order of file count, so `scripts/operations/tests` (6
files, about 90 s of real production timeouts) started last and ran alone:
measured on 4 vCPU, 2026-12-19, the full run went from 228 s to 183 s at
`--jobs 4`. The map orders and groups work only; a stale or missing entry can
make a run slower but never drops a test. The daily run writes a fresh map to
its artifact (`--record-durations`); copy it over the committed file when the
order drifts.

A failing `assert a == b` on large `bytes` or `str` values is slow in CI, where
pytest formats the whole difference (56 s for two 52 kB files). Compare first
and assert the boolean.

Hosted runners are shared by every repository of the account, so a PR should ask
for few of them. `Enforcement Gate` has two jobs: the scheduler guard, which is
a digested scheduler-mutation surface, and `PR Policy Checks`, which holds the
former eight jobs as steps. Each step keeps its check's name and runs even after
another one fails. Add a new policy check as a step there, not as a job. After
any edit to `enforcement-gate.yml` or `scheduler-mutation-main.yml`, stage the
change and run `check-scheduler-mutation-surfaces.py --render-html` on the audit
report; its digest covers both files.

## Inventory and mapping

`scripts/ci/hub_test_inventory.py` enumerates `test_*.py` under `tests/`,
`coordination/tests/` and script areas. This follows `pyproject.toml`'s Python
test naming convention. It includes nested and adjacent script tests, extending
the one-level `scripts/*/tests/` scope to avoid losing nested data tools.
Symlinks and environment/cache directories are excluded. Shell tests, helper
modules, and names outside the Python convention are outside this inventory.

Families are `tests/<first-directory>`, `tests/root`,
`scripts/<area>/tests` and `coordination/tests`. Every file belongs to one family.
The committed generated artifact is `config/ci/hub-test-families.json`.
The initial tree has 763 Python test files in 85 families; the four new harness
files bring the generated inventory to 767. These are direct counts of the tree,
rather than the approximate count in the issue. The largest groups are
`tests/data` (72), `scripts/data/tests` (49), `tests/enforcement` (47),
`tests/skills` (39) and `tests/cron` (32).

Rules and a rationale for each are in `config/ci/hub-test-rules.json`.
The first matching rule wins. Rule targets are intersected with known families;
an empty code match selects the full inventory. Skills select skills contracts;
configuration and workflows select contract families; script areas select both
embedded tests and the corresponding hub family. Unmapped paths select all
families. Documentation selects none, except definitions or fixtures belonging
to a contract/test area. Changing the inventory convention requires reviewing
this rule contract and regenerating the inventory.

For changed paths P, let F(p) be a rule's selected family set. The answer is
S = union of F(p) over P; selected test files are the union of files in S.
The file count is the cardinality of that union. The set operation and
cardinality basis is *Contemporary Mathematics* (2023), section 1.4, cited below;
the directory policy is specified by issue #4228. No empirical coefficient or
engineering limit is used.
Synthetic expected sets and counts are independently written in test docstrings.

```sh
python -I scripts/ci/hub_test_inventory.py
python -I scripts/ci/hub_test_inventory.py --check
python -I scripts/ci/hub_test_select.py explain --base origin/main --head HEAD
python -I scripts/ci/hub_test_select.py json --base origin/main --head HEAD
```

Explanation is read-only and uses the merge-base diff. Uncommitted changes are
not part of `HEAD`. A saved `git diff --name-status -z --find-renames` stream may
be supplied with `--diff-file`. Both sides of a rename/copy are evaluated;
deletions select from the current inventory. No shell executes the displayed
pytest command. The command is an explanation of selection before health/policy
filtering, so it can include tests that the advisory workflow will exclude.

## Worked example

Inputs: a synthetic inventory has `tests/data/test_one.py`,
`scripts/data/tests/test_two.py` and `tests/skills/test_three.py`.
The diff renames `docs/old.md` to `scripts/data/new.py` and deletes
`tests/skills/test_old.py`.

Method: the old documentation path contributes the empty set; the new script
path contributes `{scripts/data/tests, tests/data}`; the deletion contributes
`{tests/skills}`. Their union contains three families and three literal files.
These counts come from the listed inputs, independently of the selector.
The tests additionally check four complete golden explanations, including
rename and deletion cases, and ten hand-calculated path selections.

Answer:

```text
Selected families: scripts/data/tests, tests/data, tests/skills
Test files: 3
Pytest: python -m pytest -q -- scripts/data/tests/test_two.py tests/data/test_one.py tests/skills/test_three.py
```

## Collection and execution budgets

Generate the [collection health table](hub-test-family-health.md) and its
machine-readable companion with an explicit external scratch directory and a
positive per-family timeout:

```sh
python -I scripts/ci/hub_test_health.py generate --scratch "$TMPDIR/collection" --timeout-seconds "$COLLECTION_TIMEOUT_SECONDS"
```

The timeout is a required experimental input, not an inferred engineering
acceptance limit. The report records it. Collection executes
`pytest --collect-only -q`, with the local conftests and cache writes redirected
or disabled. External plugin autoload is disabled for diagnostic reproducibility.
Collection can therefore differ from a fully provisioned development environment.
Missing dependencies and import-time effects are reported, rather than repaired
by installing the complete project environment.

A diagnostic import-time guard rejects external process launches, network
connections, licensed solver imports and writes outside scratch. This is not an
OS sandbox. Test bodies do not run during collection. Raw logs stay in scratch;
public diagnostics contain exception types and missing dependency names only,
so traceback source and environment values cannot enter generated reports.
Each completed family is cached with a digest of local source/configuration,
inventory, policy, timeout and interpreter inputs. An unchanged case is reused.

`NOT_GATING` means collection failed, timed out or found no tests.
`NOT_EVALUATED` means body effects have not been reviewed; this includes network
and scheduler families. The initial body allowlist contains only `tests/ci`,
whose synthetic tests were run directly. Successful collection alone never adds
a family to that allowlist. The report records collection for every family,
including those with unreviewed bodies.

The workflow has a ten-minute setup/aggregate budget and a thirty-minute test
budget, following the existing `baseline-check.yml` budgets. The four-job fan-out
is an operational rollout input from the task's four-worker ceiling, not a test
acceptance limit. Jobs skip drafts; opening a ready PR triggers discovery.
`Hub test aggregate` runs after dependencies finish, rejects failed/cancelled
discovery and required family jobs, and allows a skipped matrix only when the
selection contains no runnable families. Matrix exclusions are reported in the
workflow summary. No new check is configured as required.

## Sources and limits

- Issue #4228 defines inventory, mapping and advisory scope. The issue contains
  no linked issues or comments at inspection time.
- [Contemporary Mathematics, section 1.4: Set Operations with Two Sets](https://openstax.org/books/contemporary-mathematics/pages/1-4-set-operations-with-two-sets),
  published 2023, accessed 2026-10-22, defines union and union cardinality.
  The multi-path union applies this operation repeatedly; disjoint family
  membership makes the inventory count the sum of family sizes.
- `pyproject.toml` defines the local Python test convention; the
  [workflow baseline](hub-test-pr-baseline.md) records current CI commands.
- [pytest usage](https://docs.pytest.org/en/stable/how-to/usage.html), accessed
  2026-10-22, documents collection-only invocation and test path selection.
- [Git diff manual](https://git-scm.com/docs/git-diff), accessed 2026-10-22,
  documents NUL records, name/status output, renames and merge-base comparison.
- [GitHub workflow syntax](https://docs.github.com/en/actions/reference/workflows-and-actions/workflow-syntax),
  accessed 2026-10-22, documents job conditions, concurrency, permissions,
  matrix execution and timeouts. Saved HTTP receipts are retained in scratch.

The health snapshot measures the local minimal environment, not hosted results.
Collection preceded lint cleanup; the full CI family passed again after cleanup.
Inventory drift is checked by the new workflow; health evidence is a dated
snapshot and must be regenerated when onboarding families. The advisory runner
still fails if a previously collectable evaluated family regresses. Additional
family body reviews and making checks required remain maintainer follow-up.
No licensed solver or scheduler is started by these tools.

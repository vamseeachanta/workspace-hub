# Ecosystem doctor

The doctor answers two questions: which checks missed their target on this machine, and which machines still owe evidence? Each run prints one JSON object with the local machine, fleet-sync row key, platform, UTC sample time, SHA-256 of the target file and a status and evidence string for each check. Exit 0 means every check returned `ok`. Exit 1 accompanies a report with `warn` or `fail`. An absent input produces a warning beginning with `skipped:`. An invocation error is a collection failure.

## Run once per machine

Use the machine manager's account, its normal tool PATH and a local workspace-hub checkout. Use Python 3.9 or later. The same script runs on all three platforms. Run these commands from the hub root.

| Platform | Command |
|---|---|
| Windows Git Bash | `python -B scripts/ecosystem-doctor/doctor_probe.py` |
| Linux | `python3 -B scripts/ecosystem-doctor/doctor_probe.py` |
| macOS | `python3 -B scripts/ecosystem-doctor/doctor_probe.py` |

Set the following arguments as applicable. Use only designated local metadata and local disks. Keep private data, credentials, home-directory trees and remote mounts out of the input paths.

| Argument | Local input |
|---|---|
| `--machine LABEL` | Equality filename label. The default matches the hostname and aliases in `config/workstations/registry.yaml`, then uses the manager's `FLEET_MACHINE` or the local hostname. Supply an explicit equality label when needed. |
| `--ledger DIR --ledger-machine ROW` | Fleet-ops ledger worktree containing `intake/fleet-sync/fleet-sync.json`. The row defaults to `FLEET_MACHINE`, then the registry hostname or machine label. The join ignores case. |
| `--fleet-ops DIR` | Fleet-ops checkout with a locally available `origin/main`. Defaults to a sibling named `fleet-ops`. |
| `--memory-dir DIR` | Live Claude project memory for this exact checkout. The probe selects the matching live index when present, then the hub index or its tracked `claude-auto-memory.md` mirror. Evidence identifies the source. Installed Claude and Codex loader sizes use file metadata. |
| `--chain-dir DIR` | This manager's local Codex dispatch directory containing `<tag>-prompt.txt` and `<tag>.log`. An empty designated directory means zero queued prompts. |
| `--task-pids FILE` | Optional `task-pids.txt` with one live scheduler root PID per line, observed within 60 seconds. Use it for detached wrappers, systemd timers and launchd jobs. |
| `--disk-conf FILE` | Local disk-gate `.conf` file, also accepted through `DISK_GATE_CONF`. Use a mount and its `floor_gb=N` per row, in GiB. Without it, only the workspace volume and the proposed 50 GiB floor are measured. |

## Reading the evidence

| Checks | Criterion and limits |
|---|---|
| Tool versions | Compare each installed CLI and the running Python against the exact proposed pins in `scripts/ecosystem-doctor/targets.yaml`. The Gemini/Agy row accepts either implementation and checks each present. Git uses the upstream version component. Each pin cites its source. Owner review establishes the tool baseline. |
| Fleet permissions | Compare the published bundle version, installed settings marker and OS-specific allow/ask/deny lists. The doctor uses the hash-pinned comparison code from fleet-ops' cached ref. A changed checker requires review. Evidence contains counts only. |
| Skills and repositories | Read the machine's dated `skill-link-health-*.json` audit. Compare the registered repo set with siblings of the canonical hub. The probe uses Git aliases for status and ahead/behind counts. The reconcile driver defines its commands separately. Code repo state is relative to the cached upstream. Restricted repos receive name-only coverage. Dirty, absent and unverified states stay visible. |
| Instructions | Measure the root harness and memory index against their caps. Inspect hub rules, feedback and lesson notes for unresolved local links, named executables, flags absent from referenced scripts, repeated rule keys and exceeded stated lesson caps. List unlinked topics by name. Source and line identify the exact entry. A repeated key or an unresolved reference is a curation candidate that the desk verifies in context. Retired root CLAUDE.md is optional. |
| Solvers | Match AQWA, OrcaWave and OrcaFlex images or a Python process with the OrcFxAPI module loaded. Trace parent PIDs to currently running Windows tasks, cron or supplied scheduler roots. A warning identifies a candidate orphan or unavailable ownership evidence. Detached and interactive jobs need the machine manager's interpretation. |
| Chains and disk | Compare prompt modification time to the 120-minute proposed limit. A current log with a terminal numeric `rc=` line establishes completion, including unsuccessful exits. Only prompt metadata and the log footer are used. Compare unrounded local free bytes against the configured floors. |
| Freshness | Read `generated_at` from the matching equality YAML and `updated_utc` from this machine's fleet-sync row. The target is 0 to 24 hours. Older equality files have local wall-clock timestamps, interpreted on the producing machine. Checkout modification time cannot refresh an observation. |

## Collect and compare

The collector assigns each file its source machine’s `<machine>.doctor.json` name. The rollup checks that name against the machine in the report and verifies the ledger row against the registry hostname (the machine label for unregistered machines). For a different ledger key, supply a repeatable `--machine-row MACHINE=ROW` from the collector’s independent mapping. A conflicting identity exits 2 before the table is printed.

An hourly report older than two hours, a future timestamp, a different target digest or a missing check is flagged. With `--ledger`, every fleet row gets a column, including machines that submitted nothing. Without it the table covers only submitted reports. Full fleet qualification also requires the role-specific proof defined in fleet-ops.

```sh
python3 -B scripts/ecosystem-doctor/rollup.py --ledger "$LEDGER" "$REPORTS"/*.doctor.json
python3 -B -m unittest discover -s tests/ecosystem_doctor -v
```

## Proposed hourly schedule

After merge, each manager will select a private local reports directory, verify its collection mapping and run the checked-in wrapper once by hand. Use absolute paths for the interpreter, wrapper and input directories. Optional probe arguments such as `--task-pids` are forwarded. An independent collection override, if needed, uses the same `--machine-row` option as the rollup.

```sh
"$PYTHON" -B "$HUB/scripts/ecosystem-doctor/hourly.py" --reports "$REPORTS" \
  --machine "$MACHINE" --ledger "$LEDGER" --ledger-machine "$ROW" --chain-dir "$CHAIN_DIR"
```

The wrapper runs the probe once. Before replacing the last report it verifies the source identity, all 19 check names, their statuses and evidence fields, and passes the report alone through the comparison, so a report the comparison would reject (for example, one without a timestamp) never replaces the last complete report. It stages the JSON in the reports directory and replaces the previous file atomically. It then compares the collected reports against the ledger. A local probe warning or failure with a complete report starts the reviewer. If another machine's report breaks the comparison for any reason, including a file over 1 MiB or a decoder error on deeply nested JSON, the wrapper reports the error by exception type only, exits 2, and still sends the local report to the reviewer with the local-only table and the comparison error. A healthy local probe uses no model tokens.

Exit-code precedence, highest first:

| Exit | Condition |
|---|---|
| probe code | The probe returned a code other than 0 or 1; nothing is published. |
| 2 | The local report is invalid (nothing is published), or the comparison of collected reports failed. A comparison failure gives 2 even if the reviewer fails to launch. |
| reviewer code | The local probe returned 1 and the comparison succeeded. A reviewer launch failure returns 1. |
| 0 | The local probe returned 0 and the comparison succeeded. |

The reviewer receives the local probe JSON and fleet comparison table on stdin. The agent declares an empty tool list. The CLI also supplies `--tools ""` and `--strict-mcp-config` with no MCP servers. The invocation uses `--settings '{"disableAllHooks":true}'` to disable hooks for this run, including the checkout’s session-start and session-end hooks. [Claude Code settings](https://code.claude.com/docs/en/settings) · [CLI reference](https://code.claude.com/docs/en/cli-reference)

| Scheduler | Example entry for the manager |
|---|---|
| Windows Task Scheduler | Use the manager’s Python executable as the program. Supply `-B`, the quoted absolute wrapper path and its arguments. Repeat hourly under the manager account and select “Do not start a new instance”. |
| Linux or macOS user cron | Run the wrapper command above at `7 * * * *` with the manager’s tool PATH and configured paths. Sleeping machines report at their next scheduled run. |

The reviewer returns machine, check, evidence, severity and owner route. Repair and scheduler installation belong to the responsible manager or desk.

For two smaller reviews, split after the common report contract. The first PR will add equivalence, freshness, shared reconciliation and the rollup with their tests. The second will extend the check list with instruction and runtime checks, add their fixtures, and introduce the agent and schedule.

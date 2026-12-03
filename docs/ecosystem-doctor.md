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
| Skills and repositories | Read the machine's dated `skill-link-health-*.json` audit. Compare the registered repo set with siblings of the canonical hub. The reconcile driver and probe share the same Git status and ahead/behind commands. Code repo state is relative to the cached upstream. Restricted repos receive name-only coverage. Dirty, absent and unverified states stay visible. |
| Instructions | Measure the root harness and memory index against their caps. Inspect hub rules, feedback and lesson notes for unresolved local links, named executables, flags absent from referenced scripts, repeated rule keys and exceeded stated lesson caps. List unlinked topics by name. Source and line identify the exact entry. A repeated key or an unresolved reference is a curation candidate that the desk verifies in context. Retired root CLAUDE.md is optional. |
| Solvers | Match AQWA, OrcaWave and OrcaFlex images or a Python process with the OrcFxAPI module loaded. Trace parent PIDs to currently running Windows tasks, cron or supplied scheduler roots. A warning identifies a candidate orphan or unavailable ownership evidence. Detached and interactive jobs need the machine manager's interpretation. |
| Chains and disk | Compare prompt modification time to the 120-minute proposed limit. A current log with a terminal numeric `rc=` line establishes completion, including unsuccessful exits. Only prompt metadata and the log footer are used. Compare unrounded local free bytes against the configured floors. |
| Freshness | Read `generated_at` from the matching equality YAML and `updated_utc` from this machine's fleet-sync row. The target is 0 to 24 hours. Older equality files have local wall-clock timestamps, interpreted on the producing machine. Checkout modification time cannot refresh an observation. |

## Collect and compare

The manager saves stdout to a local `<machine>.doctor.json` file and supplies that report through the existing collection route. Keep one report per machine per comparison. An hourly report older than two hours, a future timestamp, a different target digest or a missing check is flagged. With `--ledger`, every fleet row gets a column, including machines that submitted nothing. Without it the table covers only submitted reports. Read the corresponding JSON for the measured evidence. Full fleet qualification also requires the role-specific proof defined in fleet-ops.

```sh
python3 -B scripts/ecosystem-doctor/rollup.py --ledger "$LEDGER" "$REPORTS"/*.doctor.json
python3 -B -m unittest discover -s tests/ecosystem_doctor -v
```

## Proposed hourly schedule

After owner merge, each manager will choose a local reports directory and verify one hand run, including the machine and ledger keys. The following Bash wrapper is an installation example. Set absolute paths and the host-specific inputs in the wrapper's environment. `PYTHON` selects the working interpreter. Supply any optional probe arguments through the wrapper's argument list. Retain the last complete report when collection fails.

```bash
#!/usr/bin/env bash
set -eu
umask 077
cd "$HUB"
tmp=$(mktemp "$REPORTS/.doctor.XXXXXX")
trap 'rm -f -- "$tmp"' EXIT
rc=0
args=(--machine "$MACHINE" --ledger "$LEDGER" --ledger-machine "$ROW" "$@")
"$PYTHON" -B scripts/ecosystem-doctor/doctor_probe.py "${args[@]}" >"$tmp" || rc=$?
case $rc in 0|1) ;; *) exit "$rc" ;; esac
# A traceback or interrupted run can also exit 1. Publish only a complete report.
"$PYTHON" -B -m json.tool "$tmp" >/dev/null
report="$REPORTS/$MACHINE.doctor.json"
mv -f -- "$tmp" "$report"
if [ "$rc" = 1 ]; then
  printf -v inputs '%q ' "${args[@]}"
  claude --agent ecosystem-doctor -p "Review $report and the collected .doctor.json files in $REPORTS. Run the local probe with these manager-supplied arguments: $inputs"
fi
```

| Scheduler | Example entry for the manager |
|---|---|
| Windows Task Scheduler | Create a task under the manager account. Repeat every hour indefinitely, run whether the user is logged on or not, and select “Do not start a new instance”. Use Git's `bin/bash.exe` as the program with the installed wrapper's quoted Git Bash path as its argument. |
| Linux or macOS user cron | `7 * * * * /bin/bash /absolute/path/to/doctor-hourly.sh`. Set the manager's tool PATH inside the wrapper. Sleeping machines report at their next scheduled run. |

Only the exception branch starts a model. The probe, report comparison and healthy hourly path use no model tokens. The doctor returns a short list with machine, check, evidence, severity and owner route. Repair and scheduler installation belong to the responsible manager or desk.

For two smaller reviews, split after the common report contract. The first PR will add equivalence, freshness, shared reconciliation and the rollup with their tests. The second will extend the check list with instruction and runtime checks, add their fixtures, and introduce the agent and schedule.

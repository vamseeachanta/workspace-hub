#!/usr/bin/env bash
# test_ecosystem_sync_push_guard.sh — Tests for .claude/cron/ecosystem-sync.sh
#
# The script publishes through a pull request (#3985): it never moves main, it
# leaves the caller's checkout alone, it keeps at most one pull request open,
# and the branch may hold only .claude/state/ecosystem-sync/last-sync.yaml and
# docs/sync-reports/.
#
# Every push goes to a local bare repository in a temp dir; nothing reaches a
# real remote. `uv`, `gh` (and `flock` where absent) are replaced by PATH stubs.
# The `gh` stub runs the script's own --jq filter, so `jq` is required.
# Run: bash scripts/cron/tests/test_ecosystem_sync_push_guard.sh

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SYNC_SCRIPT="$(cd "$SCRIPT_DIR/../../.." && pwd)/.claude/cron/ecosystem-sync.sh"
STATE=".claude/state/ecosystem-sync/last-sync.yaml"

# Isolate fixture git processes from any caller repository binding.
unset GIT_DIR GIT_WORK_TREE GIT_COMMON_DIR GIT_INDEX_FILE

command -v jq >/dev/null || { echo "jq is required" >&2; exit 2; }

PASSES=0
FAILS=0
pass() { PASSES=$((PASSES + 1)); echo "  PASS: $1"; }
fail() { FAILS=$((FAILS + 1)); echo "  FAIL: $1"; }
assert_eq() {
    if [[ "$2" == "$3" ]]; then pass "$1"; else fail "$1 (expected '$2', got '$3')"; fi
}

# Creates <tmp>/remote.git (bare), <tmp>/local (clone carrying the script) and
# <tmp>/bin with the stubs. Prints <tmp>.
setup_fixture() {
    local tmp
    tmp="$(mktemp -d)"
    git init --bare --quiet --initial-branch=main "$tmp/remote.git"
    git clone --quiet "$tmp/remote.git" "$tmp/local" 2>/dev/null
    (
        cd "$tmp/local" || exit 1
        git config user.email "test@example.invalid"
        git config user.name "test"
        git config core.autocrlf false
        git checkout --quiet -B main
        mkdir -p .claude/cron "$(dirname "$STATE")" docs/sync-reports
        cp "$SYNC_SCRIPT" .claude/cron/ecosystem-sync.sh
        echo "last_sync: never" > "$STATE"
        echo "initial" > README.md
        printf 'logs/\n' > .gitignore
        git add -A
        git commit --quiet -m "fixture"
        git push --quiet origin main 2>/dev/null
    )
    mkdir -p "$tmp/bin"
    # Stub uv: emulates run.py appending to the state and writing a report.
    #   STUB_UV_RC=<n> exit code; STUB_REPORT_NAME=<name> report file name
    #   STUB_NO_OUTPUT=1 write nothing; STUB_ADVANCE_MAIN=1 main moves mid-run
    #   STUB_CONFIG_SEEN=<file> append the content of the --config file to it
    cat > "$tmp/bin/uv" <<'STUB'
#!/usr/bin/env bash
if [[ -n "${STUB_CONFIG_SEEN:-}" ]]; then
    while [[ $# -gt 0 ]]; do
        case "$1" in
            --config) cat "$2" >> "$STUB_CONFIG_SEEN" ;;
            --config=*) cat "${1#--config=}" >> "$STUB_CONFIG_SEEN" ;;
        esac
        shift
    done
fi
if [[ "${STUB_NO_OUTPUT:-0}" != "1" ]]; then
    echo "run: ${STUB_REPORT_NAME:-digest.md}" >> .claude/state/ecosystem-sync/last-sync.yaml
    mkdir -p docs/sync-reports
    echo "# digest" > "docs/sync-reports/${STUB_REPORT_NAME:-digest.md}"
fi
if [[ "${STUB_ADVANCE_MAIN:-0}" == "1" ]]; then
    other="$(mktemp -d)"
    git clone --quiet "$(git config --get remote.origin.url)" "$other/c" 2>/dev/null
    (cd "$other/c" && git -c user.email=o@example.invalid -c user.name=o \
        commit --quiet --allow-empty -m "other machine" && git push --quiet origin main 2>/dev/null)
    rm -rf "$other"
fi
exit "${STUB_UV_RC:-0}"
STUB
    # Stub gh: `pr list` filters prs.json, `pr create` records its --head.
    cat > "$tmp/bin/gh" <<STUB
#!/usr/bin/env bash
case "\$1 \$2" in
"pr list")
    [[ "\${STUB_GH_LIST_RC:-0}" == "0" ]] || exit "\$STUB_GH_LIST_RC"
    while [[ \$# -gt 0 ]]; do [[ "\$1" == "--jq" ]] && filter="\$2"; shift; done
    jq -r "\$filter" "$tmp/prs.json" | tr -d '\r' ;;
"pr create")
    [[ "\${STUB_GH_CREATE_RC:-0}" == "0" ]] || exit "\$STUB_GH_CREATE_RC"
    while [[ \$# -gt 0 ]]; do [[ "\$1" == "--head" ]] && echo "\$2" >> "$tmp/created"; shift; done ;;
*) exit 64 ;;
esac
STUB
    echo '[]' > "$tmp/prs.json"
    : > "$tmp/created"
    chmod +x "$tmp/bin/uv" "$tmp/bin/gh"
    if ! command -v flock >/dev/null 2>&1; then
        printf '#!/usr/bin/env bash\nexit 0\n' > "$tmp/bin/flock"
        chmod +x "$tmp/bin/flock"
    fi
    echo "$tmp"
}

run_sync() {
    local tmp="$1"
    (
        cd "$tmp/local" || exit 99
        PATH="$tmp/bin:$PATH" ECOSYSTEM_SYNC_LOCKFILE="$tmp/sync.lock" \
            bash .claude/cron/ecosystem-sync.sh "${@:2}"
    )
}

# MSYS_NO_PATHCONV: Git Bash on Windows would rewrite a <branch>:<path> argument.
remote() { (cd "$1/remote.git" && MSYS_NO_PATHCONV=1 git "${@:2}"); }
main_head() { remote "$1" rev-parse main; }
sync_branches() { remote "$1" for-each-ref --format='%(refname:short)' 'refs/heads/chore/ecosystem-sync-*'; }
branch_files() { remote "$1" diff --name-only "main...$2" | sort | tr '\n' ' '; }
# The caller's branch, commit, index, files and worktree list.
checkout_state() {
    git -C "$1/local" rev-parse --abbrev-ref HEAD HEAD
    git -C "$1/local" status --porcelain
    git -C "$1/local" worktree list --porcelain | grep -c '^worktree '
}
open_pr() { echo "[{\"headRefName\":\"$2\",\"isCrossRepository\":${3:-false}}]" > "$1/prs.json"; }
# Pushes branch $2 to the remote with file $3 added on top of main.
push_branch() {
    (
        cd "$1/local" || exit 1
        git checkout --quiet -b tmp-branch
        mkdir -p "$(dirname "$3")"
        echo "earlier" >> "$3"
        git add -- "$3"
        git commit --quiet -m "earlier"
        git push --quiet origin "tmp-branch:refs/heads/$2" 2>/dev/null
        git checkout --quiet main
        git branch --quiet -D tmp-branch
    )
}

echo "=== output goes to a branch and a pull request; main and the checkout stay ==="
T="$(setup_fixture)"
before="$(main_head "$T")"
# Work in progress in the caller's checkout must neither block nor ride along.
echo "wip" > "$T/local/unrelated.txt"
git -C "$T/local" add unrelated.txt
echo "dirty" >> "$T/local/README.md"
state_before="$(checkout_state "$T")"
run_sync "$T"; rc=$?
branch="$(sync_branches "$T")"
assert_eq "exit code 0" "0" "$rc"
assert_eq "remote main unchanged" "$before" "$(main_head "$T")"
assert_eq "the pull request head is the one pushed branch" "$branch" "$(cat "$T/created")"
assert_eq "branch holds only sync output" "$STATE docs/sync-reports/digest.md " "$(branch_files "$T" "$branch")"
assert_eq "caller's checkout untouched, worktree removed" "$state_before" "$(checkout_state "$T")"

echo "=== an open sync pull request is extended, not duplicated ==="
open_pr "$T" "$branch"
first="$(remote "$T" rev-parse "$branch")"
STUB_REPORT_NAME="second.md" run_sync "$T"; rc=$?
assert_eq "exit code 0" "0" "$rc"
assert_eq "still one sync branch" "$branch" "$(sync_branches "$T")"
assert_eq "still one pull request" "1" "$(wc -l < "$T/created" | tr -d ' ')"
assert_eq "the new commit sits on the earlier one" "$first" "$(remote "$T" rev-parse "$branch~1")"
assert_eq "the run started from the unmerged state" "last_sync: never|run: digest.md|run: second.md" \
    "$(remote "$T" show "$branch:$STATE" | paste -sd '|')"
assert_eq "remote main unchanged" "$before" "$(main_head "$T")"
rm -rf "$T"

echo "=== unpushed local commits never reach the remote ==="
T="$(setup_fixture)"
before="$(main_head "$T")"
echo "change" >> "$T/local/README.md"
git -C "$T/local" commit --quiet -am "unrelated local work"
run_sync "$T"; rc=$?
branch="$(sync_branches "$T")"
assert_eq "exit code 0" "0" "$rc"
assert_eq "remote main unchanged" "$before" "$(main_head "$T")"
assert_eq "branch holds only sync output" "$STATE docs/sync-reports/digest.md " "$(branch_files "$T" "$branch")"
rm -rf "$T"

echo "=== main moving during the run does not matter ==="
T="$(setup_fixture)"
STUB_ADVANCE_MAIN=1 run_sync "$T"; rc=$?
assert_eq "exit code 0" "0" "$rc"
assert_eq "main ends at the other machine's commit" "other machine" "$(remote "$T" log -1 --format=%s main)"
rm -rf "$T"

echo "=== a fork or an unrelated pull request is not extended ==="
T="$(setup_fixture)"
echo '[{"headRefName":"chore/ecosystem-sync-fork","isCrossRepository":true},{"headRefName":"fix/other","isCrossRepository":false}]' > "$T/prs.json"
run_sync "$T"; rc=$?
assert_eq "exit code 0" "0" "$rc"
assert_eq "a new pull request is opened" "$(sync_branches "$T")" "$(cat "$T/created")"
rm -rf "$T"

echo "=== a foreign file on the open branch blocks the push ==="
T="$(setup_fixture)"
push_branch "$T" "chore/ecosystem-sync-old" "scripts/helper.sh"
open_pr "$T" "chore/ecosystem-sync-old"
old="$(remote "$T" rev-parse chore/ecosystem-sync-old)"
run_sync "$T"; rc=$?
assert_eq "exit code 6" "6" "$rc"
assert_eq "branch unchanged" "$old" "$(remote "$T" rev-parse chore/ecosystem-sync-old)"
rm -rf "$T"

echo "=== nothing is published when there is nothing new, or the run fails ==="
T="$(setup_fixture)"
STUB_NO_OUTPUT=1 run_sync "$T"; rc=$?
assert_eq "no output: exit code 0" "0" "$rc"
STUB_UV_RC=2 run_sync "$T"; rc=$?
assert_eq "failed run: its exit code" "2" "$rc"
STUB_GH_LIST_RC=1 run_sync "$T"; rc=$?
assert_eq "pull requests cannot be listed: exit code 3" "3" "$rc"
assert_eq "no branch pushed" "" "$(sync_branches "$T")"
STUB_GH_CREATE_RC=1 run_sync "$T"; rc=$?
assert_eq "pull request not created: exit code 8" "8" "$rc"
assert_eq "no worktree left behind" "1" "$(git -C "$T/local" worktree list | wc -l | tr -d ' ')"
rm -rf "$T"

echo "=== a relative --config is read from the caller's repository ==="
T="$(setup_fixture)"
echo "host-local" > "$T/local/host.yaml"
STUB_NO_OUTPUT=1 STUB_CONFIG_SEEN="$T/seen" run_sync "$T" --config host.yaml
STUB_NO_OUTPUT=1 STUB_CONFIG_SEEN="$T/seen" run_sync "$T" --config=host.yaml
STUB_NO_OUTPUT=1 STUB_CONFIG_SEEN="$T/seen" run_sync "$T" --config "$T/local/host.yaml"
assert_eq "both forms and an absolute path are found" "host-local|host-local|host-local" \
    "$(paste -sd '|' "$T/seen" 2>/dev/null)"
rm -rf "$T"

echo ""
echo "Results: $PASSES passed, $FAILS failed"
[[ "$FAILS" == "0" ]]

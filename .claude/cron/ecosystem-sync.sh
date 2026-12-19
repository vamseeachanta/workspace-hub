#!/usr/bin/env bash
# Daily ecosystem sync. See docs/plans/2026-04-19-aceengineer-ecosystem-sync-design.md
#
# Publishes its digest and state through a pull request, never by a push to
# main (#3985). The run happens in a temporary worktree, so the caller's
# checkout, index and branch are left alone. While an earlier sync pull request
# is open, the next run adds a commit to its branch: at most one is open, and
# the state it has not merged yet is still the state the next run starts from.
#
# Exit codes: the code of run.py, or 3 setup failed, 4 push failed, 6 the branch
# holds a path outside the sync output, 7 commit failed, 8 pull request failed.
set -euo pipefail

REPO_ROOT="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
cd "$REPO_ROOT"

LOCKFILE="${ECOSYSTEM_SYNC_LOCKFILE:-/tmp/ecosystem-sync.lock}"
LOG_DIR="$REPO_ROOT/logs/ecosystem-sync"
mkdir -p "$LOG_DIR"
LOG="$LOG_DIR/$(date -u +%Y-%m-%d).log"

STATE_FILE=".claude/state/ecosystem-sync/last-sync.yaml"
REPORT_DIR="docs/sync-reports/"
BRANCH_PREFIX="chore/ecosystem-sync-"

WORK_PARENT=""

log() { echo "$(date -u +%FT%TZ) ecosystem-sync: $*" >> "$LOG"; }
die() { local code="$1"; shift; log "$*"; exit "$code"; }

cleanup() {
  [[ -n "$WORK_PARENT" ]] || return 0
  cd "$REPO_ROOT"
  git worktree remove --force "$WORK_PARENT/tree" >> "$LOG" 2>&1 || true
  rm -rf "$WORK_PARENT"
  git worktree prune >> "$LOG" 2>&1 || true
}

# Reads NUL-delimited paths on stdin; prints disallowed paths, one per line.
outside_allowlist() {
  local path
  while IFS= read -r -d '' path; do
    [[ "$path" == "$STATE_FILE" || "$path" == "$REPORT_DIR"* ]] && continue
    printf '  %q\n' "$path" || return 1
  done
}

# The branch may hold nothing but sync output, whoever else pushed to it.
guard_branch() {
  local oid="$1" foreign
  foreign="$(git diff --name-only -z --no-renames "refs/remotes/origin/main...$oid" | outside_allowlist)" \
    || die 6 "git diff failed; not pushing"
  [[ -z "$foreign" ]] || die 6 "paths outside the sync output; not pushing:"$'\n'"$foreign"
}

# The head branch of the open sync pull request of this repository, if any.
open_sync_branch() {
  gh pr list --state open --base main --limit 200 \
    --json headRefName,isCrossRepository \
    --jq "[.[] | select(.isCrossRepository | not) | .headRefName | select(startswith(\"$BRANCH_PREFIX\"))][0] // empty"
}

# The run happens in another directory, so a relative path given by the caller
# is made absolute against the caller's repository first.
from_repo_root() {
  case "$1" in
    /* | [A-Za-z]:[\\/]*) printf '%s' "$1" ;;
    *) printf '%s' "$REPO_ROOT/$1" ;;
  esac
}

main() {
  exec 9>"$LOCKFILE"
  if ! flock -n 9; then
    log "previous run in progress, skipped"
    exit 0
  fi
  log "starting"

  git fetch origin +refs/heads/main:refs/remotes/origin/main >> "$LOG" 2>&1 || die 3 "git fetch failed"

  local branch existing base
  existing="$(open_sync_branch 2>> "$LOG")" || die 3 "cannot list open pull requests"
  if [[ -n "$existing" ]]; then
    branch="$existing"
    base="refs/remotes/origin/$branch"
    git fetch origin "+refs/heads/$branch:$base" >> "$LOG" 2>&1 || die 3 "cannot fetch $branch"
  else
    branch="$BRANCH_PREFIX$(date -u +%Y-%m-%d-%H%M%S)"
    base="refs/remotes/origin/main"
  fi

  local arg previous="" args=()
  for arg in "$@"; do
    if [[ "$previous" == "--config" ]]; then
      args+=("$(from_repo_root "$arg")")
    elif [[ "$arg" == --config=* ]]; then
      args+=("--config=$(from_repo_root "${arg#--config=}")")
    else
      args+=("$arg")
    fi
    previous="$arg"
  done

  trap cleanup EXIT
  WORK_PARENT="$(mktemp -d)"
  git worktree add --detach "$WORK_PARENT/tree" "$base" >> "$LOG" 2>&1 || die 3 "git worktree add failed"
  cd "$WORK_PARENT/tree"

  local start rc=0
  start=$(date +%s)
  uv run scripts/ecosystem-sync/run.py ${args[@]+"${args[@]}"} >> "$LOG" 2>&1 || rc=$?
  log "rc=$rc duration=$(($(date +%s) - start))s"
  [[ "$rc" == "0" ]] || exit "$rc"

  mkdir -p "$REPORT_DIR"
  git add -- "$STATE_FILE" "$REPORT_DIR" 2>> "$LOG" || die 7 "git add failed"
  if git diff --cached --quiet; then
    log "nothing to publish"
    exit 0
  fi
  local today oid
  today="$(date -u +%Y-%m-%d)"
  git commit -m "chore(ecosystem-sync): $today digest + state" >> "$LOG" 2>&1 || die 7 "git commit failed"
  oid="$(git rev-parse HEAD)"
  guard_branch "$oid"
  git push origin "$oid:refs/heads/$branch" >> "$LOG" 2>&1 || die 4 "push to $branch failed"

  if [[ -n "$existing" ]]; then
    log "updated the open pull request of $branch"
    exit 0
  fi
  gh pr create --base main --head "$branch" \
    --title "chore(ecosystem-sync): $today digest + state" \
    --body "Daily ecosystem sync output, ready to merge on green checks. It changes only \`$STATE_FILE\` and \`$REPORT_DIR\`. Later runs add to this pull request until it is merged." \
    >> "$LOG" 2>&1 || die 8 "pushed $branch, but gh pr create failed"
  log "opened a pull request from $branch"
}

main "$@"

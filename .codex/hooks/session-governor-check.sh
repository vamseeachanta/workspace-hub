#!/usr/bin/env bash
# session-governor-check.sh - PreToolUse hook for session governance enforcement
# Integrates session_governor.py check_session_limits() into Claude Code hooks.
# Issue: #1839 Phase 2b - Wire runtime enforcement into hooks
#
# Tracks tool calls by the validated session_id in the hook payload.
#
# Below 80% of the governance ceiling, exits silently (fast path).
# At 80%+, delegates to session_governor.py for authoritative verdict.
# At the ceiling, emits a {"decision":"block"} to prevent further tool calls.
#
# Protocol: stdout JSON for Claude context, stderr for user terminal.
# Follows {"decision":"block","reason":"..."} convention (cross-review-gate.sh).
#
# Error tracking: consecutive error count is maintained by error-loop-tracker.sh
# (PostToolUse hook) in .claude/state/session-governor/consecutive-error-count-sid-<id>.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"
WS="${WORKSPACE_HUB:-$(cd "$SCRIPT_DIR/../.." 2>/dev/null && pwd)}"
GOVERNOR="$WS/scripts/workflow/session_governor.py"

# shellcheck source=scripts/workflow/session-governor-event.sh
block_unavailable() {
  echo '{"decision":"block","reason":"Session governor could not verify its state."}'
  exit 0
}
source "$SCRIPT_DIR/../../scripts/workflow/session-governor-event.sh" || block_unavailable
read_governor_event pre session-governor || block_unavailable
SESSION_KEY=${EVENT[0]}
COUNTER_FILE="tool-call-count-sid-$SESSION_KEY"

# 80% of the 1000-call threshold in governance-checkpoints.yaml
FAST_PATH_CEILING=800
THRESHOLD=1000

# Called by with_governor_lock.
# shellcheck disable=SC2329
increment_counter() {
  local counter_file=$1 error_file=$2 count errors=0
  # Include the legacy numeric counters during the transition.
  find . -maxdepth 1 -type f -links 1 -user "$(id -u)" \( -name 'tool-call-count-*' \
    -o -name 'consecutive-error-count-sid-*' -o -name 'last-error-hash-sid-*' \
    -o -name 'error-date-sid-*' \) -mtime +7 -delete 2>/dev/null || true
  count=$(governor_file read "$counter_file") || return 1
  count=${count:-0}
  [[ "$count" =~ ^[0-9]{1,18}$ ]] || return 1
  count=$((10#$count + 1))
  governor_file write "$counter_file" "$count" || return 1
  if ((count >= $3)); then
    errors=$(governor_file read "$error_file") || return 1
    errors=${errors:-0}
    [[ "$errors" =~ ^[0-9]{1,18}$ ]] || return 1
  fi
  printf '%d %d\n' "$count" "$((10#$errors))"
}

ERROR_COUNT_FILE="consecutive-error-count-sid-$SESSION_KEY"
snapshot=$(with_governor_lock increment_counter "$COUNTER_FILE" "$ERROR_COUNT_FILE" "$FAST_PATH_CEILING") || block_unavailable
read -r COUNT CONSEC_ERRORS <<< "$snapshot"

# -- Fast path: below warning zone --
if [[ $COUNT -lt $FAST_PATH_CEILING ]]; then
  exit 0
fi

# Resolve Python interpreter portably (uv python find → python3 → python)
_UV_PY=$(governor_python) || block_unavailable

# -- Delegate to session governor for authoritative verdict --
GOV_EXIT=0
[[ -f "$GOVERNOR" ]] || block_unavailable
"$_UV_PY" "$GOVERNOR" --check-limits --tool-calls "$COUNT" --consecutive-errors "$CONSEC_ERRORS" > /dev/null 2>&1 || GOV_EXIT=$?
((COUNT >= THRESHOLD || CONSEC_ERRORS >= 3)) && GOV_EXIT=2

case $GOV_EXIT in
  2) # STOP - governance ceiling reached, block further tool calls
    if [[ $CONSEC_ERRORS -ge 3 ]]; then
      echo "[session-governor] HARD STOP: ${CONSEC_ERRORS}x consecutive identical error - error loop detected." >&2
      echo "[session-governor] Do NOT retry. Escalate to user for diagnosis." >&2
      printf '{"decision":"block","reason":"Session governance HARD STOP: %d consecutive identical errors detected (error-loop-breaker threshold: 3). Stop retrying the same approach. Escalate to user. Run: uv run scripts/workflow/session_governor.py --check-limits --tool-calls %d --consecutive-errors %d"}\n' "$CONSEC_ERRORS" "$COUNT" "$CONSEC_ERRORS"
    else
      echo "[session-governor] HARD STOP: ${COUNT}/${THRESHOLD} tool calls - governance ceiling reached." >&2
      echo "[session-governor] Commit current work and end the session." >&2
      printf '{"decision":"block","reason":"Session governance HARD STOP: %d tool calls reached the %d-call ceiling (governance-checkpoints.yaml). Commit current work and end the session. Run: uv run scripts/workflow/session_governor.py --check-limits --tool-calls %d --consecutive-errors %d"}\n' "$COUNT" "$THRESHOLD" "$COUNT" "$CONSEC_ERRORS"
    fi
    exit 0
    ;;
  1) # PAUSE - warning zone, allow but warn
    if [[ $CONSEC_ERRORS -ge 2 ]]; then
      echo "[session-governor] WARNING: ${CONSEC_ERRORS}x consecutive identical error - approaching error loop threshold (3)." >&2
      echo "[session-governor] Consider a different approach before retrying." >&2
    else
      echo "[session-governor] WARNING: ${COUNT}/${THRESHOLD} tool calls - approaching governance ceiling." >&2
      echo "[session-governor] Consider wrapping up current work." >&2
    fi
    exit 0
    ;;
  0) # CONTINUE
    exit 0
    ;;
  *) block_unavailable ;;
esac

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
STATE_DIR="$WS/.claude/state/session-governor"
GOVERNOR="$WS/scripts/workflow/session_governor.py"

# shellcheck source=scripts/workflow/session-governor-event.sh
source "$SCRIPT_DIR/../../scripts/workflow/session-governor-event.sh" || exit 1
read_governor_event pre session-governor || exit 0
SESSION_KEY=${EVENT[0]}
COUNTER_FILE="$STATE_DIR/tool-call-count-sid-$SESSION_KEY"

# 80% of the 1000-call threshold in governance-checkpoints.yaml
FAST_PATH_CEILING=800
THRESHOLD=1000

# Called by with_governor_lock.
# shellcheck disable=SC2329
increment_counter() {
  local state_dir=$1 counter_file=$2 error_file=$3 count=0 errors=0
  # Include the legacy numeric counters during the transition.
  find "$state_dir" -maxdepth 1 -type f \( -name 'tool-call-count-*' \
    -o -name 'consecutive-error-count-sid-*' -o -name 'last-error-hash-sid-*' \
    -o -name 'error-date-sid-*' \) -mtime +7 -delete 2>/dev/null || true
  if [[ -f "$counter_file" ]]; then
    count=$(<"$counter_file")
    [[ "$count" =~ ^[0-9]+$ ]] || count=0
  fi
  count=$((10#$count + 1))
  printf '%s\n' "$count" > "$counter_file" || return 1
  if ((count >= $4)) && [[ -f "$error_file" ]]; then
    errors=$(<"$error_file")
    [[ "$errors" =~ ^[0-9]+$ ]] || errors=0
  fi
  printf '%d %d\n' "$count" "$((10#$errors))"
}

ERROR_COUNT_FILE="$STATE_DIR/consecutive-error-count-sid-$SESSION_KEY"
snapshot=$(with_governor_lock increment_counter "$STATE_DIR" "$COUNTER_FILE" "$ERROR_COUNT_FILE" "$FAST_PATH_CEILING") || exit 1
read -r COUNT CONSEC_ERRORS <<< "$snapshot"

# -- Fast path: below warning zone --
if [[ $COUNT -lt $FAST_PATH_CEILING ]]; then
  exit 0
fi

# Resolve Python interpreter portably (uv python find → python3 → python)
_UV_PY=$(uv python find 2>/dev/null) || _UV_PY=""
[[ -z "$_UV_PY" ]] && _UV_PY=$(command -v python3 2>/dev/null || command -v python 2>/dev/null || true)

# -- Delegate to session governor for authoritative verdict --
GOV_EXIT=0
if [[ -n "$_UV_PY" && -f "$GOVERNOR" ]]; then
  "$_UV_PY" "$GOVERNOR" --check-limits --tool-calls "$COUNT" --consecutive-errors "$CONSEC_ERRORS" > /dev/null 2>&1 || GOV_EXIT=$?
fi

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
  *) # CONTINUE or governor unavailable - allow silently
    exit 0
    ;;
esac

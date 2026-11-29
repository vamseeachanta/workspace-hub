#!/usr/bin/env bash
# error-loop-tracker.sh — PostToolUse hook for consecutive error detection
# Issue: #2056 — Wire error-loop-breaker into session governance hooks
#
# Tracks consecutive tool errors by hashing error signatures.
# When the same error repeats N times consecutively, the PreToolUse
# session-governor-check.sh reads the count and triggers a hard stop.
#
# State files (in .claude/state/session-governor/):
#   consecutive-error-count-sid-<id>  — current consecutive identical error count
#   last-error-hash-sid-<id>          — hash of the last error (for dedup)
#
# Protocol: PostToolUse hooks receive JSON on stdin with tool_name,
# tool_input, and tool_response (when available). The tool_response
# may contain is_error, stderr, stdout, or content fields.
#
# This hook is non-blocking and never emits stdout (no decision influence).
# All output goes to stderr for operator visibility.

set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd)"
WS="${WORKSPACE_HUB:-$(cd "$SCRIPT_DIR/../.." 2>/dev/null && pwd)}"
STATE_DIR="$WS/.claude/state/session-governor"
# shellcheck source=scripts/workflow/session-governor-event.sh
source "$SCRIPT_DIR/../../scripts/workflow/session-governor-event.sh" || exit 1
read_governor_event post error-loop-tracker || exit 0

# The parser emits the validated ID and response fields as NUL-delimited strings.
SESSION_KEY=${EVENT[0]}
TOOL_NAME=${EVENT[1]}
RESPONSE_TEXT=${EVENT[4]}
EXIT_CODE=${EVENT[5]}
ERROR_SIG=""
if [[ ${EVENT[2]} == true ]]; then
  ERROR_SIG="$TOOL_NAME|${EVENT[3]}"
else
  shopt -s nocasematch
  error_pattern='(^|'$'\n'')(Error:|FATAL:)|Traceback \(most recent|panic:|(Syntax|Type|Name|Import|ModuleNotFound|FileNotFound|Permission|Connection)Error:'
  if [[ "$RESPONSE_TEXT" =~ $error_pattern ]]; then
    ERROR_SIG="$TOOL_NAME|${RESPONSE_TEXT:0:200}"
  elif [[ -n "$EXIT_CODE" && "$EXIT_CODE" != 0 && "$EXIT_CODE" != null ]]; then
    ERROR_SIG="$TOOL_NAME|exit:$EXIT_CODE|${EVENT[6]}"
  fi
fi

CURRENT_HASH=""
if [[ -n "$ERROR_SIG" ]]; then
  CURRENT_HASH=$(printf '%s\n' "$ERROR_SIG" | md5sum | cut -d' ' -f1) || exit 1
fi

update_error_state() {
  local STATE_DIR=$1 SESSION_KEY=$2 CURRENT_HASH=$3
  local ERROR_COUNT_FILE="$STATE_DIR/consecutive-error-count-sid-$SESSION_KEY"
  local ERROR_HASH_FILE="$STATE_DIR/last-error-hash-sid-$SESSION_KEY"
  local ERROR_DATE_FILE="$STATE_DIR/error-date-sid-$SESSION_KEY"
  local TODAY STORED_DATE PREV_HASH CURRENT_COUNT

  # -- Reset on new day --
  TODAY=$(date +%Y%m%d)
  if [[ -f "$ERROR_DATE_FILE" ]]; then
    STORED_DATE=$(cat "$ERROR_DATE_FILE" 2>/dev/null) || STORED_DATE=""
    if [[ "$STORED_DATE" != "$TODAY" ]]; then
      echo "0" > "$ERROR_COUNT_FILE"
      echo "" > "$ERROR_HASH_FILE"
      echo "$TODAY" > "$ERROR_DATE_FILE"
    fi
  else
    echo "$TODAY" > "$ERROR_DATE_FILE"
  fi

  # -- Update consecutive error state --
  if [[ -n "$CURRENT_HASH" ]]; then
    PREV_HASH=""
    if [[ -f "$ERROR_HASH_FILE" ]]; then
      PREV_HASH=$(cat "$ERROR_HASH_FILE" 2>/dev/null) || PREV_HASH=""
    fi

    if [[ "$CURRENT_HASH" == "$PREV_HASH" ]]; then
      # Same error repeating — increment counter
      CURRENT_COUNT=0
      if [[ -f "$ERROR_COUNT_FILE" ]]; then
        CURRENT_COUNT=$(cat "$ERROR_COUNT_FILE" 2>/dev/null) || CURRENT_COUNT=0
      fi
      [[ "$CURRENT_COUNT" =~ ^[0-9]+$ ]] || CURRENT_COUNT=0
      CURRENT_COUNT=$((10#$CURRENT_COUNT + 1))
      echo "$CURRENT_COUNT" > "$ERROR_COUNT_FILE"
      echo "[error-loop-tracker] Same error repeated: ${CURRENT_COUNT}x consecutive" >&2
    else
      # Different error — reset counter to 1, update hash
      echo "1" > "$ERROR_COUNT_FILE"
      echo "$CURRENT_HASH" > "$ERROR_HASH_FILE"
    fi
  else
    # Successful tool call — reset consecutive error counter
    echo "0" > "$ERROR_COUNT_FILE"
    echo "" > "$ERROR_HASH_FILE"
  fi
}

with_governor_lock update_error_state "$STATE_DIR" "$SESSION_KEY" "$CURRENT_HASH"

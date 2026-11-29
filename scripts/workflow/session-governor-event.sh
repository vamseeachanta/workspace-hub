#!/usr/bin/env bash
# Sourced by both governor hooks. Validate before a decoded ID reaches Bash
# (command substitution would otherwise strip trailing newlines from an ID).
governor_event_fields() {
  if command -v jq >/dev/null 2>&1; then
    local flags=-sj
    # Native Windows jq otherwise rewrites newlines inside error signatures.
    case ${OSTYPE:-} in msys*|cygwin*) flags=-bsj ;; esac
    jq "$flags" --arg mode "$1" '
      select(length == 1) | .[0] | select(type == "object")
      | select(.session_id | strings | test("\\A[A-Za-z0-9_-]{8,128}\\z"))
      | [.session_id] + (if $mode == "post" then
          (.tool_response | if type == "object" then . else {} end) as $r |
          [(.tool_name // "unknown"), ($r.is_error // false),
           (($r.content // $r.stderr // $r.stdout // "") | tostring | .[:200]),
           ((($r.stderr // "") | tostring) + " " + (($r.content // "") | tostring | .[:500])),
           ($r.exit_code // 0), ((.tool_input.command? // "") | tostring | .[:100])]
        else [] end)
      | map(tostring | split("\u0000") | join("")) | .[] + "\u0000"
    '
  else
    python3 -I -c '
import json, re, sys
event = json.load(sys.stdin)
sid = event["session_id"]
if not isinstance(sid, str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,128}", sid):
    sys.exit(1)

def text(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, separators=(",", ":"))

fields = [sid]
if sys.argv[1] == "post":
    response = event.get("tool_response")
    if not isinstance(response, dict):
        response = {}
    tool_input = event.get("tool_input")
    command = tool_input.get("command") if isinstance(tool_input, dict) else ""
    def first(*keys, default=""):
        return next((response[k] for k in keys if response.get(k) is not None and response[k] is not False), default)
    fields += [event.get("tool_name") or "unknown", first("is_error", default=False),
               text(first("content", "stderr", "stdout"))[:200],
               text(first("stderr")) + " " + text(first("content"))[:500],
               first("exit_code", default=0), text(command or "")[:100]]
sys.stdout.buffer.write(b"".join(text(v).replace("\0", "").encode("utf-8") + b"\0" for v in fields))
' "$1"
  fi
}

read_governor_event() {
  EVENT=()
  local field
  while IFS= read -r -d '' field; do
    EVENT+=("$field")
  done < <(if [[ ! -t 0 ]]; then head -c 65536 | governor_event_fields "$1" 2>/dev/null; fi)
  if [[ -z "${EVENT[0]:-}" ]]; then
    printf '[%s] Missing or invalid session_id in hook input; skipping session accounting.\n' "$2" >&2
    return 1
  fi
}

# Serialize state changes and the age sweep on a stable inode. The lock is
# released when the calling subshell exits, including on process termination.
with_governor_lock() (
  local action=$1
  shift
  mkdir -p "$STATE_DIR" || exit 1
  if command -v flock >/dev/null 2>&1; then
    exec 9>>"$STATE_DIR/.governor.lock" && flock -x 9 && "$action" "$@"
  else
    # Git Bash and macOS ship Perl without the util-linux flock command.
    # Keep the lock owner alive until the Bash state update finishes.
    local body
    body=$(declare -f "$action")
    perl -MFcntl=:flock -e '
      open my $lock, ">>", shift or die "open governor lock: $!";
      flock $lock, LOCK_EX or die "lock governor state: $!";
      system { $ARGV[0] } @ARGV;
      exit($? == -1 || ($? & 127) ? 1 : $? >> 8);
    ' "$STATE_DIR/.governor.lock" bash -c "$body"$'\n''"$@"' governor "$action" "$@"
  fi
)

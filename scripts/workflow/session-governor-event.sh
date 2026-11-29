#!/usr/bin/env bash
# Sourced by both governor hooks. Validate before a decoded ID reaches Bash
# (command substitution would otherwise strip trailing newlines from an ID).
governor_python() {
  uv python find 2>/dev/null || command -v python3 || command -v python
}

# Project just the top-level ID for PreToolUse. Skip nested values in place,
# including arbitrarily long Write content before the ID. Keep at most the
# opening/closing quotes plus six JSON escape bytes per permitted character.
governor_input() {
  if [[ $1 == post ]]; then
    head -c 65536
    return
  fi
  perl -e '
    my ($depth, $quoted, $escape, $key, $want, $token) = (0, 0, 0, 0, 0, "");
    my $id = "null";
    while (defined(my $c = getc STDIN)) {
      if ($quoted) {
        $token .= $c if $depth == 1 && length($token) <= 770;
        if ($escape) { $escape = 0; next }
        if ($c eq "\\") { $escape = 1; next }
        next unless $c eq q{"};
        $quoted = 0;
        next unless $depth == 1;
        if ($key) {
          $token =~ s/\\u00([[:xdigit:]]{2})/chr(hex($1))/ge;
          $want = $token eq q{"session_id"} ? 1 : 0;
          $key = 0;
        } elsif ($want == 2) {
          $id = $token if $token =~ /\A"(?:[A-Za-z0-9_-]|\\u00[[:xdigit:]]{2}){8,128}"\z/;
          last;
        }
      } elsif ($c eq q{"}) {
        $quoted = 1;
        $token = q{"};
      } elsif ($c eq "{" || $c eq "[") {
        if (!$depth) { last unless $c eq "{"; $key = 1 }
        ++$depth;
      } elsif ($c eq "}" || $c eq "]") {
        last if --$depth <= 0;
      } elsif ($depth == 1 && $c eq ":" && $want == 1) {
        $want = 2;
      } elsif ($depth == 1 && $c eq ",") {
        $key = 1;
        $want = 0;
      } elsif (!$depth && $c !~ /\s/) {
        last;
      }
    }
    # Let the hook producer finish writing even when the ID came first.
    1 while read STDIN, my $tail, 65536;
    print qq{{"session_id":$id}};
  '
}

governor_event_fields() {
  if command -v jq >/dev/null 2>&1; then
    local flags=-sj
    # Native Windows jq otherwise rewrites newlines inside error signatures.
    case ${OSTYPE:-} in msys*|cygwin*) flags=-bsj ;; esac
    jq "$flags" --arg mode "$1" '
      select(length == 1) | .[0] | select(type == "object")
      | [((.session_id | strings | select(test("\\A[A-Za-z0-9_-]{8,128}\\z"))) // "shared")] + (if $mode == "post" then
          (.tool_response | if type == "object" then . else {} end) as $r |
          [(.tool_name // "unknown"), ($r.is_error // false),
           (($r.content // $r.stderr // $r.stdout // "") | tostring | .[:200]),
           ((($r.stderr // "") | tostring) + " " + (($r.content // "") | tostring | .[:500])),
           ($r.exit_code // 0), ((.tool_input.command? // "") | tostring | .[:100])]
        else [] end)
      | map(tostring | split("\u0000") | join("")) | .[] + "\u0000"
    '
  else
    local python
    python=$(governor_python) || return 1
    "$python" -I -c '
import json, re, sys
def session_id(value):
    return value if isinstance(value, str) and re.fullmatch(r"[A-Za-z0-9_-]{8,128}", value) else "shared"

event = json.load(sys.stdin)
sid = session_id(event.get("session_id"))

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
  done < <(if [[ -t 0 ]]; then printf '{}'; else governor_input "$1"; fi | governor_event_fields "$1" 2>/dev/null)
  if [[ -z "${EVENT[0]:-}" ]]; then
    # An unavailable parser cannot authorize a call or clear an error streak.
    printf '[%s] Could not decode hook input.\n' "$2" >&2
    return 1
  fi
  if [[ ${EVENT[0]} == shared ]]; then
    printf '[%s] Missing or invalid session_id in hook input; using shared counter.\n' "$2" >&2
  fi
}

# All paths are direct children of the pinned state directory. Check the
# opened inode before truncating it, even when another process changes a name.
governor_file() {
  perl -MFcntl=:DEFAULT,:mode,:flock -MErrno=ENOENT -e '
    use strict;
    my ($op, $name) = splice @ARGV, 0, 2;
    die "invalid state name" if $name =~ m{/};
    my $flags = $op eq "read" ? O_RDONLY : O_RDWR | O_CREAT;
    my $fh;
    unless (sysopen($fh, $name, $flags | O_NOFOLLOW | O_NONBLOCK, 0600)) {
      exit 0 if $op eq "read" && $! == ENOENT;
      die "open governor state $name: $!";
    }
    my @st = stat($fh);
    die "unsafe governor state $name" unless @st && S_ISREG($st[2]) && $st[3] == 1 && $st[4] == $>;
    if ($op eq "read") {
      my $size = sysread($fh, my $value, 129);
      die "invalid governor state $name" unless defined($size) && $size <= 128;
      print $value;
    } elsif ($op eq "write") {
      my $value = "$ARGV[0]\n";
      syswrite($fh, $value) == length($value) or die "write $name: $!";
      truncate($fh, length($value)) or die "truncate $name: $!";
      close $fh or die "close $name: $!";
    } else {
      flock $fh, LOCK_EX or die "lock governor state: $!";
      system { $ARGV[0] } @ARGV;
      exit($? == -1 || ($? & 127) ? 1 : $? >> 8);
    }
  ' "$@"
}

with_governor_lock() (
  local action=$1 part parent body
  shift
  umask 077
  cd -P -- "$WS" || exit 1
  for part in .claude state session-governor; do
    parent=${PWD%/}
    [[ ! -L $part ]] && mkdir -p -- "$part" && cd -P -- "$part" &&
      [[ $PWD == "$parent/$part" ]] || exit 1
  done
  [[ -O . ]] || exit 1
  body=$(declare -f governor_file "$action")
  governor_file lock .governor.lock bash -c "$body"$'\n''"$@"' governor "$action" "$@"
)

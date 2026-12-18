#!/usr/bin/env bash
# ecosystem-data-nudge.sh — UserPromptSubmit hook (#801)
# When a prompt mentions an engineering domain, emit ONE line pointing to the
# ecosystem data-source catalog + the ecosystem-data-sources skill, so a session
# proactively surfaces available data instead of the user re-prompting.
#
# Contract (verified against skill-nudge-start.sh): read hook JSON on stdin,
# echo context to STDOUT, exit 0. NEVER block the prompt. Fail-open.
# Fires at most once per domain per session (keyed on session_id).
set -uo pipefail

WS="${WORKSPACE_HUB:-$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." 2>/dev/null && pwd)}"
MAP="${WS}/.claude/hooks/ecosystem-domain-map.json"

# Fail-open: no map or no jq -> silently do nothing.
command -v jq >/dev/null 2>&1 || exit 0
[[ -f "$MAP" ]] || exit 0

INPUT=""
IFS= read -r -d '' INPUT || true   # builtin stdin slurp (no cat spawn)

# One jq spawn per prompt (#3349): it parses stdin and emits, per domain, the
# name, home repo, precedent flag and one keyword alternation. Matching is bash
# [[ =~ ]], so no process starts per keyword. Control characters in the prompt
# become spaces, which keeps the output line-based. Bad stdin -> no output.
US=$'\x1f'
CFG="$(printf '%s' "$INPUT" | jq -r --slurpfile m "$MAP" '
    def esc: gsub("(?<c>[.\\[\\]\\\\*^$()+?{}|])"; "\\" + .c);
    ((.session_id // "nosession") | tostring | gsub("[^a-zA-Z0-9._-]"; "-")),
    ((.prompt // "") | tostring | ascii_downcase | gsub("[[:cntrl:]]"; " ")),
    ($m[0].domains | to_entries | sort_by(.key)[]
      | [.key, (.value.repo_home // ""), (.value.has_ace_share_precedent | tostring),
         ([.value.keywords[]? | select(. != "") | ascii_downcase | esc] | join("|"))]
      | join("\u001f"))
  ' 2>/dev/null)" || true
[[ -n "$CFG" ]] || exit 0
mapfile -t LINES_OUT <<< "${CFG//$'\r'/}"
SID="${LINES_OUT[0]:-nosession}"
PROMPT_LC="${LINES_OUT[1]:-}"
[[ -n "$PROMPT_LC" ]] || exit 0

# State dir is injectable for test isolation; production defaults to /tmp
# (session_id is globally unique per session, so the once-per-session key is safe).
STATE="${ECOSYSTEM_NUDGE_STATE_DIR:-/tmp}/claude-${SID}-ecodomains"
FIRED=()
[[ -f "$STATE" ]] && mapfile -t FIRED < "$STATE" 2>/dev/null
SEEN="${US}$(IFS="$US"; printf '%s' "${FIRED[*]-}")${US}"

# First domain with a keyword hit that has not fired this session: emit + record.
for line in "${LINES_OUT[@]:2}"; do
    IFS="$US" read -r domain repo prec keywords <<< "$line"
    [[ -n "$domain" && -n "$keywords" ]] || continue
    [[ "$SEEN" == *"${US}${domain}${US}"* ]] && continue
    RE="(^|[^a-z0-9])(${keywords})([^a-z0-9]|$)"
    [[ "$PROMPT_LC" =~ $RE ]] || continue
    extra=""
    [[ "$prec" == "true" ]] && extra=" Latent ACE_SHARE precedent exists; read it."
    echo "[ecosystem-data] This looks like **${domain}** work (home: ${repo:-?}). We likely already have data — see llm-wiki \`data/domain-database-index.yml\` and invoke the \`ecosystem-data-sources\` skill for sources + the domain-database issue.${extra}"
    { printf '%s\n' "$domain" >> "$STATE"; } 2>/dev/null || true
    exit 0
done

exit 0

#!/usr/bin/env bash
# Daily on the Windows machines: skill candidates go to this public repository,
# agent logs go to the private snapshot repository.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_HUB="$(cd "${SCRIPT_DIR}/../.." && pwd)"
source "${SCRIPT_DIR}/lib/git-safe.sh"

COMPUTER_NAME="${COMPUTERNAME:-windows-machine}"
git_safe_init "$WS_HUB"
cd "$WS_HUB"

WORKSPACE_HUB="$WS_HUB"
DRY_RUN=false
PY_RUN=(uv run python)
log() { echo "[win-session-state] $*"; }
source "${SCRIPT_DIR}/lib/private-snapshot.sh"

# A failed private copy leaves the logs on this machine and fails the job at the
# end; it never falls back to the public repository.
private_status=0
if ! { stage_private_agent_logs "${AGENT_LOG_DIRS[@]}" && finalize_claude_private_snapshot_repo; }; then
  log "ERROR: agent logs were not copied to the private snapshot repo; they remain on this machine"
  private_status=1
fi

git_safe_sync "chore: session learnings from ${COMPUTER_NAME}" \
  .claude/state/candidates/

exit "$private_status"

#!/usr/bin/env bash
# commit-learning-artifacts.sh — Git-add + commit all learning state that gitignore allows
#
# Called at the end of comprehensive-learning-nightly.sh to ensure
# insights and cross-agent state survive machine loss. The raw agent logs
# (corrections, patterns, reflect-history, session-signals) go to the private
# snapshot repository instead.
#
# Usage: bash scripts/cron/commit-learning-artifacts.sh [--dry-run]
# Cron:  Called by comprehensive-learning-nightly.sh (last step)
#
# Snapshot redaction and normal commit hooks remain enabled.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE_HUB="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$WORKSPACE_HUB"

DRY_RUN=false
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=true ;;
  esac
done

log() { echo "[commit-learning-artifacts] $*"; }

# Source git-safe if available (for coordinated git access)
GIT_SAFE_LOG_PREFIX="[commit-learning]"
if [[ -f "${WORKSPACE_HUB}/scripts/cron/lib/git-safe.sh" ]]; then
  source "${WORKSPACE_HUB}/scripts/cron/lib/git-safe.sh"
  git_safe_init "$WORKSPACE_HUB"
fi

# ── C20: every host copy into this PUBLIC tree goes through the redactor ──
# The snapshots below copy host agent state (codex history, memories) into a
# public repository. Each copy is redacted by the identifier gate's Redactor
# (scripts/legal/public_redaction.py); a file whose name carries an identifier
# is not copied at all. The private deny list (WORKSPACE_HUB_DENY_LIST) extends
# the redactor when this host has one; without it the public rules apply (S01).
# If the redactor cannot load -- a missing rules file, a named list or map that
# is absent -- nothing is snapshotted and nothing is committed.
if [[ -n "${WORKSPACE_HUB_PYTHON:-}" ]]; then
  PY_RUN=("$WORKSPACE_HUB_PYTHON")
else
  PY_RUN=(uv run python)
fi
PUBLIC_REDACTION="${WORKSPACE_HUB}/scripts/legal/public_redaction.py"
# The private client codename map, when this host has one, extends the redactor.
PII_MAP="${PII_CODENAME_MAP:-${WORKSPACE_HUB}/config/agents/.client-codename-map.local.yaml}"
if [[ -z "${LEGAL_CLIENT_MAP:-}" && -f "$PII_MAP" ]]; then
  export LEGAL_CLIENT_MAP="$PII_MAP"
fi
if ! "${PY_RUN[@]}" "$PUBLIC_REDACTION" self-check; then
  log "ERROR: the public redactor cannot load -- nothing snapshotted or committed (C20)"
  exit 1
fi

# Copy SRC to DEST through the redactor. Absent SRC is not an error (optional
# host state); a failed redaction is.
redact_copy() {
  local src="$1" dest="$2"
  [[ -f "$src" ]] || return 0
  mkdir -p "$(dirname "$dest")"
  "${PY_RUN[@]}" "$PUBLIC_REDACTION" copy "$src" "$dest"
}
pii_snapshot_copy() { redact_copy "$1" "$2"; }
fail_closed() { log "ERROR: redacting copy failed -- nothing committed (C20)"; exit 1; }

# Private snapshot repository: functions and the list of private log folders.
source "${WORKSPACE_HUB}/scripts/cron/lib/private-snapshot.sh"

# ── Snapshot agent memories ───────────────────────────────────────────
log "Snapshotting agent memories..."

# Hermes memories (#1777) — private snapshot repo only.
if [[ -f "${HOME}/.hermes/memories/MEMORY.md" ]]; then
  stage_private_snapshot_file "${HOME}/.hermes/memories/MEMORY.md" config/agents/hermes/memories/MEMORY.md.snapshot || fail_closed
  stage_private_snapshot_file "${HOME}/.hermes/memories/USER.md" config/agents/hermes/memories/USER.md.snapshot || fail_closed
fi

# Claude Code project memory (#1779) — private snapshot repo only.
# Owner decision E07: Claude memory snapshots are not written to this public
# checkout. They are copied to the private snapshot repository above; the public
# repo keeps only the live .claude/memory bridge surface.
CLAUDE_MEM="${HOME}/.claude/projects/-mnt-local-analysis-workspace-hub/memory"
if [[ -d "$CLAUDE_MEM" ]]; then
  copy_claude_private_memory_dir "$CLAUDE_MEM" || fail_closed
fi
CLAUDE_MEM_WED="${HOME}/.claude/projects/-mnt-local-analysis-workspace-hub-worldenergydata/memory"
if [[ -d "$CLAUDE_MEM_WED" ]]; then
  copy_claude_private_file "$CLAUDE_MEM_WED/MEMORY.md" worldenergydata-MEMORY.md || fail_closed
fi
# Codex state (#1781) — private snapshot repo only. history.jsonl is raw prompt
# history and must not be staged in this public repository.
if [[ -d "${HOME}/.codex" ]]; then
  stage_private_snapshot_file "${HOME}/.codex/rules/default.rules" config/agents/codex/state-snapshots/default.rules || fail_closed
  stage_private_snapshot_file "${HOME}/.codex/history.jsonl" config/agents/codex/state-snapshots/history.jsonl || fail_closed
  stage_private_snapshot_file "${HOME}/.codex/session_index.jsonl" config/agents/codex/state-snapshots/session_index.jsonl || fail_closed
fi

# Gemini state (#1781) — private snapshot repo only.
if [[ -d "${HOME}/.gemini" ]]; then
  stage_private_snapshot_file "${HOME}/.gemini/state.json" config/agents/gemini/state-snapshots/state.json || fail_closed
  stage_private_snapshot_file "${HOME}/.gemini/projects.json" config/agents/gemini/state-snapshots/projects.json || fail_closed
fi

if [[ -f .claude/state/cross-agent-memory.yaml ]]; then
  stage_private_snapshot_file .claude/state/cross-agent-memory.yaml .claude/state/cross-agent-memory.yaml || fail_closed
fi

# ── Redact session-signals before staging ─────────────────────────────
REDACT_SCRIPT="${WORKSPACE_HUB}/scripts/cron/redact-session-signals.sh"
if [[ -x "$REDACT_SCRIPT" ]]; then
  log "Redacting session-signals..."
  bash "$REDACT_SCRIPT" 2>&1 || log "WARNING: session-signal redaction had errors"
fi

# Agent logs (owner decision 2b) — private snapshot repo only.
stage_private_agent_logs "${AGENT_LOG_DIRS[@]}" || fail_closed

finalize_claude_private_snapshot_repo || fail_closed

# ── Codename-redact client identifiers from learning state (#3097) ─────
# Defense-in-depth: the learning pipeline emits client names into committed
# state. Codename-redact them using a PRIVATE local map (the real names live
# only in the private aceengineer-strategy archive — never in this public repo).
# Provision per cron host: copy
#   aceengineer-strategy/pii-remediation/3097-2026-06-14/client-codename-map.yaml
# to $PII_CODENAME_MAP (default below). If absent, warn and retain the
# existing public redactor; no identifier gate runs at commit time.
PII_REDACTOR="${WORKSPACE_HUB}/scripts/legal/redact-client-pii.py"
if [[ -f "$PII_MAP" && -f "$PII_REDACTOR" ]]; then
  log "Codename-redacting client identifiers from learning state..."
  uv run python "$PII_REDACTOR" --map "$PII_MAP" --root "$WORKSPACE_HUB" \
    .claude/state/cc-insights .claude/state/candidates .claude/state/graduation .claude/state/trends \
    .claude/state/skill-eval-results \
    2>&1 || log "WARNING: client redaction had errors"
else
  log "WARNING: PII codename map not found ($PII_MAP) — skipping optional client codename redaction"
fi

# ── Stage learning artifacts ──────────────────────────────────────────
log "Staging learning artifacts..."

# .claude/state/ directories (already excepted in .gitignore). The agent log
# folders in AGENT_LOG_DIRS are not here: they went to the private repo above.
STATE_DIRS=(
  .claude/state/cc-insights/
  .claude/state/candidates/
  .claude/state/graduation/
  .claude/state/trends/
  .claude/state/skill-eval-results/
)

STATE_FILES=(
  .claude/state/learned-patterns.json
  .claude/state/skill-scores.yaml
  .claude/state/cc-user-insights.yaml
  .claude/state/hermes-insights.yaml
  .claude/state/drift-summary.yaml
  .claude/state/portfolio-signals.yaml
  .claude/state/readiness-issues.md
  .claude/state/session-health.yaml
  .claude/state/correction-trend-meta.json
  .claude/state/correction-confidence-threshold.json
  .claude/state/skill-scope-classification.json
)

staged=0

for dir in "${STATE_DIRS[@]}"; do
  if [[ -d "$dir" ]]; then
    git add "$dir" 2>/dev/null && ((staged++)) || true
  fi
done

for file in "${STATE_FILES[@]}"; do
  if [[ -f "$file" ]]; then
    git add "$file" 2>/dev/null && ((staged++)) || true
  fi
done

# logs/orchestrator/ exports are raw session dumps with client names in commands —
# NOT learning artifacts. Skip staging them; they trigger legal deny-list (client references)
# and serve no purpose in the repo. (#1985)

# .gitignore itself (in case we just added exceptions)
git add .gitignore 2>/dev/null || true

log "Staged $staged artifact sources"

# ── Preserve existing staged snapshot redaction ──────────────────────
# Re-stage redacted output. Redaction failures still stop snapshot publication;
# the retired identifier/scanner gate is not invoked.
mapfile -d '' STAGED_FILES < <(git diff --cached --name-only --diff-filter=ACMR -z 2>/dev/null || true)
if (( ${#STAGED_FILES[@]} > 0 )); then
  if ! "${PY_RUN[@]}" "$PUBLIC_REDACTION" inplace "${STAGED_FILES[@]}"; then
    git reset -q HEAD -- . >/dev/null 2>&1 || true
    fail_closed
  fi
  git add -- "${STAGED_FILES[@]}" 2>/dev/null || true
fi

# ── Check if anything changed ─────────────────────────────────────────
if git diff --cached --quiet 2>/dev/null; then
  log "No changes to commit"
  exit 0
fi

# Show what would be committed
CHANGED=$(git diff --cached --stat 2>/dev/null | tail -1)
log "Changes: $CHANGED"

if $DRY_RUN; then
  log "[dry-run] Would commit the above changes"
  git diff --cached --name-only
  git reset HEAD -- . >/dev/null 2>&1 || true
  exit 0
fi

# ── Commit and push ──────────────────────────────────────────────────
DATE_STAMP=$(date +%Y-%m-%d)

if type -t git_safe_commit >/dev/null 2>&1; then
  git_safe_commit "chore(nightly): commit learning artifacts ${DATE_STAMP}"
  git_safe_push
else
  git commit -m "chore(nightly): commit learning artifacts ${DATE_STAMP}"
  git push 2>/dev/null || log "WARNING: git push failed — changes committed locally"
fi

log "Learning artifacts committed and pushed (${DATE_STAMP})"

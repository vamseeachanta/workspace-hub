# Plan for #4471: cron researcher failure diagnostics — UTC day selection, bounded stderr, exit-code classification

> **Status:** draft
> **Complexity:** T2
> **Date:** 2026-11-11
> **Issue:** https://github.com/vamseeachanta/workspace-hub/issues/4471
> **Client:** N/A
> **Lane:** lane:claude
> **Review artifacts:** scripts/review/results/2026-11-11-plan-4471-claude.md | ...-codex.md

---

## Resource Intelligence Summary

### Existing repo code
- Found: `scripts/cron/gsd-researcher-nightly.sh` — the script under repair; three concrete bugs identified below
- Found: `scripts/cron/tests/test_gsd_researcher_nightly.sh` — test file exists; gap: no fake-executable isolation tests for success/failure/timeout/redaction paths
- Gap: No bounded stderr capture or redaction layer exists in `run_claude()`

### Standards
Not applicable — cron script improvement, no engineering standards involved.

### LLM Wiki pages consulted
No relevant wiki pages.

### Documents consulted
- Issue #4471 body — describes three failure-diagnostic deficiencies: UTC day selection, stderr capture, exit-code classification
- `scripts/cron/gsd-researcher-nightly.sh` lines 22-23 — DATE uses `-u` (UTC) but DAY_NUM does not
- `scripts/cron/gsd-researcher-nightly.sh` lines 269-280 — `run_claude()` pipes stderr directly to log file without bound or redaction
- `scripts/cron/gsd-researcher-nightly.sh` lines 299-309 — exit codes 124 (SIGTERM sent) and 137 (SIGKILL fired) both map to "CLI timeout", losing the kill-after-10s distinction

### Gaps identified
- Bug 1: `DAY_NUM=$(date +%u)` on line 23 uses local timezone; on a machine with UTC+N offset, runs near midnight can pick the wrong domain. `date -u +%u` is the fix.
- Bug 2: `run_claude()` redirects stderr (`2>>"$LOG_FILE"`) with no size cap and no redaction. If the CLI emits credentials, tokens, or key material in stderr, that lands unredacted in a log file. Bounded capture via a temp file + filtered copy is the safe pattern.
- Bug 3: `timeout --kill-after=10s` sends SIGTERM (rc=124) first; if the process ignores it, SIGKILL fires (rc=137). Collapsing both to "CLI timeout" hides kill events, complicating post-mortem. The case statement must distinguish them.

### Evidence (embedded verification)

**Issue statuses** (verified 2026-11-11 via `gh issue view`):
- `#4471` — OPEN — cron researcher failure diagnostics

**File existence** (`ls -la` 2026-11-11):
- EXISTS: scripts/cron/gsd-researcher-nightly.sh
- EXISTS: scripts/cron/tests/test_gsd_researcher_nightly.sh

**Line excerpts** (`sed -n 22,24p scripts/cron/gsd-researcher-nightly.sh`):
```
DATE=$(date -u +%Y-%m-%d)
DAY_NUM=$(date +%u)  # 1=Mon, 7=Sun
TIME_BUDGET=300
```

**Line excerpts** (`sed -n 269,280p scripts/cron/gsd-researcher-nightly.sh`):
```
run_claude() {
    local context="$1"
    printf '%s\n' "$context" | timeout --kill-after=10s "$TIME_BUDGET" claude -p "$PROMPT" \
        --model "$MODEL" \
        --tools "Read,WebSearch" \
        --allowedTools "Read WebSearch" \
        --max-budget-usd "$BUDGET" \
        --no-session-persistence \
        2>>"$LOG_FILE"
}
```

**Line excerpts** (`sed -n 299,310p scripts/cron/gsd-researcher-nightly.sh`):
```
CALL_RC=$?
if [[ "$CALL_RC" -ne 0 || -z "${RESULT//[[:space:]]/}" ]]; then
    case "$CALL_RC" in
        124|137) FAILURE="CLI timeout" ;;
        0) FAILURE="CLI empty output" ;;
        *) FAILURE="CLI failure" ;;
    esac
```

**Gap proofs**:
- `grep -c "fake_claude\|FAKE_CLAUDE\|stub_claude" scripts/cron/tests/test_gsd_researcher_nightly.sh` → 0 → no fake-executable isolation tests exist

**Reproduction proofs**:
N/A — these are code-review bugs, not runtime failures requiring a reproduction run. The code paths are verified by reading the source.

---

## Artifact Map

| Artifact | Path |
|---|---|
| This plan | docs/plans/2026-11-11-issue-4471-cron-researcher-failure-diagnostics.md |
| Implementation | `scripts/cron/gsd-researcher-nightly.sh` |
| Tests | `scripts/cron/tests/test_gsd_researcher_nightly.sh` |
| Plan review — Claude | scripts/review/results/2026-11-11-plan-4471-claude.md |
| Plan review — Codex | scripts/review/results/2026-11-11-plan-4471-codex.md |

---

## Deliverable

`scripts/cron/gsd-researcher-nightly.sh` will use UTC-based day selection, bounded+filtered stderr capture in `run_claude()`, and distinct exit-code labels for SIGTERM (124) vs SIGKILL (137); `test_gsd_researcher_nightly.sh` will gain fake-executable isolation tests covering each path.

---

## Pseudocode

```
# Fix 1: UTC day selection (line 23)
DAY_NUM=$(date -u +%u)   # was: date +%u — no -u flag

# Fix 2: bounded+filtered stderr in run_claude()
run_claude() {
    local context="$1"
    local stderr_tmp
    stderr_tmp=$(mktemp)
    printf '%s\n' "$context" \
        | timeout --kill-after=10s "$TIME_BUDGET" claude -p "$PROMPT" \
            --model "$MODEL" \
            --tools "Read,WebSearch" \
            --allowedTools "Read WebSearch" \
            --max-budget-usd "$BUDGET" \
            --no-session-persistence \
            2>"$stderr_tmp"
    local rc=$?
    # Redact: strip lines containing "key", "token", "secret", "auth", "password"
    # Cap: at most 200 lines to prevent unbounded log growth
    grep -viE "(key|token|secret|auth|password)" "$stderr_tmp" \
        | head -200 >> "$LOG_FILE"
    rm -f "$stderr_tmp"
    return $rc
}

# Fix 3: distinguish SIGTERM vs SIGKILL in exit-code case
case "$CALL_RC" in
    124) FAILURE="CLI timeout (SIGTERM)" ;;
    137) FAILURE="CLI killed (SIGKILL after kill-after)" ;;
    0)   FAILURE="CLI empty output" ;;
    *)   FAILURE="CLI failure" ;;
esac

# Tests: fake-executable pattern in test_gsd_researcher_nightly.sh
setup_fake_claude() {
    local exit_code="$1" output="$2"
    mkdir -p "$TEST_BIN_DIR"
    printf '#!/usr/bin/env bash\nprintf "%%s\n" "%s"\nexit %d\n' \
        "$output" "$exit_code" > "$TEST_BIN_DIR/claude"
    chmod +x "$TEST_BIN_DIR/claude"
    export PATH="$TEST_BIN_DIR:$PATH"
}
test_success_path:  setup_fake_claude 0 "# Research: ai-tooling — 2026-11-11"; run; assert output written
test_timeout_path:  setup_fake_claude 124 ""; run; assert FAILURE="CLI timeout (SIGTERM)" logged
test_killed_path:   setup_fake_claude 137 ""; run; assert FAILURE="CLI killed (SIGKILL..." logged
test_redaction:     setup_fake_claude 0 "token=abc123"; check log does NOT contain "token=abc123"
```

---

## Files to Change

| Action | Path | Reason |
|---|---|---|
| Modify | `scripts/cron/gsd-researcher-nightly.sh` | Fix UTC flag (line 23), bounded+filtered stderr (lines 269-280), exit-code distinction (lines 299-309) |
| Modify | `scripts/cron/tests/test_gsd_researcher_nightly.sh` | Add fake-executable isolation tests for all four paths above |

---

## TDD Test List

| Test name | What it verifies | Expected input | Expected output |
|---|---|---|---|
| test_day_num_uses_utc | DAY_NUM set by UTC not local tz | Mocked `date -u +%u` returning 3 | DOMAIN=ai-tooling |
| test_run_claude_success | Output written on exit 0 | fake-claude exits 0, prints valid research | Output file contains research |
| test_run_claude_timeout_sigterm | SIGTERM (rc=124) logged as "CLI timeout (SIGTERM)" | fake-claude exits 124 | Log contains "CLI timeout (SIGTERM)" |
| test_run_claude_killed_sigkill | SIGKILL (rc=137) logged as "CLI killed (SIGKILL..." | fake-claude exits 137 | Log contains "CLI killed (SIGKILL" |
| test_stderr_redaction | Lines with "token" stripped from log | fake-claude emits "token=abc" on stderr | Log does NOT contain "token=abc" |
| test_stderr_cap | Log capped at 200 lines from stderr | fake-claude emits 500 lines on stderr | Log adds ≤200 stderr lines |

---

## Acceptance Criteria

- [ ] `DAY_NUM=$(date -u +%u)` replaces `$(date +%u)` in `gsd-researcher-nightly.sh:23`
- [ ] `run_claude()` uses temp file for stderr, pipes through `grep -viE` redaction filter and `head -200`, then appends to `$LOG_FILE`
- [ ] Exit-code case statement distinguishes `124` ("CLI timeout (SIGTERM)") from `137` ("CLI killed (SIGKILL after kill-after)")
- [ ] All six fake-executable tests in `test_gsd_researcher_nightly.sh` pass
- [ ] No regression: `uv run pytest scripts/cron/tests/ -v` passes (or equivalent test runner for bash tests)
- [ ] Dry-run: `bash scripts/cron/gsd-researcher-nightly.sh --dry-run` exits 0 on the modified script

---

## Adversarial Review Summary

<!-- Filled in after adversarial review completes. Do not post status:plan-approved. -->

| Provider | Verdict | Key findings |
|---|---|---|
| Claude | PENDING | — |
| Codex | PENDING | — |

**Overall result:** PENDING

---

## Retention

**Basis:** [Boundary policy, Section 8.1](../document-intelligence/durable-vs-transient-knowledge-boundary.md#81-retention-schedule) (#2209): plan files are retained for the issue lifetime plus 30 days.

```json
{
  "issue": "#4471",
  "artifact_class": "plan",
  "issue_state": "open",
  "closed_on": null,
  "retention_days": 30,
  "retention_basis": "../document-intelligence/durable-vs-transient-knowledge-boundary.md#81-retention-schedule",
  "retention_status": "advisory",
  "disposition": "archive"
}
```

---

## Risks and Open Questions

- **Risk:** The grep-based redaction filter uses a keyword list; a credential in an unexpected format (e.g., base64-encoded) would not be caught. This plan uses keyword matching as a best-effort improvement over the current zero-redaction state; a follow-on issue should track comprehensive log sanitization.
- **Risk:** bash tests in `test_gsd_researcher_nightly.sh` may need a test harness (bats or plain bash); verify the existing test file's runner before adding new tests.
- **Open:** Should the stderr size cap (200 lines) be configurable via an environment variable? Flag for user during review.

---

## Complexity: T2

**T2** — two files modified, TDD required (bash fake-executable tests), three distinct bug fixes with behavioral changes.

# Agent logs and shared learnings

Decision 2, 11 December 2026. Agent logs record prompts word for word, so client text
kept reaching this public repository. The logs are no longer shared; the learnings drawn from
them are.

## What changed

- The four log folders `.claude/state/corrections/`, `.claude/state/patterns/`,
  `.claude/state/reflect-history/` and `.claude/state/session-signals/` are no longer tracked.
  Neither are the Codex prompt history and session index
  (`config/agents/codex/state-snapshots/history.jsonl`, `session_index.jsonl`) or the four
  one-off `.planning/quick/review-2760-*.out` files. `.gitignore` keeps new logs out.
- The root-level `state/session-signals/`, `state/reflect-history/` and
  `state/learned-patterns.jsonl` are also removed from the tracked tree and ignored.
  `scripts/analysis/daily-reflect.sh` writes to the ignored
  `.claude/state/reflect-history/` directory. New `.planning/quick/*.out` tool
  outputs are ignored; historical outputs other than the four named above remain
  pending a separate retention review.
- Raw logs are not committed anywhere central. `scripts/cron/commit-learning-artifacts.sh`
  (nightly) no longer stages the four folders or copies the Codex history to the private
  snapshot repository. `scripts/cron/win-session-state-commit.sh` (Windows, daily) no longer
  commits correction logs. `scripts/learning/comprehensive-learning.sh` no longer commits the
  folders from secondary machines.
- The learnings distilled from the logs up to 11 December 2026 (rules, lessons, patterns and
  candidates) are in one file in the private snapshot repository:
  `learnings/agent-learnings.md`. Its format is described at the top of the file.

## How the nightly run uses it

The nightly run reads the logs on its own machine, as before, plus the shared learnings file
(phase 0 in `scripts/analysis/comprehensive_learning_pipeline.py`). It finds the file through
`AGENT_LEARNINGS_FILE`, or else `learnings/agent-learnings.md` in the private snapshot clone
(`CLAUDE_MEMORY_SNAPSHOT_PRIVATE_CLONE`). Phase 0 keeps a local index in
`.claude/state/shared-learnings-index.json`, which is ignored. Phase 7 does not raise a work
item for a candidate that the shared file already records.

When a machine learns something new that others should know, add it to the shared file in
the private repository as a new item. Do not copy log text into it, and keep client, person
and machine names out.

## Before this change merges

Merging deletes the tracked log files from every checkout at its next `git pull`. Each
machine copies its four log folders and the three root-level raw-log locations outside
the repository first, then copies them back after the pull. They are ignored from then
on, so local log writers keep working. New daily reflection reports use the ignored
output directory described above.

Git history is not rewritten, so the old versions stay in history.

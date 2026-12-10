# Agent logs: move to the private snapshot repository

Owner decision 2b, 10 December 2026. Agent logs record prompts word for word, so client text
keeps reaching them. They move from this public repository to the private repository
`claude-memory-snapshots`.

## What moves

`config/agents/private-log-paths.txt` is the list for the commands below. It covers 832
tracked files:

| Path | Tracked files |
|---|---:|
| `.claude/state/corrections/` | 114 |
| `.claude/state/patterns/` | 178 |
| `.claude/state/reflect-history/` | 31 |
| `.claude/state/session-signals/` | 503 |
| `config/agents/codex/state-snapshots/history.jsonl` | 1 |
| `config/agents/codex/state-snapshots/session_index.jsonl` | 1 |
| `.planning/quick/review-2760-claude.out` | 1 |
| `.planning/quick/review-2760-codex.out` | 1 |
| `.planning/quick/review-2760-focused-source-update-claude.out` | 1 |
| `.planning/quick/review-2760-focused-source-update-codex.out` | 1 |

## What has already changed

- `scripts/cron/commit-learning-artifacts.sh` (nightly) and
  `scripts/cron/win-session-state-commit.sh` (daily, Windows) copy the four folders to
  `hosts/<machine>/` in the private repository, through `scripts/cron/lib/private-snapshot.sh`.
  They stop if GitHub does not report that repository as private.
- `scripts/learning/comprehensive-learning.sh` no longer commits the folders from secondary
  machines.
- `.gitignore` excludes the folders and the two Codex history files, so new logs are not added.

The files listed above are **still tracked**. Until they are removed, a job that runs
`git add -u` (`sync-ecosystem`, `sync-machine-branch`) can still publish changes to them.

## The move

Removing the files here deletes them from every checkout at its next `git pull`, so each
machine makes its own copy first.

1. Confirm the repository is private:
   `gh repo view vamseeachanta/claude-memory-snapshots --json visibility`.
2. On each machine with a workspace-hub checkout, from the repository root (Git Bash on
   Windows), before it pulls the removal:

   ```bash
   copy=~/agent-logs-before-move
   mkdir -p "$copy"
   tar -cf - -T config/agents/private-log-paths.txt | tar -xf - -C "$copy"
   (cd "$copy" && find . -type f ! -name SHA256SUMS -exec sha256sum {} + > SHA256SUMS)
   ```

3. Copy each machine's folder into `hosts/<machine>/` in the private repository, then commit
   and push there.
4. When every machine is confirmed, remove the files from this repository in one pull request:

   ```bash
   git rm -r -q --cached --pathspec-from-file=config/agents/private-log-paths.txt
   ```

5. After pulling the removal, each machine copies its four folders back from its own copy.
   They are ignored by then, so the hooks and the nightly run keep working on them.

## After the move

- `tests/legal/test_swept_json_files_parse.py` reads eight correction logs by name. Update it
  in the removal pull request, and drop the moved files from `.legal-identifier-gate.yaml`.
- The nightly learning run reads only the logs on its own machine. To learn from all machines
  again, it needs to read `hosts/*/` in the private repository.
- Git history is not rewritten, so the old versions stay in history.

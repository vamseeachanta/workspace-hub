#!/usr/bin/env bash
# install-soul-runtime.sh — RETIRED 19 Dec 2026 (#4645).
#
# The standing instruction set for every AI session is the 10 rules in fleet-ops
# harness/AGENTS.md, installed into ~/.claude/CLAUDE.md, ~/.codex/AGENTS.md and
# ~/.gemini/GEMINI.md by fleet-ops harness/deploy_harness.sh. The SOUL runtimes in
# config/agents/ are reference only and are no longer deployed. This script used
# to symlink those same files to the SOUL runtimes, which would overwrite the
# 10 rules, so it now deploys nothing and changes nothing. The previous body is in
# git history.
#
# Summary line kept in the old shape for callers that parse it.
echo "install-soul-runtime.sh: retired; SOUL runtimes are reference only, nothing deployed"
echo "Summary: 0 created, 0 unchanged, 0 skipped, 0 failed (retired)"
exit 0

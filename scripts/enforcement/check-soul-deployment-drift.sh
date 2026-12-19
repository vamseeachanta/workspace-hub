#!/usr/bin/env bash
# check-soul-deployment-drift.sh — RETIRED 19 Dec 2026 (#4645).
#
# The SOUL runtimes are reference only and are no longer deployed, so there is no
# SOUL deployment to compare against origin/main. What a machine loads is now the
# 10 rules from fleet-ops harness/AGENTS.md; fleet-ops harness/machine_check.sh
# compares ~/.claude/CLAUDE.md against that file every day.
#
# Accepts the old arguments and exits 0. The previous body is in git history.
QUIET=0
for a in "$@"; do
    case "$a" in
        --quiet) QUIET=1 ;;
        --no-fetch|--self-test) ;;
        -h|--help) sed -n '2,9p' "$0"; exit 0 ;;
        *) echo "unknown argument: $a" >&2; exit 2 ;;
    esac
done
[[ "$QUIET" == 1 ]] || echo "soul deployment drift: retired; SOUL runtimes are reference only (see fleet-ops harness/machine_check.sh)"
exit 0

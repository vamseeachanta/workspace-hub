#!/usr/bin/env python3
"""Count Gemini `agy` runs per day and per week from RESULT comments.

Gemini runs on the owner's subscription through the `agy` CLI, which exposes no
quota percentage. The honest usage figure is a COUNT: each agy run is logged as
a RESULT comment on the fleet-ops ledger issue. This module turns comment
records ({"created_at": ISO, "body": text}) into a ledger of runs per UTC day,
and summarises it for the seat status. It never estimates a percentage.

Usage:
  gh api repos/<owner>/<repo>/issues/<n>/comments --paginate |       gemini_agy_runs.py --merge config/ai-tools/gemini-agy-runs.json
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

DEFAULT_LEDGER = Path(__file__).resolve().parents[2] / "config/ai-tools/gemini-agy-runs.json"
_RESULT_RE = re.compile(r"^\s*(?:#+\s*)?\**RESULT(?![A-Za-z0-9_])", re.IGNORECASE)
_AGY_RE = re.compile(r"(?<![A-Za-z0-9_])agy(?![A-Za-z0-9_])|gemini-4-", re.IGNORECASE)


def is_agy_result(body: str) -> bool:
    """A RESULT comment that names agy or a gemini-4 model."""
    return bool(body and _RESULT_RE.search(body) and _AGY_RE.search(body))


def count_by_day(comments: list[dict]) -> dict[str, int]:
    out: dict[str, int] = {}
    for c in comments:
        if not is_agy_result(c.get("body") or ""):
            continue
        day = str(c.get("created_at") or "")[:10]
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
            out[day] = out.get(day, 0) + 1
    return out


def summarise(per_day: dict[str, int], at: dt.datetime) -> dict:
    today = at.date()
    week_start = today - dt.timedelta(days=6)
    week = 0
    for day, n in per_day.items():
        try:
            d = dt.date.fromisoformat(day)
        except ValueError:
            continue
        if week_start <= d <= today:
            week += int(n)
    return {"runs_today": int(per_day.get(today.isoformat(), 0)), "runs_last_7_days": week}


def load_ledger(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"per_day": {}}
    if not isinstance(data.get("per_day"), dict):
        data["per_day"] = {}
    return data


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--merge", type=Path, default=DEFAULT_LEDGER, help="ledger JSON to update from stdin comments")
    args = p.parse_args(argv)
    raw = json.load(sys.stdin)
    comments = raw if isinstance(raw, list) else [raw]
    counted = count_by_day(comments)
    ledger = load_ledger(args.merge)
    # A day seen in this input replaces the stored count (re-runs are idempotent);
    # days absent from the input keep their stored value.
    ledger["per_day"].update(counted)
    ledger["per_day"] = dict(sorted(ledger["per_day"].items()))
    args.merge.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

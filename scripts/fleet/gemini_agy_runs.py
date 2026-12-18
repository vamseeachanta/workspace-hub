#!/usr/bin/env python3
"""Count Gemini `agy` runs per day and per week from RESULT comments.

Gemini runs on the maintainer's subscription through the `agy` CLI, which exposes no
quota percentage. Each logged agy run is counted from
a RESULT comment on the usage ledger issue. This module turns comment
records ({"created_at": ISO, "body": text}) into a ledger of runs per UTC day,
and summarises it for the usage status. It never estimates a percentage.

Usage:
  gh api repos/<maintainer>/<repo>/issues/<n>/comments --paginate | gemini_agy_runs.py

Input accepts successive JSON page arrays, a single array, or a comment object.
Use --complete-since YYYY-MM-DD only when all comments since that UTC date were
retrieved. The last complete collection is recorded before input is consumed;
missing days then mean zero only within that range, as of that collection time.
Without this assertion, counts are merged but coverage is unavailable.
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
    except FileNotFoundError:
        return {"per_day": {}}
    if not isinstance(data, dict) or not isinstance(data.get("per_day"), dict):
        raise ValueError("invalid ledger structure")
    for day, count in data["per_day"].items():
        dt.date.fromisoformat(day)
        if type(count) is not int or count < 0:
            raise ValueError("invalid ledger count")
    return data


def read_comments(text: str) -> list[dict]:
    decoder = json.JSONDecoder()
    comments = []
    remaining = text.strip()
    if not remaining:
        raise ValueError("empty comment input")
    while remaining:
        page, end = decoder.raw_decode(remaining)
        page = page if isinstance(page, list) else [page]
        for comment in page:
            if not isinstance(comment, dict) or not isinstance(comment.get("body"), str):
                raise ValueError("invalid comment record")
            timestamp = dt.datetime.fromisoformat(comment["created_at"].replace("Z", "+00:00"))
            if timestamp.tzinfo is None:
                raise ValueError("comment timestamp requires a timezone")
            comments.append({**comment, "created_at": timestamp.astimezone(dt.timezone.utc).isoformat()})
        remaining = remaining[end:].strip()
    return comments


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--merge", type=Path, default=DEFAULT_LEDGER, help="ledger JSON to update from stdin comments")
    p.add_argument("--complete-since", type=dt.date.fromisoformat,
                   help="assert complete comment retrieval since this UTC date")
    p.add_argument("--collected-at", help="UTC collection cutoff (default: before reading input)")
    args = p.parse_args(argv)
    try:
        collected = (dt.datetime.fromisoformat(args.collected_at.replace("Z", "+00:00"))
                     if args.collected_at else dt.datetime.now(dt.timezone.utc))
        if collected.tzinfo is None:
            raise ValueError("collection cutoff requires a timezone")
        collected = collected.astimezone(dt.timezone.utc)
        if args.collected_at and not args.complete_since:
            raise ValueError("collection cutoff requires complete retrieval")
        if args.complete_since and args.complete_since > collected.date():
            raise ValueError("coverage starts after collection")
        comments = read_comments(sys.stdin.read())
        ledger = load_ledger(args.merge)
    except (OSError, ValueError, KeyError, TypeError):
        sys.stderr.write("invalid or unreadable input or ledger; ledger unchanged\n")
        return 2
    if args.complete_since:
        comments = [c for c in comments
                    if args.complete_since.isoformat() <= c["created_at"][:10]
                    and dt.datetime.fromisoformat(c["created_at"]) <= collected]
        ledger["per_day"] = {d: n for d, n in ledger["per_day"].items()
                             if not args.complete_since <= dt.date.fromisoformat(d) <= collected.date()}
        ledger["coverage_start"] = args.complete_since.isoformat()
        ledger["last_complete_collection_at"] = collected.isoformat()
    else:
        ledger.pop("coverage_start", None)
        ledger.pop("last_complete_collection_at", None)
    counted = count_by_day(comments)
    if args.complete_since:
        # The covered window was cleared above; complete counts replace it.
        ledger["per_day"].update(counted)
    else:
        # A partial input cannot lower or replace a stored day count; it only adds
        # days the ledger lacks, and it cannot establish coverage.
        for day, n in counted.items():
            ledger["per_day"].setdefault(day, n)
    ledger["per_day"] = dict(sorted(ledger["per_day"].items()))
    args.merge.write_text(json.dumps(ledger, indent=2, sort_keys=True) + "\n",
                           encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())

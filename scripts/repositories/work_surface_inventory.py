#!/usr/bin/env python3
"""Build a public-safe inventory of declared repositories and local contract coverage."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.strict_yaml import strict_yaml_load

PROFILES = {"code", "knowledge", "control-product"}
SENSITIVITIES = {
    "public", "business-internal", "client-confidential", "personal-sensitive", "unclassified"
}


def load_declared_repositories(path: Path) -> dict[str, dict[str, Any]]:
    data = strict_yaml_load(path.read_text(encoding="utf-8"))
    if data is None:
        data = {}
    if not isinstance(data, dict) or not isinstance(data.get("repos", []), list):
        raise ValueError("invalid inventory declarations")
    declared: dict[str, dict[str, Any]] = {}
    for raw in data.get("repos", []):
        if not isinstance(raw, dict):
            raise ValueError("invalid inventory declaration")
        name = raw.get("repo")
        if not isinstance(name, str) or not name or name in declared:
            raise ValueError(f"invalid or duplicate repository name: {name!r}")
        if not isinstance(raw.get("profile"), str) or raw["profile"] not in PROFILES:
            raise ValueError(f"invalid profile for {name}")
        if not isinstance(raw.get("sensitivity"), str) or raw["sensitivity"] not in SENSITIVITIES:
            raise ValueError(f"invalid sensitivity for {name}")
        if not isinstance(raw.get("mcp_required"), bool):
            raise ValueError(f"mcp_required must be boolean for {name}")
        declared[name] = raw
    return declared


def load_machine_repositories(path: Path, machine: str) -> set[str]:
    data = strict_yaml_load(path.read_text(encoding="utf-8"))
    if data is None:
        data = {}
    if not isinstance(data, dict) or not isinstance(data.get("machines", {}), dict):
        raise ValueError("invalid inventory configuration")
    record = data.get("machines", {}).get(machine, {})
    if not isinstance(record, dict) or not isinstance(record.get("repos", []), list):
        raise ValueError("invalid inventory configuration record")
    return {name for name in record.get("repos", []) if isinstance(name, str)}


# Adapters a complete provider contract needs. Claude reads AGENTS.md natively;
# CLAUDE.md is retired as a repository file (2026-08-01), so a root or
# `.claude/CLAUDE.md` is reported as `legacy_claude_md` and never required.
REQUIRED_ADAPTERS = ("agents_md", "claude_dir", "codex_dir", "gemini_dir")
ADAPTER_FACTS = REQUIRED_ADAPTERS + ("legacy_claude_md",)
SCHEMA_VERSION = 2


class UnrecordedRepositories(ValueError):
    """A declared repository has no recorded observation to recompute from."""


def _observe_facts(repo: Path) -> dict[str, Any]:
    return {
        "agents_md": (repo / "AGENTS.md").is_file(),
        "claude_dir": (repo / ".claude").is_dir(),
        "codex_dir": (repo / ".codex").is_dir(),
        "gemini_dir": (repo / ".gemini").is_dir(),
        "legacy_claude_md": (repo / "CLAUDE.md").is_file()
        or (repo / ".claude" / "CLAUDE.md").is_file(),
        "mcp_file": (repo / ".mcp.json").is_file(),
    }


def _absent_facts() -> dict[str, Any]:
    return {key: False for key in ADAPTER_FACTS} | {"mcp_file": False}


def _contract(facts: dict[str, Any], mcp_required: bool, sensitivity: str) -> dict[str, Any]:
    contract = {key: bool(facts[key]) for key in ADAPTER_FACTS}
    contract["mcp"] = "present" if facts["mcp_file"] else (
        "missing-required" if mcp_required else "not-required")
    contract["complete"] = (
        all(contract[key] for key in REQUIRED_ADAPTERS)
        and contract["mcp"] != "missing-required"
        and sensitivity != "unclassified"
    )
    return contract


def observe_work_surface(
    workspace_root: Path, declared_names: set[str]
) -> tuple[dict[str, dict[str, Any]], int]:
    observed: dict[str, dict[str, Any]] = {}
    unexpected = 0
    for child in workspace_root.iterdir():
        if child.is_symlink():
            if child.name in declared_names:
                observed[child.name] = {"observed_local": False}
            continue
        is_dir = child.is_dir()
        is_repo = is_dir and (child / ".git").exists()
        if child.name not in declared_names:
            unexpected += int(is_repo)
            continue
        observed[child.name] = {
            "observed_local": is_repo, "non_git": is_dir and not is_repo,
            "facts": _observe_facts(child) if is_repo else _absent_facts(),
        }
    return observed, unexpected


def join_inventory(
    declared: dict[str, dict[str, Any]],
    configured: set[str],
    observed: dict[str, dict[str, Any]],
    unexpected_count: int,
) -> dict[str, Any]:
    records = []
    counts = {"complete": 0, "present": 0, "missing": 0, "non_git": 0}
    adapters = {key: 0 for key in ADAPTER_FACTS} | {"mcp_present": 0}
    for name in sorted(declared):
        meta = declared[name]
        seen = observed.get(name, {})
        local = bool(seen.get("observed_local"))
        configured_here = name in configured
        facts = seen.get("facts") if local else _absent_facts()
        contract = _contract(facts, meta["mcp_required"], meta["sensitivity"])
        if local:
            state = "configured-present" if configured_here else "observed-unregistered"
            counts["present"] += 1
            for key in ADAPTER_FACTS:
                adapters[key] += int(contract[key])
            adapters["mcp_present"] += int(contract["mcp"] == "present")
        elif seen.get("non_git"):
            state = "non-git"
            counts["non_git"] += 1
        else:
            state = "configured-missing" if configured_here else "declared-missing"
            counts["missing"] += 1
        counts["complete"] += int(contract["complete"])
        records.append({
            "configured_for_machine": configured_here,
            "contract": contract,
            "mcp_required": meta["mcp_required"],
            "name": name,
            "observed_local": local,
            "profile": meta["profile"],
            "sensitivity": meta["sensitivity"],
            "state": state,
        })
    complete = counts["complete"]
    return {
        "repositories": records,
        "schema_version": SCHEMA_VERSION,
        "summary": {
            "adapter_coverage": {"complete": complete, "incomplete": len(declared) - complete},
            "adapters": adapters,
            "contract_complete": complete,
            "configured": len(configured),
            "declared": len(declared),
            "missing": counts["missing"],
            "non_git": counts["non_git"],
            "observed_declared": counts["present"],
            "present": counts["present"],
            "unexpected_count": unexpected_count,
            "unknown": unexpected_count,
        },
    }


def build_inventory(mission_map: Path, workstation_registry: Path,
                    workspace_root: Path, machine: str) -> dict[str, Any]:
    declared = load_declared_repositories(mission_map)
    configured = load_machine_repositories(workstation_registry, machine)
    observed, unexpected = observe_work_surface(workspace_root, set(declared))
    return join_inventory(declared, configured, observed, unexpected)


def _recorded_facts(contract: dict[str, Any]) -> dict[str, Any]:
    """Return observed facts from a recorded contract (schema 1 or 2)."""
    if "legacy_claude_md" in contract:
        legacy = contract["legacy_claude_md"]
    else:  # schema 1 recorded the two CLAUDE.md locations separately
        legacy = contract.get("root_claude_md", False) or contract.get("claude_in_dir", False)
    facts = {key: bool(contract.get(key, False)) for key in REQUIRED_ADAPTERS}
    return facts | {"legacy_claude_md": bool(legacy), "mcp_file": contract.get("mcp") == "present"}


def recompute_inventory(record: dict[str, Any], declared: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Reapply the registry and contract rule to recorded observations.

    Nothing on the work surface is read. A declared repository without a
    recorded observation raises ValueError: it needs an observation run. A
    recorded local repository that is no longer declared becomes an undeclared
    local repository, which is what an observation run would count.
    """
    if not isinstance(record, dict) or not isinstance(record.get("repositories"), list):
        raise ValueError("invalid recorded inventory")
    recorded = {item["name"]: item for item in record["repositories"]}
    unrecorded = sorted(set(declared) - set(recorded))
    if unrecorded:
        raise UnrecordedRepositories(
            "no recorded observation for declared repositories "
            f"{', '.join(unrecorded)}; run the generator without --recompute on a workstation")
    observed: dict[str, dict[str, Any]] = {}
    configured: set[str] = set()
    unexpected = int(record["summary"]["unexpected_count"])
    for name, item in recorded.items():
        if item["configured_for_machine"]:
            configured.add(name)
        if name not in declared:
            unexpected += int(item["observed_local"])
            continue
        observed[name] = {
            "observed_local": item["observed_local"],
            "non_git": item["state"] == "non-git",
            "facts": _recorded_facts(item["contract"]),
        }
    # Configured names that were never declared are recorded only as a count;
    # placeholders keep that count without inventing names.
    extra = int(record["summary"]["configured"]) - len(configured)
    configured |= {f"\0undeclared-{index}" for index in range(max(extra, 0))}
    return join_inventory(declared, configured, observed, unexpected)


_ADAPTER_ROWS = (
    ("`AGENTS.md`", "yes", "agents_md"),
    ("`.claude/`", "yes", "claude_dir"),
    ("`.codex/`", "yes", "codex_dir"),
    ("`.gemini/`", "yes", "gemini_dir"),
    ("`.mcp.json`", "where declared", "mcp_present"),
    ("`CLAUDE.md` (retired)", "no", "legacy_claude_md"),
)


def render_markdown(inventory: dict[str, Any]) -> str:
    summary = inventory["summary"]
    lines = [
        "# Workspace Repository Overview", "",
        "> Generated by `scripts/repositories/work_surface_inventory.py`. Do not edit manually.", "",
        "This is discovery evidence only. It is not a routing, placement, or membership authority. "
        "Repository observations come from the last observation run on one workstation; "
        "`--recompute` reapplies the registry and the contract rule to them without observing again.", "",
        "## Summary", "",
        f"- Declared repositories: {summary['declared']}",
        f"- Configured for this machine: {summary['configured']}",
        f"- Present Git repositories: {summary['present']}",
        f"- Missing declared repositories: {summary['missing']}",
        f"- Declared non-Git directories: {summary['non_git']}",
        f"- Complete provider contracts: {summary['contract_complete']}",
        f"- Incomplete provider contracts: {summary['adapter_coverage']['incomplete']}",
        f"- Undeclared local repositories: {summary['unexpected_count']} (names suppressed)", "",
        "## Adapter coverage", "",
        f"Counted over the {summary['present']} present repositories. A complete contract has "
        "every required adapter, `.mcp.json` where the registry requires it, and a sensitivity class.", "",
        "| Adapter | Required | Present repositories |",
        "|---|---|---:|",
    ]
    lines += [f"| {label} | {required} | {summary['adapters'][key]} |"
              for label, required, key in _ADAPTER_ROWS]
    lines += [
        "",
        "## Declared repositories", "",
        "| Repository | Profile | Sensitivity | State | Machine configured | Local | Contract |",
        "|---|---|---|---|---:|---:|---|",
    ]
    for item in inventory["repositories"]:
        lines.append(
            f"| {item['name']} | {item['profile']} | {item['sensitivity']} | {item['state']} | "
            f"{'yes' if item['configured_for_machine'] else 'no'} | "
            f"{'yes' if item['observed_local'] else 'no'} | "
            f"{'complete' if item['contract']['complete'] else 'incomplete'} |"
        )
    return "\n".join(lines) + "\n"


def write_or_check(path: Path, content: str, check: bool) -> bool:
    if check:
        return path.is_file() and path.read_text(encoding="utf-8") == content
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return True


def main() -> int:
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace-root", type=Path, default=root.parent)
    parser.add_argument("--machine", default="macbook-portable")
    parser.add_argument("--mission-map", type=Path, default=root / "config/mission/mission-map.yaml")
    parser.add_argument("--workstations", type=Path, default=root / "config/workstations/registry.yaml")
    parser.add_argument("--json-output", type=Path, default=root / "docs/reports/work-surface-inventory.json")
    parser.add_argument("--markdown-output", type=Path, default=root / "docs/WORKSPACE_HUB_REPOSITORY_OVERVIEW.md")
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--recompute", action="store_true",
        help="reapply the registry and contract rule to the observations recorded in "
             "--json-output; the work surface is not read")
    args = parser.parse_args()
    try:
        if args.recompute:
            record = json.loads(args.json_output.read_text(encoding="utf-8"))
            inventory = recompute_inventory(record, load_declared_repositories(args.mission_map))
        else:
            inventory = build_inventory(
                args.mission_map, args.workstations, args.workspace_root, args.machine)
    except UnrecordedRepositories as error:
        print(error, file=sys.stderr)
        return 1
    except (OSError, ValueError, KeyError, TypeError):
        print("invalid inventory input", file=sys.stderr)
        return 1
    json_text = json.dumps(inventory, indent=2, sort_keys=True) + "\n"
    ok_json = write_or_check(args.json_output, json_text, args.check)
    ok_md = write_or_check(args.markdown_output, render_markdown(inventory), args.check)
    if args.check and not (ok_json and ok_md):
        return 1
    if not args.check:
        print(json.dumps(inventory["summary"], sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

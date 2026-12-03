"""Offline observations for tools, fleet permissions, skill links and registered checkouts."""
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
from datetime import datetime, timezone

from doctor_common import PRIVATE_PREFIXES, age_hours, local_text, registry, safe_path

# Public code checkouts eligible for git status. All other registry entries are
# presence-only, using names from the parent directory without entering them.
CODE_REPOS = {"workspace-hub", "digitalmodel", "assetutilities", "worldenergydata", "assethold"}
# Reviewed fleet-ops:infra/claude-permissions/apply_permissions.py at 5a57e1684.
CHECKER_SHA256 = "1afddc802bd24dceda4398421f2ff3e6f85b775a7fe73d57cf5fd72a5f45927e"


def result(status, evidence):
    return {"status": status, "evidence": evidence}


def run(argv):
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "BASH_FUNC_"))
           and k not in {"BASH_ENV", "ENV"}}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL="",
               DISABLE_AUTOUPDATER="1", CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
               GH_NO_UPDATE_NOTIFIER="1", DO_NOT_TRACK="1")
    try:
        return subprocess.check_output(argv, env=env, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                       timeout=20, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return None


def version(name, pin):
    if name == "python":
        observed = platform.python_version()
    else:
        executable = shutil.which(name)
        raw = run([executable, "--version"]) if executable else None
        match = re.search(rb"(?<!\d)\d+\.\d+\.\d+(?:-[\w.-]+)?", raw or b"")
        if not match:
            return result("warn", "skipped: " + name + " version unavailable")
        observed = match[0].decode("ascii")
    return result("ok" if observed == pin else "warn", f"{name} {observed}, target {pin}")


def permissions(fleet, pin):
    if not safe_path(fleet):
        return result("warn", "skipped: fleet checkout unavailable")
    prefix = ["git", "-C", str(fleet), "show"]
    ref = "origin/main:infra/claude-permissions/"
    checker = run(prefix + [ref + "apply_permissions.py"])
    if not checker or hashlib.sha256(checker).hexdigest() != CHECKER_SHA256:
        return result("warn", "skipped: verified fleet checker unavailable")
    # The sync wrapper writes temp files and logs even in check mode. Use the
    # same pure comparison functions, from exactly the bytes checked above.
    api = {"__name__": "fleet_permissions"}
    exec(compile(checker, "apply_permissions.py", "exec"), api)
    try:
        bundle = json.loads(run(prefix + [ref + "fleet-permissions.json"]) or b"")
        settings = json.loads(local_text(Path.home() / ".claude/settings.json"))
        want = api["desired_lists"](bundle, api["detect_os"]())
        clean, differences = api["diff"](settings, want, pin)
        current = bundle["version"] == pin
    except (ValueError, TypeError, KeyError, OSError, AttributeError, api["SourceError"]):
        return result("warn", "skipped: settings or published bundle unavailable")
    return result("ok" if current and clean else "fail",
                  f"bundle at target {pin}: {current}, {len(differences)} settings differences")


def links(path, machine, hours):
    try:
        data = json.loads(local_text(path))
        repos, repairs = data["repos_total"], data["repairable"]
        state = data["worst_state"]
        absent = data["unexpected_missing_repos"]
        defects = [data[k] for k in ("missing", "dangling", "flattened", "modified_real_dir")]
        if (data["machine"] != machine or not re.fullmatch(r"[A-Z-]{1,32}", state)
                or not isinstance(data["audited_at"], str) or type(repos) is not int or repos <= 0
                or not isinstance(absent, list) or any(type(n) is not int or n < 0 for n in [repairs, *defects])):
            raise ValueError
        age = age_hours(data["audited_at"], datetime.now(timezone.utc))
    except (ValueError, KeyError, TypeError, OSError):
        return result("warn", "skipped: matching nonempty skill-link audit unavailable")
    healthy = state == "HEALTHY" and not any(defects) and not repairs and not absent
    return result("ok" if healthy and 0 <= age <= hours else "warn",
                  f"{state}, {sum(defects)} link defects ({repairs} repairable), "
                  f"{len(absent)} missing repos of {repos}, age {age:.1f}/{hours:g} h")


def repo_state(root, repo):
    commands = root / "scripts/readiness/lib/repo-state.gitconfig"
    if not safe_path(commands) or not commands.is_file():
        return None
    git = ["git", "-C", str(repo), "-c", "core.fsmonitor=false", "-c", "core.untrackedCache=false",
           "-c", "include.path=" + str(commands)]
    keys = run(git + ["config", "--name-only", "--null", "--list"])
    if keys is None:
        return None
    for key in keys.decode("utf-8", errors="replace").split("\0"):
        if re.fullmatch(r"filter\..+\.(clean|smudge|process|required)", key):
            git += ["-c", key + ("=false" if key.endswith(".required") else "=")]
    private = (*(prefix + "*" for prefix in PRIVATE_PREFIXES), "llm-wiki-*", "*client-wiki*", ".ssh", ".aws", ".gnupg", ".kube",
               ".env*", "*credential*", "*secret*", "id_rsa*", "id_ed25519*", "auth.json",
               ".netrc", "*.key", "*.pfx", "*.p12", "*.pem")
    exclusions = [f":(exclude,icase,glob)**/{p}{suffix}" for p in private for suffix in ("", "/**")]
    paths = run(git + ["reconcile-paths", "--ignore-submodules=all", "--", ".", *exclusions])
    if paths is None:
        return None
    counts = run(git + ["reconcile-upstream"]) or b"? ?"
    if not re.fullmatch(rb"\s*(?:\d+|\?)\s+(?:\d+|\?)\s*", counts):
        return None
    return f"{len(paths.splitlines())} " + " ".join(counts.decode("ascii").split())


def repositories(root, machine):
    try:
        row = registry(root)[machine]
        present = set(os.listdir(root.parent))
    except (KeyError, ValueError, OSError):
        return result("warn", "skipped: matching registry or sibling directory unavailable")
    missing, limited, drift = [], [], []
    for name in sorted(set(row["repos"]) | {"workspace-hub"}):
        if name != "workspace-hub" and name not in present:
            missing.append(name)
        elif name not in CODE_REPOS:
            limited.append(name)
        else:
            repo = root if name == "workspace-hub" else root.parent / name
            counts = None
            if safe_path(repo / ".git") and (repo / ".git").exists():
                counts = repo_state(root, repo)
            if counts != "0 0 0":
                drift.append(f"{name} {counts or 'unavailable'}")
    details = []
    if missing:
        details.append("missing: " + ", ".join(missing))
    if drift:
        details.append("dirty/ahead/behind: " + ", ".join(drift))
    if limited:
        details.append(f"{len(limited)} name-only entries (state unverified)")
    return result("warn" if missing or drift else "ok",
                  "; ".join(details) or "registered code repos clean at cached upstream")


def checks(root, machine, targets, fleet_ops=None):
    rows = {"tool." + name: version(name, targets[name]) for name in ("claude", "codex", "git", "gh", "python")}
    alternatives = [version(name, targets[name]) for name in ("agy", "gemini") if shutil.which(name)]
    rows["tool.gemini_agy"] = result(
        "ok" if alternatives and all(r["status"] == "ok" for r in alternatives) else "warn",
        "; ".join(r["evidence"] for r in alternatives) or "skipped: neither agy nor gemini on PATH")
    rows["fleet_permissions"] = permissions(fleet_ops or root.parent / "fleet-ops", targets["permissions"])
    rows["skill_links"] = links(root / f".claude/state/skill-link-health-{machine}.json",
                                machine, float(targets["equality_hours"]))
    rows["repositories"] = repositories(root, machine)
    return rows

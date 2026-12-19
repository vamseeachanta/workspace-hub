"""Offline instruction checks on the hub's bounded, repo-owned Markdown surfaces."""
import os
from pathlib import Path
import re
import shutil
from doctor_common import PRIVATE_PREFIXES, safe_path

PRIVATE = re.compile("|".join(map(re.escape, PRIVATE_PREFIXES))
                     + r"|client|family|wiki|credential|secret|^\.ssh$|^\.env|^auth\.|token", re.I)
RELATIVE = re.compile(r"[\w.-]+(?:/[\w.-]+)*/?")
ENTRY = re.compile(r"\]\(([^ )#]+)(?:#[^ )]*)?\)|`([^`]+)`|\[\[([\w-]+)\]\]|"
                   r"(?<![\w./-])((?:scripts|config|docs|tests|\.claude)/[\w./-]+)")
CAP = re.compile(r"(?:line (?:cap|limit)|max(?:imum)? lines)\W+(\d+)|(\d+)[ -]lines? (?:max|limit|cap)", re.I)
RULE = re.compile(r"^\s*[-*] +\**([\w][\w /-]{1,48}?)\**:\** +(.+)")
DIRECTIVE = re.compile(r"^\s*[-*] +(always|never|do not|must not|must) +(.+)", re.I)


def scoped(path):
    return not any(PRIVATE.search(part) for part in path.parts) and safe_path(path)


def references(line, source, root, memory, topics, known_links, script_flags):
    for link, code, wiki, bare in ENTRY.findall(line):
        words = (link or code or bare.rstrip(".,") or wiki + ".md").split()
        if not words:
            continue
        if words[0] in {"bash", "python", "python3", "sh"} and len(words) > 1:
            words = words[1:]
        ref = words[0].removeprefix("./")
        if not RELATIVE.fullmatch(ref):
            continue
        if not (link or wiki or "/" in ref or Path(ref).suffix.lower() in {
                ".md", ".py", ".sh", ".ps1", ".json", ".yaml", ".yml", ".toml", ".ini", ".txt"}):
            # Only explicitly named executables. Never run commands from prose.
            if re.search(r"\b(?:run|command)\s+`" + re.escape(ref) + r"(?: |`)", line, re.I):
                local_dirs = [p for p in os.get_exec_path() if os.path.isabs(p)
                              and safe_path(Path(p))]
                if not shutil.which(ref, path=os.pathsep.join(local_dirs)):
                    yield f"command unavailable: {ref}"
            continue
        candidates = [source.parent / ref, root / ref]
        if Path(ref).name == ref:
            candidates.extend([memory / ref, topics / ref])
        candidates = [Path(os.path.normpath(p)) for p in candidates]
        candidates = [p for p in candidates if (p.is_relative_to(root) or p.is_relative_to(memory)) and scoped(p)]
        if not candidates:
            continue
        dest = next((p for p in candidates if p.exists()), None)
        if dest is None:
            yield f"unresolved local reference: {ref}"
            continue
        if link or wiki:
            known_links.add(dest)
        flags = [word.split("=")[0] for word in words[1:] if re.fullmatch(r"--[\w-]+(?:=\S*)?", word)]
        if flags and dest.is_relative_to(root / "scripts") and dest.suffix in {".py", ".sh", ".ps1"} and dest.is_file():
            if dest.stat().st_size > 1024 * 1024:
                yield f"{ref}: flag check skipped, source exceeds 1 MiB"
                continue
            if dest not in script_flags:
                script_flags[dest] = set(re.findall(r"--[\w-]+", dest.read_text(encoding="utf-8", errors="replace")))
            for flag in flags:
                if flag not in script_flags[dest]:
                    yield f"{ref}: flag spelling absent from script: {flag}"


def checks(root, machine, targets, memory_dir=None):
    memory = root / ".claude/memory"
    topics = memory / "topics"
    fields = ("size", "references", "rules", "lessons", "unlinked")
    slug = re.sub(r"[:/\\]", "-", str(root.absolute()))
    expected = Path.home() / ".claude/projects" / slug / "memory"
    if memory_dir is None and scoped(expected / "MEMORY.md") and (expected / "MEMORY.md").is_file():
        memory_dir = expected
    if memory_dir is not None:
        memory = Path(memory_dir)
        if memory.parts[:1] == ("~",):
            memory = Path.home().joinpath(*memory.parts[1:])
        if memory != expected or not scoped(memory):
            return {f"instructions.{field}": {"status": "warn", "evidence":
                    "skipped: supplied directory is outside the exact hub project memory"} for field in fields}
        topics = memory

    def label(path):
        if memory_dir is not None and path.is_relative_to(memory):
            return "live-memory/" + path.relative_to(memory).as_posix()
        return path.relative_to(root).as_posix()

    def files(directory, pattern):
        if scoped(directory) and directory.is_dir():
            return sorted(p for p in directory.glob(pattern) if scoped(p) and p.is_file())
        return []

    findings = {name: [] for name in fields}
    harness = [root / name for name in ("CLAUDE.md", "AGENTS.md", "MEMORY.md")]
    harness = [p for p in harness if scoped(p) and p.is_file()]
    indexes = files(memory, "MEMORY.md")
    if not indexes and memory_dir is None:
        indexes = files(memory, "claude-auto-memory.md")
    index = next(iter(indexes), None)
    memory_files = set(files(memory, "*.md")) | set(files(topics, "*.md"))
    memory_files.discard(index)
    lessons = [p for p in files(memory, "*.md") if "lesson" in p.stem.lower()]
    notes = files(memory, "KNOWLEDGE.md") + lessons + files(topics, "feedback_*.md")
    sources = harness + files(root / ".claude/rules", "*.md") + notes + ([index] if index else [])
    linked_topics, rules, sizes = set(), {}, []
    script_flags = {}
    cap_count = 0
    size_status = "ok"
    for path in sources:
        name = label(path)
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        if path in harness or path == index:
            amount = path.stat().st_size
            line_cap = int(targets.get("agents_md_lines", targets["harness_lines"])
                           if path.name == "AGENTS.md" else targets["harness_lines"])
            criterion = (f'warning >{targets["index_warn_kib"]} KiB, failure >={targets["index_fail_kib"]} KiB'
                         if path == index else f'cap {line_cap} lines')
            sizes.append(f"{name}: {len(lines)} lines, {amount} bytes ({criterion})")
            if path == index and amount >= int(targets["index_fail_kib"]) * 1024:
                size_status = "fail"
            elif ((path in harness and len(lines) > line_cap) or
                  (path == index and amount > int(targets["index_warn_kib"]) * 1024)):
                if size_status != "fail":
                    size_status = "warn"
        for number, line in enumerate(lines, 1):
            where = f"{name}:{number}"
            for detail in references(line, path, root, memory, topics, linked_topics if path == index else set(), script_flags):
                findings["references"].append(f"{where} {detail}")
            if path in lessons and (cap := CAP.search(line)):
                cap_count += 1
                limit = int(cap.group(1) or cap.group(2))
                if len(lines) > limit:
                    findings["lessons"].append(f"{where} {len(lines)} lines, cap {limit}")
            rule = RULE.match(line)
            directive = DIRECTIVE.match(line)
            if rule or directive:
                phrase = (rule.group(1) if rule else directive.group(2)).strip("*. ").casefold()
                if phrase in {"why", "how to apply", "source", "note", "example"}:
                    continue
                normalized = " ".join(line.casefold().split())
                if phrase in rules:
                    prior, text = rules[phrase]
                    kind = "duplicate" if text == normalized else "same key, differing instruction"
                    key = f" ({phrase})" if rule and not PRIVATE.search(phrase) else ""
                    findings["rules"].append(f"{prior} and {where}: {kind}{key}")
                rules.setdefault(phrase, (where, normalized))

    # Installed loaders may be long generated runtimes. Record metadata without
    # opening them or applying the repo harness cap to user-level guidance.
    for local, canonical in ((".claude/CLAUDE.md", "claude/SOUL.runtime.md"),
                             (".codex/AGENTS.md", "codex/AGENTS.runtime.md")):
        path = Path.home() / local
        if not safe_path(path.parent):
            continue
        if path.is_symlink():
            path = Path(os.path.normpath(path.parent / path.readlink()))
            if not path.as_posix().endswith("/config/agents/" + canonical) or not safe_path(path):
                sizes.append(f"installed {local}: skipped unverified loader target")
                if size_status == "ok":
                    size_status = "warn"
                continue
        if safe_path(path) and path.is_file():
            sizes.append(f"installed {local}: {path.stat().st_size} bytes (installed loader)")
    if root / "AGENTS.md" not in harness or not index:
        if root / "AGENTS.md" not in harness:
            sizes.append("skipped: AGENTS.md unavailable")
        if not index:
            sizes.append("skipped: memory index unavailable")
        if size_status == "ok":
            size_status = "warn"
    if index:
        findings["unlinked"] = [label(p) for p in sorted(memory_files - linked_topics)]
    measured = {"size": sizes, "references": sources, "rules": sources,
                "lessons": lessons, "unlinked": index}
    report = {}
    for name, entries in findings.items():
        status = size_status if name == "size" else ("warn" if entries else "ok")
        evidence = "\n".join(sizes if name == "size" else entries) or "0 findings in scoped inputs"
        if name == "lessons" and not entries:
            evidence = f"{cap_count} stated caps across {len(lessons)} lesson files, 0 exceeded"
        if not measured[name]:
            status, evidence = "warn", "skipped: no scoped input"
        report["instructions." + name] = {"status": status, "evidence": evidence}
    return report

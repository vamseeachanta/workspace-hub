"""The docs entry points must not link to files that are not in the repository."""
from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[2]
ENTRY_POINTS = [
    "README.md",
    "docs/README.md",
    "docs/ROUTING_INDEX.md",
    "docs/document-intelligence/README.md",
    "docs/registry/README.md",
    "docs/setup/README.md",
    *sorted(path.relative_to(ROOT).as_posix() for path in (ROOT / "docs/modules").glob("*/README.md")),
]
LINK = re.compile(r"\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")
FENCE = re.compile(r"^```.*?^```", re.DOTALL | re.MULTILINE)


def broken_links(document: Path) -> list[str]:
    text = FENCE.sub("", document.read_text(encoding="utf-8"))
    broken = []
    for link in LINK.findall(text):
        target = unquote(link.split("#", 1)[0])
        if not target or re.match(r"[a-z][a-z0-9+.-]*:", target):
            continue
        if not (document.parent / target).exists():
            broken.append(link)
    return broken


@pytest.mark.parametrize("name", ENTRY_POINTS)
def test_relative_links_resolve(name: str) -> None:
    assert broken_links(ROOT / name) == []


def test_every_docs_folder_is_listed_in_the_index() -> None:
    index = (ROOT / "docs/README.md").read_text(encoding="utf-8")
    folders = {path.relative_to(ROOT / "docs").parts[0]
               for path in (ROOT / "docs").glob("*/**/*") if path.is_file()}
    assert [name for name in sorted(folders) if f"]({name}/" not in index] == []


def test_broken_link_is_reported(tmp_path: Path) -> None:
    document = tmp_path / "index.md"
    (tmp_path / "real.md").write_text("x\n", encoding="utf-8")
    document.write_text("[a](real.md#top) [b](gone.md) [c](https://example.com/x)\n"
                        "```\n[d](in-code.md)\n```\n", encoding="utf-8")
    assert broken_links(document) == ["gone.md"]

"""Sensitive command-line tools never repeat a rejected argument (#3536).

argparse puts the rejected token in its error text. The tools below take client
names, private paths or memory content, so they use lib.safe_cli.SafeArgumentParser.
"""

import ast
import os
from pathlib import Path
import subprocess
import sys

import pytest
from lib.safe_cli import SafeArgumentParser

ROOT = Path(__file__).resolve().parents[2]
SENTINEL = "PRIVATE_SENTINEL"
SENSITIVE_DIRS = ("legal", "client_llm_wiki", "memory", "security")
SENSITIVE_FILES = ("scripts/enforcement/check-public-surface.py",)

# One rejected argument of each kind per tool; every other argument is fixed text.
CASES = [
    ("scripts/client_llm_wiki/home_projection.py", [SENTINEL]),
    ("scripts/client_llm_wiki/home_projection.py",
     ["build", "record", "--owner-root", ".", "--out", "out", f"--{SENTINEL}"]),
    ("scripts/enforcement/check-public-surface.py", ["--mode", SENTINEL]),
    ("scripts/legal/check-client-pii.py", [f"--{SENTINEL}"]),
    ("scripts/legal/check_numeric_text.py", ["base", "head", f"--{SENTINEL}"]),
    ("scripts/legal/redact-client-pii.py", ["--map", "map.yml", f"--{SENTINEL}"]),
    ("scripts/legal/manage_rule_authority.py", [SENTINEL]),
    ("scripts/memory/build_topics_index.py", [f"--{SENTINEL}"]),
    ("scripts/memory/compact-memory.py", ["--memory-root", ".", f"--{SENTINEL}"]),
    ("scripts/memory/compact_index_links.py", ["index.md", "--dry-run", "--byte-budget", SENTINEL]),
    ("scripts/memory/context-presence-report.py", [f"--{SENTINEL}"]),
    ("scripts/memory/curate-memory.py", ["--memory-root", ".", SENTINEL]),
    ("scripts/memory/curate_readback_slice.py", ["--target", SENTINEL]),
    ("scripts/memory/distill-provider-sessions.py", ["--limit", SENTINEL]),
    ("scripts/memory/eval-memory-quality.py", ["--format", SENTINEL]),
    ("scripts/memory/extract_hermes_patterns.py", [f"--{SENTINEL}"]),
    ("scripts/memory/local_memory_backup.py", [SENTINEL]),
    ("scripts/memory/recall.py", ["--limit", SENTINEL]),
    ("scripts/security/scan_skill_unicode.py", [f"--{SENTINEL}"]),
]


def sensitive_scripts():
    for name in SENSITIVE_DIRS:
        for path in sorted((ROOT / "scripts" / name).rglob("*.py")):
            if "tests" not in path.relative_to(ROOT).parts:
                yield path
    yield from (ROOT / name for name in SENSITIVE_FILES)


def plain_parsers(source):
    """Line numbers that construct argparse.ArgumentParser or import it by name."""
    lines = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            name = getattr(node.func, "attr", getattr(node.func, "id", None))
            if name == "ArgumentParser":
                lines.append(node.lineno)
        elif isinstance(node, ast.ImportFrom) and node.module == "argparse":
            if any(alias.name == "ArgumentParser" for alias in node.names):
                lines.append(node.lineno)
    return sorted(lines)


def run(arguments, cwd):
    # Run as an operator would, without pytest's import path.
    env = {key: value for key, value in os.environ.items() if key != "PYTHONPATH"}
    return subprocess.run(
        [sys.executable, *arguments], cwd=cwd, env=env, capture_output=True, text=True, check=False, timeout=60,
    )


@pytest.mark.parametrize(("script", "arguments"), CASES, ids=lambda value: value if isinstance(value, str) else "")
def test_rejected_argument_is_not_repeated(script, arguments, tmp_path):
    result = run([str(ROOT / script), *arguments], tmp_path)
    assert result.returncode == 2, result.stderr
    assert SENTINEL not in result.stdout + result.stderr
    assert "invalid arguments" in result.stderr or "INVALID_ARGUMENTS" in result.stderr


def test_bootstrap_cli_keeps_subcommand_errors_private(capsys):
    from client_llm_wiki.bootstrap_contract_cli import build_parser

    with pytest.raises(SystemExit) as caught:
        build_parser().parse_args(["classify", "--registry", "r.yml", "--short-name", "x", f"--{SENTINEL}"])
    assert caught.value.code == 2
    captured = capsys.readouterr()
    assert SENTINEL not in captured.out + captured.err
    assert "client-wiki-bootstrap: error: invalid arguments" in captured.err


def test_sensitive_tools_use_the_non_reflecting_parser():
    found = {
        path.relative_to(ROOT).as_posix(): lines
        for path in sensitive_scripts()
        if (lines := plain_parsers(path.read_text(encoding="utf-8")))
    }
    assert found == {}, "use lib.safe_cli.SafeArgumentParser"


@pytest.mark.parametrize("source", [
    "import argparse\nargparse.ArgumentParser()",
    "import argparse as a\na.ArgumentParser(prog='x')",
    "\nfrom argparse import ArgumentParser as P",
])
def test_a_planted_plain_parser_is_found(source):
    assert plain_parsers(source) == [2]


def test_static_error_keeps_the_fixed_diagnostic(capsys):
    parser = SafeArgumentParser(prog="boundary")
    with pytest.raises(SystemExit) as caught:
        parser.static_error("--byte-budget must be nonnegative")
    assert caught.value.code == 2
    assert capsys.readouterr().err.endswith("boundary: error: --byte-budget must be nonnegative\n")

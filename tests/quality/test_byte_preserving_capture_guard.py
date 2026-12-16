"""Offline AST guard for explicitly classified byte-preserving utilities.

Reviewed exceptions are pinned to complete AST calls, not whole files or lines.
Python 3.12 subprocess Frequently Used Arguments defines the prohibited modes.
"""
import ast
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_audit():
    spec = importlib.util.spec_from_file_location(
        'capture_guard_audit', ROOT / 'scripts/quality/byte_capture_audit.py'
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_classified_utilities_have_no_unreviewed_text_captures():
    audit = load_audit()
    config = json.loads((ROOT / 'config/quality/byte-capture-allowlist.json').read_bytes())
    assert set(config) == set(audit.CONTRACTS)
    for path, entries in config.items():
        assert all(entry['reason'].strip() for entry in entries)
        allowed = {entry['call_sha256']: entry['reason'] for entry in entries}
        source = (ROOT / path).read_bytes().decode('utf-8')
        assert audit.guard_findings(source, allowed) == [], path
        actual = {fingerprint for _, fingerprint in audit.capture_fingerprints(source)}
        assert set(allowed) <= actual, f'stale exception: {path}'


@pytest.mark.parametrize('mode', [
    'text=True', 'universal_newlines=True', "encoding='utf-8'", "errors='replace'",
])
def test_guard_rejects_text_mode_aliases(mode):
    """Literal call is the independent oracle; each listed mode enables text IO."""
    audit = load_audit()
    source = f"from subprocess import run as invoke\ninvoke(['git', 'show'], {mode})\n"
    assert len(audit.guard_findings(source, {})) == 1


def test_guard_allowlist_is_exact_call_and_requires_reason():
    source = "import subprocess\nsubprocess.run(['git', 'status'], text=True)\n"
    node = ast.parse(source).body[1].value
    fingerprint = hashlib.sha256(ast.dump(node).encode('utf-8')).hexdigest()
    audit = load_audit()
    assert audit.guard_findings(source, {fingerprint: 'Only metadata is parsed.'}) == []
    assert audit.guard_findings(source, {fingerprint: ''})
    assert audit.guard_findings(source.replace('status', 'show'), {fingerprint: 'Metadata'})


def test_guard_accepts_bytes_capture():
    audit = load_audit()
    assert audit.guard_findings(
        "import subprocess\nsubprocess.run(['git', 'show'], capture_output=True)\n", {}
    ) == []

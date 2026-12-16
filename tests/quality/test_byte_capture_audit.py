"""Independent synthetic scan examples; line numbers count literal source lines."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_audit():
    spec = importlib.util.spec_from_file_location(
        "byte_capture_audit", ROOT / "scripts/quality/byte_capture_audit.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_python_captures_and_writes():
    """Hand count: calls on lines 3, 4, 5, 6; write on line 7."""
    source = (
        "import subprocess as sp\nfrom subprocess import run as execute\n"
        "sp.run(['git'], text=True)\nexecute(['git'], universal_newlines=True)\n"
        "sp.check_output(['git'], encoding='utf-8')\nb'value'.decode()\n"
        "target.write_bytes(b'value')\n"
    )
    audit = load_audit()
    captures, writes = audit.python_sites(source)
    assert captures == [(3, 'text'), (4, 'universal_newlines'),
                        (5, 'encoding'), (6, 'default decode')]
    assert writes == [7]


def test_binary_and_explicit_decode_are_not_text_capture():
    """Python subprocess docs: text=False is binary; explicit decode is separate."""
    audit = load_audit()
    captures, writes = audit.python_sites(
        "import subprocess\nsubprocess.run(['git'], text=False)\n"
        "data.decode('utf-8')\nsubprocess.run(['git'], capture_output=True)\n"
    )
    assert captures == []
    assert writes == []


def test_shell_substitution_is_conservative():
    """Hand count: substitution line 2, write line 3; arithmetic is excluded."""
    audit = load_audit()
    captures, writes = audit.shell_sites(
        '# ignored $(cat example)\nvalue="$(cat input)"\n'
        'printf "%s" "$value" > output\ncount=$((count + 1))\n'
    )
    assert captures == [(2, 'command substitution')]
    assert writes == [3]


def test_inventory_read_only_and_syntax_gap(tmp_path):
    """A syntax gap must remain visible rather than silently disappearing."""
    audit = load_audit()
    path = tmp_path / 'probe.py'
    path.write_text('broken(\n')
    rows = audit.inventory(tmp_path, ['probe.py'])
    assert rows[0]['verdict'] == 'NOT_EVALUATED: Python syntax error'
    path.write_text("import subprocess\nsubprocess.run(['git'], text=True)\n")
    rows = audit.inventory(tmp_path, ['probe.py'])
    assert rows[0]['operation'] == 'read-only candidate'
    assert rows[0]['line'] == 2


def test_html_escapes_paths_and_is_deterministic():
    audit = load_audit()
    rows = [{'file': '<probe>.py', 'line': 1, 'capture': 'text',
             'operation': 'rewrite', 'promise': 'no', 'verdict': 'review'}]
    first = audit.render(rows, 1)
    assert '&lt;probe&gt;.py' in first
    assert first == audit.render(rows, 1)


def test_shell_embedded_python_capture_is_visible():
    """A shell heredoc is still part of a helper; lexical sites need review."""
    audit = load_audit()
    sites, _ = audit.shell_sites(
        "python3 - <<'PYTHON'\nsubprocess.run(['git'], text=True)\nPYTHON\n"
    )
    assert sites == [(2, 'embedded text-mode candidate')]


def test_git_discovery_clears_inherited_repository_bindings(monkeypatch, tmp_path, capsys):
    """Injected bindings must not redirect even read-only discovery to a caller repo."""
    from types import SimpleNamespace

    audit = load_audit()
    (tmp_path / 'scripts').mkdir()
    (tmp_path / 'scripts/probe.py').write_text('pass\n')
    names = ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_INDEX_FILE')
    for name in names:
        monkeypatch.setenv(name, str(tmp_path / 'caller'))
    monkeypatch.setattr('sys.argv', ['audit', '--root', str(tmp_path)])

    def run(command, **kwargs):
        assert command[:3] == ['git', 'ls-files', '-z']
        assert kwargs['cwd'] == tmp_path
        assert not set(names) & set(kwargs['env'])
        return SimpleNamespace(stdout=b'scripts/probe.py\0')

    monkeypatch.setattr(audit.subprocess, 'run', run)
    audit.main()
    assert 'covers 1 Python and shell files' in capsys.readouterr().out


def test_report_groups_sites_without_losing_line_numbers():
    """Hand count: one utility has two observations on lines 3 and 9."""
    audit = load_audit()
    row = {'file': 'probe.py', 'line': 3, 'capture': 'text',
           'operation': 'rewrite', 'promise': 'yes', 'verdict': 'review'}
    report = audit.render([row, dict(row, line=9)], 1)
    assert report.count('<td>probe.py</td>') == 1
    assert '<td>3, 9</td>' in report


def test_extensionless_python_and_shell_helpers_are_inventoried(tmp_path):
    """Hand count: each shebang fixture has its capture on line 3."""
    audit = load_audit()
    (tmp_path / 'python-tool').write_text(
        '#!/usr/bin/env python3\nimport subprocess\nsubprocess.run([], text=True)\n'
    )
    (tmp_path / 'shell-tool').write_text(
        '#!/usr/bin/env bash\nset -e\nvalue=$(cat input)\n'
    )
    (tmp_path / 'helper.bash').write_text('value=$(cat input)\n')
    rows = audit.inventory(tmp_path, ['python-tool', 'shell-tool', 'helper.bash'])
    assert [(r['file'], r['line']) for r in rows] == [
        ('helper.bash', 1), ('python-tool', 3), ('shell-tool', 3),
    ]

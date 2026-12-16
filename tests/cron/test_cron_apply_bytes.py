"""IO boundary regressions; no installed crontab or service is accessed.

Python 3.12 subprocess Frequently Used Arguments specifies universal-newline
translation. Expected bytes below are hand-assembled literal segments, not
output computed by the repair. UTF-8 surrogateescape is documented by Python
3.12 codecs Error Handlers: https://docs.python.org/3.12/library/codecs.html#error-handlers
"""
import hashlib
import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('cron_bytes', ROOT / 'scripts/cron/cron_apply.py')
ca = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ca)

# Hand calculation: ASCII head/tail segments retain their explicit separators;
# BOM is EF BB BF, and FF is deliberately undecodable UTF-8 (codecs source above).
PAYLOADS = [
    b'head\r\nTOKEN\r\ntail\r\n',
    b'head\r\nTOKEN\ntail\r',
    b'head\nTOKEN\ntail',
    b'\xef\xbb\xbfhead\r\nTOKEN\r\ntail\r\n',
    b'head\xff\r\nTOKEN\ntail',
]


def digest(raw):
    return hashlib.sha256(raw).digest()


@pytest.mark.parametrize('payload', PAYLOADS)
def test_read_edit_write_preserves_unrelated_bytes(tmp_path, payload):
    """Hand replacement: only TOKEN becomes VALUE; remove either to hash context.

    The child simulates crontab's stdout/stdin through a file, so text=True
    really normalizes CRLF on the read side. No mock returns pre-normalized text.
    """
    source = tmp_path / 'input'
    target = tmp_path / 'output'
    source.write_bytes(payload)

    def reader(command, **kwargs):
        assert command == ['crontab', '-l']
        return subprocess.run(
            [sys.executable, '-c',
             'import sys;from pathlib import Path;sys.stdout.buffer.write(Path(sys.argv[1]).read_bytes())',
             str(source)], check=kwargs.pop('check', False), **kwargs,
        )

    def writer(command, **kwargs):
        assert command == ['crontab', '-']
        return subprocess.run(
            [sys.executable, '-c',
             'import sys;from pathlib import Path;Path(sys.argv[1]).write_bytes(sys.stdin.buffer.read())',
             str(target)], check=kwargs.pop('check', False), **kwargs,
        )

    text = ca.read_crontab(_run=reader)
    ca.write_crontab(text.replace('TOKEN', 'VALUE'), _run=writer)
    actual = target.read_bytes()
    expected = payload.replace(b'TOKEN', b'VALUE')
    assert digest(actual) == digest(expected)
    assert digest(actual.replace(b'VALUE', b'')) == digest(payload.replace(b'TOKEN', b''))
    assert source.read_bytes() == payload


@pytest.mark.parametrize('payload', PAYLOADS)
def test_backup_retains_original_bytes(monkeypatch, tmp_path, payload):
    """Hand expectation: backup is the input literal, without any transformation."""
    monkeypatch.setattr(ca, 'BACKUP_DIR', tmp_path)
    text = payload.decode('utf-8', errors='surrogateescape')
    backup = ca.create_backup('local', 'unique', text)
    assert digest(backup.read_bytes()) == digest(payload)
    assert ca._state_diagnostics(text)['sha256'] == hashlib.sha256(payload).hexdigest()
    with pytest.raises(FileExistsError):
        ca.create_backup('local', 'unique', 'replacement')
    assert digest(backup.read_bytes()) == digest(payload)


def test_crlf_drift_is_observable():
    """Hand inequality: CR LF and LF are different byte sequences."""
    from types import SimpleNamespace

    def reader(payload):
        def run(*args, **kwargs):
            assert not kwargs.get('text')
            return SimpleNamespace(returncode=0, stdout=payload, stderr=b'')
        return ca.read_crontab(_run=run)

    assert reader(b'line\r\n') != reader(b'line\n')

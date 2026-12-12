"""Unknown identities stop curation before any output or publication."""
import importlib.util
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/lib"))
import machine_identity


@pytest.mark.parametrize("script", ["audit_skill_currency", "curate_session_memory"])
def test_unknown_identity_writes_nothing(script, tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location(script, ROOT / "scripts/curation" / (script + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.delenv("EQ_MACHINE", raising=False)
    monkeypatch.setenv("WORKSPACE_HUB_MACHINE_IDENTITY", str(tmp_path / "missing.yaml"))
    monkeypatch.setattr(module.os, "uname", lambda: SimpleNamespace(nodename="unmapped-node"))
    monkeypatch.setattr(module, "STATE", tmp_path / "output")
    monkeypatch.setattr(machine_identity, "identity_label", lambda host: None)
    with pytest.raises(SystemExit, match="identity"):
        module.main([])
    assert not (tmp_path / "output").exists()
    captured = capsys.readouterr()
    assert "unmapped-node" not in captured.out + captured.err

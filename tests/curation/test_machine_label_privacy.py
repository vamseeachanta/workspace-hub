"""Unknown machine identities shall stop report generation before any writes."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("script", ["audit_skill_currency", "curate_session_memory"])
@pytest.mark.parametrize("stdout", [False, True])
def test_unknown_machine_writes_nothing(script, stdout, tmp_path, monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location(
        script, ROOT / "scripts" / "curation" / f"{script}.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.delenv("EQ_MACHINE", raising=False)
    monkeypatch.setenv("WORKSPACE_HUB_MACHINE_IDENTITY", str(tmp_path / "absent.yaml"))
    unknown = "unregistered-example"
    monkeypatch.setattr(module.os, "uname", lambda: SimpleNamespace(nodename=unknown))
    state = tmp_path / "state"
    monkeypatch.setattr(module, "STATE", state)

    def unexpected(*args, **kwargs):
        pytest.fail("Report generation started without a declared identity")

    monkeypatch.setattr(module, "audit" if script == "audit_skill_currency" else "build_state",
                        unexpected)
    result = module.main(["--stdout"] if stdout else [])
    assert result != 0
    output = capsys.readouterr()
    assert unknown not in output.out + output.err
    assert not state.exists()

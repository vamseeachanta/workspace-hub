"""Exercise the hook entry points with disposable state and a recording governor."""
import json
import os
import shutil
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PRE = "session-governor-check.sh"
POST = "error-loop-tracker.sh"
A, B = "session_A", "session-B"


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("WORKSPACE_HUB", tmp_path.as_posix())
    monkeypatch.setenv("UV_OFFLINE", "1")
    stub = tmp_path / "scripts/workflow/session_governor.py"
    stub.parent.mkdir(parents=True)
    stub.write_text(
        "import sys\n"
        "from pathlib import Path\n"
        "args = sys.argv[1:]\n"
        "Path('governor.args').write_text(' '.join(args))\n"
        "assert len(args) == 5 and args[0] == '--check-limits'\n"
        "assert args[1] == '--tool-calls' and args[3] == '--consecutive-errors'\n"
        "sys.exit(2 if int(args[2]) >= 1000 or int(args[4]) >= 3 else 0)\n",
        encoding="utf-8",
    )
    return tmp_path


def invoke(workspace, hook, event, launcher=("bash",)):
    payload = event if isinstance(event, str) else json.dumps(event)
    result = subprocess.run(
        [*launcher, (ROOT / ".claude/hooks" / hook).as_posix()],
        input=payload, cwd=workspace, capture_output=True, text=True, timeout=30,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )
    assert result.returncode == 0, result.stderr
    return result


def state(workspace):
    return workspace / ".claude/state/session-governor"


def count(workspace, sid):
    return state(workspace) / f"tool-call-count-sid-{sid}"


def test_same_session_accumulates(workspace):
    for sid in (A, A, B, A):
        assert invoke(workspace, PRE, {"session_id": sid}).stdout == ""
    assert {p.name: p.read_text().strip() for p in state(workspace).glob("tool-call-count-*")} == {
        count(workspace, A).name: "3", count(workspace, B).name: "1",
    }
    assert not (workspace / "governor.args").exists()


@pytest.mark.parametrize("hook", [PRE, POST])
@pytest.mark.parametrize("event", [
    "", "not JSON", {"session_id": "../x"}, {"session_id": "x" * 300},
    {"session_id": A + "\n"}, {"session_id": 12345678}, {"pad": "x" * 65536, "session_id": A},
], ids=["empty", "malformed", "path", "too-long", "newline", "number", "over-budget"])
def test_missing_valid_id_is_inert(workspace, hook, event):
    result = invoke(workspace, hook, event)
    assert result.stdout == ""
    assert len(result.stderr.strip().splitlines()) == 1
    assert not list(state(workspace).glob("*"))
    assert not (workspace / "governor.args").exists()


def test_threshold_is_per_session(workspace):
    state(workspace).mkdir(parents=True)
    count(workspace, A).write_text("999")
    blocked = invoke(workspace, PRE, {"session_id": A})
    assert json.loads(blocked.stdout)["decision"] == "block"
    assert count(workspace, A).read_text().strip() == "1000"
    assert (workspace / "governor.args").read_text() == "--check-limits --tool-calls 1000 --consecutive-errors 0"
    assert invoke(workspace, PRE, {"session_id": B}).stdout == ""
    assert count(workspace, B).read_text().strip() == "1"


@pytest.mark.skipif(shutil.which("setsid") is None, reason="requires setsid")
def test_launcher_does_not_change_session(workspace):
    for launcher in (("sh", "-c", 'bash "$1"', "hook"), ("setsid", "bash")):
        invoke(workspace, PRE, {"session_id": A}, launcher)
    assert count(workspace, A).read_text().strip() == "2"
    assert list(state(workspace).glob("tool-call-count-*")) == [count(workspace, A)]


def test_error_streak_is_per_session(workspace):
    error = {"is_error": True, "stderr": "synthetic error"}
    for sid, response in ((A, error), (A, error), (B, {}), (A, error)):
        invoke(workspace, POST, {"session_id": sid, "tool_name": "Bash", "tool_response": response})
    for sid in (A, B):
        count(workspace, sid).write_text("799")
    assert json.loads(invoke(workspace, PRE, {"session_id": A}).stdout)["decision"] == "block"
    assert (workspace / "governor.args").read_text().endswith("--consecutive-errors 3")
    assert invoke(workspace, PRE, {"session_id": B}).stdout == ""
    assert (workspace / "governor.args").read_text() == "--check-limits --tool-calls 800 --consecutive-errors 0"


@pytest.mark.parametrize("hook", [PRE, POST])
def test_twins_are_byte_identical(hook):
    assert (ROOT / ".claude/hooks" / hook).read_bytes() == (ROOT / ".codex/hooks" / hook).read_bytes()


def test_legacy_counter_retention(workspace):
    directory = state(workspace)
    directory.mkdir(parents=True)
    for name, days in (("tool-call-count-123", 8), ("tool-call-count-456", 1)):
        path = directory / name
        path.write_text("1")
        stamp = time.time() - days * 86400
        os.utime(path, (stamp, stamp))
    invoke(workspace, PRE, {"session_id": A})
    assert not (directory / "tool-call-count-123").exists()
    assert (directory / "tool-call-count-456").read_text() == "1"


def test_concurrent_calls_are_not_lost(workspace):
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(lambda _: invoke(workspace, PRE, {"session_id": A}), range(16)))
    assert count(workspace, A).read_text().strip() == "16"

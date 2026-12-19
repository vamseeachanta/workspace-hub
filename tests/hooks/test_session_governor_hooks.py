"""Exercise the hook entry points with disposable state and a recording governor."""
import json
import os
import shutil
import subprocess
import sys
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


@pytest.mark.parametrize("event", [
    "", "not JSON", {"tool_input": {"session_id": A}}, {"session_id": "../x"},
    {"session_id": "x" * 300}, {"session_id": A + "\n"}, {"session_id": 12345678},
], ids=["empty", "malformed", "nested", "path", "too-long", "newline", "number"])
def test_missing_valid_id_counts_and_blocks(workspace, event):
    state(workspace).mkdir(parents=True)
    count(workspace, "shared").write_text("999")
    assert json.loads(invoke(workspace, PRE, event).stdout)["decision"] == "block"
    assert count(workspace, "shared").read_text().strip() == "1000"


def test_missing_id_shares_error_streak(workspace):
    event = {"tool_response": {"is_error": True, "stderr": "oops"}}
    for _ in range(3):
        invoke(workspace, POST, event)
    count(workspace, "shared").write_text("799")
    assert json.loads(invoke(workspace, PRE, {}).stdout)["decision"] == "block"


@pytest.mark.parametrize("parser", ["default", "python", "uv"])
@pytest.mark.parametrize("id_first", [True, False], ids=["id-first", "id-last"])
def test_large_write_blocks_at_session_ceiling(workspace, parser, id_first):
    launcher = ("bash",)
    if parser != "default":
        # Mask jq and python3, including the Windows Store alias. Expose only
        # the selected resolver route to the hook and its parser subshell.
        bootstrap = '''
command() {
    if [[ $1 == -v ]]; then
        case $2 in jq|python3) return 1 ;; python) [[ $MODE == python ]] || return 1 ;; esac
    fi
    builtin command "$@"
}
uv() { [[ $MODE == uv && "$*" == "python find" ]] && printf '%s\\n' "$PY"; }
python3() { return 127; }
python() { "$PY" "$@"; }
export MODE=$1 PY=$2
source "$3"
'''
        launcher = ("bash", "-c", bootstrap, "hook", parser, Path(sys.executable).as_posix())
    state(workspace).mkdir(parents=True)
    count(workspace, A).write_text("999")
    body = {"tool_name": "Write", "tool_input": {"session_id": B, "content": "x" * 65536}}
    event = {"session_id": A, **body} if id_first else {**body, "session_id": A}
    assert json.loads(invoke(workspace, PRE, event, launcher).stdout)["decision"] == "block"
    assert count(workspace, A).read_text().strip() == "1000"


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


@pytest.mark.parametrize("parser", ["default", "python"])
@pytest.mark.parametrize("content_field", ["content", "stdout", "stderr"])
def test_large_success_resets_error_streak(workspace, parser, content_field):
    launcher = ("bash",)
    if parser == "python":
        bootstrap = '''
command() {
    [[ $1 == -v && $2 == jq ]] && return 1
    builtin command "$@"
}
uv() { printf '%s\\n' "$PY"; }
export PY=$1
source "$2"
'''
        launcher = ("bash", "-c", bootstrap, "hook", Path(sys.executable).as_posix())
    error = {"session_id": A, "tool_name": "Read", "tool_response": {"is_error": True, "stderr": "synthetic error"}}
    streak = state(workspace) / f"consecutive-error-count-sid-{A}"
    for _ in range(2):
        invoke(workspace, POST, error, launcher)
    assert streak.read_text().strip() == "2"
    success = {"session_id": A, "tool_name": "Read", "tool_response": {content_field: "x" * 70000}}
    invoke(workspace, POST, success, launcher)
    assert streak.read_text().strip() == "0"
    invoke(workspace, POST, error, launcher)
    assert streak.read_text().strip() == "1"
    count(workspace, A).write_text("799")
    assert invoke(workspace, PRE, {"session_id": A}, launcher).stdout == ""
    assert (workspace / "governor.args").read_text() == "--check-limits --tool-calls 800 --consecutive-errors 1"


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

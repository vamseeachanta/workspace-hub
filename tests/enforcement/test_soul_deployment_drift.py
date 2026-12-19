"""The SOUL deployment drift check is retired (#4645): nothing is deployed to compare."""
import subprocess

from test_soul_auto_load import ROOT, bash_executable

CHECK = ROOT / "scripts/enforcement/check-soul-deployment-drift.sh"


def run(*args):
    return subprocess.run([bash_executable(), str(CHECK), *args], check=False,
                          capture_output=True, text=True, encoding="utf-8", timeout=30)


def test_retired_check_passes_and_says_so():
    result = run("--no-fetch")
    assert result.returncode == 0, result.stderr
    assert "retired" in result.stdout


def test_retired_check_quiet_is_silent():
    result = run("--quiet", "--no-fetch")
    assert result.returncode == 0 and result.stdout == ""


def test_retired_check_rejects_unknown_argument():
    assert run("--bogus").returncode == 2

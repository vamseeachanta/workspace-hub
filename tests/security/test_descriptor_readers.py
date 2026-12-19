"""Bounded probes for issue #3439; synthetic fixtures need no external data.

Expected rejection follows POSIX.1-2024 open(): O_NONBLOCK opens a read FIFO
without waiting for a writer, O_NOFOLLOW rejects a final symlink, and regular
file consumers must reject FIFO, socket, directory and character-device modes.
The five-second subprocess watchdog follows bootstrap_git's existing Git
timeout; it bounds a defective reader, rather than measuring performance.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/legal"))
# The probes run in their own process from a module that does not import pytest (#4631).
PROBES = Path(__file__).with_name("descriptor_probes.py")

READERS = (
    "tree", "claims", "links", "bound_manifest", "layout", "config",
    "contract", "clone_verify", "clone_normalize", "packed_refs",
    "private", "transaction", "marker", "authority", "broker", "runtime", "runtime_path",
)


@pytest.mark.skipif(sys.platform != "linux", reason="descriptor and FIFO probes use Linux")
@pytest.mark.parametrize("reader", READERS)
@pytest.mark.parametrize("kind", ["fifo", "symlink", "device", "socket", "directory", "replaced_fifo"])
def test_nonregular_rejected_before_read(tmp_path, reader, kind):
    if reader == "tree" and kind == "directory":
        pytest.skip("tree scanner intentionally accepts directories")
    result = subprocess.run(
        [sys.executable, str(PROBES), reader, kind, str(tmp_path)],
        capture_output=True, text=True, encoding="utf-8", timeout=5, check=False,
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("reader", ["private", "authority", "broker", "digest"])
def test_size_boundary(tmp_path, reader):
    """Independent hand calculation: len(b'abc') = 3; 3 > 2, 3 == 3.

    Limits are explicit test inputs. No production default is inferred.
    At the exact limit the bytes are accepted; one byte below rejects.
    """
    import genesis_broker as broker
    import manage_rule_authority as authority
    from client_llm_wiki import bootstrap_attestation as attestation
    from rule_authority import codec, private_io

    tmp_path.chmod(0o700)
    leaf = tmp_path / "input"
    leaf.write_bytes(b"abc")
    leaf.chmod(0o600)

    def read(limit):
        if reader == "private":
            return private_io.read_private_file(leaf, limit)
        if reader == "authority":
            return authority._read(leaf, limit)
        if reader == "broker":
            fd = broker.open_nofollow(str(leaf), max_size=limit)
            try:
                return os.read(fd, len(b"abc"))
            finally:
                os.close(fd)
        with leaf.open("rb") as stream:
            return attestation.stable_digest(stream.fileno(), os.fstat(stream.fileno()), limit)[2]

    assert read(len(b"abc")) == b"abc"
    with pytest.raises((OSError, codec.AuthorityError, attestation.BootstrapManifestError)):
        read(len(b"ab"))


@pytest.mark.skipif(sys.platform != "linux", reason="descriptor and FIFO probes use Linux")
@pytest.mark.parametrize("kind", [
    "regular", "tracking", "fifo", "preflight_replaced_fifo", "status_replaced_fifo",
    "replaced_fifo", "replaced_regular", "invalid", "include_fifo", "commondir", "locked",
    "write_failure", "long_head", "existing_ref", "dirty_index",
])
def test_clone_entrypoint_real_git(tmp_path, kind):
    from client_llm_wiki.bootstrap_git import isolated_env

    result = subprocess.run(
        [sys.executable, str(PROBES), "real_clone", kind, tmp_path.as_posix()],
        env={**isolated_env(), "PYTHONDONTWRITEBYTECODE": "1"},
        capture_output=True, text=True, encoding="utf-8", timeout=5, check=False,
    )
    assert result.returncode == 0, result.stderr


def test_probe_helpers_fail_like_pytest():
    """The probe module's raises/fail stand in for pytest's; they must fail the same way."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("descriptor_probes", PROBES)
    probes = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(probes)
    assert "pytest" not in PROBES.read_text(encoding="utf-8").split('"""', 2)[2]
    with probes.raises(OSError):
        raise FileNotFoundError("expected subclass")
    with pytest.raises(probes.ProbeFailure, match="DID NOT RAISE"):
        with probes.raises(OSError):
            pass
    with pytest.raises(ValueError):  # an unexpected error propagates unchanged
        with probes.raises(OSError):
            raise ValueError("unexpected")
    with pytest.raises(probes.ProbeFailure, match="accepted"):
        try:
            probes.fail("non-regular input accepted")
        except Exception:  # reader-style handlers cannot swallow a probe failure
            pass

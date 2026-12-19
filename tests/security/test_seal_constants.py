"""Memory files are sealed on every interpreter, with or without fcntl's names.

uv's bundled Python builds lack the ``fcntl.F_SEAL_*`` constants, which failed
over 100 tests with an unrelated-looking import error.
``scripts/legal/genesis_broker.py`` falls back to the kernel's numbers. CI still
uses the setup-python build, which has the names.
"""
from __future__ import annotations

import errno
import importlib.util
import os
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
# Linux include/uapi/linux/fcntl.h; F_LINUX_SPECIFIC_BASE is 1024.
KERNEL_ABI = {
    "F_ADD_SEALS": 1033,
    "F_GET_SEALS": 1034,
    "F_SEAL_SEAL": 1,
    "F_SEAL_SHRINK": 2,
    "F_SEAL_GROW": 4,
    "F_SEAL_WRITE": 8,
}
linux_only = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="file seals are a Linux API")


def load_broker():
    spec = importlib.util.spec_from_file_location("seal_broker", ROOT / "scripts/legal/genesis_broker.py")
    broker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(broker)
    return broker


@linux_only
@pytest.mark.parametrize("names_present", [True, False])
def test_broker_seals_use_the_kernel_numbers(monkeypatch, names_present) -> None:
    import fcntl

    for name, value in KERNEL_ABI.items():
        # A build that has a name must agree with the kernel header.
        assert getattr(fcntl, name, value) == value
        if names_present:
            monkeypatch.setattr(fcntl, name, value, raising=False)
        else:
            monkeypatch.delattr(fcntl, name, raising=False)
    broker = load_broker()
    assert {name: getattr(broker, name) for name in KERNEL_ABI} == KERNEL_ABI
    assert broker.SEALS == 15


@linux_only
def test_sealed_file_refuses_every_change() -> None:
    broker = load_broker()
    fd = broker.sealed_memfd("seal-test", b"payload")
    try:
        for change in (
            lambda: os.pwrite(fd, b"x", 0),
            lambda: os.ftruncate(fd, 1),
            lambda: os.ftruncate(fd, 100),
            lambda: broker.fcntl.fcntl(fd, broker.F_ADD_SEALS, broker.F_SEAL_WRITE),
        ):
            with pytest.raises(OSError) as caught:
                change()
            assert caught.value.errno == errno.EPERM
        assert os.pread(fd, 100, 0) == b"payload"
    finally:
        os.close(fd)


def test_main_full_run_prefers_the_setup_python_interpreter() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/main-full-run.yml").read_text(encoding="utf-8"))
    assert workflow["env"]["UV_PYTHON_PREFERENCE"] == "system"

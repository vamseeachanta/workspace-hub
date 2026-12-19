"""Contract tests for the tracked scheduler-mutation inventory."""

from __future__ import annotations

import copy
import importlib.util
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml
from scheduler_contract_fixtures import checkout_records, index_records

REPO_ROOT = Path(__file__).resolve().parents[2]
CHECKER = REPO_ROOT / "scripts/enforcement/check-scheduler-mutation-surfaces.py"
REGISTRY = REPO_ROOT / "config/scheduled-tasks/mutation-surfaces.yaml"

DIRECT = {
    "scripts/cron/cron_apply.py",
    "scripts/coordination/context/setup_cron.sh",
    "scripts/operations/maintenance/setup_maintenance_cron.sh",
    "scripts/setup/setup-engineering-update-cron.sh",
    "scripts/install/setup-kanban-loader-timer.sh",
    "scripts/windows/setup-scheduler-tasks.ps1",
    "scripts/coordination/context/setup_scheduled_task.ps1",
    "scripts/solver/setup-scheduler.ps1",
    "scripts/install/setup-tmux-autosave-timer.sh",
    "scripts/monitoring/bundle-sentinel-install/install.sh",
    "scripts/install/disable-cnh-source-watch-timer.sh",
    "scripts/operations/pause-memory-publishers.sh",
    "scripts/operations/pause-memory-publishers.ps1",
}
TRANSITIVE = {
    "scripts/cron/setup-cron.sh",
    "scripts/setup/new-machine-setup.sh",
    "scripts/cron/harness-update.sh",
}


def load_checker():
    spec = importlib.util.spec_from_file_location("scheduler_mutation_checker", CHECKER)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_current_mutation_inventory_is_registered():
    assert CHECKER.is_file(), "checker must exist"
    assert REGISTRY.is_file(), "registry must exist"
    checker = load_checker()
    records = index_records(checker, REPO_ROOT)
    discovered = checker.discover_mutation_surfaces(records)
    registry = yaml.safe_load(REGISTRY.read_bytes())
    result = checker.validate_registry(registry, discovered, records)
    assert result.errors == []
    assert discovered.direct == DIRECT
    assert discovered.transitive == TRANSITIVE
    assert {row["path"] for row in registry["surfaces"]} == DIRECT | TRANSITIVE


def test_cli_reports_machine_readable_failures_and_success(monkeypatch, capsys):
    checker, records, _registry = current_contract()
    monkeypatch.setattr(checker, "read_index_records", lambda _root: records)
    assert checker.main(["--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["direct"] == sorted(DIRECT)
    assert payload["transitive"] == sorted(TRANSITIVE)
    assert payload["errors"] == []
    assert payload["status"] == "ok"
    assert len(payload["input_digest"]) == 64


@pytest.mark.parametrize("registry", [None, 7, ["not", "a", "mapping"]])
def test_cli_reports_malformed_yaml_root_as_json(monkeypatch, capsys, registry):
    checker = load_checker()
    records = index_records(checker, REPO_ROOT)
    records[checker.REGISTRY] = yaml.safe_dump(registry).encode()
    monkeypatch.setattr(checker, "read_index_records", lambda _root: records)
    assert checker.main(["--json"]) == 1
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["status"] == "error"
    assert payload["errors"] == ["registry root must be a mapping"]
    assert "Traceback" not in captured.err


@pytest.mark.parametrize(
    ("path", "body", "kind"),
    [
        (b"scripts/new-writer.sh", b"printf x | crontab -\n", "direct"),
        (b"scripts/new-writer.ps1", b"Register-ScheduledTask -TaskName X\n", "direct"),
        (b"scripts/wrapper.sh", b"bash scripts/cron/setup-cron.sh\n", "transitive"),
    ],
)
def test_unregistered_mutation_surface_fails(path, body, kind):
    checker = load_checker()
    records = index_records(checker, REPO_ROOT)
    records[path] = body
    discovered = checker.discover_mutation_surfaces(records)
    registry = yaml.safe_load(REGISTRY.read_bytes())
    result = checker.validate_registry(registry, discovered, records)
    assert any(path.decode() in error for error in result.errors)
    assert path.decode() in getattr(discovered, kind)


def test_read_only_crontab_helpers_are_not_mutators():
    checker = load_checker()
    discovered = checker.discover_mutation_surfaces(
        {
            b"scripts/status.sh": b"crontab -l\n",
            b"scripts/status.py": b"subprocess.run(['crontab', '-l'])\n",
            b"scripts/status.ps1": b"Get-ScheduledTask -TaskName X\n",
        }
    )
    assert discovered.direct == set()
    assert discovered.transitive == set()


def test_forensic_sentinel_is_path_restricted():
    checker = load_checker()
    literal = b'pattern = "Register-ScheduledTask -TaskName X"  # scheduler-mutation-forensic\n'
    allowed = checker.discover_mutation_surfaces(
        {b"tests/enforcement/test_scheduler_mutation_surfaces.py": literal}
    )
    production = checker.discover_mutation_surfaces({b"scripts/evil.ps1": literal})
    assert allowed.direct == set()
    assert production.direct == {"scripts/evil.ps1"}


def test_status_lattice_is_deterministic():
    checker = load_checker()
    safe = checker.derive_status(
        branches=[{"destructive": True, "strength": "exact"}],
        attestations=[True],
        required_transactions=[True],
    )
    assert safe == "compliant"
    for strength in ("substring", "unknown"):
        assert checker.derive_status(
            branches=[{"destructive": True, "strength": strength}],
            attestations=[True],
            required_transactions=[True],
        ) == "migration-required"
    assert checker.derive_status([], [False], [True]) == "migration-required"
    assert checker.derive_status([], [True], [False]) == "migration-required"


def test_digest_framing_is_unambiguous_and_byte_sorted():
    checker = load_checker()
    registry = b"registry"
    left = {b"a": b"bc", b"ab": b"c"}
    right = {b"a": b"b", b"cab": b"c"}
    assert checker.input_digest(registry, left) != checker.input_digest(registry, right)
    assert checker.input_digest(registry, left) == checker.input_digest(
        registry, dict(reversed(list(left.items())))
    )
    odd = {b"line\nname": b"x", b"tab\tname": b"y", b"-dash": b"z", b"bad-\xff": b"q"}
    assert len(checker.input_digest(registry, odd)) == 64


def test_cat_file_transport_requires_nul_mode(tmp_path):
    checker = load_checker()
    git = tmp_path / "git"
    git.write_text(
        "#!/bin/sh\n"
        "if [ \"$1\" = ls-files ]; then exit 0; fi\n"
        "echo 'unknown switch Z' >&2\nexit 129\n"
    )
    git.chmod(0o755)
    with pytest.raises(checker.GitTransportError, match="Git.*-Z"):
        checker.read_index_records(tmp_path, git_command=str(git))


def current_contract():
    checker = load_checker()
    records = checkout_records(checker, REPO_ROOT)
    registry = yaml.safe_load(REGISTRY.read_bytes())
    return checker, records, registry


@pytest.mark.parametrize(
    ("attestation", "unsafe"),
    [
        ("python-physical-host-equality-guard-v1", b"# refusing local crontab reconciliation\n"),
        ("python-prewrite-baseline-cas-v1", b"# if current != A\n_write(new)\n"),
        ("python-rollback-after-cas-v1", b"# if current != after\n_write(A)\n"),
        ("windows-current-user-principal-v1", b"# -UserId $env:USERNAME\nRegister-ScheduledTask -TaskName X\n"),
        ("windows-task-set-operation-v1", b"# Set-ScheduledTask -TaskName\n"),
        ("shell-exact-sentinel-v1", b"# grep -vF \"$CRON_SENTINEL\"\nrun_crontab -\n"),
    ],
)
def test_closed_attestation_evaluators_reject_mutated_source_shapes(attestation, unsafe):
    checker, records, _ = current_contract()
    source = checker.attestation_source(attestation)
    records[source] = unsafe
    assert checker.evaluate_attestation(attestation, records, source) is False


def test_classifier_branch_set_is_complete_and_exact():
    checker, records, registry = current_contract()
    expected = checker.derive_cron_classifier_branches(records)
    assert expected == {
        "canonical-exact-line", "legacy-exact-line",
    }
    cron = next(row for row in registry["surfaces"] if row["path"] == "scripts/cron/cron_apply.py")
    cron["operations"][0]["authority_branches"].pop()
    result = checker.validate_registry(registry, checker.discover_mutation_surfaces(records), records)
    assert any("branch set" in error for error in result.errors)
    records[b"scripts/cron/cron_line_model.py"] += b"\nif extra_route: return {'class': 'cataloged'}\n"
    assert checker.derive_cron_classifier_branches(records) is None


def test_discovery_covers_every_declared_primitive():
    checker = load_checker()
    records = {
        b"scripts/a.sh": b"printf x | run_crontab -\n",
        b"scripts/b.sh": b"write_unit \"$SERVICE_PATH\"\nremove_unit \"$SERVICE_PATH\"\n",
        b"scripts/c.sh": b"run_systemctl enable --now x.timer\n",
        b"scripts/d.ps1": b"Set-ScheduledTask -TaskName X\n",
    }
    found = checker.discover_mutation_surfaces(records)
    assert found.primitives == {
        "scripts/a.sh": {"crontab-replace"},
        "scripts/b.sh": {"systemd-user-unit-write"},
        "scripts/c.sh": {"systemd-user-enable-disable"},
        "scripts/d.ps1": {"windows-task-set"},
    }


PRIMITIVE_WITNESSES = {  # one matching line per pattern, in pattern order
    "crontab-replace": [b"x | crontab -", b"['crontab', '-']", b"'crontab -'"],  # scheduler-mutation-forensic
    "systemd-user-unit-write": [b"write_unit x", b"cat > ~/.config/systemd/user/x"],  # scheduler-mutation-forensic
    "systemd-user-enable-disable": [b"systemctl --user enable x"],  # scheduler-mutation-forensic
    "windows-task-set": [b"Set-ScheduledTask -TaskName X"],  # scheduler-mutation-forensic
    "windows-task-unregister-register": [b"Register-ScheduledTask -TaskName X"],  # scheduler-mutation-forensic
}


def test_every_primitive_pattern_requires_a_prefilter_literal():
    """The literal prefilter may skip a line only if no pattern can match it."""
    checker = load_checker()
    assert set(PRIMITIVE_WITNESSES) == set(checker.PRIMITIVE_PATTERNS)
    for primitive, patterns in checker.PRIMITIVE_PATTERNS.items():
        assert len(patterns) == len(PRIMITIVE_WITNESSES[primitive])
        for pattern, line in zip(patterns, PRIMITIVE_WITNESSES[primitive]):
            assert re.search(pattern, line)
            found = checker.discover_mutation_surfaces({b"scripts/x.sh": b"true\n" + line + b"\n"})
            assert primitive in found.primitives["scripts/x.sh"]


def test_prefiltered_discovery_equals_the_unfiltered_scan():
    """Same primitives as testing every pattern on every line of every tracked script."""
    checker = load_checker()
    records = {path: body for path, body in index_records(checker, REPO_ROOT).items()
               if path.startswith(b"scripts/") and path.endswith((b".sh", b".py", b".ps1"))
               and path not in checker.FORENSIC}
    expected = {}
    for path, body in records.items():
        lines = checker._code(body).splitlines()
        hits = {name for name, patterns in checker.PRIMITIVE_PATTERNS.items()
                if any(re.search(pattern, line) for pattern in patterns for line in lines)}
        if hits:
            expected[path.decode()] = hits
    assert checker.discover_mutation_surfaces(records).primitives == expected


def test_config_sources_are_tracked_connected_and_corrected():
    checker, records, registry = current_contract()
    cron = next(row for row in registry["surfaces"] if row["path"] == "scripts/cron/cron_apply.py")
    branches = {b["id"]: b for b in cron["operations"][0]["authority_branches"]}
    assert branches["legacy-exact-line"]["config_source"] == "config/workstations/harness-state-classes.yaml"
    branches["legacy-exact-line"]["config_source"] = "missing.yaml"
    result = checker.validate_registry(registry, checker.discover_mutation_surfaces(records), records)
    assert any("config_source" in error for error in result.errors)


def test_kanban_backend_operation_set_includes_install_and_uninstall():
    checker, records, _ = current_contract()
    operations = checker.derive_kanban_operations(records)
    assert operations == {
        "install:systemd-unit-write", "install:systemd-enable",
        "install:crontab-replace", "uninstall:systemd-unit-remove",
        "uninstall:systemd-disable", "uninstall:crontab-replace",
    }
    records[b"scripts/install/setup-kanban-loader-timer.sh"] = records[b"scripts/install/setup-kanban-loader-timer.sh"].replace(b"remove_unit \"$SERVICE_PATH\"", b":")
    assert checker.derive_kanban_operations(records) != operations


def test_true_transaction_guarantees_require_specific_attestations():
    checker, records, registry = current_contract()
    cron = next(row for row in registry["surfaces"] if row["path"] == "scripts/cron/cron_apply.py")
    cron["operations"][0]["attestations"].remove("python-prewrite-cas-v1")
    result = checker.validate_registry(registry, checker.discover_mutation_surfaces(records), records)
    assert any("pre_write_cas" in error for error in result.errors)


def test_digest_uses_exact_plan_defined_union_and_cli_emits_it(monkeypatch, capsys):
    checker, records, registry = current_contract()
    selected = checker.digest_record_union(registry, records)
    assert b".github/workflows/enforcement-gate.yml" in selected
    assert b"scripts/enforcement/check-scheduler-mutation-surfaces.py" in selected
    monkeypatch.setattr(checker, "read_index_records", lambda _root: records)
    assert checker.main(["--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["input_digest"] == checker.input_digest(REGISTRY.read_bytes(), selected)


def test_index_bytes_win_over_dirty_worktree(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    path = tmp_path / "tracked.sh"
    path.write_text("indexed\n")
    subprocess.run(["git", "add", "tracked.sh"], cwd=tmp_path, check=True)
    path.write_text("dirty\n")
    assert load_checker().read_index_records(tmp_path)[b"tracked.sh"] == b"indexed\n"


def test_real_cli_rejects_incomplete_index_and_accepts_complete_index():
    """Before staging, new required digest inputs are absent; after staging, valid.

    The process must read the actual index rather than silently using working
    files. This keeps the real CLI transport covered alongside source snapshots.
    """
    checker = load_checker()
    records = checker.read_index_records(REPO_ROOT)
    missing = checker.digest_record_union.__globals__["PIN_TEST_SOURCES"] - records.keys()
    completed = subprocess.run(
        [sys.executable, str(CHECKER), "--json"], cwd=REPO_ROOT,
        text=True, capture_output=True, check=False,
    )
    payload = json.loads(completed.stdout)
    if missing:
        assert completed.returncode == 1
        assert payload["status"] == "error"
        assert all(path.decode() in payload["errors"][0] for path in missing)
    else:
        assert completed.returncode == 0, payload
        assert payload["status"] == "ok"
        assert payload["errors"] == []


def test_cat_file_transport_handles_odd_path_bytes(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    root = os.fsencode(tmp_path)
    fixtures = {
        b"line\nname.sh": b"newline", b"tab\tname.sh": b"tab",
        b"-leading.sh": b"dash", b"nonutf8-\xff.sh": b"bytes",
    }
    for name, body in fixtures.items():
        fd = os.open(root + b"/" + name, os.O_WRONLY | os.O_CREAT, 0o644)
        os.write(fd, body)
        os.close(fd)
        subprocess.run([b"git", b"add", b"--", name], cwd=root, check=True)
    records = load_checker().read_index_records(tmp_path)
    assert {name: records[name] for name in fixtures} == fixtures


def test_transitive_guard_and_unknown_indirection_fail_closed():
    checker, records, registry = current_contract()
    wrapper = next(row for row in registry["surfaces"] if row["kind"] == "transitive-entrypoint")
    wrapper["delegation"]["modes"][0]["source_attestation"] = "unknown-id"
    result = checker.validate_registry(registry, checker.discover_mutation_surfaces(records), records)
    assert any("delegation attestation" in error for error in result.errors)
    found = checker.discover_mutation_surfaces({b"scripts/x.sh": b"$SCHEDULER_INSTALLER --apply\n"})
    assert "scripts/x.sh" in found.unknown_edges


def test_duplicate_operation_ids_are_rejected():
    checker, records, registry = current_contract()
    row = registry["surfaces"][0]
    row["operations"].append(copy.deepcopy(row["operations"][0]))
    result = checker.validate_registry(registry, checker.discover_mutation_surfaces(records), records)
    assert any("duplicate operation" in error for error in result.errors)


def test_dedicated_disposition_coordinates_are_exact():
    _, _, registry = current_contract()
    groups = {g["group_id"]: g["issue"]["number"] for g in registry["disposition_groups"]}
    assert groups == {
        "legacy-crontab-writers": 3476,
        "kanban-dual-backend": 3477,
        "windows-task-writers": 3478,
        "harness-update": 3479,
        "tmux-session-persistence": 3792,
        "bundle-integrity-sentinel": 3792,
        "cnh-source-watch-disable": 3792,
        "x02-memory-publisher-pausers": 3982,
    }

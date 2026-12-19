"""Offline routing and security contracts for the two configurable workflows."""

import ast
import json
import re
from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = {
    "baseline-check.yml": {
        "test": "Run Tests", "lint": "Code Quality", "governance": "Governance Checks",
    },
    "domain-matrix.yml": {
        "discover": "Discover domains", "test-domain": "Domain ${{ matrix.name }}",
        "aggregate": "Aggregate domain results",
    },
}
LABELS = ["self-hosted", "Linux", "ARM64"]


def evaluate(expression, context):
    """Evaluate only the boolean/comparison/literal JSON routing subset.

    GitHub string equality is case insensitive. Missing context properties are
    empty strings, and boolean operators return the selected operand.
    """
    assert expression.startswith("${{") and expression.endswith("}}")
    source = expression[3:-2].strip().replace("&&", " and ").replace("||", " or ")
    tree = ast.parse(source, mode="eval")

    def visit(node):
        if isinstance(node, ast.Constant):
            return node.value
        if isinstance(node, (ast.Attribute, ast.Name)):
            return context.get(ast.unparse(node), "")
        if isinstance(node, ast.BoolOp):
            result = visit(node.values[0])
            for value in node.values[1:]:
                if isinstance(node.op, ast.And) and not result:
                    return result
                if isinstance(node.op, ast.Or) and result:
                    return result
                result = visit(value)
            return result
        if isinstance(node, ast.Compare):
            assert len(node.ops) == 1 and isinstance(node.ops[0], (ast.Eq, ast.NotEq))
            equal = visit(node.left).casefold() == visit(node.comparators[0]).casefold()
            return equal if isinstance(node.ops[0], ast.Eq) else not equal
        if isinstance(node, ast.Call):
            assert isinstance(node.func, ast.Name) and node.func.id == "fromJSON"
            assert len(node.args) == 1 and not node.keywords
            assert isinstance(node.args[0], ast.Constant), "JSON must be a fixed literal"
            return json.loads(visit(node.args[0]))
        raise AssertionError(f"Unsupported routing syntax: {ast.dump(node)}")

    return visit(tree.body)


@pytest.fixture(params=WORKFLOWS)
def workflow(request):
    path = ROOT / ".github/workflows" / request.param
    return request.param, yaml.safe_load(path.read_text())


@pytest.mark.parametrize("token", [None, "", "unknown", '"other-runner"', '["self-hosted"]', "self-hosted-arm64"])
@pytest.mark.parametrize("event,head,draft,eligible", [
    ("pull_request", "example/repository", False, True),
    ("pull_request", "example/repository", True, True),
    ("pull_request", "example/fork", False, False),
    ("pull_request", "example/fork", True, False),
    ("pull_request", "", False, False),
    ("push", "", False, True),
    ("workflow_dispatch", "", False, True),
    ("pull_request_target", "example/repository", False, False),
    ("schedule", "", False, False),
    ("workflow_call", "", False, False),
])
def test_runner_selection(workflow, token, event, head, draft, eligible):
    _, document = workflow
    context = {
        "github.event_name": event,
        "github.repository": "example/repository",
        "github.event.pull_request.head.repo.full_name": head,
        "github.event.pull_request.draft": draft,
    }
    if token is not None:
        context["vars.PR_GATE_RUNNER"] = token
    expected = LABELS if eligible and token == "self-hosted-arm64" else "ubuntu-latest"
    for job in document["jobs"].values():
        assert evaluate(job["runs-on"], context) == expected


def test_gates_and_checkout_security(workflow):
    filename, document = workflow
    assert document["permissions"] == {"contents": "read"}
    assert {key: job["name"] for key, job in document["jobs"].items()} == WORKFLOWS[filename]
    for key, job in document["jobs"].items():
        assert job.get("if") == ("always()" if key == "aggregate" else None)
        for step in job["steps"]:
            assert "draft" not in str(step.get("if", "")).lower()
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] is False
    text = (ROOT / ".github/workflows" / filename).read_text()
    assert re.search(r"^#.*PR_GATE_RUNNER.*self-hosted-arm64", text, re.MULTILINE)


# WH_PR_RUNNER: workspace-hub PR gates run on GitHub-hosted runners unless the
# repository variable is "self-hosted" (rollback). Fork PRs are always hosted.
HUB = "vamseeachanta/workspace-hub"
SELF_HOSTED = ["self-hosted", "Linux"]


def _pr_context(repository, head, token):
    context = {
        "github.event_name": "pull_request",
        "github.repository": repository,
        "github.event.pull_request.head.repo.full_name": head,
    }
    if token is not None:
        context["vars.WH_PR_RUNNER"] = token
    return context


@pytest.mark.parametrize("filename", ["pr-fast-gate.yml", "enforcement-gate.yml"])
@pytest.mark.parametrize("token", [None, "", "ubuntu-latest", "self-hosted-arm64", "self-hosted"])
@pytest.mark.parametrize("head", [HUB, "someone/fork", ""])
def test_fast_gate_runner_switch(filename, token, head):
    document = yaml.safe_load((ROOT / ".github/workflows" / filename).read_text())
    expected = SELF_HOSTED if head == HUB and token == "self-hosted" else "ubuntu-latest"
    for job in document["jobs"].values():
        assert evaluate(job["runs-on"], _pr_context(HUB, head, token)) == expected


def test_enforcement_gate_is_pull_request_only():
    """The hosted default is only safe because the workflow has no push/schedule trigger."""
    document = yaml.load(
        (ROOT / ".github/workflows/enforcement-gate.yml").read_text(), Loader=yaml.BaseLoader
    )
    assert set(document["on"]) == {"pull_request"}


# One hosted runner per check left a PR waiting for twelve slots (2026-12-18).
# Each former job is now a step; it still blocks, and still runs after a failure.
BLOCKING_POLICY_STEPS = {
    "Smoke — workspace_hub importable (PEP 420 + PYTHONPATH=src)": "test_workspace_hub_importable.py",
    "Stage Prompt Drift Guard": "stage_prompt_drift_check.py",
    "Brand-Token Drift Guard (#3402)": "check-brand-token-drift.py",
    "Review Evidence Check": "require-review-on-push.sh",
    "Plan Approval Check": "require-plan-approval.sh",
    "Retired Queue Path Check": "check-retired-queue-paths.py",
    "Model-ID Sourcing Guard (advisory)": "check-model-id-sourcing.sh",
    "Skill-Index Coherence": "check-skill-index-coherence.py",
}


def test_enforcement_gate_keeps_every_policy_check_in_one_job():
    document = yaml.safe_load((ROOT / ".github/workflows/enforcement-gate.yml").read_text(encoding="utf-8"))
    assert list(document["jobs"]) == ["scheduler-mutation-surfaces", "pr-policy"]
    job = document["jobs"]["pr-policy"]
    assert "continue-on-error" not in job and "if" not in job
    steps = {step["name"]: step for step in job["steps"]}
    for name, script in BLOCKING_POLICY_STEPS.items():
        assert script in steps[name]["run"], name
        assert steps[name]["if"] == "${{ !cancelled() }}", name
        assert "continue-on-error" not in steps[name], name
    advisory = {name for name, step in steps.items() if step.get("continue-on-error")}
    # Marker-Label Parity enforces the retired plan-approval label: advisory (#4645).
    assert advisory == {"Compliance Dashboard (advisory)", "Marker-Label Parity Check"}
    parity = steps["Marker-Label Parity Check"]
    assert "check-marker-label-parity.sh" in parity["run"]
    assert parity["if"] == "${{ !cancelled() }}"


def test_public_surface_guard_blocks_on_the_scan_only():
    document = yaml.safe_load((ROOT / ".github/workflows/public-surface-guard.yml").read_text(encoding="utf-8"))
    assert list(document["jobs"]) == ["blocking-public-surface"]
    job = document["jobs"]["blocking-public-surface"]
    assert "continue-on-error" not in job
    steps = {step["name"]: step for step in job["steps"]}
    assert not steps["Scan PR added lines"].get("continue-on-error") and "if" not in steps["Scan PR added lines"]
    for name in ("Warn about client identifiers", "Post or update warning comment"):
        assert steps[name]["continue-on-error"] is True
        assert "!cancelled()" in steps[name]["if"]


@pytest.mark.parametrize("filename", ["enforcement-gate.yml", "public-surface-guard.yml"])
def test_a_newer_push_replaces_the_older_run(filename):
    document = yaml.safe_load((ROOT / ".github/workflows" / filename).read_text(encoding="utf-8"))
    assert document["concurrency"]["cancel-in-progress"] is True
    assert "github.event.pull_request.number" in document["concurrency"]["group"]


@pytest.mark.parametrize("token", [None, "", "self-hosted"])
@pytest.mark.parametrize("event,repository,head,expected", [
    ("pull_request", HUB, HUB, "switch"),
    ("pull_request", HUB, "someone/fork", "ubuntu-latest"),
    ("pull_request", "example/caller", "example/caller", SELF_HOSTED),
    ("pull_request", "example/caller", "someone/fork", "ubuntu-latest"),
    ("push", "example/caller", "", SELF_HOSTED),
    ("workflow_dispatch", HUB, "", SELF_HOSTED),
])
def test_public_surface_guard_runner_switch(token, event, repository, head, expected):
    """Only workspace-hub's own PRs follow WH_PR_RUNNER; callers keep their routing."""
    document = yaml.safe_load((ROOT / ".github/workflows/public-surface-guard.yml").read_text())
    if expected == "switch":
        expected = SELF_HOSTED if token == "self-hosted" else "ubuntu-latest"
    context = _pr_context(repository, head, token)
    context["github.event_name"] = event
    for job in document["jobs"].values():
        assert evaluate(job["runs-on"], context) == expected


def test_self_hosted_jobs_keep_the_uv_cache_on_the_host():
    """Self-hosted runners neither download, upload nor prune the uv cache.

    They sit on metered lines and ~/.cache/uv outlives the job. ``enable-cache``
    stays true so setup-uv still exports UV_CACHE_DIR; without it uv-env.sh falls
    back to a cache inside the checkout. Hosted runners keep the GitHub cache.
    """
    checked = set()
    for path in sorted((ROOT / ".github/workflows").glob("*.yml")):
        for job_id, job in yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"].items():
            for step in job.get("steps", []):
                options = step.get("with", {})
                if not step.get("uses", "").startswith("astral-sh/setup-uv@") or "enable-cache" not in options:
                    continue
                checked.add(path.name)
                assert options["enable-cache"] is True, (path.name, job_id)
                for environment, expected in (("self-hosted", False), ("github-hosted", True)):
                    context = {"runner.environment": environment}
                    for key in ("restore-cache", "save-cache"):
                        assert evaluate(options[key], context) is expected, (path.name, job_id, key)
    assert checked == {
        "baseline-check.yml", "domain-matrix.yml", "enforcement-gate.yml", "fleet-snapshot-labels.yml",
        "main-full-run.yml", "pr-fast-gate.yml", "public-surface-guard.yml", "scheduler-mutation-main.yml",
        "skills-validation.yml",
    }


def test_claude_review_runs_on_a_hosted_runner():
    """The review job queued for up to 11 min and then waited 2.5 to 3.5 min for the
    self-hosted clean-up hook (#4579, #4580); a hosted runner has neither."""
    document = yaml.safe_load((ROOT / ".github/workflows/claude-code-review.yml").read_text())
    job = document["jobs"]["claude-review"]
    assert job["runs-on"] == "ubuntu-latest"
    assert 0 < job["timeout-minutes"] <= 15
    assert document["concurrency"]["cancel-in-progress"] is True
    assert "github.event.pull_request.number" in document["concurrency"]["group"]

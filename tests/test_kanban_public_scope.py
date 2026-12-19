"""Public-scope guard for the kanban mirror (workspace-hub#3770).

workspace-hub is a PUBLIC repository. Issue cards from repositories that are not
public shall never be read by the reconciler nor stored in tracked kanban files.

The publication rule itself is the comparator: a repository counts as public only
when it is listed in ``.claude/memory/kanban/public-repos.yaml`` AND GitHub reports
``visibility == "public"`` at fetch time. Anything else, including an unreadable
allowlist or a failed visibility lookup, is treated as private (fail closed).

Two kinds of test live here:

* runtime tests drive ``scripts/kanban/reconcile.py`` with synthetic issue data and
  fake ``gh`` runners, and assert which repositories are read;
* tree tests scan the files tracked in this checkout and fail when any of them
  carries a card, board or issue link for a repository outside the allowlist.
  ``test_tree_scanner_reports_a_planted_private_card`` proves the scanner can fail.
"""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
KANBAN = ROOT / ".claude/memory/kanban"
ALLOWLIST = KANBAN / "public-repos.yaml"
DEFAULT_OWNER = "vamseeachanta"
SLUG_KEYS = {"slug", "parent_slug", "board_slug", "board"}
SLUG_LIST_KEYS = {"spans_boards", "children"}
ISSUE_URL = re.compile(
    r"github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)/(?:issues|pull)/\d+"
)


@pytest.fixture
def rc():
    spec = importlib.util.spec_from_file_location(
        "kanban_public_scope_reconcile", ROOT / "scripts/kanban/reconcile.py"
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


# ---------------------------------------------------------------------------
# Runtime: the reconciler reads only allowlisted, live-public repositories.
# ---------------------------------------------------------------------------

def make_mirror(tmp_path: Path, rc, *, allow=("sample/public",), allowlist_text=None) -> Path:
    root = tmp_path / "mirror"
    (root / "boards").mkdir(parents=True)
    rc.write_yaml(root / "manifest.yaml", {"manifest": {"boards": [
        {"slug": "repo-public", "tier": "repo", "repo": "sample/public",
         "file": "boards/repo-public.yaml"},
        {"slug": "repo-private", "tier": "repo", "repo": "sample/private",
         "file": "boards/repo-private.yaml"},
    ]}})
    if allowlist_text is not None:
        (root / "public-repos.yaml").write_text(allowlist_text, encoding="utf-8")
    elif allow is not None:
        rc.write_yaml(root / "public-repos.yaml", {"public_repos": list(allow)})
    return root


def gh_card(repo: str, number: int, title: str = "Synthetic card") -> dict:
    return {
        "idempotency_key": f"gh:{repo}#{number}",
        "title": title,
        "source": "github_issue",
        "source_url": f"https://github.com/{repo}/issues/{number}",
        "gh_state": "OPEN",
        "gh_labels": [],
    }


def recording_fetcher(calls: list[str]):
    def fetch(repo):
        calls.append(repo)
        # Hand calculation: one input issue produces one card per fetched repo.
        return [{"number": 1, "title": "Synthetic task", "state": "OPEN", "labels": []}]
    return fetch


def test_repo_missing_from_allowlist_is_never_fetched(tmp_path, rc):
    root = make_mirror(tmp_path, rc)
    calls: list[str] = []

    result = rc.reconcile_kanban(root, issue_fetcher=recording_fetcher(calls), dry_run=False)

    assert calls == ["sample/public"]
    assert result.withheld == ["sample/private"]
    assert rc.load_yaml(root / "boards/repo-private.yaml").get("cards") == []
    assert len(rc.load_yaml(root / "boards/repo-public.yaml")["cards"]) == 1


@pytest.mark.parametrize("allowlist_text", [
    None,                                   # file absent
    "",                                     # empty file
    "public_repos: sample/public\n",        # scalar, not a list
    "public_repos: [sample/public\n",       # unparseable YAML
    "other_key: [sample/public]\n",         # wrong key
])
def test_unreadable_allowlist_fails_closed(tmp_path, rc, allowlist_text):
    root = make_mirror(tmp_path, rc, allow=None, allowlist_text=allowlist_text)
    calls: list[str] = []

    result = rc.reconcile_kanban(root, issue_fetcher=recording_fetcher(calls), dry_run=True)

    assert calls == []
    assert result.withheld == ["sample/private", "sample/public"]


def test_existing_private_cards_are_dropped_not_preserved(tmp_path, rc):
    root = make_mirror(tmp_path, rc)
    rc.write_yaml(root / "boards/repo-private.yaml", {
        "board": {"slug": "repo-private", "tier": "repo", "repo": "sample/private"},
        "cards": [gh_card("sample/private", 7)],
    })
    # A stale card from a repository that is no longer in the manifest at all.
    rc.write_yaml(root / "boards/repo-public.yaml", {
        "board": {"slug": "repo-public", "tier": "repo", "repo": "sample/public"},
        "cards": [gh_card("sample/departed", 3), {
            "idempotency_key": "authored:note", "title": "Authored", "source": "manual",
        }],
    })

    rc.reconcile_kanban(root, issue_fetcher=recording_fetcher([]), dry_run=False)

    private_cards = rc.load_yaml(root / "boards/repo-private.yaml")["cards"]
    public_keys = [c["idempotency_key"] for c in rc.load_yaml(root / "boards/repo-public.yaml")["cards"]]
    assert private_cards == []
    assert "gh:sample/departed#3" not in public_keys
    assert "authored:note" in public_keys            # hand-authored cards are kept
    assert "gh:sample/public#1" in public_keys


def test_fetch_refusal_withholds_the_repo_and_drops_its_cards(tmp_path, rc):
    root = make_mirror(tmp_path, rc, allow=("sample/public", "sample/private"))
    rc.write_yaml(root / "boards/repo-private.yaml", {
        "board": {"slug": "repo-private", "tier": "repo", "repo": "sample/private"},
        "cards": [gh_card("sample/private", 7)],
    })
    calls: list[str] = []

    def fetch(repo):
        calls.append(repo)
        if repo == "sample/private":
            raise rc.NonPublicRepositoryError(f"{repo}: visibility private")
        return [{"number": 1, "title": "Synthetic task", "state": "OPEN", "labels": []}]

    result = rc.reconcile_kanban(root, issue_fetcher=fetch, dry_run=False)

    assert result.withheld == ["sample/private"]
    assert result.skipped == []
    assert rc.load_yaml(root / "boards/repo-private.yaml")["cards"] == []
    assert len(rc.load_yaml(root / "boards/repo-public.yaml")["cards"]) == 1


def seed_orphan_private_board(root: Path, rc, *, board_repo="sample/departed", extra_cards=()):
    """A local board left behind after its non-public repo left the manifest."""
    path = root / "boards/repo-departed-models.yaml"
    rc.write_yaml(path, {
        "board": {"slug": "repo-departed-models", "tier": "domain", "repo": board_repo},
        "cards": [gh_card("sample/departed", 9),
                  {"idempotency_key": "gap:repo-departed:001", "title": "Gap",
                   "source": "detected_gap"},
                  *extra_cards],
    })
    return path


def test_orphan_board_of_a_non_public_repo_is_purged_not_fatal(tmp_path, rc):
    root = make_mirror(tmp_path, rc)
    orphan = seed_orphan_private_board(root, rc)

    result = rc.reconcile_kanban(root, issue_fetcher=recording_fetcher([]), dry_run=False)

    assert rc.load_yaml(orphan)["cards"] == []
    assert rc.load_yaml(orphan)["board"]["slug"] == "repo-departed-models"
    assert orphan in result.changed_files
    assert len(rc.load_yaml(root / "boards/repo-public.yaml")["cards"]) == 1


def test_orphan_board_purge_respects_dry_run(tmp_path, rc):
    root = make_mirror(tmp_path, rc)
    orphan = seed_orphan_private_board(root, rc)
    before = orphan.read_bytes()

    result = rc.reconcile_kanban(root, issue_fetcher=recording_fetcher([]), dry_run=True)

    assert orphan.read_bytes() == before
    assert orphan in result.changed_files


def test_orphan_board_with_authored_cards_still_aborts(tmp_path, rc):
    """Only non-public issue cards are purged; authored cards keep the #2878 guard."""
    root = make_mirror(tmp_path, rc)
    orphan = seed_orphan_private_board(root, rc, board_repo=None, extra_cards=[
        {"idempotency_key": "manual:1", "title": "Authored", "source": "manual"},
    ])
    before = orphan.read_bytes()

    with pytest.raises(RuntimeError, match="unmanifested board"):
        rc.reconcile_kanban(root, issue_fetcher=recording_fetcher([]), dry_run=False)

    assert orphan.read_bytes() == before


def fake_gh(visibility_stdout="public\n", visibility_rc=0, raise_os=False):
    calls = []

    def run(cmd, **_kwargs):
        calls.append(cmd)
        if cmd[:2] == ["gh", "api"] and cmd[2].startswith("repos/"):
            if raise_os:
                raise OSError("gh not installed")
            return SimpleNamespace(returncode=visibility_rc, stdout=visibility_stdout, stderr="")
        assert cmd[:3] == ["gh", "api", "graphql"]
        return SimpleNamespace(returncode=0, stderr="", stdout=(
            '{"data":{"repository":{"issues":{"pageInfo":{"hasNextPage":false,'
            '"endCursor":null},"nodes":[]}}}}'
        ))
    return run, calls


@pytest.mark.parametrize("stdout,code,raise_os", [
    ("private\n", 0, False),
    ("internal\n", 0, False),
    ("\n", 0, False),                 # visibility field absent
    ("public\n", 1, False),           # lookup failed: unknown = private
    ("", 0, True),                    # gh missing
])
def test_issue_query_never_runs_unless_github_says_public(rc, stdout, code, raise_os):
    run, calls = fake_gh(stdout, code, raise_os)

    with pytest.raises(rc.NonPublicRepositoryError):
        rc.fetch_public_repo_issues("sample/repo", runner=run)

    assert not any(cmd[:3] == ["gh", "api", "graphql"] for cmd in calls)


def test_public_repo_proceeds_to_the_issue_query(rc):
    run, calls = fake_gh("public\n")

    assert rc.fetch_public_repo_issues("sample/repo", runner=run) == []
    assert calls[0] == ["gh", "api", "repos/sample/repo", "--jq", ".visibility"]
    assert calls[1][:3] == ["gh", "api", "graphql"]


def test_main_checks_visibility_before_fetching(tmp_path, rc, monkeypatch, capsys):
    root = make_mirror(tmp_path, rc, allow=("sample/public", "sample/private"))
    looked_up: list[str] = []

    def visibility(repo, **_kwargs):
        looked_up.append(repo)
        return "private"

    def never(*_args, **_kwargs):
        raise AssertionError("issue query ran for a repository that is not public")

    monkeypatch.setattr(rc, "repo_visibility", visibility)
    monkeypatch.setattr(rc, "fetch_repo_issues", never)

    assert rc.main(["--kanban-root", str(root), "--dry-run"]) == 0
    assert sorted(looked_up) == ["sample/private", "sample/public"]
    assert "withheld 2 non-public repo(s)" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Tree: tracked files in this public checkout reference public repositories only.
# ---------------------------------------------------------------------------

def load_allowlist() -> set[str]:
    data = yaml.safe_load(ALLOWLIST.read_text(encoding="utf-8"))
    return {str(r).lower() for r in data["public_repos"]}


def full_name(name: str) -> str:
    return (name if "/" in name else f"{DEFAULT_OWNER}/{name}").lower()


def slug_is_public(slug: str, allowed: set[str]) -> bool:
    """`repo-<name>` or `repo-<name>-<domain>` for an allowlisted <name>.

    Limitation: a private repository whose name extends a public one
    (`<public>-x`) is indistinguishable by slug alone; `repo:` fields catch it.
    """
    for repo in allowed:
        owner, name = repo.split("/", 1)
        if owner != DEFAULT_OWNER:
            continue
        stem = f"repo-{name}"
        if slug == stem or slug.startswith(stem + "-"):
            return True
    return False


def non_public_references(data, allowed: set[str], where: str = "") -> list[str]:
    """Every repository reference in a parsed kanban YAML document that is not allowed."""
    found: list[str] = []

    def check_repo(value, path):
        if isinstance(value, str) and value and full_name(value) not in allowed:
            found.append(f"{path}: {value}")

    def check_slug(value, path):
        if isinstance(value, str) and value.startswith("repo-") and not slug_is_public(value, allowed):
            found.append(f"{path}: {value}")

    def walk(node, path):
        if isinstance(node, dict):
            for key, value in node.items():
                here = f"{path}.{key}"
                if key in {"repo", "repo_stem"}:
                    check_repo(value, here)
                elif key == "spans_repos" and isinstance(value, list):
                    for item in value:
                        check_repo(item, here)
                elif key in SLUG_KEYS:
                    check_slug(value, here)
                elif key in SLUG_LIST_KEYS and isinstance(value, list):
                    for item in value:
                        check_slug(item, here)
                elif key == "idempotency_key" and isinstance(value, str):
                    if value.startswith("gh:"):
                        check_repo(value[3:].split("#", 1)[0], here)
                    elif value.startswith("gap:"):
                        check_slug(value.split(":")[1], here)
                elif key == "source_url" and isinstance(value, str):
                    for owner, name in ISSUE_URL.findall(value):
                        check_repo(f"{owner}/{name}", here)
                elif key == "repos" and isinstance(value, dict):
                    for repo in value:
                        check_repo(repo, f"{here}[{repo}]")
                walk(value, here)
        elif isinstance(node, list):
            for i, item in enumerate(node):
                walk(item, f"{path}[{i}]")

    walk(data, where)
    return found


def tracked(*pathspecs: str) -> list[str]:
    out = subprocess.run(
        ["git", "-C", str(ROOT), "ls-files", "-z", "--", *pathspecs],
        capture_output=True, text=True, check=True,
    ).stdout
    return [p for p in out.split("\0") if p]


def test_allowlist_is_well_formed():
    allowed = load_allowlist()
    assert f"{DEFAULT_OWNER}/workspace-hub" in allowed
    for repo in allowed:
        assert re.fullmatch(r"[a-z0-9-]+/[a-z0-9_.-]+", repo), repo


def test_tree_scanner_reports_a_planted_private_card():
    allowed = {"sample/public", f"{DEFAULT_OWNER}/workspace-hub"}
    planted = {
        "repos": {"sample/hidden": {"board": "repo-hidden"}},
        "cards": [
            gh_card("sample/hidden", 1),
            {"idempotency_key": "gap:repo-hidden-finance:001"},
            {"idempotency_key": "eco:x", "spans_repos": ["hidden"], "spans_boards": ["repo-hidden"]},
            gh_card("sample/public", 2),
            {"idempotency_key": "eco:y", "spans_boards": ["repo-workspace-hub-ops"]},
        ],
    }

    found = non_public_references(planted, allowed)

    # Hand count: repos key + its board slug (2), the hidden gh card's key and
    # source_url (2), the gap key (1), spans_repos + spans_boards (2) = 7.
    assert len(found) == 7, found
    assert not any("sample/public" in item or "workspace-hub" in item for item in found)


def test_tracked_kanban_yaml_references_only_public_repos():
    allowed = load_allowlist()
    files = tracked(".claude/memory/kanban/*.yaml", ".claude/memory/kanban/**/*.yaml")
    assert ".claude/memory/kanban/manifest.yaml" in files
    problems = []
    for rel in files:
        data = yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))
        problems += non_public_references(data, allowed, rel)
    assert problems == [], "\n".join(problems)


def test_tracked_gap_files_are_for_public_repos_only():
    allowed = load_allowlist()
    stems = [Path(rel).stem for rel in tracked(".claude/memory/kanban/gaps/*.yaml")]
    assert [s for s in stems if full_name(s) not in allowed] == []


def test_only_hand_authored_ecosystem_board_is_tracked():
    assert tracked(".claude/memory/kanban/boards") == [".claude/memory/kanban/boards/ecosystem.yaml"]


def test_tracked_kanban_files_link_only_public_repo_issues():
    """Reports, data and docs derived from the boards carry no private issue links."""
    allowed = load_allowlist()
    problems = []
    for rel in tracked():
        if "kanban" not in rel.lower() or rel.startswith("tests/"):
            continue
        path = ROOT / rel
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for owner, name in ISSUE_URL.findall(text):
            if f"{owner}/{name}".lower() not in allowed:
                problems.append(f"{rel}: {owner}/{name}")
    assert problems == [], "\n".join(sorted(set(problems)))

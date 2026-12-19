"""Contract for config/mcp/recommended.mcp.json (external MCP servers, Dec 2026).

The file is a drop-in `.mcp.json` fragment for Claude Code. Its promise, stated in
docs/mcp/external-mcp-servers.md, is narrow and checkable:

* only remote servers (no local install, no command execution on the workstation);
* HTTPS endpoints only;
* no secret in the repository: any header value is a ``${VAR}`` placeholder;
* every server in the file is documented, ranked, in the guide.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG = REPO_ROOT / "config" / "mcp" / "recommended.mcp.json"
GUIDE = REPO_ROOT / "docs" / "mcp" / "external-mcp-servers.md"

PLACEHOLDER = re.compile(r"^(?:Bearer )?\$\{[A-Z][A-Z0-9_]*\}$")
# Non-secret switches that may carry a literal value (header name -> allowed values).
LITERAL_HEADERS = {"X-MCP-Lockdown": {"true"}, "X-MCP-Readonly": {"true"}}
# Shapes of real credentials that must never be committed.
SECRET_SHAPES = re.compile(
    r"(ghp_|gho_|github_pat_|sk-[A-Za-z0-9]|ctx7sk|xox[bp]-|AKIA[0-9A-Z]{16}|hf_[A-Za-z0-9]{20})"
)
ALLOWED_SERVER_KEYS = {"type", "url", "headers"}


def _servers() -> dict:
    data = json.loads(CONFIG.read_text(encoding="utf-8"))
    assert set(data) == {"mcpServers"}, "only the mcpServers key is allowed (Claude Code schema)"
    servers = data["mcpServers"]
    assert isinstance(servers, dict) and servers, "mcpServers must be a non-empty object"
    return servers


def test_config_is_valid_json_with_servers():
    assert _servers()


@pytest.mark.parametrize("name", sorted(json.loads(CONFIG.read_text(encoding="utf-8"))["mcpServers"]))
def test_server_is_remote_https_only(name):
    entry = _servers()[name]
    assert set(entry) <= ALLOWED_SERVER_KEYS, f"{name}: unexpected keys {set(entry) - ALLOWED_SERVER_KEYS}"
    assert entry.get("type") == "http", f"{name}: only remote streamable-HTTP servers belong here"
    assert "command" not in entry and "args" not in entry, f"{name}: local servers are owner steps"
    assert entry["url"].startswith("https://"), f"{name}: endpoint must be HTTPS"


def test_no_secret_in_any_header_or_url():
    for name, entry in _servers().items():
        for header, value in (entry.get("headers") or {}).items():
            if header in LITERAL_HEADERS:
                assert value in LITERAL_HEADERS[header], f"{name}: {header} must be one of {LITERAL_HEADERS[header]}"
                continue
            assert PLACEHOLDER.match(value), f"{name}: header {header} must be a ${{VAR}} placeholder"
        assert not SECRET_SHAPES.search(json.dumps(entry)), f"{name}: credential-shaped string"
        assert "key=" not in entry["url"].lower() and "token=" not in entry["url"].lower(), (
            f"{name}: credential in query string"
        )


def test_every_configured_server_is_documented_in_guide():
    guide = GUIDE.read_text(encoding="utf-8")
    for name, entry in _servers().items():
        assert f"`{name}`" in guide, f"{name} is configured but not named in the guide"
        assert entry["url"] in guide, f"{name} endpoint is not stated in the guide"


def test_guide_has_answer_first_structure():
    guide = GUIDE.read_text(encoding="utf-8")
    headings = [line for line in guide.splitlines() if line.startswith("## ")]
    order = ["Adopt now", "Other candidates", "Rejected", "Owner steps", "own MCP server"]
    positions = []
    for word in order:
        hits = [i for i, h in enumerate(headings) if word.lower() in h.lower()]
        assert hits, f"guide lacks a '## {word}' section"
        positions.append(hits[0])
    assert positions == sorted(positions), "sections must run: adopt, others, rejected, owner steps, own server"

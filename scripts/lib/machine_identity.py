"""Machine label from the off-repo identity file (see scripts/readiness/lib/machine-identity.sh).

Standard library only. An absent file returns None; a malformed file, or one that names another
box, stops the caller. Messages never print a hostname.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

KNOWN_LABELS = ("dev-primary", "dev-secondary", "macbook-portable", "ace-win-1", "ace-win-2")


def identity_label(host: str) -> str | None:
    """Return the label this box declares for itself, or None when no file exists."""
    path = Path(os.environ.get("WORKSPACE_HUB_MACHINE_IDENTITY")
                or Path.home() / ".config" / "workspace-hub" / "machine-identity.yaml")
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8")
    fields = {k: v.strip().strip('"') for k, v in re.findall(r"(?m)^(\w+)\s*:[ \t]*(.*)$", text)}
    if fields.get("machine") not in KNOWN_LABELS:
        raise SystemExit("machine-identity: the 'machine:' label is missing or unknown")
    expected = fields.get("expected_hostname", "").lower()
    if expected and expected != host.lower():
        raise SystemExit("machine-identity: expected_hostname does not match this box")
    return fields["machine"]

"""Local input boundaries and readers shared by the doctor and its rollup."""
import hashlib
import json
import re
import stat
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LABEL = re.compile(r"[a-z0-9][a-z0-9._-]{0,63}", re.I)
PRIVATE_PREFIXES = None
BOOTSTRAP_PREFIX_DIGESTS = {"f9919894df522438003b5a65c38c3541bfb5294476d632ea58ad576c2667a3df"}


def private_component(name):
    if PRIVATE_PREFIXES is not None:
        return name.startswith(PRIVATE_PREFIXES)
    # Before the inventory can be opened, match its namespace by fingerprint.
    # A namespace ends at a hyphen, including when it contains earlier hyphens.
    return any(hashlib.sha256(name[:dash.end()].encode(errors="surrogatepass")).hexdigest() in BOOTSTRAP_PREFIX_DIGESTS
               for dash in re.finditer("-", name))


def safe_path(path):
    """Allow local metadata only. Reject links/reparse points before following them."""
    path = Path(path)
    if str(path).startswith(("//", "\\\\")) or ".." in path.parts:
        return False
    for part in path.parts:
        name = part.casefold()
        if (private_component(name) or name.startswith((".env", "llm-wiki-", "id_rsa", "id_ed25519"))
                or "client-wiki" in name or "credential" in name or "secret" in name
                or name in {".ssh", ".aws", ".gnupg", ".netrc", "auth.json", ".kube"}
                or name.endswith((".pem", ".key", ".pfx", ".p12"))):
            return False
    cursor = Path(path.absolute().anchor)
    for component in path.absolute().parts[1:]:
        cursor /= component
        try:
            meta = cursor.lstat()
        except FileNotFoundError:
            break
        except OSError:
            return False
        if stat.S_ISLNK(meta.st_mode) or getattr(meta, "st_file_attributes", 0) & 0x400:
            return False
    return True


def local_text(path):
    if not safe_path(path) or not path.is_file():
        raise OSError("local metadata unavailable")
    return path.read_text(encoding="utf-8-sig")


def personal_prefixes(inventory):
    """Use the namespaces of data and media repositories marked personal."""
    prefixes = re.findall(r"^# ([\w-]+-)(?:data|media) \(Personal\)\s*$", inventory, re.M | re.I)
    if not prefixes:
        raise ValueError("personal repository namespaces unavailable")
    return tuple(sorted({prefix.casefold() for prefix in prefixes}))


PRIVATE_PREFIXES = personal_prefixes(local_text(ROOT / "config/repos.conf"))


def read_targets():
    # Simple flat YAML scalars; normalize CRLF so Git for Windows agrees with Unix.
    source = local_text(ROOT / "scripts/ecosystem-doctor/targets.yaml")
    targets = {}
    for line in source.splitlines():
        line = line.partition("#")[0].strip()
        if line:
            key, sep, value = line.partition(":")
            if not sep or not value.strip() or key in targets:
                raise ValueError("invalid targets.yaml")
            targets[key] = value.strip()
    return targets, hashlib.sha256(source.encode()).hexdigest()


def registry(root):
    """Read only identity and repository lists from the hub registry's block layout."""
    result = {}
    current = None
    for line in local_text(root / "config/workstations/registry.yaml").splitlines():
        line = line.partition("#")[0].rstrip()
        if re.fullmatch(r"  [\w-]+:", line):
            current = {"hostname_aliases": [], "repos": []}
            result[line.strip()[:-1]] = current
            field = None
        elif current is not None and re.match(r"^    [\w_]+:", line):
            field, value = (s.strip() for s in line.split(":", 1))
            if field == "hostname":
                current[field] = value
            elif field in ("repos", "hostname_aliases") and value:
                current[field] = [v.strip() for v in value.strip("[]").split(",") if v.strip()]
        elif current is not None and field == "repos" and line.startswith("      - "):
            current[field].append(line.strip()[2:])
    return result


def ledger_rows(ledger):
    rows = json.loads(local_text(ledger / "intake/fleet-sync/fleet-sync.json"))["machines"]
    result = {}
    for row in rows:
        key = row["machine"].casefold()
        if not LABEL.fullmatch(key) or key in result:
            raise ValueError("invalid or duplicate fleet row")
        result[key] = row.get("updated_utc")
    if not result:
        raise ValueError("empty fleet roster")
    return result


def age_hours(timestamp, now, local_time=False):
    stamp = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        if not local_time:
            raise ValueError("missing time zone")
        stamp = stamp.astimezone()  # Legacy equality collectors wrote local wall time.
    return (now - stamp).total_seconds() / 3600

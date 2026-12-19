#!/usr/bin/env python3
"""Read the client-wiki registry for ``check-client-wiki-registry.sh`` (#4615).

The checker used host ``yq`` v4, which made it exit 2 on hosts without it.
This reader uses PyYAML (in the dev group) instead and keeps yq v4's
YAML 1.2 meaning where the checker depends on it:

* only ``true``/``false`` (any case form yq accepts) are booleans, so
  ``yes``, ``on`` and similar stay strings;
* a duplicate mapping key is malformed YAML, not a silent last-wins.

Commands
--------
``classify FILE``
    Prints ``stub`` (the exact relocated public stub), ``malformed-stub``
    (a stub look-alike or an empty authoritative registry) or ``entries``.
``entries FILE``
    Writes one NUL-terminated record per wiki entry: index, short_name,
    repo, posture, status, local_working_clone, the raw-root count, then
    each raw root. A null or false field is written as an empty string,
    as yq's ``// ""`` did.

Exit codes: 0 success, 1 malformed or unusable registry content,
2 dependency error (PyYAML missing or an unexpected failure).
"""

from __future__ import annotations

import re
import sys

try:
    import yaml
except ImportError:  # pragma: no cover - exercised through the shell checker
    print("FAIL: registry reader needs PyYAML (uv sync --group dev)", file=sys.stderr)
    raise SystemExit(2)

STUB_KEYS = ["registry_version", "relocated", "wikis"]
ENTRY_FIELDS = ("short_name", "repo", "posture", "status", "local_working_clone")
_BOOL_TAG = "tag:yaml.org,2002:bool"
_YAML12_BOOL = re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$")


class RegistryError(Exception):
    """Registry content that the checker must reject with exit 1."""


class _Yaml12Loader(yaml.SafeLoader):
    """SafeLoader with YAML 1.2 booleans and duplicate-key rejection."""


_Yaml12Loader.yaml_implicit_resolvers = {
    first: [(tag, regexp) for tag, regexp in resolvers if tag != _BOOL_TAG]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Yaml12Loader.add_implicit_resolver(_BOOL_TAG, _YAML12_BOOL, list("tTfF"))


def _construct_bool(loader: yaml.SafeLoader, node: yaml.Node) -> bool:
    value = loader.construct_scalar(node)
    if not _YAML12_BOOL.match(value):
        raise yaml.constructor.ConstructorError(
            None, None, f"invalid boolean {value!r}", node.start_mark
        )
    return value.lower() == "true"


def _construct_mapping(loader: yaml.SafeLoader, node: yaml.MappingNode) -> dict:
    # Duplicates are checked on the explicit keys only, before merge keys
    # (``<<: *anchor``) are expanded: an explicit key may override a merged
    # one. flatten_mapping puts merged pairs first, so the explicit value wins.
    seen: set = set()
    for key_node, _ in node.value:
        if key_node.tag == "tag:yaml.org,2002:merge":
            continue
        key = loader.construct_object(key_node, deep=True)
        try:
            duplicate = key in seen
        except TypeError as exc:
            raise yaml.constructor.ConstructorError(
                None, None, "unhashable mapping key", key_node.start_mark
            ) from exc
        if duplicate:
            raise yaml.constructor.ConstructorError(
                None, None, f"duplicate mapping key {key!r}", key_node.start_mark
            )
        seen.add(key)
    loader.flatten_mapping(node)
    mapping: dict = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=True)
        mapping[key] = loader.construct_object(value_node, deep=True)
    return mapping


_Yaml12Loader.add_constructor(_BOOL_TAG, _construct_bool)
_Yaml12Loader.add_constructor(
    yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping
)


def load(path: str) -> object:
    try:
        with open(path, encoding="utf-8") as stream:
            return yaml.load(stream, Loader=_Yaml12Loader)  # noqa: S506 - safe subclass
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise RegistryError(f"registry is malformed YAML: {exc}") from exc


def classify(document: object) -> str:
    if not isinstance(document, dict):
        return "malformed-stub"
    version = document.get("registry_version")
    relocated = document.get("relocated")
    wikis = document.get("wikis")
    keys = sorted(str(key) for key in document)
    if (
        type(version) is str
        and version == "0.2"
        and relocated is True
        and isinstance(wikis, list)
        and not wikis
        and keys == STUB_KEYS
    ):
        return "stub"
    if relocated is True or not isinstance(wikis, list) or not wikis:
        return "malformed-stub"
    return "entries"


def _text(value: object) -> str:
    if value is None or value is False:
        return ""
    if value is True:
        return "true"
    if isinstance(value, (dict, list)):
        raise RegistryError("registry field is not a scalar")
    text = str(value)
    if "\0" in text:
        raise RegistryError("registry field contains a NUL character")
    return text


def entry_records(document: object) -> list[str]:
    if not isinstance(document, dict) or not isinstance(document.get("wikis"), list):
        raise RegistryError("registry has no wikis sequence")
    fields: list[str] = []
    for index, entry in enumerate(document["wikis"]):
        if not isinstance(entry, dict):
            entry = {}
        roots = entry.get("raw_roots")
        if roots is None:
            roots = []
        if not isinstance(roots, list):
            raise RegistryError(f"entry index={index} raw_roots is not a sequence")
        fields.append(str(index))
        fields.extend(_text(entry.get(name)) for name in ENTRY_FIELDS)
        fields.append(str(len(roots)))
        fields.extend(_text(root) for root in roots)
    return fields


def main(argv: list[str]) -> int:
    if len(argv) != 2 or argv[0] not in {"classify", "entries"}:
        print("usage: client_wiki_registry_read.py classify|entries FILE", file=sys.stderr)
        return 2
    command, path = argv
    try:
        document = load(path)
        if command == "classify":
            print(classify(document))
        else:
            out = sys.stdout.buffer
            for field in entry_records(document):
                out.write(field.encode("utf-8") + b"\0")
            out.flush()
    except RegistryError as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

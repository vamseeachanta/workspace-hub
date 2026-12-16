"""Read-only, conservative inventory of text capture and possible rewrite sites.

Python 3.12 subprocess, Frequently Used Arguments, defines newline translation.
Bash Command Substitution defines deletion of trailing newlines. This is a
syntactic candidate scan, not interprocedural dataflow or a shell parser.
"""
from __future__ import annotations

import argparse
import ast
import hashlib
import html
import os
import re
import subprocess
from pathlib import Path

# Reviewed contract locations; the report separates their IO from metadata.
CONTRACTS = {
    'scripts/cron/cron_apply.py': 'yes: exact readback and recovery backup',
    'scripts/readiness/repair-sibling-sso-flow.py': 'yes: bounded pointer repair',
    'scripts/legal/public_redaction.py': 'yes: unchanged JSON literal text',
    'scripts/data/document-index/phase-c-classify.py': 'yes: non-target records',
}
WRITE_METHODS = {
    'write_text', 'write_bytes', 'write', 'writelines', 'rename', 'replace',
    'copy', 'copy2', 'copyfile', 'move', 'unlink', 'remove', 'rmtree',
}


def python_sites(source):
    """Return capture and possible write locations, retaining import aliases."""
    tree = ast.parse(source)
    modules = {'subprocess'}
    functions = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(a.asname or a.name for a in node.names if a.name == 'subprocess')
        if isinstance(node, ast.ImportFrom) and node.module == 'subprocess':
            functions.update(a.asname or a.name for a in node.names)
    captures, writes = [], []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = ast.unparse(node.func)
        method = name.rsplit('.', 1)[-1]
        is_subprocess = name in functions or any(name.startswith(m + '.') for m in modules)
        if is_subprocess:
            for keyword in node.keywords:
                if keyword.arg not in ('text', 'universal_newlines', 'encoding', 'errors'):
                    continue
                if isinstance(keyword.value, ast.Constant) and not keyword.value.value:
                    continue
                captures.append((node.lineno, keyword.arg))
        if method == 'decode' and not node.args and not any(
            k.arg == 'encoding' for k in node.keywords
        ):
            captures.append((node.lineno, 'default decode'))
        if method in WRITE_METHODS:
            writes.append(node.lineno)
        if method in ('open', 'fdopen'):
            modes = list(node.args[1:2]) + [k.value for k in node.keywords if k.arg == 'mode']
            if any(isinstance(m, ast.Constant) and isinstance(m.value, str)
                   and any(c in m.value for c in 'wax+') for m in modes):
                writes.append(node.lineno)
    return sorted(set(captures)), sorted(set(writes))


def capture_fingerprints(source):
    """Pin exceptions to the complete call AST, independent of whitespace."""
    sites, _ = python_sites(source)
    lines = {line for line, kind in sites if kind != 'default decode'}
    return sorted({
        (node.lineno, hashlib.sha256(ast.dump(node).encode('utf-8')).hexdigest())
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Call) and node.lineno in lines
        and any(k.arg in ('text', 'universal_newlines', 'encoding', 'errors')
                for k in node.keywords)
    })


def guard_findings(source, allowed):
    """Every exception needs an exact call digest and a substantive reason."""
    return [(line, digest) for line, digest in capture_fingerprints(source)
            if not allowed.get(digest, '').strip()]


def shell_sites(source):
    """Overinclude substitutions; heredocs and comments are not fully parsed."""
    captures, writes = [], []
    for number, line in enumerate(source.splitlines(), 1):
        if line.lstrip().startswith('#'):
            continue
        if re.search(r'\$\((?!\()|`[^`]+`', line):
            captures.append((number, 'command substitution'))
        if re.search(r'\b(?:text|universal_newlines)\s*=\s*True|\b(?:encoding|errors)\s*=', line):
            captures.append((number, 'embedded text-mode candidate'))
        if re.search(r'(?<![<>=])>(?![=&])|\b(?:sed\s+-i|tee|cp|mv|install|touch)\b', line):
            writes.append(number)
    return captures, writes


def script_kind(path):
    """Classify extensions and executable-style shebangs without executing them."""
    if path.is_symlink() or not path.is_file():
        return None
    if path.suffix == '.py':
        return 'python'
    if path.suffix in ('.sh', '.bash'):
        return 'shell'
    with path.open('rb') as stream:
        first = stream.readline().decode('utf-8', errors='surrogateescape')
    if first.startswith('#!'):
        if re.search(r'\bpython(?:[0-9.]+)?\b', first):
            return 'python'
        if re.search(r'\b(?:bash|sh|dash|ksh|zsh)\b', first):
            return 'shell'
    return None


def inventory(root, paths):
    rows = []
    for relative in sorted(paths):
        path = root / relative
        kind = script_kind(path)
        if kind is None:
            continue
        source = path.read_bytes().decode('utf-8', errors='surrogateescape')
        try:
            captures, writes = (python_sites(source) if kind == 'python'
                                else shell_sites(source))
        except (SyntaxError, ValueError):
            rows.append({'file': relative, 'line': 1, 'capture': 'parse gap',
                             'operation': 'NOT_EVALUATED', 'promise': 'NOT_EVALUATED',
                             'verdict': 'NOT_EVALUATED: Python syntax error'})
            continue
        for number, kind in captures:
            rows.append({
                'file': relative, 'line': number, 'capture': kind,
                'operation': 'rewrite candidate' if writes else 'read-only candidate',
                'promise': CONTRACTS.get(relative, 'NOT_EVALUATED: contract not established'),
                'verdict': ('metadata capture; pointer content already uses byte IO'
                         if relative.endswith('repair-sibling-sso-flow.py') else
                         'NOT_EVALUATED: inspect capture-to-write flow'),
            })
        # Preserve explicit contracts even if there is no risky capture left.
        if relative in CONTRACTS and not captures:
            rows.append({'file': relative, 'line': 1, 'capture': 'no text capture',
                             'operation': 'rewrite', 'promise': CONTRACTS[relative],
                             'verdict': 'no subprocess text capture; file IO is separate scope'})
    return rows


def render(rows, count):
    columns = ('file', 'line', 'capture', 'operation', 'promise', 'verdict')
    grouped = {}
    for row in rows:
        entry = grouped.setdefault(row['file'], dict(row, line=[], capture=set()))
        entry['line'].append(row['line'])
        entry['capture'].add(row['capture'])
    display = []
    for entry in grouped.values():
        display.append(dict(entry, line=', '.join(map(str, sorted(set(entry['line'])))),
                            capture=', '.join(sorted(entry['capture']))))
    table = '\n'.join('<tr>' + ''.join(
        '<td>' + html.escape(str(row[key])) + '</td>' for key in columns
    ) + '</tr>' for row in display)
    return f'''<!doctype html>
<html lang="en"><meta charset="utf-8"><title>Text capture inventory</title>
<style>body{{font-family:system-ui;margin:2em}}table{{border-collapse:collapse}}
td,th{{border:1px solid #bbb;padding:.4em;text-align:left}}td{{overflow-wrap:anywhere}}</style>
<h1>Text capture inventory</h1>
<p>The current-tree scan covers {count} Python and shell files under scripts,
including tests and archived helpers. The table records {len(rows)} capture or
contract observations, grouped by utility with all observed line numbers retained. Counts are computed by byte_capture_audit.py.</p>
<h2>Revision history</h2><p>Initial, 2026-10-22: capture inventory and explicit coverage limits.</p>
<p>Regenerate with <code>python scripts/quality/byte_capture_audit.py &gt;
docs/reports/byte-capture-inventory.html</code>. Git lists tracked and unignored
new files; no utility is executed. Source line numbers refer to that tree.</p>
<p>Candidate means syntactic evidence only. A string replace or stdout write may
be a false positive; a delegated writer may be missed. NOT_EVALUATED is not a
byte-preservation verdict. All substitutions are listed, including metadata-only
and read-only uses, to avoid hiding possible shell round trips. Shell arithmetic
is excluded. Embedded Python in shell is covered only lexically. Dynamic aliases,
wrappers and eval require manual follow-up. Extensionless helpers are selected by shebang; symlinks are not followed.</p>
<p>The confirmed subprocess repair is cron_apply.py: binary read/write and backup
IO now retain CRLF, mixed endings, an unterminated final line and BOM. The planner
still generates its specified text; arbitrary planner byte preservation is not
established. The bounded pointer repair already uses byte IO; its text subprocess
calls query metadata. public_redaction.py and phase-c-classify.py have direct file
IO contracts, not subprocess-capture defects; their file decoding remains separate
follow-up scope. The dated snapshot repair is excluded from changes.</p>
<p>Sources: <a href="https://docs.python.org/3.12/library/subprocess.html#frequently-used-arguments">Python 3.12 subprocess</a>;
<a href="https://git-scm.com/docs/git-show">git show</a>;
<a href="https://www.gnu.org/software/bash/manual/html_node/Command-Substitution.html">Bash command substitution</a>.
See <a href="../modules/development/byte-preserving-repairs.md">repair conventions</a>
for reviewed boundaries and worked bytes.</p>
<table><thead><tr>{''.join('<th>' + k + '</th>' for k in columns)}</tr></thead>
<tbody>{table}</tbody></table>
<p>Table: capture sites, possible write classification, contract evidence and disposition.</p>
</html>
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    args = parser.parse_args()
    raw = subprocess.run(
        ['git', 'ls-files', '-z', '--cached', '--others', '--exclude-standard', '--', 'scripts'],
        cwd=args.root, capture_output=True, check=True,
        env={k: v for k, v in os.environ.items()
             if k not in ('GIT_DIR', 'GIT_WORK_TREE', 'GIT_COMMON_DIR', 'GIT_INDEX_FILE')},
    ).stdout
    paths = sorted({p.decode('utf-8', errors='surrogateescape') for p in raw.split(b'\0') if p})
    paths = [p for p in paths if script_kind(args.root / p)]
    print(render(inventory(args.root, paths), len(paths)), end='')


if __name__ == '__main__':
    main()

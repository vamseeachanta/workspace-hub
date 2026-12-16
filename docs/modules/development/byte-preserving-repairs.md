# Byte-preserving repairs

Byte-preserving repairs capture bytes. A token-only or name-only repair shall
retain every byte outside its declared replacement spans. The input, expected
output and preserved context shall be compared by bytes and SHA-256 in tests.

## Revision history

| Revision | Date | Change and reason |
|---|---|---|
| Initial | 2026-10-22 | Define binary capture and recovery IO to prevent unrelated newline changes. |

## Repair-tool conventions

Capture subprocess file content without `text`, `universal_newlines`, `encoding`
or `errors`. Python's subprocess text mode translates output line endings to
LF. Explicit `bytes.decode()` does not perform this newline translation.
Decode UTF-8 explicitly with `errors="surrogateescape"` when existing arbitrary
bytes must round trip, retain the BOM, and encode with the same handler. Write
bytes, including recovery backups. Do not use `utf-8-sig`, `errors="replace"`,
`strip()` or `splitlines()` followed by `join()` to reconstruct preserved input.
A metadata-only capture may use text mode with a reviewed reason.

```python
result = subprocess.run(
    ["git", "show", revision_and_path], capture_output=True, check=True,
)
original = result.stdout
text = original.decode("utf-8", errors="surrogateescape")
updated = text.replace("TOKEN", "VALUE")  # Declared replacement span only.
target.write_bytes(updated.encode("utf-8", errors="surrogateescape"))
```

The caller shall validate its revision, target and replacement scope before
writing; this transport example does not establish those authorization checks.
For fewer than three affected utilities, keep the byte capture local rather than
introduce a shared Git wrapper. Only one subprocess repair is changed in this
audit, so the shared-helper slice is omitted.

Shell command substitution deletes trailing newlines; it is unsuitable for
round-tripping file content. Use a direct pipeline or file redirection. Carriage
return handling depends on the invoked program and shall also be tested; Bash's
substitution rule alone does not remove every carriage return.

## Worked three-line example

Independent hand calculation: ASCII `A` is hex `41`, `TOKEN` is
`54 4f 4b 45 4e`, `VALUE` is `56 41 4c 55 45`, and `C` is `43`.
Append CR LF (`0d 0a`) to each line. Replace only the five token bytes.
Text mode instead maps every CR LF to LF (`0a`) before replacement.

| Stage | Byte literal | Hex |
|---|---|---|
| Input | `b"A\r\nTOKEN\r\nC\r\n"` | `410d0a544f4b454e0d0a430d0a` |
| Wrong: text capture then replacement | `b"A\nVALUE\nC\n"` | `410a56414c55450a430a` |
| Right: binary capture then explicit codec | `b"A\r\nVALUE\r\nC\r\n"` | `410d0a56414c55450d0a430d0a` |

Table 1. Hex values are derived directly from the displayed literals and checked
in `tests/quality/test_byte_repair_example.py`.

## Audit boundary and guard

The [current-tree inventory](../../reports/byte-capture-inventory.html) lists
syntactic candidates, including read-only metadata captures. `NOT_EVALUATED`
means that the preservation contract or capture-to-write flow has not been
established. It does not mean the utility preserves bytes. Python aliases are
recognized; dynamic wrappers, scripts without a recognized extension or shebang, and complete shell dataflow
remain outside the automatic scan. The scan never executes the utilities.

`tests/quality/test_byte_preserving_capture_guard.py` checks the explicit utility
set in `scripts/quality/byte_capture_audit.py`. Exceptions in
`config/quality/byte-capture-allowlist.json` pin complete call AST digests and
reasons. Any new text capture or changed exception call requires review. The
pointer helper's existing text captures query metadata; its repair uses byte IO.
The other classified file-only repairs have no subprocess text capture. This
guard does not certify their file decoders or planner behavior.

The cron repair changes subprocess and backup transport only. Its planner may
render managed lines; this change does not promise arbitrary input bytes survive
that rendering. No live crontab is modified by the regression suite. Direct file
IO in the JSON redactor and record classifier needs separate examination; no
private mapping or dated snapshot repair is changed here.

## Sources

- [Python 3.12 subprocess: Frequently Used Arguments](https://docs.python.org/3.12/library/subprocess.html#frequently-used-arguments)
  defines binary defaults and text-mode newline conversion. The invoked test
  environment reports Python 3.11; the same behavior is specified in
  [Python 3.11 subprocess](https://docs.python.org/3.11/library/subprocess.html#frequently-used-arguments).
- [Python 3.12 codecs: Error Handlers](https://docs.python.org/3.12/library/codecs.html#error-handlers)
  specifies the surrogateescape round trip.
- [Git show: Description and Objects](https://git-scm.com/docs/git-show)
  specifies plain file content for blob objects; Git formatting options and
  working-tree conversion are separate from subprocess decoding.
- [Git ls-files: Options](https://git-scm.com/docs/git-ls-files) defines NUL-delimited
  tracked and unignored untracked path discovery used by the inventory.
- [Bash: Command Substitution](https://www.gnu.org/software/bash/manual/html_node/Command-Substitution.html)
  specifies trailing-newline deletion.

The public documentation was retrieved on 2026-10-22; response bodies and HTTP
status records are retained in external scratch, outside the published change.

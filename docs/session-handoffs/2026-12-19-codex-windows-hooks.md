# Codex Windows hook launch repair — #4643

Windows shells pass Bash parameter substitutions in hook command paths literally.
The resulting script-not-found failures occur independently of model access errors.

Added `commandWindows` handlers using PowerShell to resolve WORKSPACE_HUB, the
Git superproject root, or the Git top-level directory. Existing Bash commands,
hook matchers and optional-hook behavior are retained. Required hooks propagate
their script exit codes. Runtime lookup errors fail before script dispatch.

Validation: `uv run --no-project python -m unittest scripts.ai.tests.test_codex_windows_hooks`.
The Windows integration test substitutes harmless scripts for every handler,
checking nested-directory resolution, paths with spaces, stdin, logger arguments,
blocking exit codes, optional error suppression, and an explicit root override.
It does not run the production hook scripts or start background update helpers.

After loading the changes, use `/hooks` to review the changed definitions.
Hook trust is intentionally not rewritten. A session retaining an unavailable
model must choose an account-supported model using `/model`; changing a saved
default alone does not prove that a running session has switched models.

Unrelated pre-existing working-tree changes are outside this repair. The existing
staged portable Unix hook-path repair is retained in the hook configuration.
No sign-in, credential, software installation, or service changes are required.

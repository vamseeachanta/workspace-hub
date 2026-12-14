# Fresh machine setup

This guide covers the bootstrap on Linux, macOS and Windows (Git Bash). See the [acceptance criteria for issue #2751](../plans/2026-05-19-issue-2751-cross-platform-harness-setup.md#acceptance-criteria).

## Prerequisites (you provide)

| Item | Why |
|---|---|
| Working internet connection | OAuth flows + npm/brew/choco package install |
| Git ≥ 2.31 | Step 2 resolves the hook directory with `git rev-parse --path-format=absolute --git-path hooks`. The [Git 2.31 release notes](https://raw.githubusercontent.com/git/git/v2.31.0/Documentation/RelNotes/2.31.0.txt) document the new option. |
| Bash (built into Linux/macOS; `Git Bash` on Windows) | The bootstrap is a bash script |
| Sudo / admin rights | Step 10 (auto-install) needs elevation for system-package installs |
| curl + CA certificates | HTTPS clone and uv installer |
| Node.js ≥ 20 with npm | Global prefix (Step 5), Codex pin (5b) and provider packages (10). The [Gemini CLI installation guide](https://geminicli.com/docs/get-started/installation/) requires Node ≥ 20. |
| uv + Python ≥ 3.10 with PyYAML | The [cron renderer](../../scripts/cron/cron_render.py#L3) declares Python ≥ 3.10. Step 6 runs it with `uv run --no-project python`. That interpreter must import `yaml`. Python also serves the settings merge and setup checks. |
| GNU coreutils (macOS) | Step 13 calls `sha256sum` to generate a filename when the machine has no registered alias. |
| Linux cron + procps | `crontab` reads and installs entries for this host. `pgrep` checks for live daemons before applying them |
| OpenSSH client | `ssh-keygen` generates the key in Step 7 |
| tmux (optional on Linux and macOS) | Step 8b configures tmux when it is on PATH. Otherwise, setup prints installation advice and continues to Step 9. |
| Anthropic, OpenAI, GitHub, Google accounts | Step 11 (auth orchestration) launches their OAuth flows |
| macOS Homebrew or Windows Chocolatey/winget | Use Homebrew on macOS and the Windows installers or package manager on Windows (OpenSSH Client is a Windows optional feature). Preinstall `gh` on macOS because the Bash entry point passes `linux` to Step 10 on Darwin. |

On Ubuntu 24.04, run as root (or prefix each command with `sudo`).

```bash
apt-get -o APT::Update::Error-Mode=any update
apt-get install -y --no-install-recommends bash git ca-certificates curl xz-utils sudo python3 python3-yaml cron procps openssh-client tmux
```

The [Ubuntu 24.04 package record](https://packages.ubuntu.com/noble/nodejs) lists `nodejs` 18.x. As the setup user, download a supported LTS release (22 or later) for the Linux CPU architecture from [Node.js downloads](https://nodejs.org/en/download). Choose the Linux binary archive (`.tar.xz`), which includes npm. On a fresh installation, enter the path to that archive when prompted. The link exposes Node to scheduled commands that use the local bin directory.

```bash
read -r -p 'Node archive path: ' node_archive &&
  mkdir -p "$HOME/.local/node" "$HOME/.local/bin" &&
  tar -xJf "$node_archive" --strip-components=1 -C "$HOME/.local/node" &&
  ln -s "$HOME/.local/node/bin/node" "$HOME/.local/bin/node"
```

Check the interpreter with the scheduled PATH in a shell without startup files. Both the path comparison and version check must succeed.

```bash
env -i HOME="$HOME" PATH="$HOME/.local/bin:$HOME/.npm-global/bin:/usr/bin:/bin" \
  sh -c 'test "$(command -v node)" = "$HOME/.local/bin/node" && node --version'
```

Add this line to the setup user's `~/.bashrc` for interactive use:

```bash
export PATH="$HOME/.local/node/bin:$PATH"
```

Open a new Bash terminal as the setup user. Run `command -v node npm` and confirm both paths are under `$HOME/.local/node/bin`. Run `node --version && npm --version` and confirm Node is version 22 or later and npm prints its version. Continue bootstrap in that terminal. Step 10's Gemini install failure is non-fatal, so continuing setup does not establish that Gemini was installed.

On macOS, install Node (including npm) and the GitHub CLI before bootstrap.

```bash
brew install node gh
```

On Linux and macOS, download the uv installer as the setup user. Read the complete script printed by `cat` in the terminal. The shell records its path for the execution step only if the download and display both succeed.

```bash
unset reviewed_installer
uv_installer=$(mktemp) &&
  curl -fLsS -o "$uv_installer" https://astral.sh/uv/install.sh &&
  cat "$uv_installer" &&
  reviewed_installer=$uv_installer
```

After reviewing the output, run the following separately in the same shell if its commands match the intended installation.

```bash
test -n "${reviewed_installer:-}" &&
  sh "$reviewed_installer" &&
  export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"
```

On macOS, give uv an interpreter with PyYAML by creating and activating a virtual environment in a directory of your choice:

```bash
uv venv --python 3.12 setup-python
source setup-python/bin/activate
uv pip install PyYAML
```

Keep that environment active through bootstrap. On Linux and macOS, verify the interpreter used by Step 6 before continuing:

```bash
uv run --no-project python -c 'import yaml'
```

On macOS, install GNU coreutils and check that the bootstrap shell can find `sha256sum` before continuing.

```bash
brew install coreutils
command -v sha256sum
```

If the check prints no path, add the GNU utilities to the current shell with `export PATH="$(brew --prefix coreutils)/libexec/gnubin:$PATH"` and repeat the check.

On Windows use the [uv Windows installer](https://docs.astral.sh/uv/getting-started/installation/), put uv and npm's global bin on PATH in Git Bash, and run the same Python import check.

## Single-command bootstrap

```bash
git clone https://github.com/vamseeachanta/workspace-hub.git
cd workspace-hub
bash scripts/setup/new-machine-setup.sh
```

On Windows, run the same commands in Git Bash.

## What runs (14 steps)

| # | Step | Interactivity | Notes |
|---|---|---|---|
| 1 | Submodule init | unattended | `git submodule update --init --recursive` |
| 2 | Git hooks | unattended | `install-all-hooks.sh` installs an executable `pre-push` wrapper at Git's effective hook path. If a different `pre-push` hook exists, the installer preserves it and exits 1. Bootstrap stops before Step 3. A maintainer must review how the two hooks will run together before retrying. |
| 3 | Claude statusline | unattended | `claude config set statusBarEnabled true` or JSON fallback |
| 3b | Claude keybindings | unattended | Copies `config/claude/keybindings.json` to `~/.claude/keybindings.json` (Ctrl+Enter = submit) |
| 4 | Shell aliases | unattended | Sources `config/shell/bashrc-snippets.sh` from `~/.bashrc` (`~/.bash_profile` on Windows) |
| 5 | npm PATH | unattended | Runs `npm config set prefix ~/.npm-global` on the non-Windows Bash path. Windows uses the existing npm bin. |
| 5b | Codex CLI pin | unattended | Runs `scripts/install/pin-codex.sh` for version-pinning |
| 6 | Crontab / Task Scheduler | unattended | Reconciles Linux cron for assigned roles/tasks and skips hosts with neither. Configure tasks separately on registered Windows hosts. |
| 7 | SSH key | unattended | Generates `ed25519` key if missing |
| 8 | `.env` template | unattended | Copies `.env.example → .env` |
| 8b | tmux | unattended | With tmux on PATH, symlinks `~/.tmux.conf`, fetches plugins and wires shell auto-attach. Detached autosave needs a working systemd user timer. |
| **9** | **AI-provider harness** | unattended | `scripts/memory/bootstrap-machine.sh` calls `scripts/agents/install-soul-runtime.sh` only if it is executable. Git records the installer as `100644`, so a fresh POSIX checkout skips it. Setup can continue without admitting the Claude loader or creating the Codex and Hermes links. On Windows Git Bash with `noacl`, a shebang file can pass `-x` despite that mode, so the installer runs. Bootstrap has already created the Claude directory; a fresh Windows home without an admitted loader then stops at Step 9. This Windows behavior is inferred from source, not a Windows run. |
| **10** | **Auto-install provider CLIs** | **may sudo** | Channel-branched: `gh` via system pkg; `claude`/`gemini` via npm; `codex` via `pin-codex.sh` |
| **11** | **Auth orchestration** | **browser** | Launches `claude auth login`, `codex auth login`, `gh auth login`, `gemini -p ping` in sequence; Hermes `.env` via `read -s` (values never echoed) |
| **12** | **Hermes config** | unattended | Renders `~/.hermes/config.yaml` from template if absent. Install the Hermes CLI separately (see [provider auth guide](PROVIDER_AUTH_GUIDE.md)). |
| **13** | **Emit machine-status** | unattended | Writes `config/machine-baselines/<token>.{md,yaml}` with 22-dim status |
| 14 | Verify | unattended | Read the PASS/WARN/FAIL summary in `scripts/setup/verify-setup.sh` output. It checks `pre-commit`, `post-merge`, `post-rewrite` and `post-commit`. Bootstrap continues even on verifier failure. |

## UX phases (what to expect interactively)

Per the plan's UX Contract:

- **Phase A — Fully unattended** (Steps 1-9, 12-14): zero user input. A fresh Windows Git Bash home stops at Step 9 when the installer runs and Claude loader admission fails; later steps remain unreached until a reviewed loader migration admits the loader. This is inferred from source, not a Windows run.
- **Phase B — Elevation-required** (Step 10): sudo password prompt on Linux/macOS, UAC on Windows. Install confirmations (`-y`) are auto-supplied; elevation itself is unavoidable on most OSes.
- **Phase C — Browser-blocking** (Step 11): each `<cli> auth login` opens a browser. Complete the OAuth flow, return to terminal. Up to 4 browser flows in sequence (~30 seconds of attention each). Hermes `.env` field prompts use `read -s` so values are never echoed.
- **Phase D — Side-effect emission** (Step 13): writes to `config/machine-baselines/<token>.{md,yaml}`. Re-runs refresh `last_updated`, dimension checks and CLI versions.

Total wall-clock: ~3-8 minutes (mostly Phase B/C user interaction).

## After setup: keep the raw baseline private

Step 13 writes the raw hostname in the YAML `hostname` field and in the Markdown heading, even when the filenames are hashed. Keep both generated files local or store them in an access-controlled private location. Leave them out of public commits and tracker comments.

Ignore the commit and post steps that Step 13 prints.

## Canonical harness-parity coverage table (4 × 22)

This is the **load-bearing table** for understanding what each stage of setup achieves. Each cell shows what state the dimension is in after that stage.

Legend: ✅ = present; ❌ = absent; (•) = machine-local-by-design (never replicates); n/a = not applicable on this OS.

| Dimension | Fresh clone alone | + bootstrap (Step 9) | + auth (Step 11) | + Hermes config (Step 12) |
|---|---|---|---|---|
| **AI-provider harness (13)** | | | | |
| 1. soul_contracts | ✅ (git-tracked) | ✅ | ✅ | ✅ |
| 2. skills (`.claude/skills/`) | ✅ (git-tracked) | ✅ | ✅ | ✅ |
| 3. rules (`.claude/rules/`) | ✅ (git-tracked) | ✅ | ✅ | ✅ |
| 4. bridged_memory (`.claude/memory/`) | ✅ (git-tracked) | ✅ | ✅ | ✅ |
| 5. claude_global_pointer (Claude loader state) | Depends on the existing loader | Step 9 skips admission when the installer is not executable; otherwise rejection stops Step 9. Step 13, if reached, reports FAIL until an admitted loader exists (PASS native, WARN legacy). | Same if reached | Same if reached |
| 6. codex_agents_symlink | ❌ | A skipped install preserves the existing state. After a successful install, `~/.codex/AGENTS.md` links to its runtime. | Same if reached | Same if reached |
| 7. hermes_soul_symlink | ❌ | A skipped install preserves the existing state. After a successful install, `~/.hermes/SOUL.md` links to its runtime. | Same if reached | Same if reached |
| 8. claude_cli_auth (`~/.claude/.credentials.json`) | ❌ | ❌ | ✅ | ✅ |
| 9. codex_cli_auth (`~/.codex/auth.json`) | ❌ | ❌ | ✅ | ✅ |
| 10. gh_cli_auth (`gh auth status`) | ❌ | ❌ | ✅ | ✅ |
| 11. gemini_cli_auth (`~/.gemini/oauth_creds.json`) | ❌ | ❌ | ✅ | ✅ |
| 12. hermes_can_boot (`~/.hermes/config.yaml` present) | ❌ | ❌ | ❌ | ✅ |
| 13. raw_session_state | (•) | (•) | (•) | (•) |
| **Repo + tooling (9 added per r2 C6)** | | | | |
| 14. submodules_initialized | ❌ | ✅ (Step 1) | ✅ | ✅ |
| 15. git_hooks_installed (status checks `pre-commit`) | ❌ | ❌ (Step 2 installs `pre-push`) | ❌ | ❌ |
| 16. shell_profile_wired | Depends on the existing Bash profile | PASS if `.bashrc` contains `bashrc-snippets`. Fresh Git Bash can report WARN because Step 4 writes `.bash_profile` and the check reads only `.bashrc`. | Same | Same |
| 17. npm_global_prefix | PASS if `npm config get prefix` prints a nonempty value, including the npm default. Otherwise WARN. | Same check after Step 5 | Same | Same |
| 18. scheduler_entries (Linux cron) | ❌ | ✅ with assigned entries (Step 6) | same | same |
| 19. ssh_key_present (`~/.ssh/id_*`) | ❌ | ✅ (Step 7) | ✅ | ✅ |
| 20. env_file_present (`.env` from template) | ❌ | ✅ (Step 8) | ✅ | ✅ |
| 21. uv_or_python_available | ✅ (prerequisites) | ✅ | ✅ | ✅ |
| 22. git_bash_available (Windows only; n/a elsewhere) | varies | varies | varies | varies |

### How to read this table

- **"+ bootstrap" covers Steps 1–9.** Reaching Step 10 does not establish loader admission or link installation because Step 9 skips a non-executable installer. If the installer runs and rejects the loader, later stages are unreached. Set `WH_NON_INTERACTIVE=1` to skip Step 11 auth prompts on an unattended run.
- **"+ auth" column = end of Step 11** — what you have after completing the 4 browser OAuth flows.
- **"+ Hermes config" column = end of Step 12** — what you have for end-to-end Hermes runtime parity.
- **Step 13** writes the actual per-machine status snapshot to `config/machine-baselines/<token>.{md,yaml}` so the table above is empirically verifiable per machine.

## What does NOT transfer with the clone (intentional)

By design, the following remain machine-local and are never committed:

- `~/.claude/projects/<dir>/memory/` — Claude Code per-project auto-memory (each machine's session learnings stay local).
- `~/.claude/history.jsonl` — session history.
- `~/.codex/sessions/`, `~/.codex/logs_2.sqlite` — Codex execution logs.
- `~/.hermes/state.db`, `~/.hermes/sessions/` — Hermes runtime state + session checkpoints.
- `~/.gemini/history/` — Gemini query history.
- All auth tokens — `~/.claude/.credentials.json`, `~/.codex/auth.json`, `~/.gemini/oauth_creds.json`, `~/.hermes/.env`, `~/.config/gh/hosts.yml`. These require per-machine re-authentication.

This is the explicit design — institutional knowledge (skills, rules, memory) replicates via git; per-machine learned state stays local.

## Cross-references

- [README.md](README.md) — index
- [EXISTING_MACHINE_AUDIT.md](EXISTING_MACHINE_AUDIT.md) — for in-place machines
- [PROVIDER_AUTH_GUIDE.md](PROVIDER_AUTH_GUIDE.md) — per-provider auth details
- [MACHINE_REGISTRY.md](MACHINE_REGISTRY.md) — control-plane fleet assessment
- [TROUBLESHOOTING.md](TROUBLESHOOTING.md) — known issues
- Plan: [`docs/plans/2026-05-19-issue-2751-cross-platform-harness-setup.md`](../plans/2026-05-19-issue-2751-cross-platform-harness-setup.md)

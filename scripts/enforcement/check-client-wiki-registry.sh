#!/usr/bin/env bash
# Audit the private client-wiki registry without reading raw-source contents.

set -euo pipefail

while IFS='=' read -r name _; do
  [[ "$name" == GIT_* ]] && unset "$name"
done < <(env)
export GIT_CONFIG_NOSYSTEM=1
export GIT_CONFIG_GLOBAL=/dev/null

SELF_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SELF_DIR/../.." && pwd -P)"
REGISTRY="${REGISTRY_PATH:-${WIKI_SIBLING_REGISTRY_PATH:-}}"
REGISTRY_PYTHON="${REGISTRY_PYTHON:-python3}"
READER="${SELF_DIR}/client_wiki_registry_read.py"
UV_BIN="${UV_BIN:-uv}"

if [[ -z "$REGISTRY" ]]; then
  if [[ -f "${REPO_ROOT}/config/.client-wikis.local.yml" ]]; then
    REGISTRY="${REPO_ROOT}/config/.client-wikis.local.yml"
  else
    REGISTRY="${REPO_ROOT}/config/client-wikis.yml"
  fi
fi

if [[ ! -f "$REGISTRY" ]]; then
  echo >&2 "WARN: registry not found at $REGISTRY — skipping (private authority not provisioned)"
  exit 0
fi

REGISTRY_SOURCE="$REGISTRY"
REGISTRY_SNAPSHOT="$(mktemp)"
ENTRIES_FILE="$(mktemp)"
trap 'rm -f "$REGISTRY_SNAPSHOT" "$ENTRIES_FILE"' EXIT
if ! cp -- "$REGISTRY_SOURCE" "$REGISTRY_SNAPSHOT"; then
  echo >&2 "FAIL: registry snapshot could not be created"
  exit 1
fi
chmod 600 "$REGISTRY_SNAPSHOT"
REGISTRY="$REGISTRY_SNAPSHOT"

resolve_tool() {
  local requested="$1" resolved
  if [[ "$requested" == */* ]]; then
    [[ -x "$requested" ]] || return 1
    printf '%s\n' "$requested"
    return 0
  fi
  resolved="$(command -v "$requested" 2>/dev/null || true)"
  [[ -n "$resolved" ]] || return 1
  printf '%s\n' "$resolved"
}

# YAML is read with PyYAML (dev group) rather than a host yq, so the checker
# behaves the same on every host (#4615). REGISTRY_PYTHON names an
# interpreter that has PyYAML; the reader exits 2 when it is missing.
PYTHON_PATH="$(resolve_tool "$REGISTRY_PYTHON" || true)"
if [[ -z "$PYTHON_PATH" ]]; then
  echo >&2 "FAIL: python3 with PyYAML is required to read the registry (set REGISTRY_PYTHON)"
  exit 2
fi

read_registry() {
  "$PYTHON_PATH" -I "$READER" "$1" "$REGISTRY"
}

set +e
CLASS="$(read_registry classify)"
CLASS_RC=$?
set -e
if [[ $CLASS_RC -eq 1 ]]; then
  echo >&2 "FAIL: registry is malformed YAML"
  exit 1
elif [[ $CLASS_RC -ne 0 ]]; then
  echo >&2 "FAIL: registry reader failed (exit $CLASS_RC)"
  exit 2
fi

case "$CLASS" in
  stub)
    echo "INFO: registry at $REGISTRY_SOURCE is the exact relocated public stub — skipping validation."
    exit 0
    ;;
  malformed-stub)
    echo >&2 "FAIL: malformed public stub or empty authoritative registry"
    exit 1
    ;;
  entries) ;;
  *)
    echo >&2 "FAIL: registry reader returned an unknown classification"
    exit 2
    ;;
esac

UV_PATH="$(resolve_tool "$UV_BIN" || true)"
if [[ -z "$UV_PATH" ]]; then
  echo >&2 "FAIL: uv is required for non-empty registry validation"
  exit 2
fi

export PYTHONPATH="${REPO_ROOT}/scripts${PYTHONPATH:+:${PYTHONPATH}}"
if ! "$UV_PATH" run --directory "$REPO_ROOT" --frozen python -c \
  'import client_llm_wiki.bootstrap_contract' >/dev/null 2>&1; then
  echo >&2 "FAIL: locked Python bootstrap contract environment is unavailable"
  exit 2
fi

set +e
VALIDATION_OUTPUT="$($UV_PATH run --directory "$REPO_ROOT" --frozen python -m \
  client_llm_wiki.bootstrap_contract validate-registry --registry "$REGISTRY" 2>&1)"
VALIDATION_RC=$?
set -e
if [[ -n "$VALIDATION_OUTPUT" ]]; then
  printf '%s\n' "$VALIDATION_OUTPUT" >&2
fi
if [[ $VALIDATION_RC -eq 1 ]]; then
  exit 1
elif [[ $VALIDATION_RC -ne 0 ]]; then
  echo >&2 "FAIL: bootstrap contract dependency error (exit $VALIDATION_RC)"
  exit 2
fi

FAILED=0
PUBLIC_WIKI_PATTERN='/llm-wiki(/|$)'

check_live_repo() {
  local short="$1" repo="$2" status="$3" output rc
  if [[ "$status" != "bootstrapped" && "$status" != "live" ]]; then
    return 0
  fi
  set +e
  output="$($UV_PATH run --directory "$REPO_ROOT" --frozen python -m \
    client_llm_wiki.bootstrap_contract verify-private-repo --repo "$repo" 2>&1)"
  rc=$?
  set -e
  [[ -z "$output" ]] || printf '%s\n' "$output" >&2
  if [[ $rc -eq 0 ]]; then return 0; fi
  if [[ $rc -eq 1 ]]; then
    echo >&2 "FAIL: $short repo $repo is not the required private live repository"
    return 1
  fi
  echo >&2 "FAIL: bootstrap contract dependency error (exit $rc)"
  return 2
}

check_clone() {
  local short="$1" repo="$2" clone="$3" parent output rc
  [[ -n "$clone" && "$clone" != "null" ]] || return 0
  parent="$(dirname "$clone")"
  if [[ ! -d "$parent" ]]; then
    echo >&2 "WARN: $short clone parent unavailable on this host — skipping availability"
    return 0
  fi
  if [[ ! -d "$clone/.git" || -L "$clone" || -L "$clone/.git" ]]; then
    echo >&2 "FAIL: $short clone $clone missing or not a real Git working tree"
    return 1
  fi
  set +e
  output="$($UV_PATH run --directory "$REPO_ROOT" --frozen python -c '
from pathlib import Path
import sys
from client_llm_wiki.bootstrap_git import BootstrapGitError, validate_clone_config
from client_llm_wiki.bootstrap_layout import bind_clone
try:
    with bind_clone(Path(sys.argv[1])) as bound:
        validate_clone_config(bound, sys.argv[2])
except (BootstrapGitError, OSError) as exc:
    print(f"FAIL: clone config/origin semantics are invalid: {exc}", file=sys.stderr)
    raise SystemExit(1)
' "$clone" "$repo" 2>&1)"
  rc=$?
  set -e
  [[ -z "$output" ]] || printf '%s\n' "$output" >&2
  if [[ $rc -eq 0 ]]; then
    return 0
  elif [[ $rc -eq 1 ]]; then
    return 1
  fi
  echo >&2 "FAIL: bootstrap contract dependency error (exit $rc)"
  return 2
}

check_raw_root() {
  local short="$1" root="$2" parent
  if [[ "$root" =~ $PUBLIC_WIKI_PATTERN ]]; then
    echo >&2 "FAIL: $short raw_roots overlaps public llm-wiki (firewall violation)"
    return 1
  fi
  parent="$(dirname "$root")"
  if [[ ! -d "$parent" ]]; then
    echo >&2 "WARN: $short raw-root parent unavailable on this host — skipping availability"
    return 0
  fi
  if [[ ! -d "$root" || -L "$root" ]]; then
    echo >&2 "FAIL: $short raw root must be an existing non-symlink directory"
    return 1
  fi
  return 0
}

set +e
read_registry entries > "$ENTRIES_FILE"
ENTRIES_RC=$?
set -e
if [[ $ENTRIES_RC -ne 0 ]]; then
  echo >&2 "FAIL: registry reader failed while reading validated registry entries (exit $ENTRIES_RC)"
  exit 2
fi

next_field() {
  IFS= read -r -d '' "$1" <&3
}

exec 3< "$ENTRIES_FILE"
while next_field index; do
  if ! next_field SHORT || ! next_field REPO || ! next_field POSTURE \
    || ! next_field STATUS || ! next_field CLONE || ! next_field ROOT_COUNT \
    || [[ ! "$ROOT_COUNT" =~ ^[0-9]+$ ]]; then
    echo >&2 "FAIL: registry reader returned a truncated entry record"
    exit 2
  fi
  ROOTS=()
  for ((i = 0; i < ROOT_COUNT; i++)); do
    if ! next_field root; then
      echo >&2 "FAIL: registry reader returned a truncated raw-root list"
      exit 2
    fi
    ROOTS+=("$root")
  done
  if [[ -z "$SHORT" || -z "$REPO" || "$POSTURE" != "client-private" || -z "$STATUS" ]]; then
    echo >&2 "FAIL: entry index=$index missing required identity/posture/status"
    FAILED=1
    continue
  fi
  set +e
  check_live_repo "$SHORT" "$REPO" "$STATUS"
  LIVE_RC=$?
  set -e
  if [[ $LIVE_RC -eq 2 ]]; then
    exit 2
  elif [[ $LIVE_RC -ne 0 ]]; then
    FAILED=1
  fi
  set +e
  check_clone "$SHORT" "$REPO" "$CLONE"
  CLONE_RC=$?
  set -e
  if [[ $CLONE_RC -eq 2 ]]; then
    exit 2
  elif [[ $CLONE_RC -ne 0 ]]; then
    FAILED=1
  fi
  for root in ${ROOTS[@]+"${ROOTS[@]}"}; do
    [[ -n "$root" ]] || continue
    if ! check_raw_root "$SHORT" "$root"; then
      FAILED=1
    fi
  done
done
exec 3<&-

exit "$FAILED"

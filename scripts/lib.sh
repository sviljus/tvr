#!/usr/bin/env bash
# Shared helpers for the test scripts. Source it, do not run it.
#
# Rules this file enforces (see docs/harness/09-testimine.md):
#   - a failing step stops the run with a non-zero exit code
#   - a run in which no step executed is a failure ("0 tests ran")

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

STEPS_RUN=0

# Own compose project name so `make ci` never recreates or removes a developer's dev stack.
export COMPOSE_PROJECT_NAME="${COMPOSE_PROJECT_NAME:-$(basename "$ROOT" | tr '[:upper:]' '[:lower:]')-ci}"
COMPOSE_FILES=(-f docker-compose.yml)
[ -f docker-compose.ci.yml ] && COMPOSE_FILES+=(-f docker-compose.ci.yml)

# in_dir <dir> <command...>: run a command inside a directory (npm --prefix keeps the caller's cwd)
in_dir() {
  local dir="$1"
  shift
  (cd "$dir" && "$@")
}

# ensure_venv: create .venv with a Python >= 3.11 and install the pinned, hash-locked dev tools (requirements-dev.txt).
# Fails closed when no suitable Python exists; recreates a too-old .venv; reinstalls when requirements-dev.txt changed.
python_at_least_311() {
  "$1" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)' >/dev/null 2>&1
}

ensure_venv() {
  local candidate python="" stamp=".venv/.requirements.sha"
  if [ -x .venv/bin/python ] && ! python_at_least_311 .venv/bin/python; then
    echo "--> .venv uses a Python older than 3.11: recreating it" >&2
    rm -rf .venv
  fi
  if [ ! -x .venv/bin/python ]; then
    # HUXLEY_PYTHON (optional) names the interpreter to use first, so CI can test each supported minor version.
    for candidate in ${HUXLEY_PYTHON:-} python3.13 python3.12 python3.11 python3; do
      if command -v "$candidate" >/dev/null 2>&1 && python_at_least_311 "$candidate"; then
        python="$candidate"
        break
      fi
    done
    if [ -z "$python" ]; then
      echo "FAIL: Python 3.11 or newer is required (brew install python@3.12)" >&2
      exit 1
    fi
    "$python" -m venv .venv
  fi
  local wanted
  wanted="$(shasum -a 256 requirements-dev.txt | cut -d' ' -f1)"
  if [ ! -f "$stamp" ] || [ "$(cat "$stamp")" != "$wanted" ]; then
    .venv/bin/python -m pip install --quiet --disable-pip-version-check --require-hashes -r requirements-dev.txt
    echo "$wanted" > "$stamp"
  fi
}

# step <name> <command...>: run one command and count it
step() {
  local name="$1"
  shift
  echo
  echo "==> ${name}"
  "$@"
  STEPS_RUN=$((STEPS_RUN + 1))
}

# skip <name> <reason>: report a suite that does not exist in this project yet
skip() {
  echo
  echo "--> skipped: $1 ($2)"
}

# finish: fail when nothing ran, so an empty setup cannot look green
finish() {
  echo
  if [ "$STEPS_RUN" -eq 0 ]; then
    echo "FAIL: no test step ran. Add the project's test suites to scripts/ (docs/harness/10-testide-kirjutamine.md §6)." >&2
    exit 1
  fi
  echo "OK: ${STEPS_RUN} step(s) passed"
}

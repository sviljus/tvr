#!/usr/bin/env bash
# Run the test(s) related to one change: scripts/test-one.sh <file or directory>
# The runner is chosen by the path. Add a case when you add a kind of test.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/suites.sh"

target="${1:-}"
target="${target#./}"
if [ -z "$target" ]; then
  echo "usage: make test T=<test file or directory>" >&2
  exit 2
fi
if [ ! -e "$target" ]; then
  echo "FAIL: ${target} does not exist" >&2
  exit 1
fi

case "$target" in
  *.http)
    # http-tests must pass TEST_FILES to the runner (docs/harness/10-testide-kirjutamine.md section 7)
    step "HTTP test ${target}" docker compose "${COMPOSE_FILES[@]}" run --rm -e TEST_FILES="$target" http-tests ;;
  # Playwright lives only under these directories; other *.spec.ts files are unit tests (vitest).
  frontend/e2e/*|frontend/tests/e2e/*)
    echo "Playwright test: use 'make pw-watch T=${target}' to watch it; running headless now"
    trap stack_down EXIT
    stack_up
    step "Playwright ${target}" in_dir frontend npx --no-install playwright test "${target#frontend/}" ;;
  frontend/*)
    step "frontend test ${target}" in_dir frontend npx --no-install vitest run "${target#frontend/}" ;;
  tests/sql/*)
    step "SQL test ${target}" python3 "$target" ;;
  DSL-tests/*)
    step "DSL test ${target}" ./scripts/validate-dsl.sh "$target" ;;
  *)
    echo "FAIL: no runner for ${target}. Add a case to scripts/test-one.sh." >&2
    exit 1 ;;
esac

finish

#!/usr/bin/env bash
# Full CI stack: run before pushing a PR. The CI pipeline must call `make ci`,
# so local and CI runs are identical by construction.
# "No step ran" is judged once, for the whole run (not for the nested fast suite).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/suites.sh"

# 1. Fast suite (static checks, unit tests, DSL, SQL regression)
fast_suite

if [ -f docker-compose.yml ]; then
  # On exit: print the last log lines on failure, then tear the stack down (volumes kept;
  # never `down -v` without explicit permission).
  cleanup() {
    local code=$?
    [ "$code" -eq 0 ] || docker compose "${COMPOSE_FILES[@]}" logs --tail=50 >&2 || true
    stack_down
  }
  trap cleanup EXIT

  # 2. Start the CI stack and wait until every service is healthy
  stack_up

  # 2a. The committed OpenAPI spec must equal what Ruuter generates from the DSL now
  if [ -f docs/specs/openapi.json ]; then
    step "OpenAPI spec is current" .venv/bin/python scripts/epr_openapi.py generate --check
  fi

  # 3. Integration and API tests (service contract: docs/harness/10-testide-kirjutamine.md section 7)
  if has_service http-tests; then
    step "HTTP integration tests" docker compose "${COMPOSE_FILES[@]}" run --rm http-tests
  else
    skip "HTTP integration tests" "no http-tests service"
  fi

  # 4. Browser end-to-end tests (headless, as in CI)
  if [ -f frontend/playwright.config.ts ]; then
    step "Playwright browsers" in_dir frontend npx --no-install playwright install --with-deps
    step "Playwright e2e" in_dir frontend npx --no-install playwright test
  else
    skip "Playwright e2e" "no frontend/playwright.config.ts"
  fi
else
  skip "CI stack" "no docker-compose.yml"
fi

# 5. Diff coverage: skips (exit 0) without a coverage report, fails when new code is below 90 percent.
# Not wrapped in step(): a skipped check must not count as a test step.
./scripts/check-diff-coverage.sh

finish

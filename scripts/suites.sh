#!/usr/bin/env bash
# Suite definitions shared by test-fast.sh and test-ci.sh. Source it after lib.sh, do not run it.
# Add a block here when you add a suite; CI calls `make ci`, so nothing else needs to change.

# fast_suite: static checks, unit tests, DSL and SQL regression. No application stack.
# Docker is used only for the DSL tools (they ship in the Ruuter image).
fast_suite() {
  # User guide (mdbook): builds when docs/book.toml exists; a missing mdbook is a failure, not a skip
  if [ -f docs/book.toml ]; then
    if ! command -v mdbook >/dev/null 2>&1; then
      echo "FAIL: docs/book.toml exists but mdbook is not installed (cargo install mdbook --locked, or the pinned release)" >&2
      exit 1
    fi
    step "mdbook build" mdbook build docs
  fi

  # Documentation: relative links resolve, every harness file is linked from AGENTS.md
  if [ -f scripts/check-docs.py ]; then
    step "documentation checks" python3 scripts/check-docs.py
  fi

  # Own CSS budget: must not grow (docs/harness/15-kasutajaliides.md section 6)
  if [ -f scripts/check-css-budget.py ] && [ -d frontend/src ]; then
    step "CSS budget" python3 scripts/check-css-budget.py
  fi

  # Python launcher (uus_projekt): unit tests with coverage >= 90 percent
  if [ -d tests/uus_projekt ]; then
    step "python tests and coverage" ./scripts/run-python-tests.sh
  fi

  # Frontend: types, lint, unit tests
  if [ -f frontend/package.json ]; then
    step "frontend install" in_dir frontend npm ci
    step "frontend types" in_dir frontend npx --no-install tsc --noEmit
    step "frontend lint" in_dir frontend npm run lint
    step "frontend unit tests" in_dir frontend npm test
  else
    skip "frontend" "no frontend/package.json"
  fi

  # Ruuter DSL: lint and in-process tests
  if [ -d DSL/Ruuter ]; then
    step "validate DSL" ./scripts/validate-dsl.sh
  else
    skip "DSL" "no DSL/Ruuter"
  fi

  # EPR mock DSL: declaration, issue reference and a success and a failure response per endpoint (TK 5.1.7);
  # the committed OpenAPI spec must be valid and cover every endpoint (TK 6.1, 8.4)
  if [ -d DSL/epr ]; then
    step "EPR DSL checks" python3 scripts/epr_dsl_check.py DSL
    step "OpenAPI validation" .venv/bin/python scripts/epr_openapi.py validate
  fi

  # SQL: static rules and append-only regression
  if [ -f tests/sql/regression.py ]; then
    step "SQL regression" python3 tests/sql/regression.py
  else
    skip "SQL regression" "no tests/sql/regression.py"
  fi

  # Sidecars: unit tests per sidecar; an unknown type fails instead of passing silently
  local dir
  for dir in sidecars/*/; do
    [ -d "$dir" ] || continue
    if [ -f "${dir}go.mod" ]; then
      step "sidecar ${dir} (go)" go test -C "$dir" ./...
    elif [ -f "${dir}Cargo.toml" ]; then
      step "sidecar ${dir} (rust)" cargo test --manifest-path "${dir}Cargo.toml"
    elif [ -f "${dir}pyproject.toml" ] || [ -f "${dir}requirements.txt" ]; then
      step "sidecar ${dir} (python)" python3 -m pytest "$dir"
    elif [ -f "${dir}gradlew" ]; then
      step "sidecar ${dir} (gradle)" "${dir}gradlew" -p "$dir" test
    elif [ -f "${dir}pom.xml" ]; then
      step "sidecar ${dir} (maven)" mvn -q -f "${dir}pom.xml" test
    else
      echo "FAIL: ${dir} has no known test runner. Add one to scripts/suites.sh." >&2
      exit 1
    fi
  done
}

# stack_up / stack_down: the CI stack (own compose project, volumes are kept)
stack_up() { step "start CI stack" docker compose "${COMPOSE_FILES[@]}" up --build -d --wait; }
stack_down() { docker compose "${COMPOSE_FILES[@]}" down >&2 || true; }

# has_service <name>: true when the service is defined, also when it sits in a compose profile.
# `--profile '*'` is needed: plain `config --services` hides profiled services.
# Capture first, `cmd | grep -q` under pipefail can fail with SIGPIPE.
has_service() {
  local services
  services="$(docker compose "${COMPOSE_FILES[@]}" --profile '*' config --services)"
  grep -qx "$1" <<<"$services"
}

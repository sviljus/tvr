#!/usr/bin/env bash
# Diff coverage: new and changed code must be covered at least 90 percent.
# Needs coverage reports (Cobertura/lcov/jacoco XML) written by the test suites into coverage/*.xml
# and the diff-cover tool (pip install diff-cover).
# Base branch: BASE if set (use the PR's base, e.g. BASE=origin/dev), else the remote's default branch.
# Skips only while there is no measurable code; once frontend/src or sidecars/ exists, a missing report FAILS.
# Rule: docs/harness/09-testimine.md section 2.
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

base="${BASE:-$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null || echo origin/main)}"

reports=(coverage/*.xml)
if [ ! -e "${reports[0]}" ]; then
  if [ -d frontend/src ] || [ -d sidecars ] || [ -d tests/uus_projekt ]; then
    echo "FAIL: measurable code exists but no coverage/*.xml report was written (configure the XML reporter)" >&2
    exit 1
  fi
  skip "diff coverage" "no coverage/*.xml report and no measurable code yet"
  exit 0
fi
diff_cover="diff-cover"
[ -x .venv/bin/diff-cover ] && diff_cover=".venv/bin/diff-cover"
if ! command -v "$diff_cover" >/dev/null 2>&1; then
  echo "FAIL: diff-cover is not installed (requirements-dev.txt, scripts/lib.sh ensure_venv)" >&2
  exit 1
fi
step "diff coverage >= 90 percent (base ${base})" "$diff_cover" "${reports[@]}" --compare-branch="$base" --fail-under=90
finish

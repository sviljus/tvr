#!/usr/bin/env bash
# Run the Python unit tests (tests/uus_projekt, tests/skriptid) with branch coverage; fail below the threshold in
# .coveragerc (90 percent) and write coverage/uus_projekt.xml for the diff-coverage check (scripts/check-diff-coverage.sh).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

ensure_venv
mkdir -p coverage
.venv/bin/python -m coverage erase
.venv/bin/python -m coverage run -m unittest discover -s tests/uus_projekt -p 'test_*.py'
.venv/bin/python -m coverage run --append -m unittest discover -s tests/skriptid -p 'test_*.py'
.venv/bin/python -m coverage report
.venv/bin/python -m coverage xml

#!/usr/bin/env bash
# Fast suite: run before every commit. Seconds, not minutes; no application stack.
# The steps live in suites.sh (shared with test-ci.sh).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/suites.sh"

fast_suite
finish

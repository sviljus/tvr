#!/usr/bin/env bash
# Stop the CI stack started by `make ci` / `make pw-watch`. Volumes are kept (never `down -v` without permission).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/suites.sh"

stack_down

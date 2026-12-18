#!/usr/bin/env bash
# Ruuter DSL checks: dsl-lint --audit (0 warnings) and dsl-test scenarios.
# Usage: scripts/validate-dsl.sh [DSL-tests path]
# Both tools ship in the Ruuter runtime image. The tag is read from docker/ruuter/Dockerfile
# so the image version lives in one place.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

if [ ! -f docker/ruuter/Dockerfile ]; then
  echo "FAIL: docker/ruuter/Dockerfile not found (needed to pick the Ruuter image)" >&2
  exit 1
fi

# Keep the digest: take the whole image reference (tag and @sha256), skip FROM flags and AS aliases.
image="$(awk '$1 == "FROM" { for (i = 2; i <= NF; i++) if ($i ~ /^turnerrainer\/ruuter:/) { print $i; exit } }' docker/ruuter/Dockerfile)"
if [ -z "$image" ]; then
  echo "FAIL: Ruuter image not found in docker/ruuter/Dockerfile" >&2
  exit 1
fi

tests="${1:-DSL-tests}"
run() { docker run --rm -v "$PWD:/workdir" -w /workdir "$image" "$@"; }

run dsl-lint --audit --dsl DSL/Ruuter
run dsl-test --dsl DSL/Ruuter --tests "$tests" --constants constants.ini

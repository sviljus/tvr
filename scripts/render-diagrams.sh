#!/usr/bin/env bash
# Render every Mermaid source docs/diagrams/*.mmd to SVG (Confluence, mdbook) and PNG (Jira).
# Confluence and Jira do not support Mermaid, so they always get these image files (docs/harness/14-dokumentatsioon.md section 11).
# Needs Node and npx; the mermaid-cli version is pinned. Run it and commit the images with the .mmd source in one PR.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

MMDC_VERSION="12.0.0"
shopt -s nullglob
sources=(docs/diagrams/*.mmd)
if [ "${#sources[@]}" -eq 0 ]; then
  echo "--> skipped: no docs/diagrams/*.mmd sources"
  exit 0
fi
if ! command -v npx >/dev/null 2>&1; then
  echo "FAIL: npx not found (install Node)" >&2
  exit 1
fi
for src in "${sources[@]}"; do
  base="${src%.mmd}"
  for ext in svg png; do
    echo "==> ${src} -> ${base}.${ext}"
    npx --yes "@mermaid-js/mermaid-cli@${MMDC_VERSION}" -i "$src" -o "${base}.${ext}" --scale 2
  done
done

#!/usr/bin/env bash
# Run Playwright tests so a human can WATCH them: visible browser, one worker, slow motion.
# Usage: scripts/jooksuta_nahtavalt_ui_testid.sh [playwright test path or grep args...]
#   PW_SLOWMO=800   delay in ms between browser actions (default 800; raise it to slow down more)
#   PW_UI=1         open the Playwright UI mode instead (step through, time travel)
#   PW_DEBUG=1      open the Playwright inspector (pause at every action)
# The stack is started if it is not running and is LEFT RUNNING, so you can rerun quickly.
# Stop it with `make stack-down`.
# playwright.config.ts must read PW_SLOWMO (docs/harness/10-testide-kirjutamine.md section 7).
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"
source "$(dirname "${BASH_SOURCE[0]}")/suites.sh"

if [ ! -f frontend/playwright.config.ts ]; then
  echo "FAIL: no frontend/playwright.config.ts. Create it (docs/harness/10-testide-kirjutamine.md section 7)." >&2
  exit 1
fi

if [ -f docker-compose.yml ]; then
  stack_up
fi

export PW_SLOWMO="${PW_SLOWMO:-800}"
args=(--workers=1 --retries=0 --timeout=120000)
if [ "${PW_UI:-0}" = "1" ]; then
  args+=(--ui)
elif [ "${PW_DEBUG:-0}" = "1" ]; then
  args=(--debug)
else
  args+=(--headed)
fi

echo "Watching: PW_SLOWMO=${PW_SLOWMO} ms, 1 worker, visible browser"
step "Playwright (watch)" in_dir frontend npx --no-install playwright test "${args[@]}" "$@"
finish

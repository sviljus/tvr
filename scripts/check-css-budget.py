#!/usr/bin/env python3
"""CSS budget check (docs/harness/15-kasutajaliides.md section 6).

Counts files, lines and `!important` in frontend/src/**/*.css and fails when any number is above the
baseline in frontend/css-budget.json. A lower number is fine; run with --update to lower the baseline.
Skips (exit 0) when frontend/src does not exist. Stdlib only. Set CSS_BUDGET_ROOT to test elsewhere.
"""
import json
import os
import sys

ROOT = os.environ.get("CSS_BUDGET_ROOT") or os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "frontend", "src")
BASELINE = os.path.join(ROOT, "frontend", "css-budget.json")


def measure():
    files = lines = important = 0
    for base, _dirs, names in os.walk(SRC):
        for name in names:
            if not name.endswith(".css"):
                continue
            files += 1
            with open(os.path.join(base, name), encoding="utf-8") as handle:
                text = handle.read()
            lines += text.count("\n") + (1 if text and not text.endswith("\n") else 0)
            important += text.count("!important")
    return {"files": files, "lines": lines, "important": important}


def main():
    if not os.path.isdir(SRC):
        print("SKIP no frontend/src")
        return 0
    current = measure()
    if "--update" in sys.argv:
        with open(BASELINE, "w", encoding="utf-8") as handle:
            json.dump(current, handle, indent=2)
            handle.write("\n")
        print(f"Baseline written: {current}")
        return 0
    if not os.path.exists(BASELINE):
        print(f"FAIL no baseline {os.path.relpath(BASELINE, ROOT)}; run with --update once", file=sys.stderr)
        return 1
    with open(BASELINE, encoding="utf-8") as handle:
        baseline = json.load(handle)
    failed = False
    for key in ("files", "lines", "important"):
        if current[key] > baseline[key]:
            print(f"FAIL own CSS grew: {key} {current[key]} > baseline {baseline[key]} "
                  "(use TEDI components and tokens, docs/harness/15-kasutajaliides.md)", file=sys.stderr)
            failed = True
    if failed:
        return 1
    print(f"OK own CSS {current} within baseline {baseline}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

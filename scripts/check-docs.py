#!/usr/bin/env python3
"""Documentation checks (docs/harness/14-dokumentatsioon.md section 9).

- every relative Markdown link resolves to an existing file
- every docs/harness/*.md file is linked from AGENTS.md
- diagrams are Mermaid only: fenced blocks in dot, graphviz, plantuml, puml or ditaa are refused
Exit code 1 on any problem. Stdlib only, works the same on Linux and macOS.
"""
import os
import re
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
SKIP_DIRS = {".git", "node_modules", "wip", "book", "dist"}
FORBIDDEN_FENCES = re.compile(r"^```\s*(dot|graphviz|plantuml|puml|ditaa)\b", re.M | re.I)
LINK = re.compile(r"\]\(([^)\s]+?)(?:\s+\"[^\"]*\")?\)")


def markdown_files():
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name.endswith(".md"):
                yield os.path.join(base, name)


def main():
    problems = []
    checked = 0
    for path in markdown_files():
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        for match in FORBIDDEN_FENCES.finditer(text):
            problems.append(f"{os.path.relpath(path, ROOT)}: diagrams must be Mermaid, found {match.group(1)} block")
        # Ignore fenced code blocks: examples may contain link-like text.
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        for target in LINK.findall(text):
            if re.match(r"^[a-z][a-z0-9+.-]*:", target) or target.startswith("#"):
                continue
            file_part = target.split("#", 1)[0]
            if not file_part:
                continue
            checked += 1
            resolved = os.path.normpath(os.path.join(os.path.dirname(path), file_part))
            if not os.path.exists(resolved):
                problems.append(f"{os.path.relpath(path, ROOT)}: broken link {target}")

    agents = os.path.join(ROOT, "AGENTS.md")
    harness = os.path.join(ROOT, "docs", "harness")
    if os.path.exists(agents) and os.path.isdir(harness):
        with open(agents, encoding="utf-8") as handle:
            agents_text = handle.read()
        for name in sorted(os.listdir(harness)):
            if name.endswith(".md") and f"docs/harness/{name}" not in agents_text:
                problems.append(f"AGENTS.md does not link docs/harness/{name}")

    for problem in problems:
        print(f"FAIL {problem}", file=sys.stderr)
    if problems:
        return 1
    print(f"OK {checked} relative link(s) checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())

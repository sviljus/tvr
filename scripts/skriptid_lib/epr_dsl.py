"""Static checks for the EPR mock Ruuter DSL files (docs/harness/18-skriptid.md, megaplan stage 2).

Every file DSL/epr/<METHOD>/<path>.yml must:
  - start with a `declaration:` block that has a `description:` and a `returns:` list (feeds the generated OpenAPI);
  - name an issue (`#123`) in the description, or say `Issue: tehniline` for technical endpoints (TK 5.1.7);
  - return at least one success status (2xx) and one failure status (4xx or 5xx) (TK 5.1.7).
Stdlib only: the DSL subset used here is plain YAML, so regular expressions are enough and CI needs no extra package.
"""
import os
import re
import sys

METHODS = {"GET", "POST", "PUT", "PATCH", "DELETE"}
ISSUE_RE = re.compile(r"#\d+")
TECHNICAL_RE = re.compile(r"Issue:\s*tehniline", re.IGNORECASE)
STATUS_RE = re.compile(r"^\s+status:\s*(\d{3})\s*$", re.MULTILINE)


def declaration_block(text):
    """Return the lines of the top-level `declaration:` block, or None when it is missing."""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if line.rstrip() == "declaration:":
            block = []
            for follower in lines[index + 1:]:
                if follower and not follower[0].isspace() and not follower.startswith("#"):
                    break
                block.append(follower)
            return block
    return None


def check_file(path, text):
    """Return a list of problems for one DSL file."""
    problems = []
    block = declaration_block(text)
    if block is None:
        return [f"{path}: missing `declaration:` block"]
    body = "\n".join(block)
    if not re.search(r"^\s{2}description:", body, re.MULTILINE):
        problems.append(f"{path}: declaration has no `description:`")
    elif not (ISSUE_RE.search(body) or TECHNICAL_RE.search(body)):
        problems.append(f"{path}: description names no issue (#123) and is not `Issue: tehniline`")
    if not re.search(r"^\s{2}returns:", body, re.MULTILINE):
        problems.append(f"{path}: declaration has no `returns:` list")
    statuses = [int(code) for code in STATUS_RE.findall(text)]
    if not any(200 <= code < 300 for code in statuses):
        problems.append(f"{path}: no success (2xx) response")
    if not any(400 <= code < 600 for code in statuses):
        problems.append(f"{path}: no failure (4xx/5xx) response")
    return problems


def endpoints(root):
    """Yield (method, route, file path) for every DSL file under <root>/<project>/<METHOD>/."""
    if not os.path.isdir(root):
        return
    for project in sorted(os.listdir(root)):
        project_dir = os.path.join(root, project)
        if not os.path.isdir(project_dir):
            continue
        for method in sorted(os.listdir(project_dir)):
            method_dir = os.path.join(project_dir, method)
            if method not in METHODS or not os.path.isdir(method_dir):
                continue
            for base, _dirs, names in sorted(os.walk(method_dir)):
                for name in sorted(names):
                    if not name.endswith(".yml") or name == ".guard.yml":
                        continue
                    relative = os.path.relpath(os.path.join(base, name), method_dir)
                    route = "/" + project + "/" + relative[: -len(".yml")].replace(os.sep, "/")
                    yield method.lower(), route, os.path.join(base, name)


def check_tree(root):
    problems = []
    count = 0
    for _method, _route, path in endpoints(root):
        count += 1
        with open(path, encoding="utf-8") as handle:
            problems.extend(check_file(path, handle.read()))
    if count == 0:
        problems.append(f"{root}: no DSL files found")
    return problems


def main(argv):
    root = argv[0] if argv else "DSL"
    problems = check_tree(root)
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if not problems:
        print("OK: DSL files pass the declaration and scenario checks")
    return 1 if problems else 0

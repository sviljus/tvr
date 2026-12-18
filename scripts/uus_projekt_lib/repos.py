"""Clone or initialise the project's repositories.

Repository URLs never carry credentials (config.repo_url_problem), so no secret appears in a command line.
Git runs without hooks and without the ext:: transport, never asks for a password and never inherits GIT_* variables.
"""
import os
import subprocess
from typing import NamedTuple

from . import permissions

CLONE_TIMEOUT = 900
SAFE_CONFIG = ("-c", "core.hooksPath=/dev/null", "-c", "protocol.ext.allow=never")


class Step(NamedTuple):
    kind: str          # init | clone | remote | viga
    path: str          # working tree
    remote: str = ""
    url: str = ""
    note: str = ""


def _last_line(text):
    """The useful part of git's output: the first error lines (ssh:, fatal:, error:), else the last line."""
    lines = [line.strip() for line in (text or "").splitlines() if line.strip()]
    errors = [line for line in lines if line.startswith(("ssh:", "fatal:", "error:"))]
    if errors:
        return " / ".join(errors[:2])[:300]
    return lines[-1][:200] if lines else ""


def run_git(args, cwd=None, timeout=CLONE_TIMEOUT):
    """Run git non-interactively; returns (exit code, last output line). Exit 127 = no git, 124 = timeout."""
    env = permissions.git_env()
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_SSH_COMMAND"] = "ssh -o BatchMode=yes"
    try:
        result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, env=env, timeout=timeout, check=False)
    except FileNotFoundError:
        return 127, "git pole paigaldatud"
    except subprocess.TimeoutExpired:
        return 124, f"ajalõpp ({timeout} s)"
    return result.returncode, _last_line(result.stderr or result.stdout)


def _symlink_in_path(folder, target):
    """True when the target or any directory between the project folder and it is a symlink."""
    current = os.path.abspath(target)
    root = os.path.abspath(folder)
    while True:
        if os.path.islink(current):
            return True
        if current == root or os.path.dirname(current) == current:
            return os.path.islink(root)
        current = os.path.dirname(current)


def _target_state(path):
    if not os.path.lexists(path):
        return "puudub"
    dot_git = os.path.join(path, ".git")
    if os.path.isfile(dot_git) or os.path.isfile(os.path.join(dot_git, "HEAD")):
        return "git"
    if os.path.isdir(path) and not os.listdir(path):
        return "tühi"
    return "muu"


def plan_repos(folder, repos):
    """Steps for the metadata repos: clone the first repo of each sub-folder, add the others as remotes."""
    if not repos:
        return [Step("init", folder, note="repot pole: git init")]
    steps, seen = [], {}
    for repo in repos:
        target = os.path.join(folder, repo["alamkaust"])
        if repo["alamkaust"] not in seen:
            if _symlink_in_path(folder, target):
                seen[repo["alamkaust"]] = "viga"
                steps.append(Step("viga", target, repo["remote"], repo["url"], "sümbolviide teel, ei klooni"))
                continue
            state = _target_state(target)
            seen[repo["alamkaust"]] = state
            if state == "muu":
                seen[repo["alamkaust"]] = "viga"
                steps.append(Step("viga", target, repo["remote"], repo["url"], "kaust on olemas ja pole tühi ega git-repo"))
            elif state == "git":
                steps.append(Step("remote", target, repo["remote"], repo["url"], "olemasolev repo: ainult remote"))
            else:
                steps.append(Step("clone", target, repo["remote"], repo["url"]))
        elif seen[repo["alamkaust"]] != "viga":
            steps.append(Step("remote", target, repo["remote"], repo["url"], "lisa-remote"))
    return steps


def describe(step):
    label = {"init": "git init", "clone": f"klooni {step.url} (remote {step.remote})",
             "remote": f"remote {step.remote} -> {step.url}", "viga": f"ei saa teha: {step.note}"}[step.kind]
    return f"{label}  ->  {step.path}"


def _apply_one(step, runner, extra_config):
    if step.kind == "viga":
        return False, step.note
    if step.kind == "init":
        code, message = runner(["init", "-q", "--", step.path])
        return code == 0, message or "valmis"
    if step.kind == "clone":
        os.makedirs(os.path.dirname(step.path), exist_ok=True)
        code, message = runner([*SAFE_CONFIG, *extra_config, "clone", "-q", "--origin", step.remote, "--", step.url, step.path])
        return code == 0, message or "valmis"
    code, top = runner(["-C", step.path, "rev-parse", "--show-toplevel"])
    if code != 0 or os.path.realpath(top) != os.path.realpath(step.path):
        return False, "kaust pole oma git-repo; remote'i ei lisatud"
    code, current = runner(["-C", step.path, "config", "--get", f"remote.{step.remote}.url"])
    if code == 0:
        return (True, "remote on juba olemas") if current == step.url else (False, f"remote {step.remote} viitab mujale ({current}); ei muudetud")
    code, message = runner(["-C", step.path, "remote", "add", "--", step.remote, step.url])
    return code == 0, message or "lisatud"


def apply_repos(steps, runner=None, extra_config=()):
    """Run the steps in order; a failed step does not stop the others. Returns [(step, ok, message)]."""
    runner = runner or run_git
    results, failed_paths = [], set()
    for step in steps:
        if step.kind == "remote" and step.path in failed_paths:
            ok, message = False, "jäetud: selle kausta kloonimine ebaõnnestus"
        else:
            ok, message = _apply_one(step, runner, extra_config)
        if not ok and step.kind in ("clone", "viga"):
            failed_paths.add(step.path)
        results.append((step, ok, message))
    return results

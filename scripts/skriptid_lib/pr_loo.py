"""Open a pull request after the checks of docs/harness/05-git-commit-pr.md (docs/harness/18-skriptid.md).

Dry run is the default: the script only reports the checks. --execute runs `gh pr create`.
Fail-closed: a protected branch, an unpushed HEAD, a bad title or a body without the
"Testitav kirjeldus" section stops the run. The script never pushes; push is a separate, allowed step.
"""
import argparse
import os
import re
import subprocess
import sys

TITLE_RE = re.compile(r"^(feat|fix|docs|test|refactor|chore|ci|build|perf|style|revert)(\([a-z0-9_-]+\))?!?: \S.*$")
BODY_SECTION_RE = re.compile(r"^## Testitav kirjeldus\s*$", re.MULTILINE)
URL_RE = re.compile(r"https?://\S+/pull/\d+")
REF_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._/-]*")
AI_ATTRIBUTION_RE = re.compile(r"co-authored-by:\s*claude|generated with|noreply@anthropic\.com", re.IGNORECASE)


class PrError(Exception):
    """A check failed; the message is shown to the user."""


def system_runner(cmd):
    """Run a command; return (returncode, stdout, stderr). Tests replace this."""
    done = subprocess.run(cmd, capture_output=True, text=True)
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def build_parser():
    parser = argparse.ArgumentParser(
        prog="pr_loo.py",
        description="Kontrolli haru, pealkiri ja kirjeldus ning ava PR. Vaikimisi kuivjooks; --execute loob PR-i.")
    parser.add_argument("--title", required=True, help="tüüp(skoop): kirjeldus")
    parser.add_argument("--body-file", required=True, help="PR-i kirjelduse fail (peab sisaldama '## Testitav kirjeldus')")
    parser.add_argument("--base", default=os.environ.get("PR_BASE", "main"))
    parser.add_argument("--protected", default=os.environ.get("PR_PROTECTED", "main,dev,master"),
                        help="komadega eraldatud kaitstud harud")
    parser.add_argument("--remote", default=os.environ.get("PR_REMOTE", "origin"))
    parser.add_argument("--execute", action="store_true", help="loo PR (muidu ainult kontroll)")
    return parser


def git(runner, *args):
    code, out, err = runner(["git", *args])
    if code != 0:
        raise PrError(f"git {' '.join(args)} ebaõnnestus: {err or out}")
    return out


def check(args, runner):
    """Run every check; return the current branch. Raises PrError on the first failure."""
    if not TITLE_RE.fullmatch(args.title):
        raise PrError(f"Pealkiri ei ole kujul 'tüüp(skoop): kirjeldus': {args.title!r}")
    for name in (args.base, args.remote):
        if not REF_RE.fullmatch(name) or ".." in name or name.endswith(("/", ".lock", ".")):
            raise PrError("--base ja --remote peavad olema lihtsad haru- või remote'i nimed")
    try:
        with open(args.body_file, encoding="utf-8") as handle:
            body = handle.read()
    except OSError as error:
        raise PrError(f"Ei saa lugeda kirjeldust {args.body_file}: {error.strerror}") from error
    if AI_ATTRIBUTION_RE.search(body) or AI_ATTRIBUTION_RE.search(args.title):
        raise PrError("Pealkiri või kirjeldus sisaldab AI-omistuse rida (17 §2.1); eemalda see")
    if not BODY_SECTION_RE.search(body):
        raise PrError("Kirjeldusel puudub jaotis '## Testitav kirjeldus' (05 §6, 10 §8)")
    code, branch, _ = runner(["git", "symbolic-ref", "--short", "-q", "HEAD"])
    if code != 0 or not branch:
        raise PrError("HEAD on eraldatud (detached); tee feature-haru")
    if branch.startswith("heads/"):
        branch = branch[len("heads/"):]
    protected = {name.strip() for name in args.protected.split(",") if name.strip()}
    if branch in protected or branch == args.base:
        raise PrError(f"Haru {branch!r} on kaitstud; tee feature-haru")
    if git(runner, "status", "--porcelain"):
        raise PrError("Töökaust ei ole puhas: commit'i või eemalda muudatused enne PR-i")
    head = git(runner, "rev-parse", "HEAD")
    code, remote_head, _ = runner(["git", "rev-parse", f"refs/remotes/{args.remote}/{branch}"])
    if code != 0 or remote_head != head:
        raise PrError(f"HEAD ei ole {args.remote}/{branch} peal (kohalik jälgimisviide; tee `git fetch`): push'i feature-haru enne, kui kasutaja on loa andnud")
    return branch


def create(args, runner, out=print):
    branch = check(args, runner)
    out(f"Kontrollid läbitud: haru {branch}, alus {args.base}.")
    if not args.execute:
        out("Kuivjooks: PR-i ei loodud (--execute loob).")
        return 0
    code, stdout, stderr = runner(["gh", "pr", "create", "--base", args.base, "--head", branch,
                                   "--title", args.title, "--body-file", args.body_file])
    if code != 0:
        raise PrError(f"gh pr create ebaõnnestus: {stderr or stdout}")
    match = URL_RE.search(stdout)
    if not match:
        raise PrError(f"gh ei andnud PR-i URL-i: {stdout!r}")
    out(match.group(0))
    out("Järgmine samm: seo PR sessiooniga ja lülita sisse CI-jälgimine (05 §6a).")
    return 0


def main(argv, runner=system_runner, out=print):
    try:
        return create(build_parser().parse_args(argv), runner, out)
    except PrError as error:
        print(f"VIGA: {error}", file=sys.stderr)
        return 1

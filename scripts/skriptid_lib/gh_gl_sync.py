"""Sync one branch from a source remote (GitHub) to a target remote (GitLab) and open a merge request.

Everything project specific is a parameter (flag or SYNC_* environment variable); nothing is hard coded.
Dry run is the default: the script only reports what it would do until --execute is given.
Fail-closed: a diverged target branch, a protected sync branch or a missing glab login stops the run.
The only force push is to the dedicated sync/* branch that exists solely to carry the merge request.
"""
import argparse
import os
import re
import subprocess
import sys

REF_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*$")
MR_URL_RE = re.compile(r"https?://\S+/merge_requests/\d+")
REMOTE_URL_RES = (
    re.compile(r"^(?:ssh://)?[^@/]+@(?P<host>[^:/]+)[:/](?P<path>.+?)(?:\.git)?/?$"),
    re.compile(r"^https?://(?:[^@/]+@)?(?P<host>[^/]+)/(?P<path>.+?)(?:\.git)?/?$"),
)


class SyncError(Exception):
    """A step failed or a safety rule refused it; the message is shown to the user."""


def system_runner(cmd):
    """Run a command; return (returncode, stdout, stderr). Tests replace this."""
    done = subprocess.run(cmd, capture_output=True, text=True)
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def parse_remote_url(url):
    """Return (host, path) from an ssh or https git remote URL."""
    for pattern in REMOTE_URL_RES:
        match = pattern.match(url.strip())
        if match:
            return match.group("host"), match.group("path")
    raise SyncError(f"Ei saa remote'i URL-ist host/tee välja: {url!r}")


def env_default(name, fallback):
    return os.environ.get("SYNC_" + name, fallback)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="gh_gl_sync.py",
        description="Sünkrooni haru allikast (GitHub) sihtmärki (GitLab) ja ava merge request. Vaikimisi kuivjooks.",
    )
    parser.add_argument("--source-remote", default=env_default("SOURCE_REMOTE", "origin"))
    parser.add_argument("--target-remote", default=env_default("TARGET_REMOTE", "gitlab"))
    parser.add_argument("--branch", default=env_default("BRANCH", "dev"), help="haru, mida sünkroonida")
    parser.add_argument("--mr-target", default=env_default("MR_TARGET", "main"), help="MR sihtharu sihtmärgis")
    parser.add_argument("--sync-branch", default=env_default("SYNC_BRANCH", ""), help="vaikimisi sync/<haru>-to-<sihtharu>")
    parser.add_argument("--gitlab-repo", default=env_default("GITLAB_REPO", ""), help="host/grupp/projekt; vaikimisi sihtremote'i URL-ist")
    parser.add_argument("--title", default=env_default("TITLE", ""), help="vaikimisi 'Sync: <haru> -> <sihtharu>'")
    parser.add_argument("--description", default=env_default("DESCRIPTION", ""))
    parser.add_argument("--no-mr", action="store_true", help="ainult haru push, MR-i ei ava")
    parser.add_argument("--execute", action="store_true", help="tee päriselt (vaikimisi kuivjooks)")
    return parser


def validate(args):
    for label, value in (("--branch", args.branch), ("--mr-target", args.mr_target), ("--sync-branch", args.sync_branch)):
        if not REF_RE.match(value) or ".." in value:
            raise SyncError(f"{label}: sobimatu haru nimi {value!r}")
    if args.branch == args.mr_target:
        raise SyncError("--branch ja --mr-target ei tohi olla samad: otse kaitstud harusse ei sünkroonita")
    if not args.sync_branch.startswith("sync/") or args.sync_branch in (args.branch, args.mr_target):
        raise SyncError("--sync-branch peab algama 'sync/' ja erinema kahest muust harust")


def sync(args, runner=system_runner, out=print):
    """Run the sync; return the process exit code."""
    args.sync_branch = args.sync_branch or f"sync/{args.branch}-to-{args.mr_target}"
    args.title = args.title or f"Sync: {args.branch} -> {args.mr_target}"
    args.description = args.description or f"Sync of {args.source_remote}/{args.branch} into {args.target_remote}/{args.mr_target}."
    validate(args)

    def git(*cmd):
        code, stdout, stderr = runner(["git", *cmd])
        if code != 0:
            raise SyncError(f"git {' '.join(cmd)} ebaõnnestus: {stderr[:300]}")
        return stdout

    host_repo = args.gitlab_repo
    if not host_repo:
        host, path = parse_remote_url(git("remote", "get-url", args.target_remote))
        host_repo = f"{host}/{path}"
    host = host_repo.split("/", 1)[0]

    git("fetch", args.source_remote, args.branch)
    git("fetch", args.target_remote, args.branch, args.mr_target)
    source_ref = f"{args.source_remote}/{args.branch}"
    target_ref = f"{args.target_remote}/{args.branch}"

    missing = git("log", f"{target_ref}..{source_ref}", "--oneline")
    if not missing:
        out(f"{target_ref} on juba ajakohane. Midagi teha pole.")
        return 0
    out(f"{target_ref} puuduvad commit'id:\n{missing}")

    code, _, _ = runner(["git", "merge-base", "--is-ancestor", target_ref, source_ref])
    if code != 0:
        raise SyncError(f"{target_ref} on lahkunud ({source_ref}-st): fast-forward pole võimalik. Force-push on keelatud, lahenda käsitsi.")

    if not args.execute:
        out(f"[kuivjooks] push {source_ref} -> {args.target_remote}:{args.branch}; "
            f"haru {args.sync_branch}; MR -> {args.mr_target} ({host_repo}). Käivita --execute.")
        return 0

    git("push", args.target_remote, f"{source_ref}:refs/heads/{args.branch}")
    git("fetch", args.target_remote, args.branch)
    sha = git("rev-parse", target_ref)
    git("push", "--force", args.target_remote, f"{sha}:refs/heads/{args.sync_branch}")
    out(f"Push tehtud: {args.branch} ja {args.sync_branch} ({sha[:9]}).")
    if args.no_mr:
        return 0

    code, _, _ = runner(["glab", "auth", "status", "--hostname", host])
    if code != 0:
        raise SyncError(f"glab pole {host} jaoks sisse logitud. Käivita ise: glab auth login --hostname {host} (tokenit ei küsita vestluses)")
    code, listing, stderr = runner(["glab", "mr", "list", "--repo", host_repo, "--source-branch", args.sync_branch,
                                    "--target-branch", args.mr_target, "--output", "json"])
    if code != 0:
        raise SyncError(f"glab mr list ebaõnnestus: {stderr[:300]}")
    if listing.strip() not in ("", "[]", "null"):
        match = re.search(r'"web_url"\s*:\s*"([^"]+)"', listing)
        out(f"Avatud MR on olemas (uuenes pushiga): {match.group(1) if match else '(URL puudub)'}")
        return 0
    code, created, stderr = runner(["glab", "mr", "create", "--repo", host_repo, "--source-branch", args.sync_branch,
                                    "--target-branch", args.mr_target, "--title", args.title,
                                    "--description", args.description, "--yes"])
    if code != 0:
        raise SyncError(f"glab mr create ebaõnnestus: {stderr[:300]}")
    match = MR_URL_RE.search(created)
    out(f"MR loodud: {match.group(0) if match else created}")
    return 0


def main(argv, runner=system_runner, out=print):
    try:
        return sync(build_parser().parse_args(argv), runner, out)
    except SyncError as error:
        print(f"VIGA: {error}", file=sys.stderr)
        return 1

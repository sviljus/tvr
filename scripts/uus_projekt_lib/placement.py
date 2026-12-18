"""Where the repository lives: host, owner (own account or elsewhere) and repository name.

The user name comes from remembered preferences, then from the user's own `gh` (a read-only `gh api user` call
that returns only the login), and is asked for once and remembered otherwise.
"""
import re
import shutil
import subprocess

from . import config

OWNER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}(/[A-Za-z0-9][A-Za-z0-9._-]{0,99})*$")
SLUG_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]{0,99}$")
GITLAB_HOSTS = ("gitlab.kemitaws.ee", "gitlab.sise.envir.ee", "muu")
HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")
KINDS = {"github": "GitHub (github.com)", "gitlab": "GitLab", "url": "Mujal (sisesta repo URL)", "puudub": "Repot veel pole (lokaalne projekt)"}


def owner_problem(text):
    return None if OWNER_RE.match(text) else "tähed, numbrid, . _ -; grupi alamosad eraldatakse /-ga"


def slug_problem(text):
    stripped = text[:-4] if text.endswith(".git") else text
    return None if SLUG_RE.match(stripped) else "tähed, numbrid, . _ -; ei alga '-'-ga"


def default_lookup(kind):
    """The login of the user's own gh session (read-only, 10 s timeout); None when unavailable."""
    if kind != "github" or not shutil.which("gh"):
        return None
    try:
        result = subprocess.run(["gh", "api", "user", "--jq", ".login"], capture_output=True, text=True, check=False, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    login = result.stdout.strip()
    return login if result.returncode == 0 and OWNER_RE.match(login) else None


def known_username(kind, remembered, lookup):
    saved = remembered.get(f"{kind}_kasutaja")
    if saved and OWNER_RE.match(saved):
        return saved
    found = lookup(kind)
    return found if found and OWNER_RE.match(found) else None


def repo_name_from_url(url):
    """A default repo name that always passes NAME_RE: lower case, letters and digits, single dashes."""
    last = re.split(r"[/:]", url.rstrip("/"))[-1]
    last = last[:-4] if last.endswith(".git") else last
    return re.sub(r"[^a-z0-9]+", "-", last.lower()).strip("-")[:63].strip("-") or "repo"


def guess_remote_type(url):
    lowered = url.lower()
    return "github" if "github" in lowered else "gitlab" if "gitlab" in lowered else "muu"


def repo_entry(url, kind):
    name = repo_name_from_url(url)
    return {"nimi": name, "url": url, "alamkaust": name, "remote": "origin", "tyyp": kind}


def unique(entry, repos):
    """Make a further repo fit next to the others: free remote and name, same sub-folder (one clone, several remotes)."""
    if not repos:
        return entry
    used = {r["remote"] for r in repos}
    remote = entry["remote"]
    if remote in used:
        base = entry["tyyp"] if entry["tyyp"] != "muu" else "sync"
        remote, number = base, 2
        while remote in used:
            remote, number = f"{base}-{number}", number + 1
    names = {r["nimi"] for r in repos}
    nimi = entry["nimi"]
    if nimi in names:
        nimi, number = f"{entry['nimi']}-{remote}"[:63].strip("-"), 2
        while nimi in names:
            nimi, number = f"{entry['nimi']}-{remote}-{number}"[:63].strip("-"), number + 1
    return {**entry, "remote": remote, "nimi": nimi, "alamkaust": repos[0]["alamkaust"]}


def choose_host(term, kind, remembered_host, checked, current=None):
    if kind == "github":
        return "github.com"
    hosts = list(GITLAB_HOSTS)
    known = current or remembered_host
    index = hosts.index(known) if known in hosts else (len(hosts) - 1 if known else 0)
    host = term.choose_one("GitLab host:", hosts, index)
    if host == "muu":
        host = term.ask("GitLab hostinimi", known if known not in hosts else None,
                        checked(lambda t: None if HOST_RE.match(t) and len(t) <= 253 else "sisesta hostinimi, nt gitlab.example.ee"))
    return host


def _ask_one(term, name, remembered, lookup, checked, updates, first):
    """Ask where one repo lives; None means "no repo yet" (only offered for the work repo)."""
    kinds = [k for k in KINDS if first or k != "puudub"]
    prompt = "Milline on töörepo?" if first else "Kuhu veel sünkida?"
    label = term.choose_one(prompt, [KINDS[k] for k in kinds], 0)
    kind = next(key for key in kinds if KINDS[key] == label)
    if kind == "puudub":
        return None
    if kind == "url":
        url = term.ask("Repo URL (https://, ssh:// või git@host:tee)", None, checked(config.repo_url_problem))
        return repo_entry(url, guess_remote_type(url))
    host = choose_host(term, kind, remembered.get("gitlab_host"), checked)
    user = known_username(kind, remembered, lookup) or updates.get(f"{kind}_kasutaja")
    if user is None:
        user = term.ask(f"Sinu kasutajanimi ({host})", None, checked(owner_problem))
        updates[f"{kind}_kasutaja"] = user
    mine = f"Minu kasutaja all ({user})"
    owner = user
    if term.choose_one(f"Kelle all on repo ({host})?", [mine, "Mujal (organisatsioon või teine kasutaja)"], 0) != mine:
        owner = term.ask("Organisatsiooni või kasutaja nimi", remembered.get(f"{kind}_omanik"), checked(owner_problem))
        updates[f"{kind}_omanik"] = owner
    slug = term.ask("Repo nimi", name, checked(slug_problem))
    slug = slug[:-4] if slug.endswith(".git") else slug
    return repo_entry(f"git@{host}:{owner}/{slug}.git", kind)


def ask_repos(term, name, remembered, lookup, checked):
    """Ask for the work repo, then for as many sync targets as the user wants; returns (repos, preference updates)."""
    repos, updates = [], {}
    while True:
        first = not repos
        entry = _ask_one(term, name, remembered, lookup, checked, updates, first)
        if entry is None:
            break
        if any(r["url"] == entry["url"] for r in repos):
            term.say("  See repo on juba lisatud.")
        else:
            repos.append(unique(entry, repos))
            term.say(f"  + {repos[-1]['url']}  (remote {repos[-1]['remote']})")
        prompt = "Kas see on ainus koht, kus repo on?" if len(repos) <= 1 else "Kinnita või lisa veel üks sünkimiskoht"
        choice = term.choose_key(prompt, {"k": "kinnita, rohkem kohti pole", "l": "lisan veel ühe repo, kuhu sünkida"}, "k")
        if choice == "k":
            break
    return repos, updates

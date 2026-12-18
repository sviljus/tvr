"""Access checks and token injection: `uus_projekt.py ligipaas kontrolli|run` (docs/harness/16-uus-projekt.md §8.2).

The token never reaches argv, output, an exception message or a log: it travels from the token file to one
environment variable of one child process, and the child's output is masked before it is shown.
Fail-closed: any project problem (metadata, git, token file permissions) refuses the command.
"""
import argparse
import ipaddress
import os
import re
import socket
import stat
import subprocess
import urllib.error
import urllib.parse
import urllib.request

from . import config, secrets_store
from .check import check_project
from .permissions import SecurityError
from .secret import Saladus, mask

TIMEOUT = 10
NAT64 = ipaddress.ip_network("64:ff9b::/96")
ENDPOINTS = {"github": "/user", "gitlab": "/api/v4/user", "jira": "/rest/api/2/myself", "confluence": "/rest/api/user/current"}
# Environment variables a child process receives per access type; the other types' variables are removed.
ENV_NAMES = {"github": ("GH_TOKEN", "GITHUB_TOKEN"), "gitlab": ("GITLAB_TOKEN",), "jira": ("JIRA_TOKEN",), "confluence": ("CONFLUENCE_TOKEN",)}


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the token to another host: turn it into an HTTP error instead."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def default_opener(request, timeout):
    """No proxy (it would see the token) and no redirects (they would carry it to another host)."""
    return urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect).open(request, timeout=timeout)


def _is_local_host(host):
    """True for localhost and for any address that is not globally routable, in every spelling the resolver accepts."""
    host = host.rstrip(".")
    if host == "localhost" or host.endswith(".localhost"):
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        try:
            address = ipaddress.ip_address(socket.inet_aton(host))  # short and numeric forms: 127.1, 0x7f.1, 2130706433
        except OSError:
            return False
    address = getattr(address, "ipv4_mapped", None) or address
    if address.version == 6 and address in NAT64:
        return True  # 64:ff9b::/96 embeds an IPv4 address, possibly a local one
    return address.is_loopback or not address.is_global


def url_problem(url, allow_local=False):
    """None when the URL may receive a token; otherwise the reason. DNS names are not resolved."""
    parsed = urllib.parse.urlparse(url) if isinstance(url, str) else None
    host = (parsed.hostname or "").lower() if parsed else ""
    if not parsed or not host or parsed.username is not None or parsed.password is not None:
        return "vigane URL"
    local = _is_local_host(host)
    if parsed.scheme == "https":
        return "kohalik host vajab lippu --luba-kohalik" if local and not allow_local else None
    if parsed.scheme == "http" and allow_local and local:
        return None
    return "ainult https:// on lubatud"


def build_request(access, token):
    """The one read request for an access; the token only sits in a header."""
    url = access["url"].rstrip("/") + ENDPOINTS[access["tyyp"]]
    header, value = ("PRIVATE-TOKEN", token.reveal()) if access["tyyp"] == "gitlab" else ("Authorization", f"Bearer {token.reveal()}")
    return urllib.request.Request(url, headers={header: value, "Accept": "application/json", "User-Agent": "uus_projekt"}, method="GET")


def probe(access, token, opener=None, allow_local=False, timeout=TIMEOUT):
    """Send the read request; return (ok, message). The message never contains the token."""
    problem = url_problem(access.get("url"), allow_local)
    if problem:
        return False, problem
    try:
        with (opener or default_opener)(build_request(access, token), timeout) as response:
            status = response.status
    except urllib.error.HTTPError as error:
        status = error.code
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        reason = getattr(error, "reason", error)
        return False, mask(f"ühendus ebaõnnestus ({type(reason).__name__})", [token])
    if 200 <= status < 300:
        return True, f"HTTP {status}"
    if 300 <= status < 400:
        return False, f"ümbersuunamist ei järgita (HTTP {status})"
    if status in (401, 403):
        return False, f"token ei kõlba või õigust pole (HTTP {status})"
    return False, f"HTTP {status}"


def load_access(folder):
    """Return (metadata, errors); errors are project problems that forbid any token use."""
    errors, _ = check_project(folder)
    if errors:
        return None, errors
    return config.load(os.path.join(folder, config.METADATA_FILE)), []


def read_token(access):
    """The token behind an access; raises SecurityError (permissions), KeyError (no such section) or FileNotFoundError."""
    match = config.TOKEN_REF_RE.match(str(access.get(config.TOKEN_REF_KEY, "")))
    if not match:
        raise SecurityError("token_viide puudub või on vigane")
    path = os.path.expanduser(match.group("path"))
    if not os.path.lexists(path):
        raise FileNotFoundError(path)
    entry = secrets_store.load_sections(path).get(match.group("section"))
    if not isinstance(entry, dict) or not isinstance(entry.get("token"), str):
        raise KeyError(match.group("section"))
    return Saladus(entry["token"])


def _token_or_message(access):
    try:
        return read_token(access), None
    except SecurityError as error:
        return None, str(error)
    except (KeyError, FileNotFoundError):
        return None, "tokenit pole (lisa see uue seadistusega: uus_projekt.py)"
    except (OSError, ValueError):
        return None, "tokenifail ei ole loetav"


def check_accesses(data, names, out, opener=None, allow_local=False, timeout=TIMEOUT):
    """One read request per access; returns the exit code (0 when all answered 2xx)."""
    accesses = data.get("ligipaas", {})
    failed = 0
    for name in names:
        access = accesses[name]
        token, message = _token_or_message(access)
        if token is not None:
            ok, message = probe(access, token, opener, allow_local, timeout)
        else:
            ok = False
        out(f"{'OK' if ok else 'VIGA'} {name}: {access.get('url')} ({message})")
        failed += not ok
    return 1 if failed else 0


# Variables that carry other credentials or redirect where a tool sends its token; the child never inherits them.
STRIPPED_RE = re.compile(r"(TOKEN|SECRET|PASSWORD|PASSWD|API_?KEY)|^(GH_HOST|GITLAB_HOST|GIT_ASKPASS|SSH_ASKPASS)$", re.IGNORECASE)


def child_environment(environ, token, access_type):
    """Parent environment without credential-like or host-redirecting variables, plus this access's variables."""
    env = {name: value for name, value in environ.items() if not STRIPPED_RE.search(name)}
    for name in ENV_NAMES[access_type]:
        env[name] = token.reveal()
    return env


def run_with_token(data, name, command, out, environ=None, runner=None):
    """Run command with the access's token in its environment only; show masked output; return its exit code."""
    access = data["ligipaas"][name]
    token, message = _token_or_message(access)
    if token is None:
        out(f"VIGA: {name}: {message}")
        return 1
    env = child_environment(os.environ if environ is None else environ, token, access["tyyp"])
    try:
        done = (runner or subprocess.run)(command, env=env, stdin=subprocess.DEVNULL, capture_output=True, text=True, errors="replace")
    except FileNotFoundError:
        out(f"VIGA: käsku ei leitud: {command[0]}")
        return 127
    except PermissionError:
        out(f"VIGA: käsku ei saa käivitada: {command[0]}")
        return 126
    for stream in (done.stdout, done.stderr):
        if stream:
            out(mask(stream.rstrip("\n"), [token]))
    return done.returncode if done.returncode >= 0 else 128 - done.returncode


def _metadata_candidate_problem(path):
    """None when `path` is not a metadata candidate at all (absent or a folder such as the token store);
    "" when it is a safe file owned by this user; otherwise why a found file is refused."""
    try:
        info = os.lstat(path)
    except OSError:
        return None
    if stat.S_ISDIR(info.st_mode):
        return None
    if not stat.S_ISREG(info.st_mode):
        return "see ei ole tavaline fail (symlink ei kõlba)"
    if info.st_uid != os.getuid():
        return "selle omanik on teine kasutaja"
    if info.st_mode & 0o022:
        return "see on rühmale või kõigile kirjutatav"
    return ""


def find_project_folder(start):
    """The nearest folder at or above `start` that holds a safe metadata file; `start` itself when none does.

    Fail-closed: a found file that is not a plain file of this user (or is writable by others) stops the search
    with ValueError, because another user could plant it in a shared parent folder to redirect a token.
    """
    current = os.path.abspath(start)
    while True:
        path = os.path.join(current, config.METADATA_FILE)
        problem = _metadata_candidate_problem(path)
        if problem == "":
            return current
        if problem:
            raise ValueError(f"leitud {path}, aga {problem}; kasuta --kaust")
        parent = os.path.dirname(current)
        if parent == current:
            return os.path.abspath(start)
        current = parent


def _parser():
    parser = argparse.ArgumentParser(prog="uus_projekt.py ligipaas", description="Ligipääsude kontroll ja tokeni süstimine käsule.")
    sub = parser.add_subparsers(dest="action", required=True)
    check = sub.add_parser("kontrolli", help="üks lugemispäring iga ligipääsu kohta")
    check.add_argument("nimi", nargs="?", help="ainult see ligipääs")
    run = sub.add_parser("run", help="käivita käsk, mille keskkonnas on tokeni muutuja: ligipaas run NIMI -- KÄSK ...")
    run.add_argument("nimi", help="ligipääsu nimi")
    for each in (check, run):
        each.add_argument("--kaust", metavar="KAUST", default=None, help="projekti kaust (vaikimisi lähim ülemine kaust, kus on .minu_teadmised)")
    check.add_argument("--luba-kohalik", action="store_true", help="luba kohalik või privaatvõrgu host (ja http loopback'il)")
    return parser


def main(argv, out=print, cwd=None, environ=None, opener=None, runner=None):
    """Entry point for `uus_projekt.py ligipaas ...`; argv excludes the word `ligipaas`."""
    head, command = (argv[:argv.index("--")], argv[argv.index("--") + 1:]) if "--" in argv else (list(argv), [])
    args = _parser().parse_args(head)
    if args.action == "run" and not command:
        out("VIGA: käsk puudub; kasuta: ligipaas run NIMI -- KÄSK ...")
        return 2
    if args.action == "kontrolli" and command:
        out("VIGA: kontrolli ei võta käsku")
        return 2
    try:
        folder = os.path.abspath(args.kaust) if args.kaust else find_project_folder(cwd or os.getcwd())
    except ValueError as error:
        out(f"VIGA: {error}")
        return 1
    try:
        data, errors = load_access(folder)
    except (OSError, ValueError) as error:
        out(f"VIGA: projekti metaandmeid või tokenifaili ei saa lugeda ({type(error).__name__})")
        return 1
    if errors:
        for error in errors:
            out(f"VIGA: {error}")
        return 1
    accesses = data.get("ligipaas", {})
    if args.nimi and args.nimi not in accesses:
        out(f"VIGA: ligipääsu {args.nimi!r} pole; olemas: {', '.join(accesses) or '(puuduvad)'}")
        return 1
    if args.action == "run":
        return run_with_token(data, args.nimi, command, out, environ, runner)
    names = [args.nimi] if args.nimi else list(accesses)
    if not names:
        out("Ligipääse pole seadistatud.")
        return 0
    return check_accesses(data, names, out, opener, args.luba_kohalik)

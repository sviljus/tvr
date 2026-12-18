"""Project metadata file `.minu_teadmised` (TOML): reading, writing and validation.

The file holds metadata only (url, type, how to use an access). It must never hold a secret:
tokens live in the secrets store (secrets_store.py) and are referenced by `token_viide`.

Naming rule: access names (the keys under [ligipaas]) are scanned like every other key, so a name that looks
like a secret ("api-key", "jira-auth") is refused; use plain names such as "github" or "jira".
"""
import os
import re
import tomllib
from pathlib import PurePosixPath
from urllib.parse import urlparse

METADATA_FILE = ".minu_teadmised"
ACCESS_TYPES = ("github", "gitlab", "confluence", "jira")
REMOTE_TYPES = ("github", "gitlab", "muu")

NAME_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,62}$")
KEY_RE = re.compile(r"^[A-Za-z0-9_-]+$")
REMOTE_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9_-]{0,62}$")
SUBPATH_PART_RE = re.compile(r"^[A-Za-z0-9_][A-Za-z0-9._-]*$")
SECRET_KEY_RE = re.compile(
    r"(token|parool|password|passwd|secret|salas|api.?key|credential|auth|bearer|private.?key|(^|[_-])pat$|(^|[_-])key$)",
    re.IGNORECASE,
)
TOKEN_REF_RE = re.compile(r"^fail:(?P<path>[^#\s]+)#(?P<section>[A-Za-z0-9_-]+)$")
SCP_URL_RE = re.compile(r"^[A-Za-z0-9._-]+@[A-Za-z0-9.-]+:[A-Za-z0-9._~/][^\s]*$")
TOKEN_REF_KEY = "token_viide"
ROOT_KEYS = {"projekt", "repo", "ligipaas"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# Well-known token shapes: a value that looks like one is refused wherever it appears (defense in depth).
TOKEN_VALUE_RE = re.compile(
    r"(?<![A-Za-z0-9])((ghp_|gho_|ghu_|ghs_|ghr_|github_pat_|glpat-|ATATT|xox[abpr]-)[A-Za-z0-9_\-]{8,}|AKIA[0-9A-Z]{16})"
)

# Only these keys are allowed in each table; an unknown key is an error (it could hold a secret).
ALLOWED_KEYS = {
    "projekt": {"nimi", "kaust", "loodud"},
    "repo": {"nimi", "url", "alamkaust", "remote", "tyyp"},
    "ligipaas": {"tyyp", "url", "kasutus", TOKEN_REF_KEY},
}


def load(path):
    """Read and parse a metadata file; raises ValueError with a safe message on bad TOML."""
    try:
        with open(path, "rb") as handle:
            return tomllib.load(handle)
    except tomllib.TOMLDecodeError as error:
        raise ValueError(f"Vigane TOML failis {path}: {error}") from None


def _scan_secret_keys(value, where, errors):
    """A key or value that looks like a secret anywhere in the metadata is an error (fail-closed)."""
    if isinstance(value, str):
        if TOKEN_VALUE_RE.search(value):
            errors.append(f"{where}: väärtus näeb välja nagu token (tokenid kuuluvad tokenifaili)")
    elif isinstance(value, dict):
        for key, inner in value.items():
            if key != TOKEN_REF_KEY and SECRET_KEY_RE.search(key):
                errors.append(f"{where}.{key}: saladuse moodi võti ei kuulu metaandmetesse (kasuta token_viide)")
            _scan_secret_keys(inner, f"{where}.{key}", errors)
    elif isinstance(value, list):
        for index, inner in enumerate(value):
            _scan_secret_keys(inner, f"{where}[{index}]", errors)


def is_safe_subpath(path_text):
    """Relative path whose parts start with a letter, digit or underscore (no '-', '.', '..', '.git', control chars)."""
    if not isinstance(path_text, str) or not path_text or path_text.startswith("/"):
        return False
    parts = PurePosixPath(path_text).parts
    return bool(parts) and all(SUBPATH_PART_RE.match(part) and part != ".git" for part in parts)


def _has_control_chars(text):
    return any(ord(char) < 0x20 or ord(char) == 0x7F for char in text)


def _has_bad_chars(text):
    return any(char.isspace() or ord(char) < 0x20 or ord(char) == 0x7F for char in text)


def repo_url_problem(url):
    """None when the URL is an https or ssh Git URL without credentials; otherwise a short reason."""
    if not isinstance(url, str) or not url:
        return "puudub või pole tekst"
    if url.startswith("-") or _has_bad_chars(url):
        return "algab '-' või sisaldab tühikut/juhtmärki"
    if SCP_URL_RE.match(url):
        user, host = url.split(":", 1)[0].split("@", 1)
        return None if not (user.startswith("-") or host.startswith("-")) else "host või kasutaja ei tohi alata '-'"
    parsed = urlparse(url)
    if parsed.scheme not in ("https", "ssh") or not parsed.hostname:
        return "lubatud ainult https://, ssh:// ja user@host:tee"
    if parsed.hostname.startswith("-") or (parsed.username or "").startswith("-"):
        return "host või kasutaja ei tohi alata '-'"
    if parsed.scheme == "https" and (parsed.username or parsed.password):
        return "https URL ei tohi sisaldada kasutajat ega parooli"
    if parsed.password:
        return "ssh URL ei tohi sisaldada parooli"
    return None


def access_url_problem(url):
    """None when the URL is plain https with a host and no credentials; otherwise a short reason."""
    parsed = urlparse(url) if isinstance(url, str) and url and not _has_bad_chars(url) else None
    if not parsed or parsed.scheme != "https" or not parsed.hostname:
        return "peab olema https:// URL hostiga"
    if parsed.username or parsed.password:
        return "URL ei tohi sisaldada kasutajat ega parooli"
    if parsed.hostname.startswith("-"):
        return "host ei tohi alata '-'"
    return None


def _check_unknown_keys(table, allowed, where, errors):
    for key in table:
        if key not in allowed:
            errors.append(f"{where}.{key}: tundmatu võti")


def _is_inside(path, root):
    """True when path is root or below it, comparing real paths and case-insensitively (APFS, symlinks)."""
    resolved = os.path.realpath(path).casefold()
    base = os.path.realpath(root).casefold()
    return resolved == base or resolved.startswith(base.rstrip(os.sep) + os.sep)


def _token_ref_problem(ref, project_name, folder):
    """The token file must sit at <abs or ~>/.minu_teadmised/<project>/tokenid and outside the project folder."""
    match = TOKEN_REF_RE.match(ref) if isinstance(ref, str) else None
    if not match:
        return "vorm 'fail:<tee>#<sektsioon>'"
    raw = match.group("path")
    if not (raw.startswith("/") or raw.startswith("~/")) or ".." in PurePosixPath(raw).parts:
        return "tee peab olema absoluutne või ~/ ja ilma '..'"
    parts = PurePosixPath(raw).parts
    if len(parts) < 3 or parts[-3:] != (METADATA_FILE, project_name, "tokenid"):
        return f"tee peab lõppema '{METADATA_FILE}/{project_name}/tokenid'"
    if isinstance(folder, str) and folder.startswith("/"):
        if _is_inside(os.path.expanduser(raw), folder):
            return "tokenifail ei tohi asuda projekti kaustas"
    return None


def secret_findings(data, where="metaandmed"):
    """Errors for any secret-like key or token-shaped value anywhere in data (used for metadata and preferences)."""
    errors = []
    _scan_secret_keys(data, where, errors)
    return errors


def _validate_project(project, errors):
    if not isinstance(project, dict):
        errors.append("projekt: puudub või pole tabel")
        return
    _check_unknown_keys(project, ALLOWED_KEYS["projekt"], "projekt", errors)
    name = project.get("nimi")
    if not isinstance(name, str) or not NAME_RE.match(name):
        errors.append("projekt.nimi: väiketähed, numbrid ja sidekriips, algab täht või number, kuni 63 märki")
    folder = project.get("kaust")
    if not isinstance(folder, str) or not folder.startswith("/") or _has_control_chars(folder):
        errors.append("projekt.kaust: peab olema absoluutne tee ilma juhtmärkideta")
    created = project.get("loodud")
    if created is not None and (not isinstance(created, str) or not DATE_RE.match(created)):
        errors.append("projekt.loodud: vorm YYYY-MM-DD")


def _validate_repos(repos, errors):
    if repos is None:
        return
    if not isinstance(repos, list):
        errors.append("repo: peab olema tabelite loend")
        return
    seen = set()
    for index, repo in enumerate(repos):
        where = f"repo[{index}]"
        if isinstance(repo, dict):
            pair = (repo.get("alamkaust"), repo.get("remote"))
            if all(isinstance(part, str) for part in pair):
                if pair in seen:
                    errors.append(f"{where}: sama alamkaust ja remote on juba kasutusel")
                seen.add(pair)
        if not isinstance(repo, dict):
            errors.append(f"{where}: pole tabel")
            continue
        _check_unknown_keys(repo, ALLOWED_KEYS["repo"], where, errors)
        for key in ("nimi", "url", "alamkaust", "remote"):
            if not isinstance(repo.get(key), str) or not repo.get(key):
                errors.append(f"{where}.{key}: puudub või pole tekst")
        if isinstance(repo.get("alamkaust"), str) and not is_safe_subpath(repo["alamkaust"]):
            errors.append(f"{where}.alamkaust: suhteline tee, osad algavad tähe, numbri või _-ga (ei '-', '.', '..', '.git')")
        if isinstance(repo.get("remote"), str) and not REMOTE_RE.match(repo["remote"]):
            errors.append(f"{where}.remote: tähed, numbrid, _ ja -, ei alga '-'-ga")
        if repo.get("tyyp", "muu") not in REMOTE_TYPES:
            errors.append(f"{where}.tyyp: lubatud {', '.join(REMOTE_TYPES)}")
        if isinstance(repo.get("url"), str):
            problem = repo_url_problem(repo["url"])
            if problem:
                errors.append(f"{where}.url: {problem}")


def _validate_accesses(accesses, project, errors):
    if accesses is None:
        return
    if not isinstance(accesses, dict):
        errors.append("ligipaas: peab olema tabelite tabel")
        return
    project_name = project.get("nimi") if isinstance(project, dict) else None
    folder = project.get("kaust") if isinstance(project, dict) else None
    for name, access in accesses.items():
        where = f"ligipaas.{name}"
        if not KEY_RE.match(name):
            errors.append(f"{where}: vigane nimi")
        if not isinstance(access, dict):
            errors.append(f"{where}: pole tabel")
            continue
        _check_unknown_keys(access, ALLOWED_KEYS["ligipaas"], where, errors)
        if access.get("tyyp") not in ACCESS_TYPES:
            errors.append(f"{where}.tyyp: lubatud {', '.join(ACCESS_TYPES)}")
        problem = access_url_problem(access.get("url"))
        if problem:
            errors.append(f"{where}.url: {problem}")
        if not isinstance(access.get("kasutus"), str) or not access.get("kasutus"):
            errors.append(f"{where}.kasutus: puudub (agent loeb siit, kuidas ligi pääseda)")
        problem = _token_ref_problem(access.get(TOKEN_REF_KEY), project_name, folder)
        if problem:
            errors.append(f"{where}.{TOKEN_REF_KEY}: {problem}")


def validate(data):
    """Return a list of human-readable errors; an empty list means the metadata is valid."""
    errors = []
    if not isinstance(data, dict):
        return ["metaandmed: juur peab olema tabel"]
    _check_unknown_keys(data, ROOT_KEYS, "metaandmed", errors)
    _scan_secret_keys(data, "metaandmed", errors)
    _validate_project(data.get("projekt"), errors)
    _validate_repos(data.get("repo"), errors)
    _validate_accesses(data.get("ligipaas"), data.get("projekt"), errors)
    return errors


def _quote_key(key):
    return key if KEY_RE.match(key) else _quote_string(key)


def _quote_string(text):
    out = ['"']
    for char in text:
        if char == "\\":
            out.append("\\\\")
        elif char == '"':
            out.append('\\"')
        elif char == "\n":
            out.append("\\n")
        elif char == "\t":
            out.append("\\t")
        elif char == "\r":
            out.append("\\r")
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append(f"\\u{ord(char):04x}")
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def _value(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        return _quote_string(value)
    if isinstance(value, list) and all(isinstance(item, str) for item in value):
        return "[" + ", ".join(_quote_string(item) for item in value) + "]"
    raise TypeError(f"Toetamatu väärtuse tüüp: {type(value).__name__}")


def _emit_table(prefix, table, lines, array=False):
    scalars = {k: v for k, v in table.items() if not isinstance(v, dict) and not _is_table_list(v)}
    tables = {k: v for k, v in table.items() if isinstance(v, dict)}
    table_lists = {k: v for k, v in table.items() if _is_table_list(v)}
    header = ".".join(_quote_key(part) for part in prefix)
    if prefix and (array or scalars or not (tables or table_lists)):
        lines.append(f"[[{header}]]" if array else f"[{header}]")
    for key, value in scalars.items():
        lines.append(f"{_quote_key(key)} = {_value(value)}")
    if scalars or prefix:
        lines.append("")
    for key, inner in tables.items():
        _emit_table(prefix + [key], inner, lines)
    for key, items in table_lists.items():
        for item in items:
            _emit_table(prefix + [key], item, lines, array=True)


def _is_table_list(value):
    return isinstance(value, list) and bool(value) and all(isinstance(item, dict) for item in value)


def dumps(data):
    """Serialise the metadata schema to TOML text (round-trips through tomllib)."""
    lines = []
    _emit_table([], data, lines)
    text = "\n".join(lines).strip("\n")
    return text + "\n"

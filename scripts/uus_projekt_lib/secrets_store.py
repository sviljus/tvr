"""Token store: ~/.minu_teadmised/<project>/tokenid (directory 0700, file 0600, TOML).

The store is the only place that holds token values. Metadata refers to it with
`token_viide = "fail:<path>#<section>"`.
"""
import os
import tomllib

from . import config, permissions
from .secret import Saladus

TOKEN_FILE = "tokenid"


def default_base():
    return os.path.join(os.path.expanduser("~"), config.METADATA_FILE)


def token_path(base, project):
    if not config.NAME_RE.match(project):
        raise ValueError("Vigane projekti nimi")
    return os.path.join(base, project, TOKEN_FILE)


def load_sections(path):
    """Parse a token file after checking base directory, project directory and the opened file itself."""
    project_dir = os.path.dirname(path)
    permissions.check_dir(os.path.dirname(project_dir))
    permissions.check_dir(project_dir)
    text = permissions.read_private_text(path)
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError:
        raise permissions.SecurityError("Tokenifail pole kehtiv TOML") from None


def preflight(base, project):
    """Check, before anything is written, that saving a token will not hit a loose or foreign store."""
    path = token_path(base, project)
    for directory in (base, os.path.dirname(path)):
        if os.path.lexists(directory):
            permissions.check_dir(directory)
    if os.path.lexists(path):
        load_sections(path)


def save_token(base, project, section, token):
    """Store a token under [section]; keeps other sections; returns the file path."""
    if not config.KEY_RE.match(section):
        raise ValueError("Vigane sektsiooni nimi")
    secret = token if isinstance(token, Saladus) else Saladus(token)
    path = token_path(base, project)
    permissions.make_private_dir(base)
    permissions.make_private_dir(os.path.dirname(path))
    sections = {}
    if os.path.lexists(path):
        sections = load_sections(path)
    sections[section] = {"token": secret.reveal()}
    permissions.write_private_file(path, config.dumps(sections))
    return path


def load_token(base, project, section):
    """Return the token as Saladus; refuses on loose permissions, symlinks or a missing section."""
    sections = load_sections(token_path(base, project))
    entry = sections.get(section)
    if not isinstance(entry, dict) or not isinstance(entry.get("token"), str):
        raise KeyError(f"Tokenit sektsioonis {section} pole")
    return Saladus(entry["token"])

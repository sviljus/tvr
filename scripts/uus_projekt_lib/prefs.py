"""User preferences (~/.uus_projekt.toml): remembered URLs and the last projects folder. No secrets."""
import os
import tomllib

from . import config, permissions

PREFS_FILE = ".uus_projekt.toml"
SECTION = "eelistused"
URL_KEYS = ("confluence_url", "jira_url")
TEXT_KEYS = ("gitlab_host", "projektide_kaust", "github_kasutaja", "gitlab_kasutaja", "github_omanik", "gitlab_omanik")


def default_path():
    return os.path.join(os.path.expanduser("~"), PREFS_FILE)


def load(path):
    """Return (preferences, warnings). Bad or unsafe content is ignored with a warning, never trusted."""
    if not os.path.lexists(path):
        return {}, []
    try:
        with open(path, "rb") as handle:
            raw = tomllib.load(handle).get(SECTION, {})
    except (tomllib.TOMLDecodeError, OSError):
        return {}, [f"Eelistuste fail on vigane ja jäetakse kasutamata: {path}"]
    if not isinstance(raw, dict):
        return {}, [f"Eelistuste fail on vigane ja jäetakse kasutamata: {path}"]
    prefs, warnings = {}, []
    for key in URL_KEYS:
        value = raw.get(key)
        if value is None:
            continue
        if config.access_url_problem(value):
            warnings.append(f"Eelistus {key} jäetakse kasutamata (vigane URL)")
        else:
            prefs[key] = value
    for key in TEXT_KEYS:
        value = raw.get(key)
        if isinstance(value, str) and value and not config.SECRET_KEY_RE.search(key):
            prefs[key] = value
    return prefs, warnings


def save(path, prefs):
    """Write only the known keys (private file); a URL with credentials or a token-shaped value is refused."""
    clean = {}
    for key in URL_KEYS:
        if prefs.get(key):
            if config.access_url_problem(prefs[key]):
                raise ValueError(f"Eelistus {key}: vigane URL")
            clean[key] = prefs[key]
    for key in TEXT_KEYS:
        if prefs.get(key):
            clean[key] = prefs[key]
    if config.secret_findings({SECTION: clean}, "eelistused"):
        raise ValueError("Eelistustes on saladuse moodi väärtus")
    if os.path.lexists(path) and os.path.islink(path):
        raise permissions.SecurityError(f"Sümbolviide pole lubatud: {path}")
    permissions.write_private_file(path, config.dumps({SECTION: clean}))

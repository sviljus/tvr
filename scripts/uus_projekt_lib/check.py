"""Project folder checks (metadata, git, token file); never prints or returns a token value."""
import os

from . import config, harness, permissions, secrets_store


def _harness_warnings(folder, repos):
    """Warn when the working tree exists but lacks the harness entry point or the managed access block."""
    first = repos[0] if isinstance(repos, list) and repos and isinstance(repos[0], dict) else {}
    alamkaust = first.get("alamkaust")
    tree = os.path.join(folder, alamkaust) if isinstance(alamkaust, str) and config.is_safe_subpath(alamkaust) else folder
    if not os.path.isdir(tree):
        return []
    path = os.path.join(tree, "AGENTS.md")
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
    except FileNotFoundError:
        return [f"{tree}: AGENTS.md puudub (kopeeri harness: uus_projekt.py --vaikimisi --nimi NIMI --kaust KAUST --harness)"]
    except (OSError, UnicodeDecodeError):
        return [f"{path}: ei saa lugeda"]
    if harness.BEGIN not in text:
        return [f"{path}: Huxley ligipääsude plokk puudub (käivita --harness)"]
    return []


def check_project(folder):
    """Return (errors, warnings) for a project folder; never prints or returns a token value."""
    errors, warnings = [], []
    metadata = os.path.join(folder, config.METADATA_FILE)
    if not os.path.isfile(metadata):
        return [f"Puudub {metadata}"], warnings
    try:
        data = config.load(metadata)
    except ValueError as error:
        return [str(error)], warnings
    except OSError as error:
        return [f"Ei saa lugeda {metadata}: {error.strerror or type(error).__name__}"], warnings
    errors.extend(config.validate(data))

    try:
        state = permissions.git_repo_state(folder)
        if state == "repo":
            if permissions.is_tracked(folder, config.METADATA_FILE):
                errors.append(f"{config.METADATA_FILE} on git-is jälgitav: eemalda (git rm --cached)")
            if not permissions.is_ignored(folder, config.METADATA_FILE):
                errors.append(f"{config.METADATA_FILE} ei ole .gitignore'is")
        else:
            warnings.append("Kaust pole git-repo: .gitignore kontroll jäi vahele")
    except permissions.SecurityError as error:
        errors.append(str(error))

    warnings.extend(_harness_warnings(folder, data.get("repo")))

    accesses = data.get("ligipaas")
    for name, access in (accesses.items() if isinstance(accesses, dict) else []):
        if not isinstance(access, dict):
            continue
        match = config.TOKEN_REF_RE.match(str(access.get(config.TOKEN_REF_KEY, "")))
        if not match:
            continue
        token_file = os.path.expanduser(match.group("path"))
        if not os.path.lexists(token_file):
            warnings.append(f"ligipaas.{name}: tokenifaili pole veel ({token_file})")
            continue
        try:
            sections = secrets_store.load_sections(token_file)
        except permissions.SecurityError as error:
            errors.append(f"ligipaas.{name}: {error}")
            continue
        if match.group("section") not in sections:
            warnings.append(f"ligipaas.{name}: tokenit sektsioonis {match.group('section')} pole")
    return errors, warnings

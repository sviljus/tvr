"""The interactive project setup: questions -> validated metadata -> files. Tokens go only to the secrets store."""
import os
import re
import tomllib

from . import config, harness, ligipaas, permissions, placement, prefs, repos, secrets_store
from .placement import guess_remote_type, repo_name_from_url  # noqa: F401  (re-exported for callers and tests)
from .check import check_project
from .ui import Terminal

GITLAB_HOSTS = ("gitlab.kemitaws.ee", "gitlab.sise.envir.ee", "muu")
HOST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.-]*$")
ACCESS_LABELS = {"github": "GitHub", "gitlab": "GitLab", "confluence": "Confluence", "jira": "Jira"}
GITHUB_URL = "https://api.github.com"
MAX_COMPONENT = 255


def _token_shape(value):
    return "väärtus näeb välja nagu token (tokenid sisestatakse ainult tokeni küsimusel)" if config.TOKEN_VALUE_RE.search(value) else None


def _checked(validator):
    """Wrap a validator so a token-shaped answer is refused in every non-secret question."""
    def check(text):
        return _token_shape(text) or (validator(text) if validator else None)
    return check


def name_problem(text):
    return None if config.NAME_RE.match(text) else "väiketähed, numbrid ja sidekriips, algab täht või number, kuni 63 märki"


def folder_problem(text):
    path = os.path.expanduser(text)
    if not path.startswith("/"):
        return "peab olema absoluutne tee (võib algada ~/)"
    if config._has_control_chars(path):
        return "ei tohi sisaldada juhtmärke"
    if any(len(part) > MAX_COMPONENT for part in path.split("/")):
        return f"kataloogi nimi on pikem kui {MAX_COMPONENT} märki"
    if os.path.exists(path) and not os.path.isdir(path):
        return "see tee on olemas ja pole kaust"
    return None


def host_problem(text):
    return None if HOST_RE.match(text) and len(text) <= 253 else "sisesta hostinimi, nt gitlab.example.ee"


def subpath_problem(text):
    return None if config.is_safe_subpath(text) else "suhteline tee; osad algavad tähe, numbri või _-ga (ei '-', '.', '..', '.git')"


def remote_problem(text):
    return None if config.REMOTE_RE.match(text) else "tähed, numbrid, _ ja -; ei alga '-'-ga"


def display_path(path):
    home = os.path.expanduser("~")
    return "~" + path[len(home):] if path.startswith(home + os.sep) else path


def _text(value):
    """A stored value usable as a default: only non-empty text, anything else is ignored."""
    return value if isinstance(value, str) and value else None


def _host_of(url):
    return url.removeprefix("https://").split("/")[0] if isinstance(url, str) else None


def _ask_access(term, key, defaults, remembered):
    """Return (metadata table, new token or None) for one access type."""
    label = ACCESS_LABELS[key]
    if key == "github":
        url = term.ask(f"{label} API URL", _text(defaults.get("url")) or GITHUB_URL, _checked(config.access_url_problem))
    elif key == "gitlab":
        current = _host_of(defaults.get("url")) or remembered.get("gitlab_host")
        hosts = list(GITLAB_HOSTS)
        index = hosts.index(current) if current in hosts else (len(hosts) - 1 if current else 0)
        host = term.choose_one(f"{label} host:", hosts, index)
        if host == "muu":
            host = term.ask(f"{label} hostinimi", current if current not in hosts else None, _checked(host_problem))
        url = f"https://{host}"
    else:
        default = _text(defaults.get("url")) or _text(remembered.get(f"{key}_url"))
        url = term.ask(f"{label} URL (https://...)", default, _checked(config.access_url_problem))
    return {"tyyp": key, "url": url}, term.ask_secret(f"{label} token")


def _ask_repos(term, existing):
    repos = list(existing)
    if repos:
        term.say(f"Olemasolevaid repo kirjeid: {len(repos)} (jäävad alles).")
    while term.confirm("Lisa repo?", default=not repos):
        url = term.ask("Repo URL (https://, ssh:// või git@host:tee)", None, _checked(config.repo_url_problem))
        name = term.ask("Repo nimi", repo_name_from_url(url), _checked(lambda t: None if config.NAME_RE.match(t) else "vigane nimi"))
        sub = term.ask("Alamkaust projekti kaustas", name, _checked(subpath_problem))
        guess = guess_remote_type(url)
        remote = term.ask("Git remote nimi", "origin" if not repos else guess if guess != "muu" else name, _checked(remote_problem))
        kinds = list(config.REMOTE_TYPES)
        kind = term.choose_one("Repo tüüp:", kinds, kinds.index(guess))
        repos.append({"nimi": name, "url": url, "alamkaust": sub, "remote": remote, "tyyp": kind})
    return repos


def _token_ref(token_base, project, section):
    return f"fail:{display_path(secrets_store.token_path(token_base, project))}#{section}"


def build_metadata(name, folder, accesses, repos, token_base, created):
    data = {"projekt": {"nimi": name, "kaust": folder, "loodud": created}}
    if repos:
        data["repo"] = repos
    if accesses:
        data["ligipaas"] = {}
        for key, table in accesses.items():
            data["ligipaas"][key] = {
                **table,
                "kasutus": f"Kasuta: uus_projekt.py ligipaas run {key} -- <käsk> (token tuleb keskkonnamuutujana, agent seda ei näe)",
                "token_viide": _token_ref(token_base, name, key),
            }
    return data


def _created(existing, today):
    value = existing.get("projekt", {}).get("loodud")
    return value if isinstance(value, str) and config.DATE_RE.match(value) else today


def _token_state(token_base, name, key, provided):
    if key in provided:
        return "token salvestatakse"
    try:
        secrets_store.load_token(token_base, name, key)
        return "olemasolev token jääb"
    except (KeyError, permissions.SecurityError, ValueError):
        return "tokenit pole (lisa hiljem)"


def _summary(term, data, tokens, token_base, removed):
    project = data["projekt"]
    term.say("")
    term.say(f"Projekt: {project['nimi']}  kaust: {project['kaust']}")
    for key, table in (data.get("ligipaas") or {}).items():
        term.say(f"  {ACCESS_LABELS[key]}: {table['url']} ({_token_state(token_base, project['nimi'], key, tokens)})")
    for key in removed:
        term.say(f"  EEMALDATAKSE ligipääs {ACCESS_LABELS.get(key, key)} (token jääb hoidlasse, viide kaob metaandmetest)")
    for repo in data.get("repo") or []:
        term.say(f"  repo {repo['nimi']}: {repo['url']} -> {repo['alamkaust']} ({repo['remote']})")


def _valid_repo(repo):
    errors = []
    config._validate_repos([repo], errors)
    return not errors


def _load_existing(term, metadata_file):
    """Return the existing metadata as plain dicts, or None when the user declines or the file is unreadable and declined."""
    if os.path.islink(metadata_file) or (os.path.lexists(metadata_file) and not os.path.isfile(metadata_file)):
        raise permissions.SecurityError(f"Sümbolviide või mitte-fail pole lubatud: {metadata_file}")
    if not os.path.isfile(metadata_file):
        return {}
    try:
        data = config.load(metadata_file)
    except (ValueError, OSError):
        term.say("HOIATUS: olemasolev .minu_teadmised on loetamatu või vigane; uuendamisel kaob selle sisu.")
        return {} if term.confirm("Kirjuta see uuega üle?", default=False) else None
    if not term.confirm("Selles kaustas on juba .minu_teadmised. Uuenda seda?", default=True):
        return None
    project = data.get("projekt") if isinstance(data.get("projekt"), dict) else {}
    accesses = data.get("ligipaas") if isinstance(data.get("ligipaas"), dict) else {}
    repos = data.get("repo") if isinstance(data.get("repo"), list) else []
    valid_repos = [r for r in repos if _valid_repo(r)]
    if len(valid_repos) != len(repos):
        term.say(f"HOIATUS: {len(repos) - len(valid_repos)} vigast repo kirjet jäetakse välja.")
    valid_accesses = {k: v for k, v in accesses.items() if isinstance(v, dict) and k in ACCESS_LABELS}
    if len(valid_accesses) != len(accesses):
        term.say(f"HOIATUS: {len(accesses) - len(valid_accesses)} ligipääsu kirjet jäetakse välja "
                 f"(nimi peab olema üks neist: {', '.join(ACCESS_LABELS)}).")
    return {"projekt": project, "ligipaas": valid_accesses, "repo": valid_repos}


def _writable_problem(folder):
    ancestor = folder
    while not os.path.exists(ancestor):
        ancestor = os.path.dirname(ancestor)
    if not os.path.isdir(ancestor) or not os.access(ancestor, os.W_OK | os.X_OK):
        return f"kausta ei saa luua ega kirjutada: {ancestor}"
    return None


STEPS = ("tokenid", "metaandmed", ".gitignore", "eelistused")


def _write_all(ctx, done):
    """Tokens first (most likely to fail), then metadata, .gitignore and preferences; `done` lists finished steps."""
    for key, token in ctx["tokens"].items():
        secrets_store.save_token(ctx["token_base"], ctx["name"], key, token)
        done.append(f"token {key}")
    done.append("tokenid")
    os.makedirs(ctx["folder"], exist_ok=True)
    permissions.write_private_file_replace(ctx["metadata_file"], config.dumps(ctx["data"]))
    done.append("metaandmed")
    permissions.ensure_gitignore(ctx["folder"], config.METADATA_FILE)
    done.append(".gitignore")
    new_prefs = {**ctx["remembered"], **ctx["pref_updates"], "projektide_kaust": os.path.dirname(ctx["folder"])}
    for key in ("confluence", "jira"):
        if key in ctx["accesses"]:
            new_prefs[f"{key}_url"] = ctx["accesses"][key]["url"]
    if "gitlab" in ctx["accesses"]:
        new_prefs["gitlab_host"] = _host_of(ctx["accesses"]["gitlab"]["url"])
    prefs.save(ctx["prefs_path"], new_prefs)
    done.append("eelistused")


def _progress(done):
    return f"tehtud: {', '.join(done) or 'midagi'}; tegemata: {', '.join(s for s in STEPS if s not in done) or 'ei midagi'}"


def _ask_folder(term, name, repos, base_dir):
    """Suggest a folder named after the project (or the repo when its name differs); any other path is allowed."""
    options = {"p": f"projekti nimega: {base_dir}/{name}"}
    repo = repos[0] if repos else None
    if repo and repo["nimi"] != name:
        options["r"] = f"repo nimega: {base_dir}/{repo['nimi']}"
    options["m"] = "muu tee (sisestan ise)"
    choice = term.choose_key("Kuhu kohalikku kausta projekt tuleb?", options, "p")
    if choice != "m":
        text = f"{base_dir}/{repo['nimi'] if choice == 'r' else name}"
        problem = folder_problem(text)
        if problem is None:
            return os.path.abspath(os.path.expanduser(text))
        term.say(f"  ! eelistatud kaust ei sobi ({problem}); sisesta kaust ise")
    text = term.ask("Projekti kaust", None if choice != "m" else f"{base_dir}/{name}", _checked(folder_problem))
    return os.path.abspath(os.path.expanduser(text))


def _add_repos(repos, new):
    """Append new repos that are not there yet (by URL); each gets a free remote and name next to the existing ones."""
    result = list(repos)
    for repo in new:
        if not any(old.get("url") == repo["url"] for old in result):
            result.append(placement.unique(repo, result))
    return result


def work_tree(folder, repo_list):
    """The first repo's folder, or the project folder when there are no repos."""
    return os.path.join(folder, repo_list[0]["alamkaust"]) if repo_list else folder


def _service(state, key, default=None):
    return (state.get("services") or {}).get(key, default)


def _show_repo_plan(term, steps):
    for step in steps:
        term.say(f"  {repos.describe(step)}")


def _show_harness_plan(term, actions):
    quiet = {"uus": 0, "sama": 0}
    for action in actions:
        if action.kind in quiet:
            quiet[action.kind] += 1
        else:
            term.say(f"  {action.kind:<8} {action.path}  {action.note}".rstrip())
    term.say(f"  uusi faile: {quiet['uus']}, juba olemas ja sama: {quiet['sama']}")


def _report(term, results):
    failed = 0
    for step, ok, message in results:
        what = step.path if step.kind == "viga" else repos.describe(step)
        term.say(f"  {'OK ' if ok else 'VIGA'} {what}: {message}")
        failed += not ok
    return failed


def _wanted(term, state, key, prompt):
    setup = state.get("setup")
    return bool(setup.get(key)) if isinstance(setup, dict) else term.confirm(prompt, default=True)


def _stage3(term, state):
    """Clone or init the repos, then copy the harness. Each part shows its plan first; returns the number of failed steps."""
    folder, failed = state["folder"], 0
    plan = repos.plan_repos(folder, state["repos"])
    cloning = state["setup"] == "ask" or bool(state["setup"].get("clone"))
    bad_paths = set()
    if cloning:
        term.say("")
        term.say("Repod:")
        _show_repo_plan(term, plan)
        if _wanted(term, state, "clone", "Klooni repod (git init, kui repot pole)?"):
            results = repos.apply_repos(plan, _service(state, "runner"), _service(state, "extra_config", ()))
            failed += _report(term, results)
            bad_paths = {step.path for step, ok, _ in results if not ok}
    tree = work_tree(folder, state["repos"])
    ctx = harness.Context(state["name"], os.path.join(folder, config.METADATA_FILE), folder)
    source = _service(state, "source", harness.harness_root())
    if not os.path.isdir(tree):
        term.say(f"Harness'i ei kopeeritud: {tree} puudub.")
        return failed
    if tree in bad_paths:
        term.say(f"Harness'i ei kopeeritud: {display_path(tree)} repo samm ebaõnnestus.")
        return failed
    actions = harness.run(source, tree, ctx, apply=False)
    term.say("")
    term.say(f"Harness kausta {display_path(tree)}:")
    _show_harness_plan(term, actions)
    blocked = [a for a in actions if a.kind == "viga"]
    if blocked:
        term.say("Harness'i ei kopeeritud: lahenda VIGA read ja käivita uuesti.")
        return failed + len(blocked)
    if _wanted(term, state, "harness", "Kopeeri harness (olemasolevat ei kirjutata üle)?"):
        done = harness.run(source, tree, ctx, apply=True)
        term.say(f"  Harness kopeeritud: {sum(a.kind != 'sama' for a in done)} muudatust.")
    return failed


def _finish(term, state, confirm):
    """Validate, show the summary, write the files and run the final check; returns an exit code."""
    name, folder, token_base = state["name"], state["folder"], state["token_base"]
    data = build_metadata(name, folder, state["accesses"], state["repos"], token_base, _created(state["existing"], state["today"]))
    problems = config.validate(data) + ([p] if (p := _writable_problem(folder)) else [])
    if state["tokens"]:
        try:
            secrets_store.preflight(token_base, name)
        except permissions.SecurityError as error:
            problems.append(str(error))
    if problems:
        for problem in problems:
            term.say(f"VIGA: {problem}")
        term.say("Midagi ei kirjutatud.")
        return 1
    old_access = state["existing"].get("ligipaas", {})
    _summary(term, data, state["tokens"], token_base, [k for k in old_access if k not in state["accesses"]])
    if confirm and not term.confirm("Kirjuta failid?", default=True):
        term.say("Katkestatud, midagi ei kirjutatud.")
        return 1

    ctx = {"tokens": state["tokens"], "token_base": token_base, "name": name, "folder": folder,
           "metadata_file": os.path.join(folder, config.METADATA_FILE), "data": data, "remembered": state["remembered"],
           "accesses": state["accesses"], "prefs_path": state["prefs_path"], "pref_updates": state["pref_updates"]}
    done = []
    try:
        _write_all(ctx, done)
    except KeyboardInterrupt:
        term.say(f"Katkestatud kirjutamise ajal ({_progress(done)}). Kontrolli: uus_projekt.py --kontrolli {folder}")
        return 130
    except (OSError, ValueError, permissions.SecurityError) as error:
        reason = getattr(error, "strerror", None) or str(error)
        term.say(f"VIGA: kirjutamine katkes: {reason} ({_progress(done)}). Kontrolli: uus_projekt.py --kontrolli {folder}")
        return 1
    stage3_failed = 0
    if state.get("setup"):
        try:
            stage3_failed = _stage3(term, state)
        except KeyboardInterrupt:
            term.say(f"Katkestatud repode või harness'i sammus. Kontrolli: uus_projekt.py --kontrolli {folder}")
            return 130
        except (OSError, ValueError, permissions.SecurityError) as error:
            term.say(f"VIGA: repode või harness'i samm katkes: {getattr(error, 'strerror', None) or error}")
            stage3_failed = 1
    try:
        errors, notes = check_project(folder)
    except KeyboardInterrupt:
        term.say(f"Failid on kirjutatud, lõppkontroll katkestati. Kontrolli: uus_projekt.py --kontrolli {folder}")
        return 130
    for note in notes:
        term.say(f"HOIATUS: {note}")
    for error in errors:
        term.say(f"VIGA: {error}")
    if errors:
        term.say("Failid on kirjutatud, aga kontroll andis vigu.")
        return 1
    if stage3_failed:
        term.say(f"Metaandmed on kirjutatud, aga {stage3_failed} repo- või harness'i sammu ebaõnnestus.")
        return 1
    if confirm and state["tokens"]:
        _offer_access_check(term, state)
    term.say(f"Valmis. Kontrolli hiljem: uus_projekt.py --kontrolli {folder}")
    _offer_claude(term, state, confirm)
    return 0


def _offer_access_check(term, state):
    """One read request per access that got a token in this run; a failure is a warning, the files are already written."""
    if not term.confirm("Kontrolli ligipääse (üks lugemispäring iga uue tokeni kohta)?", default=True):
        return
    data, errors = ligipaas.load_access(state["folder"])
    if errors:
        for error in errors:
            term.say(f"HOIATUS: ligipääsu kontroll jäi vahele: {error}")
        return
    names = [key for key in data.get("ligipaas", {}) if key in state["tokens"]]
    code = ligipaas.check_accesses(data, names, term.say, _service(state, "opener"))
    if code:
        term.say("HOIATUS: kontroll ebaõnnestus. Parandus: uus_projekt.py ligipaas kontrolli --kaust " + state["folder"])


def _offer_claude(term, state, confirm):
    """Remember where claude should start; the CLI starts it after the closing effects (exec replaces the process)."""
    wanted = term.confirm("Käivita claude projekti kaustas?", default=True) if confirm else bool(state.get("claude"))
    launch = _service(state, "launch")
    if wanted and launch is not None:
        tree = work_tree(state["folder"], state["repos"])
        launch["dir"] = tree if os.path.isdir(tree) else state["folder"]


def _new_state(existing, prefs_path, token_base, today, remembered, name, folder):
    return {"name": name, "folder": folder, "token_base": token_base, "today": today, "remembered": remembered,
            "prefs_path": prefs_path, "existing": existing, "accesses": dict(existing.get("ligipaas", {})), "tokens": {},
            "repos": list(existing.get("repo", [])), "pref_updates": {}}


def _manual(term, state):
    """The step-by-step path: access types with their tokens, then more repos."""
    term.page(5, 6, "Ligipääsud")
    old_access = state["existing"].get("ligipaas", {})
    labels = [ACCESS_LABELS[k] for k in ACCESS_LABELS]
    picks = term.choose_many("Millised ligipääsud projektil on?", labels, [ACCESS_LABELS[k] for k in old_access])
    state["accesses"], state["tokens"] = {}, {}
    for key in (k for k, label in ACCESS_LABELS.items() if label in picks):
        table, token = _ask_access(term, key, old_access.get(key, {}), state["remembered"])
        state["accesses"][key] = table
        if token is not None:
            state["tokens"][key] = token
    term.page(6, 6, "Lisarepod")
    state["repos"] = _ask_repos(term, state["repos"])


def run(term: Terminal, prefs_path, token_base, today, lookup=placement.default_lookup, services=None):
    """Run the setup; returns an exit code (0 ok, 1 not written or checks failed)."""
    remembered, warnings = prefs.load(prefs_path)
    term.page(1, 4, "Projekti nimi")
    for warning in warnings:
        term.say(f"HOIATUS: {warning}")
    name = term.ask("Projekti nimi", None, _checked(name_problem))
    term.fact("Projekt", name)
    term.page(2, 4, "Repo")
    new_repos, updates = placement.ask_repos(term, name, remembered, lookup, _checked)
    term.fact("Repo", ", ".join(r["url"] for r in new_repos) or "pole veel")
    term.page(3, 4, "Kaust")
    folder = _ask_folder(term, name, new_repos, remembered.get("projektide_kaust", "~/code"))
    term.fact("Kaust", display_path(folder))
    existing = _load_existing(term, os.path.join(folder, config.METADATA_FILE))
    if existing is None:
        term.say("Katkestatud, midagi ei kirjutatud.")
        return 1
    state = _new_state(existing, prefs_path, token_base, today, remembered, name, folder)
    state["repos"] = _add_repos(state["repos"], new_repos)
    state["pref_updates"] = updates
    state["services"], state["setup"] = services, "ask"
    term.page(4, 4, "Soovitus")
    choice = term.choose_key("Kuidas edasi?", {"j": "kirjuta nii nagu soovitatud (ligipääsud jäävad nagu on)",
                                               "m": "muuda samm-sammult (ligipääsud, tokenid, repod)",
                                               "e": "katkesta"}, "j")
    if choice == "e":
        term.say("Katkestatud, midagi ei kirjutatud.")
        return 1
    if choice == "m":
        _manual(term, state)
    return _finish(term, state, confirm=choice == "m")


def run_defaults(term, prefs_path, token_base, today, name, folder, clone=False, copy_harness=False, services=None, claude=False):
    """Non-interactive: project name (and folder) from flags; existing metadata is kept, nothing is asked."""
    remembered, warnings = prefs.load(prefs_path)
    for warning in warnings:
        term.say(f"HOIATUS: {warning}")
    problem = name_problem(name) or (folder_problem(folder) if folder else None)
    if problem:
        term.say(f"VIGA: {problem}")
        return 1
    path = os.path.abspath(os.path.expanduser(folder or f"{remembered.get('projektide_kaust', '~/code')}/{name}"))
    metadata_file = os.path.join(path, config.METADATA_FILE)
    existing = {}
    if os.path.lexists(metadata_file):
        existing, notes = _load_existing_quiet(metadata_file)
        if existing is None:
            term.say("VIGA: olemasolev .minu_teadmised on loetamatu; --vaikimisi ei kirjuta seda üle")
            return 1
        if notes:
            for note in notes:
                term.say(f"VIGA: {note}")
            term.say("--vaikimisi ei kustuta kirjeid vaikselt. Paranda .minu_teadmised käsitsi või käivita ilma --vaikimisi.")
            return 1
    old_name = existing.get("projekt", {}).get("nimi")
    if old_name is not None and old_name != name:
        term.say(f"VIGA: kaustas on projekt {old_name!r}; --vaikimisi ei nimeta seda ümber ({name!r}). Kasuta sama nime.")
        return 1
    state = _new_state(existing, prefs_path, token_base, today, remembered, name, path)
    state["services"], state["setup"] = services, ({"clone": clone, "harness": copy_harness} if clone or copy_harness else None)
    state["claude"] = claude
    return _finish(term, state, confirm=False)


def _load_existing_quiet(metadata_file):
    """Like _load_existing without prompts: (None, []) when unreadable; notes list what would be dropped silently."""
    notes = []

    class Silent:
        def say(self, text):
            if "jäetakse välja" in text:
                notes.append(text.removeprefix("HOIATUS: "))

        def confirm(self, prompt, default=True):
            return default if "Uuenda" in prompt else False
    return _load_existing(Silent(), metadata_file), notes

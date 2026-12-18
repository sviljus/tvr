"""Copy the harness into a project without overwriting anything, and keep the managed AGENTS.md block current.

Rules: an existing file is never replaced (it is reported and listed in docs/harness/KOHANDUSED.md); AGENTS.md only gets
a managed block between markers (after a one-time backup); .gitignore only gets missing lines; an existing .env.local
keeps its content and may only be appended to, with non-secret pointers. A missing .env.local is never created.
"""
import contextlib
import os
import stat
from pathlib import Path
from typing import NamedTuple

from . import permissions

BEGIN = "<!-- HUXLEY:BEGIN (hallatav plokk, ära muuda käsitsi) -->"
END = "<!-- HUXLEY:END -->"
ENV_BEGIN = "# HUXLEY:BEGIN"
ENV_END = "# HUXLEY:END"
BACKUP_SUFFIX = ".huxley-bak"
CUSTOM_FILE = "docs/harness/KOHANDUSED.md"
SEPARATE_ENTRY = "AGENTS.harness.md"

# Exactly what is copied: the generic harness, never the launcher itself or project-specific test setup.
FILES = (
    "CLAUDE.md", ".github/pull_request_template.md", ".github/workflows/ci.yml", "Makefile",
    "wip/README.md", "wip/_mall.md", "wip/_megaplan-mall.md", "wip/_testitav-kirjeldus.md", "wip/_kasutusjuhendi-peatukk-mall.md",
    "scripts/lib.sh", "scripts/suites.sh", "scripts/test-ci.sh", "scripts/test-fast.sh", "scripts/test-one.sh",
    "scripts/check-docs.py", "scripts/check-css-budget.py", "scripts/check-diff-coverage.sh", "scripts/validate-dsl.sh",
    "scripts/render-diagrams.sh", "scripts/jooksuta_nahtavalt_ui_testid.sh", "scripts/stack-down.sh",
    "scripts/gh_gl_sync.py", "scripts/confluence_publish.py", "scripts/jira_taskid.py", "docs/harness/jira-spec-naide.json",
    ".claude/skills/jira-taskid/SKILL.md",
)
DIRS = (("docs/harness", ".md"), ("scripts/skriptid_lib", ".py"))


class Context(NamedTuple):
    name: str            # project name
    metadata_file: str   # absolute path of .minu_teadmised
    folder: str          # project folder (parent of the working tree)


class Action(NamedTuple):
    kind: str            # uus | sama | alles | plokk | liida | lõppu | hoiatus | viga
    path: str            # relative to the working tree
    note: str = ""


def harness_root():
    return str(Path(__file__).resolve().parents[2])


def source_files(source):
    """Manifest paths (sorted, relative) that exist in the source tree."""
    found = [rel for rel in FILES if os.path.isfile(os.path.join(source, rel))]
    for directory, suffix in DIRS:
        base = os.path.join(source, directory)
        if os.path.isdir(base):
            found.extend(f"{directory}/{name}" for name in os.listdir(base)
                         if name.endswith(suffix) and os.path.isfile(os.path.join(base, name)) and f"{directory}/{name}" != CUSTOM_FILE)
    return sorted(set(found))


def _chain_has_symlink(root, path):
    current = os.path.abspath(path)
    root = os.path.abspath(root)
    while True:
        if os.path.islink(current):
            return True
        if current == root or os.path.dirname(current) == current:
            return False
        current = os.path.dirname(current)


def _read_bytes(path):
    with open(path, "rb") as handle:
        return handle.read()


def _write_new(path, data, executable=False):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o755 if executable else 0o644)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)


def _replace_text(path, text):
    """Replace a regular file atomically, keeping its permission bits."""
    mode = stat.S_IMODE(os.lstat(path).st_mode)
    temp = f"{path}.tmp-{os.getpid()}"
    descriptor = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, mode)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.chmod(temp, mode)
        os.replace(temp, path)
    except BaseException:
        with contextlib.suppress(FileNotFoundError):
            os.unlink(temp)
        raise


def _append_text(path, text):
    """Append only: the existing content is never read back into the file, truncated or rewritten."""
    reader = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        size = os.fstat(reader).st_size
        needs_newline = size > 0 and os.pread(reader, 1, size - 1) != b"\n"
    finally:
        os.close(reader)
    writer = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_NOFOLLOW)
    try:
        os.write(writer, (("\n" if needs_newline else "") + text).encode("utf-8"))
    finally:
        os.close(writer)


def _is_regular(path):
    return stat.S_ISREG(os.lstat(path).st_mode)


def agents_block(ctx, target, separate):
    relative = os.path.relpath(ctx.metadata_file, target)
    folder = os.path.relpath(ctx.folder, target)
    command = "python3.12 <huxley>/scripts/uus_projekt.py ligipaas"
    parts = [BEGIN]
    if separate:
        parts += ["## Huxley harness", "",
                  f"Selle projekti arendus- ja agendireeglid: [{SEPARATE_ENTRY}]({SEPARATE_ENTRY}) ja `docs/harness/`.",
                  "Kui need reeglid on vastuolus selle failiga, kehtib rangem. Turva-, review- ja testireegleid ei nõrgendata.",
                  f"Projekti erandid: `{CUSTOM_FILE}`.", ""]
    parts += ["## Projekti ligipääsud", "",
              f"- Metaandmed: `{relative}` (git ei jälgi seda). Loe sealt iga `[[repo]]` ja `[ligipaas.*]` kirje: `url`, `tyyp`, `kasutus`.",
              f"- Tokenid on eraldi hoidlas `~/.minu_teadmised/{ctx.name}/tokenid`. Ära loe seda faili. "
              "Ära kirjuta tokenit käsureale, URL-i, logisse ega faili.",
              f"- Token käsule: `{command} run NIMI --kaust {folder} -- KÄSK` (token tuleb keskkonnamuutujana ainult sellele käsule). "
              f"Kontroll: `{command} kontrolli --kaust {folder}`. `<huxley>` on Huxley harness'i repo: küsi selle asukohta kasutajalt, ära arva. Kirjeldus: `docs/harness/16-uus-projekt.md` §8.2.",
              END]
    return "\n".join(parts) + "\n"


def upsert_block(text, block):
    """Replace the managed block, or append it. ValueError when the markers are damaged."""
    begins, ends = text.count(BEGIN), text.count(END)
    if begins == 0 and ends == 0:
        return block if not text else text + ("" if text.endswith("\n") else "\n") + "\n" + block
    if begins != 1 or ends != 1 or text.index(BEGIN) > text.index(END):
        raise ValueError("HUXLEY markerid on rikutud")
    start, stop = text.index(BEGIN), text.index(END) + len(END)
    if text[stop:stop + 1] == "\n":
        stop += 1
    return text[:start] + block + text[stop:]


def _plan_copy(source, target, rel, apply, dest_rel=None):
    dest_rel = dest_rel or rel
    dest = os.path.join(target, dest_rel)
    if _chain_has_symlink(target, dest):
        return Action("viga", dest_rel, "sümbolviide teel")
    data = _read_bytes(os.path.join(source, rel))
    if not os.path.lexists(dest):
        if apply:
            _write_new(dest, data, executable=bool(os.stat(os.path.join(source, rel)).st_mode & stat.S_IXUSR))
        return Action("uus", dest_rel)
    if not _is_regular(dest):
        return Action("viga", dest_rel, "pole tavaline fail")
    return Action("sama", dest_rel) if _read_bytes(dest) == data else Action("alles", dest_rel, "erineb harness'i versioonist")


def _block_is_separate(text):
    """The variant of an existing managed block, so a rerun never switches it (a damaged block is caught by upsert_block)."""
    start, stop = text.find(BEGIN), text.find(END)
    return stop > start >= 0 and SEPARATE_ENTRY in text[start:stop]


def _plan_agents(source, target, ctx, apply):
    src_text = _read_bytes(os.path.join(source, "AGENTS.md")).decode("utf-8")
    dest = os.path.join(target, "AGENTS.md")
    if _chain_has_symlink(target, dest):
        return [Action("viga", "AGENTS.md", "sümbolviide teel")]
    if not os.path.lexists(dest):
        if apply:
            _write_new(dest, (upsert_block(src_text, agents_block(ctx, target, False))).encode("utf-8"))
        return [Action("uus", "AGENTS.md", "harness'i sisenemispunkt ja ligipääsude plokk")]
    if not _is_regular(dest):
        return [Action("viga", "AGENTS.md", "pole tavaline fail")]
    try:
        text = _read_bytes(dest).decode("utf-8")
    except UnicodeDecodeError:
        return [Action("viga", "AGENTS.md", "pole UTF-8")]
    actions = []
    separate = _block_is_separate(text) if BEGIN in text else not text.startswith(src_text.rstrip("\n"))
    if separate:
        actions.append(_plan_copy(source, target, "AGENTS.md", apply, SEPARATE_ENTRY))
    try:
        updated = upsert_block(text, agents_block(ctx, target, separate))
    except ValueError as error:
        return [*actions, Action("viga", "AGENTS.md", str(error))]
    if updated == text:
        return [*actions, Action("sama", "AGENTS.md", "plokk on ajakohane")]
    if apply:
        backup = dest + BACKUP_SUFFIX
        if not os.path.lexists(backup):
            _write_new(backup, text.encode("utf-8"))
        _replace_text(dest, updated)
    return [*actions, Action("plokk", "AGENTS.md", f"{'uuendan' if BEGIN in text else 'lisan'} hallatava ploki (varukoopia {os.path.basename(dest)}{BACKUP_SUFFIX})")]


def _ignore_lines(text):
    return [line.strip() for line in text.splitlines() if line.strip() and not line.lstrip().startswith("#")]


def _plan_gitignore(source, target, apply):
    src_path, dest = os.path.join(source, ".gitignore"), os.path.join(target, ".gitignore")
    if not os.path.isfile(src_path):
        return None
    if _chain_has_symlink(target, dest):
        return Action("viga", ".gitignore", "sümbolviide teel")
    src_text = _read_bytes(src_path).decode("utf-8")
    if not os.path.lexists(dest):
        if apply:
            _write_new(dest, src_text.encode("utf-8"))
        return Action("uus", ".gitignore")
    if not _is_regular(dest):
        return Action("viga", ".gitignore", "pole tavaline fail")
    have = set(_ignore_lines(_read_bytes(dest).decode("utf-8", errors="replace")))
    missing = [line for line in _ignore_lines(src_text) if line not in have]
    if not missing:
        return Action("sama", ".gitignore")
    if apply:
        _append_text(dest, "# Huxley harness\n" + "\n".join(missing) + "\n")
    return Action("liida", ".gitignore", f"{len(missing)} puuduvat rida lõppu")


def _env_block(ctx):
    return f'{ENV_BEGIN}\nHUXLEY_PROJECT="{ctx.name}"\nHUXLEY_METADATA="{ctx.metadata_file}"\n{ENV_END}\n'


def _plan_env(target, ctx, apply):
    """An existing .env.local is only appended to; a missing one is never created. The content is never printed."""
    actions = []
    for base in dict.fromkeys([target, ctx.folder]):
        path = os.path.join(base, ".env.local")
        shown = os.path.relpath(path, target)
        if not os.path.lexists(path):
            continue
        if os.path.islink(path) or not _is_regular(path):
            actions.append(Action("viga", shown, "sümbolviide või pole tavaline fail; ei puutu"))
            continue
        with open(path, encoding="utf-8", errors="replace") as handle:
            marked = any(line.rstrip() == ENV_BEGIN for line in handle)
        if marked:
            actions.append(Action("sama", shown, "HUXLEY plokk on juba lõpus"))
        elif any(char in ctx.metadata_file + ctx.name for char in '"\\$`\n\r'):
            actions.append(Action("alles", shown, "tee sisaldab sobimatut märki; midagi ei lisatud"))
        else:
            if apply:
                _append_text(path, _env_block(ctx))
            actions.append(Action("lõppu", shown, "lisan lõppu 2 muutujat (ainult nimi ja metaandmete tee); olemasolevat ei muudeta"))
        try:
            if permissions.git_repo_state(base) == "repo" and not permissions.is_ignored(base, ".env.local"):
                actions.append(Action("hoiatus", shown, "pole .gitignore'is: lisa rida .env.local"))
        except permissions.SecurityError as error:
            actions.append(Action("hoiatus", shown, str(error)))
    return actions


def custom_text(kept):
    lines = ["# Projekti erandid harness'ist", "",
             "Siin on failid, mille projekt jättis harness'i versioonist erinevaks. Erandid ei nõrgenda turva-, review- ega testireegleid.", "",
             "| Fail | Märkus |", "|---|---|"]
    lines += [f"| `{action.path}` | {action.note} |" for action in kept]
    return "\n".join(lines) + "\n"


def _plan_custom(target, actions, apply):
    kept = [a for a in actions if a.kind == "alles" and os.path.basename(a.path) != ".env.local"]
    dest = os.path.join(target, CUSTOM_FILE)
    if not kept or os.path.lexists(dest) or _chain_has_symlink(target, dest):
        return None
    if apply:
        _write_new(dest, custom_text(kept).encode("utf-8"))
    return Action("uus", CUSTOM_FILE, "erandite loend")


def run(source, target, ctx, apply=False):
    """Plan (apply=False) or perform (apply=True) the copy; returns the actions in order."""
    if _chain_has_symlink(target, target):
        return [Action("viga", ".", "töörepo kaust on sümbolviide")]
    if apply and not os.path.isdir(target):
        return [Action("viga", ".", "töörepo kausta pole (kloonimine ebaõnnestus?)")]
    actions = []
    for rel in source_files(source):
        actions.append(_plan_copy(source, target, rel, apply))
    if os.path.isfile(os.path.join(source, "AGENTS.md")):
        actions.extend(_plan_agents(source, target, ctx, apply))
    ignore = _plan_gitignore(source, target, apply)
    if ignore:
        actions.append(ignore)
    actions.extend(_plan_env(target, ctx, apply))
    custom = _plan_custom(target, actions, apply)
    if custom:
        actions.append(custom)
    return actions

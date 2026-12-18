"""Command line front end: interactive setup (default), --demo, --versioon and --kontrolli."""
import argparse
import datetime
import os
import shlex
import shutil
import sys
import time

from . import flow, ligipaas, logo, matrix, permissions, prefs, secrets_store, version
from .check import check_project
from . import ui
from .ui import Aborted, Terminal

HELP_EPILOG = "Projekti käivituse juhend: docs/harness/16-uus-projekt.md."


def _build_parser():
    parser = argparse.ArgumentParser(
        prog="uus_projekt.py",
        description="Uue projekti käivitus: metaandmed, ligipääsud ja repod.",
        epilog=HELP_EPILOG,
    )
    parser.add_argument("--versioon", action="store_true", help="näita versiooni")
    parser.add_argument("--kontrolli", metavar="KAUST", help="kontrolli projekti .minu_teadmised ja õigusi")
    parser.add_argument("--demo", action="store_true", help="näita ainult logo ja matrix-efekte")
    parser.add_argument("--vaikimisi", action="store_true", help="ära küsi midagi: kasuta soovitust (vaja --nimi)")
    parser.add_argument("--nimi", metavar="NIMI", help="projekti nimi (koos --vaikimisi)")
    parser.add_argument("--kaust", metavar="TEE", help="projekti kaust (koos --vaikimisi; vaikimisi eelistatud kaust/nimi)")
    parser.add_argument("--klooni", action="store_true", help="koos --vaikimisi: klooni repod (või git init)")
    parser.add_argument("--harness", action="store_true", help="koos --vaikimisi: kopeeri harness töörepo kausta")
    parser.add_argument("--claude", action="store_true", help="koos --vaikimisi: käivita lõpus claude projekti kaustas")
    parser.add_argument("--no-effects", action="store_true", help="lülita matrix-efektid välja")
    return parser


def _start_claude(directory, out, services):
    """Replace this process with claude in directory; without claude on PATH, print the command instead."""
    found = services.get("which", shutil.which)("claude")
    if not found:
        out(f"claude puudub PATH-ist. Käivita käsitsi: cd {shlex.quote(directory)} && claude")
        return 0
    path = os.path.abspath(found)  # resolved before chdir: a relative PATH entry must not pick another binary in the project folder
    try:
        services.get("chdir", os.chdir)(directory)
        sys.stdout.flush()
        services.get("execv", os.execv)(path, ["claude"])
    except OSError as error:
        out(f"VIGA: claude'i ei saa käivitada: {error.strerror or type(error).__name__}")
        return 1
    except KeyboardInterrupt:
        out("Katkestatud, claude'i ei käivitatud (failid on kirjutatud).")
        return 130
    return 0


def _make_effects(args, out, env, is_tty, size, sleep):
    enabled = matrix.effects_enabled(env, is_tty, args.no_effects)
    unicode_ok = "utf" in (getattr(sys.stdout, "encoding", "") or "").lower()
    return matrix.Effects(enabled, out, size, sleep, seed=int(time.time()), unicode_ok=unicode_ok)


def _write(text):
    sys.stdout.write(text)
    sys.stdout.flush()


def _banner(term, effects):
    lines = logo.logo_lines(effects.unicode_ok)
    effects.intro(lines)
    for line in lines:
        term.say(line)
    term.say("")


def main(argv, out=print, env=None, is_tty=None, size=None, sleep=time.sleep, input_fn=input, secret_fn=None,
         prefs_path=None, token_base=None, today=None, key_fn=None, services=None):
    if argv and argv[0] == "ligipaas":
        extra = services or {}
        return ligipaas.main(argv[1:], out=out, cwd=extra.get("cwd"), environ=extra.get("environ"),
                             opener=extra.get("opener"), runner=extra.get("runner"))
    parser = _build_parser()
    args = parser.parse_args(argv)
    if (args.nimi or args.kaust or args.klooni or args.harness or args.claude) and not args.vaikimisi:
        parser.error("--nimi, --kaust, --klooni, --harness ja --claude vajavad --vaikimisi")
    if args.vaikimisi and not args.nimi:
        parser.error("--vaikimisi vajab --nimi")
    if args.versioon:
        out(f"uus_projekt {version()}")
        return 0
    if args.kontrolli:
        errors, warnings = check_project(os.path.abspath(args.kontrolli))
        for warning in warnings:
            out(f"HOIATUS: {warning}")
        for error in errors:
            out(f"VIGA: {error}")
        out("OK" if not errors else f"{len(errors)} viga")
        return 0 if not errors else 1

    env = os.environ if env is None else env
    is_tty = sys.stdout.isatty() if is_tty is None else is_tty
    size = matrix.terminal_size() if size is None else size
    effects = _make_effects(args, _write if is_tty else out, env, is_tty, size, sleep)
    term_kwargs = {"input_fn": input_fn, "out": out, "effects": effects}
    term_kwargs["width"] = size[0]
    if key_fn is None and effects.enabled and input_fn is input and sys.stdin.isatty():
        key_fn = ui.read_key
        term_kwargs["key_scope"] = ui.cbreak_mode
    if key_fn is not None:
        term_kwargs["key_fn"] = key_fn
    if secret_fn is not None:
        term_kwargs["secret_fn"] = secret_fn
    term = Terminal(**term_kwargs)
    try:
        _banner(term, effects)
        if args.demo:
            effects.transition()
            effects.outro()
            return 0
        launch = {}
        services = {**(services or {}), "launch": launch}
        common = (term, prefs_path or prefs.default_path(), token_base or secrets_store.default_base(),
                  today or datetime.date.today().isoformat())
        if args.vaikimisi:
            code = flow.run_defaults(*common, args.nimi, args.kaust, args.klooni, args.harness, services, args.claude)
        else:
            code = flow.run(*common, services=services)
        try:
            effects.outro()
        except KeyboardInterrupt:
            pass
        if code == 0 and launch.get("dir"):
            return _start_claude(launch["dir"], out, services)
        return code
    except (Aborted, KeyboardInterrupt):
        out("Katkestatud, midagi ei kirjutatud.")
        return 130
    except permissions.SecurityError as error:
        out(f"VIGA: {error}")
        return 1
    except OSError as error:
        out(f"VIGA: faili- või kaustatoiming ebaõnnestus: {error.strerror or type(error).__name__}")
        return 1

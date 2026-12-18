"""Question and answer helpers. All input and output is injected, so the flow is testable without a terminal."""
import contextlib
import getpass
import os
import sys

from .secret import Saladus


MAX_ANSWER = 1024


class Aborted(Exception):
    """The user ended input (Ctrl+D or Ctrl+C); nothing is written."""


@contextlib.contextmanager
def cbreak_mode(fd=None):  # pragma: no cover - needs a real terminal
    """Keep the terminal in cbreak mode (no echo, no line wait) for a whole menu, so fast keys are not lost or echoed."""
    import termios
    import tty
    fd = sys.stdin.fileno() if fd is None else fd
    saved = termios.tcgetattr(fd)
    try:
        tty.setcbreak(fd, termios.TCSANOW)
        yield
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, saved)


def decode_escape(next_byte):
    """Decode the bytes after ESC. next_byte() returns one byte or None when nothing follows.

    Plain arrows (ESC [ A, ESC [ B and the application-mode ESC O A, ESC O B) give up/down; every other sequence
    (modifier arrows, Home, F-keys) is consumed completely and gives "other", so no leftover byte acts as a key.
    """
    first = next_byte()
    if first is None:
        return "esc"
    if first == b"O":
        return {b"A": "up", b"B": "down"}.get(next_byte(), "other")
    if first != b"[":
        return "other"
    params = b""
    while True:
        byte = next_byte()
        if byte is None:
            return "other"
        if b"\x40" <= byte <= b"\x7e":
            return {b"A": "up", b"B": "down"}.get(byte, "other") if not params else "other"
        params += byte


def read_key(fd=None):  # pragma: no cover - needs a real terminal; decode_escape is tested on its own
    """Read one key (call inside cbreak_mode): up, down, enter, esc, eof, other or the character itself."""
    import select
    fd = sys.stdin.fileno() if fd is None else fd

    def next_byte():
        return os.read(fd, 1) if select.select([fd], [], [], 0.05)[0] else None

    first = os.read(fd, 1)
    if first == b"\x1b":
        return decode_escape(next_byte)
    if first in (b"\r", b"\n"):
        return "enter"
    if first in (b"\x04", b""):
        return "eof"
    return first.decode("utf-8", "ignore") or "other"


class Terminal:
    def __init__(self, input_fn=input, secret_fn=getpass.getpass, out=print, effects=None, key_fn=None,
                 key_scope=contextlib.nullcontext, width=80):
        self.input_fn, self.secret_fn, self.out, self.effects = input_fn, secret_fn, out, effects
        self.key_fn, self.key_scope, self.width = key_fn, key_scope, width
        self.facts = {}

    def fact(self, label, value):
        """Remember an answer; page() shows all remembered answers above the next question."""
        self.facts[label] = value

    def page(self, step, total, title):
        """Start a fresh screen: header, the answers so far, then only the current step's questions."""
        live = self.effects is not None and self.effects.enabled
        green, dim, off = ("\x1b[32;1m", "\x1b[32;2m", "\x1b[0m") if live else ("", "", "")
        if live:
            self.out("\x1b[2J\x1b[H")
        self.out(f"{green}HUXLEY ▸ UUS PROJEKT{off}   {dim}samm {step}/{total}{off}   {green}{title.upper()}{off}")
        self.out(f"{dim}{'─' * 44}{off}")
        for label, value in self.facts.items():
            self.out(f"{dim}  {label:<9}{off} {value}")
        if self.facts:
            self.out(f"{dim}{'─' * 44}{off}")
        self.out("")

    def say(self, text=""):
        self.out(text)

    def _read(self, prompt):
        try:
            return self.input_fn(prompt)
        except (EOFError, KeyboardInterrupt):
            raise Aborted from None

    def _after_answer(self):
        if self.effects is not None:
            self.effects.transition()

    def ask(self, prompt, default=None, validate=None):
        """Ask until the answer is valid; validate returns an error text or None."""
        suffix = f" [{default}]" if default else ""
        while True:
            answer = self._read(f"{prompt}{suffix}: ").strip() or (default or "")
            problem = "liiga pikk (kuni 1024 märki)" if len(answer) > MAX_ANSWER else None
            if not problem:
                problem = validate(answer) if validate else (None if answer else "Vastus ei tohi olla tühi")
            if problem:
                self.out(f"  ! {problem}")
                continue
            self._after_answer()
            return answer

    def ask_secret(self, prompt):
        """Hidden input; an empty answer returns None (skip or keep existing). The value is never echoed."""
        while True:
            try:
                raw = self.secret_fn(f"{prompt} (Enter = jäta vahele): ")
            except (EOFError, KeyboardInterrupt):
                raise Aborted from None
            if not raw:
                self._after_answer()
                return None
            try:
                secret = Saladus(raw.strip())
            except ValueError as error:
                self.out(f"  ! {error}")
                continue
            self._after_answer()
            return secret

    def _key(self):
        try:
            key = self.key_fn()
        except (EOFError, KeyboardInterrupt):
            raise Aborted from None
        if key == "eof":
            raise Aborted
        return key

    def _draw(self, prompt, labels, cursor, marks, hint, redraw=False):
        """Draw a menu with the cursor line highlighted; redraw=True overwrites the previous drawing in place.

        Every line is cut to the terminal width, so each logical line is one screen row and the cursor move is exact.
        """
        room = max(self.width - 1, 10)
        head = prompt if len(prompt) + len(hint) + 2 > room else f"{prompt}  \x1b[2m{hint}\x1b[0m"
        up = f"\x1b[{len(labels) + 1}F" if redraw else ""
        self.out(f"{up}\x1b[2K{head[:room] if head is prompt else head}")
        for index, label in enumerate(labels):
            mark = "" if marks is None else ("[x] " if marks[index] else "[ ] ")
            line = f"{'›' if index == cursor else ' '} {mark}{label}"[:room]
            self.out("\x1b[2K" + (f"\x1b[7m{line}\x1b[0m" if index == cursor else line))

    def _arrow_pick(self, prompt, labels, cursor, marks=None, hotkeys=None):
        """Arrow-key loop; returns (cursor, marks). Enter confirms; Space toggles when marks is given; digits and hotkeys jump."""
        hint = "↑↓ liigu, Enter valib" + (", Space märgib" if marks is not None else "")
        self._draw(prompt, labels, cursor, marks, hint)
        with self.key_scope():
            return self._pick_loop(prompt, labels, cursor, marks, hotkeys, hint)

    def _pick_loop(self, prompt, labels, cursor, marks, hotkeys, hint):
        while True:
            key = self._key()
            if key == "up":
                cursor = (cursor - 1) % len(labels)
            elif key == "down":
                cursor = (cursor + 1) % len(labels)
            elif key == "enter":
                return cursor, marks
            elif marks is not None and key == " ":
                marks[cursor] = not marks[cursor]
            elif hotkeys and key.lower() in hotkeys:
                return hotkeys.index(key.lower()), marks
            elif key.isdigit() and 1 <= int(key) <= len(labels):
                cursor = int(key) - 1
                if marks is None:
                    return cursor, marks
            else:
                continue
            self._draw(prompt, labels, cursor, marks, hint, redraw=True)

    def choose_many(self, prompt, options, defaults=()):
        """Numbered multi-select ("1,3"); with arrow keys Space marks. Empty/Enter keeps the marks; returns options in order."""
        if self.key_fn is not None:
            _, marks = self._arrow_pick(prompt, list(options), 0, [option in defaults for option in options])
            self._after_answer()
            return [option for option, marked in zip(options, marks) if marked]
        while True:
            self.out(prompt)
            for number, option in enumerate(options, 1):
                self.out(f"  {number}) [{'x' if option in defaults else ' '}] {option}")
            hint = "tühi = märgitud jäävad, 0 = mitte ühtegi" if defaults else "tühi = mitte ühtegi"
            answer = self._read(f"Vali numbrid komadega ({hint}): ").strip()
            if not answer:
                self._after_answer()
                return [option for option in options if option in defaults]
            picked = self._parse_numbers(answer, len(options))
            if picked is None:
                self.out("  ! Sisesta numbrid vahemikust, eraldatud komaga")
                continue
            self._after_answer()
            return [options[index] for index in sorted(picked)]

    @staticmethod
    def _parse_numbers(answer, count):
        if answer == "0":
            return set()
        picked = set()
        for part in answer.split(","):
            part = part.strip()
            if not part.isdigit() or not 1 <= int(part) <= count:
                return None
            picked.add(int(part) - 1)
        return picked

    def choose_key(self, prompt, options, default):
        """Pick by a one-letter key (options: key -> label); Enter takes the default key."""
        if self.key_fn is not None:
            keys = list(options)
            index, _ = self._arrow_pick(prompt, [f"{key}) {label}" for key, label in options.items()], keys.index(default), hotkeys=keys)
            self._after_answer()
            return keys[index]
        while True:
            self.out(prompt)
            for key, label in options.items():
                self.out(f"  {key}) {label}")
            answer = self._read(f"Valik [{default}]: ").strip().lower() or default
            if answer in options:
                self._after_answer()
                return answer
            self.out(f"  ! Vali üks tähtedest: {', '.join(options)}")

    def choose_one(self, prompt, options, default_index=0):
        if self.key_fn is not None:
            index, _ = self._arrow_pick(prompt, list(options), default_index)
            self._after_answer()
            return options[index]
        while True:
            self.out(prompt)
            for number, option in enumerate(options, 1):
                self.out(f"  {number}) {option}")
            answer = self._read(f"Number [{default_index + 1}]: ").strip()
            if not answer:
                self._after_answer()
                return options[default_index]
            if answer.isdigit() and 1 <= int(answer) <= len(options):
                self._after_answer()
                return options[int(answer) - 1]
            self.out("  ! Sisesta number loendist")

    def confirm(self, prompt, default=True):
        hint = "J/e" if default else "j/E"
        while True:
            answer = self._read(f"{prompt} [{hint}]: ").strip().lower()
            if not answer:
                result = default
            elif answer in ("j", "jah", "y", "yes"):
                result = True
            elif answer in ("e", "ei", "n", "no"):
                result = False
            else:
                self.out("  ! Vasta j või e")
                continue
            self._after_answer()
            return result

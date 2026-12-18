"""Matrix-style rain: pure, seeded frame generation plus a small terminal player.

Frame generation never touches the terminal, so it is testable. The player writes ANSI sequences and always
restores the cursor and the screen, also on errors and Ctrl+C.
"""
import contextlib
import random
import shutil
import signal
import threading

GLYPHS = "01ABCDEFGHIJKLMNOPQRSTUVWXYZ23456789@#$%&*+=<>"
MIN_WIDTH, MIN_HEIGHT = 40, 12

# Levels: 0 empty, 1 dim, 2 mid, 3 head, 4 logo
_COLORS = {1: "\x1b[32m", 2: "\x1b[92m", 3: "\x1b[97m", 4: "\x1b[1;97m"}
RESET = "\x1b[0m"
HIDE_CURSOR, SHOW_CURSOR = "\x1b[?25l", "\x1b[?25h"
ENTER_ALT, LEAVE_ALT = "\x1b[?1049h", "\x1b[?1049l"
HOME, CLEAR = "\x1b[H", "\x1b[2J"


@contextlib.contextmanager
def signals_as_interrupt():
    """Turn SIGTERM and SIGHUP into KeyboardInterrupt while effects play, so the `finally` that restores the terminal runs."""
    if threading.current_thread() is not threading.main_thread():
        yield
        return

    def raise_interrupt(_signum, _frame):
        raise KeyboardInterrupt

    previous = {sig: signal.signal(sig, raise_interrupt) for sig in (signal.SIGTERM, signal.SIGHUP)}
    try:
        yield
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)


def effects_enabled(env, is_tty, no_effects_flag=False):
    """Effects only on a real color terminal; any opt-out wins."""
    if no_effects_flag or not is_tty:
        return False
    if env.get("NO_COLOR") or env.get("UUS_PROJEKT_NO_EFFECTS"):
        return False
    return env.get("TERM", "") not in ("", "dumb")


class Rain:
    """Falling columns of glyphs; each step moves every column down."""

    def __init__(self, width, height, seed=0):
        self.width, self.height = width, height
        self.rng = random.Random(seed)
        self.columns = [self._new_column(initial=True) for _ in range(width)]

    def _new_column(self, initial=False):
        top = -self.rng.randint(0, self.height) if initial else -self.rng.randint(0, max(1, self.height // 2))
        return {
            "head": top,
            "speed": self.rng.choice((1, 1, 2)),
            "length": self.rng.randint(4, max(5, self.height // 2)),
        }

    def step(self):
        for index, column in enumerate(self.columns):
            column["head"] += column["speed"]
            if column["head"] - column["length"] > self.height:
                self.columns[index] = self._new_column()

    def rows(self):
        """Return height rows of width cells (char, level); level 0 means empty."""
        grid = [[(" ", 0)] * self.width for _ in range(self.height)]
        for x, column in enumerate(self.columns):
            for offset in range(column["length"]):
                y = column["head"] - offset
                if 0 <= y < self.height:
                    level = 3 if offset == 0 else 2 if offset < column["length"] * 0.4 else 1
                    grid[y][x] = (self.rng.choice(GLYPHS), level)
        return grid


def compose(rows, logo, progress, seed=0):
    """Overlay the centered logo on rain rows; progress (0..1) is the fraction of logo characters revealed."""
    height, width = len(rows), len(rows[0])
    top = max(0, (height - len(logo)) // 2)
    cells = []
    for dy, line in enumerate(logo):
        left = max(0, (width - len(line)) // 2)
        for dx, char in enumerate(line):
            if char != " " and top + dy < height and left + dx < width:
                cells.append((top + dy, left + dx, char))
    order = random.Random(seed).sample(range(len(cells)), len(cells))
    reveal = set(order[: round(len(cells) * max(0.0, min(1.0, progress)))])
    out = [list(row) for row in rows]
    if reveal:
        # Clear the logo box (plus a one-cell margin) so the letters stay readable on top of the rain.
        for dy, line in enumerate(logo):
            left = max(0, (width - len(line)) // 2)
            for y in range(top + dy - 1, top + dy + 2):
                for x in range(left - 1, left + len(line) + 1):
                    if 0 <= y < height and 0 <= x < width:
                        out[y][x] = (" ", 0)
    for index, (y, x, char) in enumerate(cells):
        if index in reveal:
            out[y][x] = (char, 4)
    return out


def to_ansi(rows):
    """Render rows to one string: cursor home, colored cells, reset at the end of each row."""
    lines = []
    for row in rows:
        parts, current = [], 0
        for char, level in row:
            if level != current:
                parts.append(_COLORS.get(level, RESET) if level else RESET)
                current = level
            parts.append(char)
        parts.append(RESET)
        lines.append("".join(parts))
    return HOME + "\n".join(lines)


class Effects:
    """Intro, transition and outro. Does nothing when disabled or when the terminal is too small."""

    def __init__(self, enabled, out, size, sleep, seed=0, unicode_ok=True):
        width, height = size
        self.enabled = enabled and width >= MIN_WIDTH and height >= MIN_HEIGHT
        self.out, self.sleep, self.seed = out, sleep, seed
        self.width, self.height = width, height
        self.unicode_ok = unicode_ok

    def _play(self, frame_count, logo=None, delay=0.045, fade=False):
        rain = Rain(self.width, self.height, self.seed)
        with signals_as_interrupt():
            self._frames(rain, frame_count, logo, delay, fade)

    def _frames(self, rain, frame_count, logo, delay, fade):
        self.out(ENTER_ALT + HIDE_CURSOR + CLEAR)
        try:
            for index in range(frame_count):
                rain.step()
                rows = rain.rows()
                if fade:
                    keep = 1 - index / max(1, frame_count - 1)
                    rows = [[cell if rain.rng.random() < keep else (" ", 0) for cell in row] for row in rows]
                if logo:
                    rows = compose(rows, logo, index / max(1, frame_count - 1), self.seed)
                self.out(to_ansi(rows))
                self.sleep(delay)
        finally:
            self.out(RESET + SHOW_CURSOR + LEAVE_ALT)

    def intro(self, logo):
        if self.enabled:
            self._play(26, logo=logo)

    def transition(self):
        if self.enabled:
            self._play(8, delay=0.035, fade=True)

    def outro(self):
        if self.enabled:
            self._play(18, fade=True)


def terminal_size():
    """(columns, lines); (0, 0) when the size cannot be read (effects then stay off)."""
    size = shutil.get_terminal_size(fallback=(0, 0))
    return size.columns, size.lines

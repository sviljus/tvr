import unittest

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import logo, matrix


def make_effects(enabled=True, size=(80, 24), out=None, sleeps=None):
    out = out if out is not None else []
    sleeps = sleeps if sleeps is not None else []
    return matrix.Effects(enabled, out.append, size, sleeps.append, seed=1), out, sleeps


class EnabledTest(unittest.TestCase):
    def test_enabled_only_on_color_tty(self):
        self.assertTrue(matrix.effects_enabled({"TERM": "xterm-256color"}, True))
        self.assertFalse(matrix.effects_enabled({"TERM": "xterm"}, False))
        self.assertFalse(matrix.effects_enabled({"TERM": "xterm"}, True, no_effects_flag=True))
        self.assertFalse(matrix.effects_enabled({"TERM": "xterm", "NO_COLOR": "1"}, True))
        self.assertFalse(matrix.effects_enabled({"TERM": "xterm", "UUS_PROJEKT_NO_EFFECTS": "1"}, True))
        self.assertFalse(matrix.effects_enabled({"TERM": "dumb"}, True))
        self.assertFalse(matrix.effects_enabled({}, True))


class RainTest(unittest.TestCase):
    def test_rows_have_requested_size_and_known_levels(self):
        rain = matrix.Rain(40, 12, seed=3)
        for _ in range(30):
            rain.step()
            rows = rain.rows()
            self.assertEqual(len(rows), 12)
            self.assertTrue(all(len(row) == 40 for row in rows))
            for row in rows:
                for char, level in row:
                    self.assertIn(level, (0, 1, 2, 3))
                    self.assertTrue(level == 0 or char in matrix.GLYPHS)

    def test_same_seed_gives_same_frames(self):
        first, second = matrix.Rain(40, 12, seed=7), matrix.Rain(40, 12, seed=7)
        for _ in range(10):
            first.step(); second.step()
            self.assertEqual(first.rows(), second.rows())

    def test_columns_are_recycled_after_leaving_the_screen(self):
        rain = matrix.Rain(5, 6, seed=1)
        for _ in range(200):
            rain.step()
        self.assertTrue(all(column["head"] - column["length"] <= rain.height for column in rain.columns))

    def test_some_cells_are_lit_after_a_while(self):
        rain = matrix.Rain(40, 12, seed=2)
        for _ in range(20):
            rain.step()
        self.assertTrue(any(level for row in rain.rows() for _, level in row))


class ComposeTest(unittest.TestCase):
    def setUp(self):
        self.rows = [[(" ", 0)] * 80 for _ in range(24)]
        self.lines = logo.logo_lines()

    def count_logo(self, rows):
        return sum(1 for row in rows for _, level in row if level == 4)

    def test_progress_reveals_a_proportion_of_the_logo(self):
        total = self.count_logo(matrix.compose(self.rows, self.lines, 1.0))
        self.assertGreater(total, 20)
        self.assertEqual(self.count_logo(matrix.compose(self.rows, self.lines, 0.0)), 0)
        half = self.count_logo(matrix.compose(self.rows, self.lines, 0.5))
        self.assertTrue(abs(half - total / 2) <= 1)

    def test_logo_box_is_cleared_once_revealing_starts_and_untouched_before(self):
        noisy = [[("x", 1)] * 80 for _ in range(24)]
        before = matrix.compose(noisy, self.lines, 0.0)
        self.assertEqual(before, noisy)
        after = matrix.compose(noisy, self.lines, 0.5)
        blanks = sum(1 for row in after for char, level in row if (char, level) == (" ", 0))
        self.assertGreater(blanks, 40)
        self.assertEqual(after[0][0], ("x", 1))

    def test_progress_is_clamped(self):
        total = self.count_logo(matrix.compose(self.rows, self.lines, 1.0))
        self.assertEqual(self.count_logo(matrix.compose(self.rows, self.lines, 5)), total)
        self.assertEqual(self.count_logo(matrix.compose(self.rows, self.lines, -1)), 0)

    def test_reveal_is_deterministic_and_does_not_mutate_input(self):
        self.assertEqual(matrix.compose(self.rows, self.lines, 0.4, seed=2), matrix.compose(self.rows, self.lines, 0.4, seed=2))
        self.assertEqual(self.count_logo(self.rows), 0)

    def test_logo_larger_than_screen_is_clipped_without_error(self):
        small = [[(" ", 0)] * 10 for _ in range(3)]
        out = matrix.compose(small, self.lines, 1.0)
        self.assertEqual((len(out), len(out[0])), (3, 10))


class AnsiTest(unittest.TestCase):
    def test_to_ansi_has_home_colors_and_resets(self):
        text = matrix.to_ansi([[("A", 3), ("B", 1), (" ", 0)], [("C", 4), ("D", 2), ("E", 5)]])
        self.assertTrue(text.startswith(matrix.HOME))
        self.assertIn("\x1b[97mA", text)
        self.assertIn("\x1b[32mB", text)
        self.assertIn("\x1b[1;97mC", text)
        self.assertIn("\x1b[92mD", text)
        self.assertEqual(text.count("\n"), 1)
        self.assertTrue(all(line.endswith(matrix.RESET) for line in text.split("\n")))


class EffectsTest(unittest.TestCase):
    def test_disabled_effects_write_nothing(self):
        effects, out, sleeps = make_effects(enabled=False)
        effects.intro(logo.logo_lines()); effects.transition(); effects.outro()
        self.assertEqual((out, sleeps), ([], []))

    def test_too_small_terminal_disables_effects(self):
        effects, out, _ = make_effects(size=(20, 5))
        self.assertFalse(effects.enabled)
        effects.intro(logo.logo_lines())
        self.assertEqual(out, [])
        self.assertFalse(make_effects(size=(0, 0))[0].enabled)

    def test_intro_enters_and_leaves_alt_screen_and_reveals_the_logo(self):
        effects, out, sleeps = make_effects()
        effects.intro(logo.logo_lines())
        self.assertTrue(out[0].startswith(matrix.ENTER_ALT))
        self.assertIn(matrix.HIDE_CURSOR, out[0])
        self.assertTrue(out[-1].endswith(matrix.SHOW_CURSOR + matrix.LEAVE_ALT))
        self.assertEqual(len(sleeps), 26)
        self.assertIn("\x1b[1;97m", out[-2])

    def test_transition_and_outro_have_fixed_frame_counts(self):
        effects, out, sleeps = make_effects()
        effects.transition()
        self.assertEqual(len(sleeps), 8)
        effects.outro()
        self.assertEqual(len(sleeps), 8 + 18)

    def test_cursor_and_screen_restored_when_playback_fails(self):
        out = []

        def boom(_seconds):
            raise KeyboardInterrupt

        effects = matrix.Effects(True, out.append, (80, 24), boom, seed=1)
        with self.assertRaises(KeyboardInterrupt):
            effects.intro(logo.logo_lines())
        self.assertTrue(out[-1].endswith(matrix.SHOW_CURSOR + matrix.LEAVE_ALT))

    def test_sigterm_during_playback_restores_the_terminal_and_the_handlers(self):
        import signal
        out = []
        handlers = (signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP))

        def terminate(_seconds):
            signal.raise_signal(signal.SIGTERM)

        effects = matrix.Effects(True, out.append, (80, 24), terminate, seed=1)
        with self.assertRaises(KeyboardInterrupt):
            effects.intro(logo.logo_lines())
        self.assertTrue(out[-1].endswith(matrix.SHOW_CURSOR + matrix.LEAVE_ALT))
        self.assertEqual((signal.getsignal(signal.SIGTERM), signal.getsignal(signal.SIGHUP)), handlers)

    def test_signal_handling_is_skipped_off_the_main_thread(self):
        import threading
        seen = []

        def work():
            with matrix.signals_as_interrupt():
                seen.append("ran")

        thread = threading.Thread(target=work)
        thread.start()
        thread.join()
        self.assertEqual(seen, ["ran"])

    def test_terminal_size_returns_two_ints(self):
        columns, lines = matrix.terminal_size()
        self.assertIsInstance(columns, int)
        self.assertIsInstance(lines, int)


if __name__ == "__main__":
    unittest.main()

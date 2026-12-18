import os
import sys
import tempfile
import types
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import cli, config, matrix, permissions, prefs, secrets_store

XTERM = {"TERM": "xterm-256color"}


def run_main(argv, inputs=(), env=None, is_tty=False, size=(80, 24), **kwargs):
    out, writes, sleeps = [], [], []
    answers = iter(inputs)

    def read(_prompt):
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    with mock.patch.object(cli, "_write", writes.append):
        code = cli.main(argv, out=out.append, env=XTERM if env is None else env, is_tty=is_tty, size=size,
                        sleep=sleeps.append, input_fn=read, secret_fn=lambda _p: "", **kwargs)
    return code, out, writes, sleeps


class DemoTest(unittest.TestCase):
    def test_demo_with_effects_plays_intro_transition_and_outro(self):
        code, out, writes, sleeps = run_main(["--demo"], is_tty=True)
        self.assertEqual(code, 0)
        self.assertEqual(len(sleeps), 26 + 8 + 18)
        self.assertTrue(any(matrix.ENTER_ALT in chunk for chunk in writes))
        self.assertTrue(any("U U S" in line for line in out))

    def test_demo_without_effects_prints_only_the_static_logo(self):
        code, out, writes, sleeps = run_main(["--demo", "--no-effects"], is_tty=True)
        self.assertEqual((code, writes, sleeps), (0, [], []))
        self.assertTrue(any("█" in line or "#" in line for line in out))

    def test_demo_is_silent_on_plain_output_when_not_a_tty(self):
        code, out, writes, sleeps = run_main(["--demo"], is_tty=False)
        self.assertEqual((code, writes, sleeps), (0, [], []))

    def test_no_color_and_dumb_terminal_disable_effects(self):
        for env in ({"TERM": "xterm", "NO_COLOR": "1"}, {"TERM": "dumb"}):
            code, _, writes, sleeps = run_main(["--demo"], env=env, is_tty=True)
            self.assertEqual((code, writes, sleeps), (0, [], []), env)

    def test_small_terminal_disables_effects(self):
        _, _, writes, sleeps = run_main(["--demo"], is_tty=True, size=(30, 8))
        self.assertEqual((writes, sleeps), ([], []))

    def test_defaults_are_used_when_nothing_is_injected(self):
        out = []
        with mock.patch.dict(os.environ, {"TERM": "dumb"}):
            self.assertEqual(cli.main(["--demo"], out=out.append, sleep=lambda _s: None), 0)

    def test_ascii_logo_is_used_when_stdout_cannot_show_blocks(self):
        fake = types.SimpleNamespace(encoding="ascii", isatty=lambda: False)
        with mock.patch.object(cli.sys, "stdout", fake):
            args = cli._build_parser().parse_args(["--demo"])
            effects = cli._make_effects(args, lambda _t: None, {}, False, (80, 24), lambda _s: None)
        self.assertFalse(effects.unicode_ok)
        self.assertNotIn("█", "".join(cli.logo.logo_lines(effects.unicode_ok)))

    def test_write_flushes_to_stdout(self):
        fake = mock.Mock()
        with mock.patch.object(cli.sys, "stdout", fake):
            cli._write("x")
        fake.write.assert_called_once_with("x")
        fake.flush.assert_called_once()


class InterruptTest(unittest.TestCase):
    def test_ctrl_c_during_effects_is_a_clean_abort(self):
        def interrupt(_seconds):
            raise KeyboardInterrupt

        out = []
        code = cli.main(["--demo"], out=out.append, env=XTERM, is_tty=True, size=(80, 24), sleep=interrupt)
        self.assertEqual(code, 130)
        self.assertIn("Katkestatud, midagi ei kirjutatud.", out)

    def test_unexpected_os_error_outside_the_write_phase_is_a_clean_message(self):
        out = []
        with mock.patch.object(cli.flow, "run", side_effect=OSError(13, "Permission denied")):
            code = cli.main(["--no-effects"], out=out.append, env={}, is_tty=False, prefs_path="/x", token_base="/y", today="2026-10-28")
        self.assertEqual(code, 1)
        self.assertIn("VIGA: faili- või kaustatoiming ebaõnnestus: Permission denied", out)

    def test_ctrl_c_during_the_final_animation_does_not_claim_that_nothing_was_written(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "p")
            out, answers = [], iter(["huxley", "4", "m", folder, "m", "", "e", "j", "e", "e", "e"])
            with mock.patch.object(matrix.Effects, "outro", side_effect=KeyboardInterrupt):
                code = cli.main(["--no-effects"], out=out.append, env={}, is_tty=False, input_fn=lambda _p: next(answers),
                                prefs_path=os.path.join(tmp, "prefs.toml"), token_base=os.path.join(tmp, "h", ".minu_teadmised"),
                                today="2026-10-28")
            self.assertEqual(code, 0)
            self.assertFalse(any("midagi ei kirjutatud" in line for line in out))
            self.assertTrue(os.path.isfile(os.path.join(folder, config.METADATA_FILE)))


class InteractiveTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "huxley")
        self.paths = {"prefs_path": os.path.join(self.tmp.name, "prefs.toml"), "token_base": os.path.join(self.tmp.name, "h", ".minu_teadmised")}

    def test_end_to_end_with_effects_on_a_color_terminal(self):
        inputs = ["huxley", "4", "m", self.folder, "m", "", "e", "j", "e", "e", "e"]
        code, out, writes, sleeps = run_main([], inputs, is_tty=True, today="2026-10-28", **self.paths)
        self.assertEqual(code, 0, out)
        self.assertGreater(len(sleeps), 26)
        self.assertTrue(os.path.isfile(os.path.join(self.folder, config.METADATA_FILE)))

    def test_ctrl_d_gives_130_and_writes_nothing(self):
        code, out, _, _ = run_main(["--no-effects"], ["huxley"], **self.paths)
        self.assertEqual(code, 130)
        self.assertIn("Katkestatud, midagi ei kirjutatud.", out)
        self.assertFalse(os.path.exists(self.folder))

    def test_security_error_is_reported_without_a_traceback(self):
        os.makedirs(self.folder)
        real = os.path.join(self.tmp.name, "elsewhere")
        open(real, "w", encoding="utf-8").close()
        os.symlink(real, os.path.join(self.folder, config.METADATA_FILE))
        inputs = ["huxley", "4", "m", self.folder, "j", "", "e", "j"]
        code, out, _, _ = run_main(["--no-effects"], inputs, **self.paths)
        self.assertEqual(code, 1)
        self.assertTrue(any(line.startswith("VIGA: Sümbolviide") for line in out))

    def test_default_paths_come_from_the_helpers_not_the_real_home(self):
        with mock.patch.object(prefs, "default_path", return_value=self.paths["prefs_path"]), \
             mock.patch.object(secrets_store, "default_base", return_value=self.paths["token_base"]):
            code, out, _, _ = run_main(["--no-effects"], ["huxley"])
        self.assertEqual(code, 130)

    def test_default_today_is_an_iso_date(self):
        inputs = ["huxley", "4", "m", self.folder, "m", "", "e", "j", "e", "e", "e"]
        with mock.patch.object(prefs, "default_path", return_value=self.paths["prefs_path"]), \
             mock.patch.object(secrets_store, "default_base", return_value=self.paths["token_base"]):
            code, out, _, _ = run_main(["--no-effects"], inputs)
        self.assertEqual(code, 0, out)
        data = config.load(os.path.join(self.folder, config.METADATA_FILE))
        self.assertRegex(data["projekt"]["loodud"], r"^\d{4}-\d{2}-\d{2}$")


if __name__ == "__main__":
    unittest.main()


class KeyModeTest(unittest.TestCase):
    def test_a_tty_without_injected_input_uses_the_real_key_reader(self):
        from uus_projekt_lib import ui
        captured, real = {}, cli.Terminal

        def fake_terminal(**kwargs):
            captured.update(kwargs)
            return real(input_fn=lambda _p: (_ for _ in ()).throw(EOFError), out=lambda _t: None)

        with mock.patch.object(cli, "Terminal", fake_terminal), mock.patch.object(cli.sys.stdin, "isatty", return_value=True), \
             mock.patch.object(cli, "_write", lambda _t: None):
            code = cli.main([], out=lambda _t: None, env=XTERM, is_tty=True, size=(80, 24), sleep=lambda _s: None)
        self.assertEqual(code, 130)
        self.assertIs(captured["key_fn"], ui.read_key)
        self.assertIs(captured["key_scope"], ui.cbreak_mode)
        self.assertEqual(captured["width"], 80)

    def test_without_a_tty_there_is_no_key_reader(self):
        captured, real = {}, cli.Terminal

        def fake_terminal(**kwargs):
            captured.update(kwargs)
            return real(input_fn=lambda _p: (_ for _ in ()).throw(EOFError), out=lambda _t: None)

        with mock.patch.object(cli, "Terminal", fake_terminal):
            cli.main(["--no-effects"], out=lambda _t: None, env={}, is_tty=False, size=(80, 24))
        self.assertNotIn("key_fn", captured)

    def test_no_effects_also_turns_the_arrow_menus_off(self):
        captured, real = {}, cli.Terminal

        def fake_terminal(**kwargs):
            captured.update(kwargs)
            return real(input_fn=lambda _p: (_ for _ in ()).throw(EOFError), out=lambda _t: None)

        with mock.patch.object(cli, "Terminal", fake_terminal), mock.patch.object(cli.sys.stdin, "isatty", return_value=True):
            cli.main(["--no-effects"], out=lambda _t: None, env=XTERM, is_tty=True, size=(80, 24))
        self.assertNotIn("key_fn", captured)

    def test_an_injected_key_function_is_used_as_given(self):
        out = []
        answers = iter(["huxley"])
        code = cli.main(["--no-effects"], out=out.append, env={}, is_tty=False, input_fn=lambda _p: next(answers),
                        key_fn=lambda: (_ for _ in ()).throw(EOFError))
        self.assertEqual(code, 130)

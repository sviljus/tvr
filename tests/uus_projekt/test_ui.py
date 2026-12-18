import unittest

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib.secret import Saladus
from uus_projekt_lib.ui import Aborted, Terminal


class FakeEffects:
    def __init__(self):
        self.transitions = 0

    def transition(self):
        self.transitions += 1


def terminal(inputs=(), secrets=(), effects=None):
    answers, hidden, out = iter(inputs), iter(secrets), []

    def read(prompt):
        out.append(prompt)
        try:
            return next(answers)
        except StopIteration:
            raise EOFError from None

    def read_secret(prompt):
        out.append(prompt)
        try:
            return next(hidden)
        except StopIteration:
            raise EOFError from None

    return Terminal(input_fn=read, secret_fn=read_secret, out=out.append, effects=effects), out


class AskTest(unittest.TestCase):
    def test_default_is_used_on_empty_answer(self):
        term, _ = terminal([""])
        self.assertEqual(term.ask("Nimi", "huxley"), "huxley")

    def test_empty_without_default_reprompts(self):
        term, out = terminal(["", "  ", "x"])
        self.assertEqual(term.ask("Nimi"), "x")
        self.assertEqual(sum("tohi olla tühi" in line for line in out), 2)

    def test_validator_error_reprompts_until_valid(self):
        term, out = terminal(["bad", "good"])
        self.assertEqual(term.ask("X", None, lambda t: None if t == "good" else "vale"), "good")
        self.assertIn("  ! vale", out)

    def test_eof_and_ctrl_c_abort(self):
        for error in (EOFError, KeyboardInterrupt):
            def read(_prompt, error=error):
                raise error
            with self.assertRaises(Aborted):
                Terminal(input_fn=read, out=lambda _t: None).ask("X")

    def test_transition_effect_runs_after_each_valid_answer_only(self):
        effects = FakeEffects()
        term, _ = terminal(["", "ok"], effects=effects)
        term.ask("X")
        self.assertEqual(effects.transitions, 1)

    def test_too_long_answer_is_refused_and_reprompts(self):
        term, out = terminal(["x" * 1025, "ok"])
        self.assertEqual(term.ask("X"), "ok")
        self.assertTrue(any("liiga pikk" in line for line in out))
        term, _ = terminal(["x" * 1024])
        self.assertEqual(len(term.ask("X")), 1024)

    def test_say_prints(self):
        term, out = terminal()
        term.say("tere")
        self.assertEqual(out, ["tere"])


class SecretTest(unittest.TestCase):
    def test_empty_answer_returns_none(self):
        term, _ = terminal(secrets=[""])
        self.assertIsNone(term.ask_secret("Token"))

    def test_value_returned_as_saladus_and_never_echoed(self):
        term, out = terminal(secrets=["  top-secret-value  "])
        secret = term.ask_secret("Token")
        self.assertIsInstance(secret, Saladus)
        self.assertEqual(secret.reveal(), "top-secret-value")
        self.assertNotIn("top-secret-value", "\n".join(out))

    def test_control_characters_reprompt(self):
        term, out = terminal(secrets=["a\tb", "ok-value"])
        self.assertEqual(term.ask_secret("Token").reveal(), "ok-value")
        self.assertTrue(any("juhtmärke" in line for line in out))

    def test_abort_on_eof_and_ctrl_c(self):
        for error in (EOFError, KeyboardInterrupt):
            def hidden(_prompt, error=error):
                raise error
            with self.assertRaises(Aborted):
                Terminal(secret_fn=hidden, out=lambda _t: None).ask_secret("Token")

    def test_transition_after_skip_and_after_value(self):
        effects = FakeEffects()
        term, _ = terminal(secrets=["", "v-1"], effects=effects)
        term.ask_secret("A"); term.ask_secret("B")
        self.assertEqual(effects.transitions, 2)


class ChooseTest(unittest.TestCase):
    OPTIONS = ["A", "B", "C"]

    def test_many_valid_sorted_deduplicated(self):
        term, _ = terminal(["3, 1,1"])
        self.assertEqual(term.choose_many("Vali", self.OPTIONS), ["A", "C"])

    def test_many_empty_means_none(self):
        term, _ = terminal([""])
        self.assertEqual(term.choose_many("Vali", self.OPTIONS), [])

    def test_many_invalid_reprompts(self):
        for bad in ("4", "a", "1,x", "1,,2", "-1", "01x"):
            with self.subTest(bad=bad):
                term, out = terminal([bad, "2"])
                self.assertEqual(term.choose_many("Vali", self.OPTIONS), ["B"])
                self.assertTrue(any("vahemikust" in line for line in out))

    def test_many_defaults_are_marked_kept_on_empty_and_cleared_by_zero(self):
        term, out = terminal([""])
        self.assertEqual(term.choose_many("Vali", self.OPTIONS, ["B", "C"]), ["B", "C"])
        self.assertIn("  2) [x] B", out)
        self.assertIn("  1) [ ] A", out)
        self.assertTrue(any("0 = mitte ühtegi" in line for line in out))
        term, _ = terminal(["0"])
        self.assertEqual(term.choose_many("Vali", self.OPTIONS, ["B"]), [])
        term, _ = terminal(["1"])
        self.assertEqual(term.choose_many("Vali", self.OPTIONS, ["B"]), ["A"])

    def test_one_default_valid_and_invalid(self):
        term, _ = terminal([""])
        self.assertEqual(term.choose_one("Vali", self.OPTIONS, 1), "B")
        term, _ = terminal(["3"])
        self.assertEqual(term.choose_one("Vali", self.OPTIONS), "C")
        for bad in ("0", "9", "x", "1.5"):
            with self.subTest(bad=bad):
                term, out = terminal([bad, "1"])
                self.assertEqual(term.choose_one("Vali", self.OPTIONS), "A")
                self.assertTrue(any("number" in line for line in out))

    def test_confirm_variants(self):
        for answer, default, expected in (("", True, True), ("", False, False), ("j", False, True), ("JAH", False, True),
                                          ("y", False, True), ("e", True, False), ("ei", True, False), ("n", True, False)):
            with self.subTest(answer=answer, default=default):
                term, _ = terminal([answer])
                self.assertEqual(term.confirm("Kas?", default), expected)

    def test_confirm_garbage_reprompts(self):
        term, out = terminal(["maybe", "j"])
        self.assertTrue(term.confirm("Kas?"))
        self.assertTrue(any("Vasta j või e" in line for line in out))

    def test_choosing_triggers_the_transition_effect(self):
        effects = FakeEffects()
        term, _ = terminal(["1", "", "j"], effects=effects)
        term.choose_many("a", ["x"]); term.choose_one("b", ["x"]); term.confirm("c")
        self.assertEqual(effects.transitions, 3)



class KeyTerminal:
    """A Terminal driven by scripted key names, as the arrow-key mode reads them."""

    def __init__(self, keys, effects=None):
        self.out = []
        keys = iter(keys)

        def key_fn():
            try:
                return next(keys)
            except StopIteration:
                raise EOFError from None

        self.term = Terminal(input_fn=lambda p: 1 / 0, out=self.out.append, effects=effects, key_fn=key_fn)

    @property
    def text(self):
        return "\n".join(self.out)


class ArrowKeysTest(unittest.TestCase):
    def test_choose_one_down_down_enter(self):
        k = KeyTerminal(["down", "down", "enter"])
        self.assertEqual(k.term.choose_one("Vali", ["a", "b", "c"]), "c")

    def test_cursor_wraps_both_ways(self):
        self.assertEqual(KeyTerminal(["up", "enter"]).term.choose_one("Vali", ["a", "b", "c"]), "c")
        self.assertEqual(KeyTerminal(["down", "enter"]).term.choose_one("Vali", ["a", "b", "c"], 2), "a")

    def test_enter_takes_the_default_and_a_digit_picks_at_once(self):
        self.assertEqual(KeyTerminal(["enter"]).term.choose_one("Vali", ["a", "b"], 1), "b")
        self.assertEqual(KeyTerminal(["2"]).term.choose_one("Vali", ["a", "b", "c"]), "b")

    def test_unknown_keys_and_out_of_range_digits_are_ignored(self):
        self.assertEqual(KeyTerminal(["x", "9", "other", "esc", "enter"]).term.choose_one("Vali", ["a", "b"]), "a")

    def test_menu_redraws_in_place_with_the_cursor_marked(self):
        k = KeyTerminal(["down", "enter"])
        k.term.choose_one("Vali", ["a", "b"])
        self.assertIn("\x1b[3F", k.text)
        self.assertIn("\x1b[7m› b\x1b[0m", k.text)

    def test_choose_many_space_toggles_and_enter_confirms(self):
        k = KeyTerminal([" ", "down", "down", " ", "enter"])
        self.assertEqual(k.term.choose_many("Vali", ["a", "b", "c"]), ["a", "c"])

    def test_choose_many_keeps_default_marks_and_can_unmark(self):
        self.assertEqual(KeyTerminal(["enter"]).term.choose_many("Vali", ["a", "b"], ["b"]), ["b"])
        self.assertEqual(KeyTerminal([" ", "enter"]).term.choose_many("Vali", ["a", "b"], ["a"]), [])

    def test_choose_many_digit_moves_the_cursor_only(self):
        self.assertEqual(KeyTerminal(["2", " ", "enter"]).term.choose_many("Vali", ["a", "b"]), ["b"])

    def test_choose_key_hotkey_selects_and_enter_takes_the_default(self):
        options = {"j": "jah", "m": "muuda", "e": "ei"}
        self.assertEqual(KeyTerminal(["M"]).term.choose_key("Mis?", options, "j"), "m")
        self.assertEqual(KeyTerminal(["enter"]).term.choose_key("Mis?", options, "e"), "e")
        self.assertEqual(KeyTerminal(["down", "enter"]).term.choose_key("Mis?", options, "j"), "m")

    def test_eof_key_and_exhausted_input_abort(self):
        for keys in (["eof"], []):
            with self.assertRaises(Aborted):
                KeyTerminal(keys).term.choose_one("Vali", ["a"])

    def test_ctrl_c_aborts(self):
        term = Terminal(input_fn=input, out=lambda _t: None, key_fn=lambda: (_ for _ in ()).throw(KeyboardInterrupt))
        with self.assertRaises(Aborted):
            term.choose_one("Vali", ["a"])

    def test_the_transition_plays_after_a_choice(self):
        effects = FakeEffects()
        KeyTerminal(["enter"], effects).term.choose_one("Vali", ["a"])
        self.assertEqual(effects.transitions, 1)


class NumberedChooseKeyTest(unittest.TestCase):
    def test_default_invalid_and_valid_answers(self):
        options = {"j": "jah", "e": "ei"}
        term, out = terminal([""])
        self.assertEqual(term.choose_key("Mis?", options, "j"), "j")
        term, out = terminal(["x", "E"])
        self.assertEqual(term.choose_key("Mis?", options, "j"), "e")
        self.assertTrue(any("Vali üks tähtedest" in line for line in out))


class PageTest(unittest.TestCase):
    def test_plain_page_has_header_and_remembered_answers_without_escape_codes(self):
        term, out = terminal()
        term.fact("Projekt", "huxley")
        term.page(2, 4, "Repo")
        text = "\n".join(out)
        self.assertIn("HUXLEY ▸ UUS PROJEKT   samm 2/4   REPO", text)
        self.assertIn("Projekt   huxley", text)
        self.assertNotIn("\x1b", text)

    def test_first_page_has_no_answers_block(self):
        term, out = terminal()
        term.page(1, 4, "Nimi")
        self.assertEqual(sum(line.startswith("─") for line in out), 1)

    def test_live_page_clears_the_screen_and_uses_color(self):
        effects = FakeEffects()
        effects.enabled = True
        term, out = terminal(effects=effects)
        term.fact("Projekt", "huxley")
        term.page(1, 4, "Nimi")
        self.assertEqual(out[0], "\x1b[2J\x1b[H")
        self.assertTrue(any("\x1b[32;1m" in line for line in out))



class WidthAndScopeTest(unittest.TestCase):
    def test_long_lines_are_cut_to_the_width_so_the_cursor_move_stays_exact(self):
        out = []
        keys = iter(["enter"])
        term = Terminal(input_fn=input, out=out.append, key_fn=lambda: next(keys), width=20)
        term.choose_one("A very long question that cannot fit", ["x" * 50, "short"])
        self.assertTrue(all(len(line.replace("\x1b[2K", "").replace("\x1b[7m", "").replace("\x1b[0m", "")) <= 19 for line in out))
        self.assertNotIn("\x1b[2m", out[0])                       # the hint is dropped when it does not fit

    def test_the_hint_stays_when_it_fits(self):
        out = []
        term = Terminal(input_fn=input, out=out.append, key_fn=lambda: "enter", width=120)
        term.choose_one("Vali", ["a"])
        self.assertIn("\x1b[2m", out[0])

    def test_the_key_scope_wraps_the_whole_menu(self):
        events = []

        class Scope:
            def __enter__(self):
                events.append("enter")

            def __exit__(self, *exc):
                events.append("exit")

        keys = iter(["down", "enter"])
        term = Terminal(input_fn=input, out=lambda _t: None, key_fn=lambda: events.append("key") or next(keys), key_scope=Scope)
        term.choose_one("Vali", ["a", "b"])
        self.assertEqual(events, ["enter", "key", "key", "exit"])


class DecodeEscapeTest(unittest.TestCase):
    @staticmethod
    def decode(data):
        from uus_projekt_lib.ui import decode_escape
        chunks = iter([bytes([b]) for b in data])
        return decode_escape(lambda: next(chunks, None)), list(chunks)

    def test_plain_and_application_mode_arrows(self):
        self.assertEqual(self.decode(b"[A"), ("up", []))
        self.assertEqual(self.decode(b"[B"), ("down", []))
        self.assertEqual(self.decode(b"OA"), ("up", []))
        self.assertEqual(self.decode(b"OB"), ("down", []))

    def test_a_lone_escape_is_esc(self):
        self.assertEqual(self.decode(b""), ("esc", []))

    def test_modifier_arrow_is_consumed_completely(self):
        self.assertEqual(self.decode(b"[1;3A"), ("other", []))
        self.assertEqual(self.decode(b"[1;5B"), ("other", []))

    def test_other_sequences_are_one_other_key(self):
        for data in (b"[C", b"[H", b"[3~", b"OP", b"[15~", b"x", b"[", b"[1;"):
            self.assertEqual(self.decode(data)[0], "other", data)

    def test_ss3_with_nothing_after_it_is_other(self):
        self.assertEqual(self.decode(b"O"), ("other", []))


if __name__ == "__main__":
    unittest.main()

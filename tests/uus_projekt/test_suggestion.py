import os
import tempfile
import unittest

from _setup import SCRIPTS  # noqa: F401
from test_flow import Harness, read_text
from test_cli_main import run_main
from uus_projekt_lib import cli, config, flow, permissions, prefs
from uus_projekt_lib.ui import Terminal

NO_LOOKUP = lambda kind: None  # noqa: E731


def make(test, inputs, secrets=()):
    h = Harness(test, inputs, secrets, auto=False)
    h.folder = os.path.join(h.tmp.name, "code", "huxley")
    prefs.save(h.prefs_path, {"projektide_kaust": os.path.join(h.tmp.name, "code")})
    return h


class SuggestionScreenTest(unittest.TestCase):
    def test_e_aborts_and_writes_nothing(self):
        h = make(self, ["huxley", "4", "p", "e"])
        self.assertEqual(h.run(), 1)
        self.assertIn("Katkestatud, midagi ei kirjutatud.", h.text)
        self.assertFalse(os.path.exists(h.folder))

    def test_j_writes_without_a_final_confirmation(self):
        h = make(self, ["huxley", "4", "p", "j"])
        self.assertEqual(h.run(), 0, h.text)
        self.assertNotIn("Kirjuta failid?", h.text)
        self.assertTrue(os.path.isfile(os.path.join(h.folder, config.METADATA_FILE)))

    def test_m_goes_step_by_step_and_still_confirms(self):
        h = make(self, ["huxley", "4", "p", "m", "", "e", "j"])
        self.assertEqual(h.run(), 0, h.text)
        self.assertIn("Kirjuta failid?", h.text)

    def test_the_screen_shows_the_answers_so_far(self):
        h = make(self, ["huxley", "4", "p", "e"])
        h.run()
        self.assertIn("  Projekt   huxley", h.text)
        self.assertIn("  Repo      pole veel", h.text)
        self.assertIn("  Kaust     ", h.text)

    def test_declined_update_of_an_existing_file_stops_before_the_suggestion(self):
        first = make(self, ["huxley", "4", "p", "j"])
        first.run()
        second = Harness(self, ["huxley", "4", "p", "e"], auto=False)
        second.prefs_path, second.base = first.prefs_path, first.base
        self.assertEqual(second.run(), 1)
        self.assertNotIn("Kuidas edasi?", second.text)

    def test_existing_repos_are_kept_and_the_same_url_is_not_added_twice(self):
        first = make(self, ["huxley", "1", "sviljus", "1", "", "k", "p", "j"])
        first.run()
        second = Harness(self, ["huxley", "1", "1", "", "k", "p", "j", "j"], auto=False, lookup=lambda k: "sviljus")
        second.prefs_path, second.base, second.folder = first.prefs_path, first.base, first.folder
        self.assertEqual(second.run(), 0, second.text)
        self.assertEqual(len(config.load(os.path.join(first.folder, config.METADATA_FILE))["repo"]), 1)


class FolderChoiceTest(unittest.TestCase):
    def test_repo_named_folder_is_offered_only_when_the_name_differs(self):
        same = make(self, ["huxley", "1", "u", "1", "", "k", "p", "e"])
        same.run()
        self.assertNotIn("repo nimega", same.text)
        other = make(self, ["huxley", "1", "u", "1", "tool", "k", "r", "e"])
        other.run()
        self.assertIn("repo nimega", other.text)
        self.assertIn(os.path.join("code", "tool"), other.text.replace("~", ""))

    def test_any_folder_can_be_typed(self):
        h = make(self, ["huxley", "4", "m", "{folder}", "j"])
        self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(os.path.isfile(os.path.join(h.folder, config.METADATA_FILE)))


class DefaultsModeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.prefs = os.path.join(self.tmp.name, "prefs.toml")
        self.base = os.path.join(self.tmp.name, "h", ".minu_teadmised")
        prefs.save(self.prefs, {"projektide_kaust": os.path.join(self.tmp.name, "code")})
        self.out = []
        self.term = Terminal(input_fn=self._no_input, out=self.out.append)

    @staticmethod
    def _no_input(prompt):
        raise AssertionError(f"defaults mode must not ask: {prompt}")

    def run_defaults(self, name, folder=None):
        return flow.run_defaults(self.term, self.prefs, self.base, "2026-10-28", name, folder)

    def test_name_only_uses_the_remembered_base_folder(self):
        self.assertEqual(self.run_defaults("huxley"), 0, self.out)
        self.assertTrue(os.path.isfile(os.path.join(self.tmp.name, "code", "huxley", config.METADATA_FILE)))

    def test_explicit_folder(self):
        folder = os.path.join(self.tmp.name, "elsewhere")
        self.assertEqual(self.run_defaults("huxley", folder), 0, self.out)
        self.assertTrue(os.path.isfile(os.path.join(folder, config.METADATA_FILE)))

    def test_rerun_keeps_existing_data(self):
        self.run_defaults("huxley")
        path = os.path.join(self.tmp.name, "code", "huxley", config.METADATA_FILE)
        before = read_text(path)
        self.assertEqual(self.run_defaults("huxley"), 0, self.out)
        self.assertEqual(read_text(path), before)

    def test_bad_name_and_bad_folder_are_refused_before_writing(self):
        self.assertEqual(self.run_defaults("Bad Name"), 1)
        self.assertEqual(self.run_defaults("huxley", "relative/path"), 1)
        self.assertTrue(any(line.startswith("VIGA:") for line in self.out))
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "code")))

    def test_unreadable_existing_file_is_never_overwritten(self):
        folder = os.path.join(self.tmp.name, "code", "huxley")
        os.makedirs(folder)
        path = os.path.join(folder, config.METADATA_FILE)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("not = [valid")
        self.assertEqual(self.run_defaults("huxley"), 1)
        self.assertEqual(read_text(path), "not = [valid")
        self.assertTrue(any("ei kirjuta seda üle" in line for line in self.out))

    def test_invalid_existing_repo_entries_are_never_dropped_silently(self):
        folder = os.path.join(self.tmp.name, "code", "huxley")
        os.makedirs(folder)
        path = os.path.join(folder, config.METADATA_FILE)
        text = '[projekt]\nnimi = "huxley"\nkaust = "x"\n\n[[repo]]\nnimi = "r"\n'
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        self.assertEqual(self.run_defaults("huxley"), 1)
        self.assertEqual(read_text(path), text)
        self.assertTrue(any("vigast repo kirjet" in line and line.startswith("VIGA:") for line in self.out), self.out)
        self.assertTrue(any("ei kustuta kirjeid vaikselt" in line for line in self.out))

    def test_a_validly_shaped_access_with_a_non_type_name_is_never_dropped_silently(self):
        folder = os.path.join(self.tmp.name, "code", "huxley")
        os.makedirs(folder)
        path = os.path.join(folder, config.METADATA_FILE)
        text = ('[projekt]\nnimi = "huxley"\nkaust = "x"\n\n[ligipaas.jira-test]\ntyyp = "jira"\nurl = "https://j.example.org"\n'
                'kasutus = "x"\ntoken_viide = "fail:~/.minu_teadmised/huxley/tokenid#jira-test"\n')
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        self.assertEqual(self.run_defaults("huxley"), 1)
        self.assertEqual(read_text(path), text)
        self.assertTrue(any(line.startswith("VIGA:") and "1 ligipääsu kirjet jäetakse välja" in line for line in self.out), self.out)
        self.assertTrue(any("ei kustuta kirjeid vaikselt" in line for line in self.out))

    def test_bad_preferences_warn_and_continue(self):
        with open(self.prefs, "w", encoding="utf-8") as handle:
            handle.write("not valid toml [")
        self.assertEqual(self.run_defaults("huxley", os.path.join(self.tmp.name, "f")), 0)
        self.assertTrue(any(line.startswith("HOIATUS:") for line in self.out))

    def test_symlinked_metadata_is_refused(self):
        folder = os.path.join(self.tmp.name, "code", "huxley")
        os.makedirs(folder)
        os.symlink(os.path.join(self.tmp.name, "x"), os.path.join(folder, config.METADATA_FILE))
        with self.assertRaises(permissions.SecurityError):
            self.run_defaults("huxley")


class CliFlagsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.paths = {"prefs_path": os.path.join(self.tmp.name, "prefs.toml"), "token_base": os.path.join(self.tmp.name, "h", ".minu_teadmised")}

    def test_vaikimisi_with_name_and_folder_needs_no_input(self):
        folder = os.path.join(self.tmp.name, "p")
        code, out, _, _ = run_main(["--no-effects", "--vaikimisi", "--nimi", "huxley", "--kaust", folder], today="2026-10-28", **self.paths)
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(folder, config.METADATA_FILE)))

    def test_flags_without_each_other_are_usage_errors(self):
        for argv in (["--vaikimisi"], ["--nimi", "x"], ["--kaust", "/tmp/x"]):
            with self.assertRaises(SystemExit) as caught:
                run_main(["--no-effects", *argv], **self.paths)
            self.assertEqual(caught.exception.code, 2)


class ReviewFixesTest(unittest.TestCase):
    def test_relative_preferred_base_folder_is_refused_and_asked_again(self):
        h = Harness(self, ["huxley", "4", "p", "{folder}", "j"], auto=False)
        prefs.save(h.prefs_path, {"projektide_kaust": "rel/dir"})
        self.assertEqual(h.run(), 0, h.text)
        self.assertIn("eelistatud kaust ei sobi", h.text)
        self.assertFalse(os.path.exists("rel/dir"))

    def test_defaults_mode_refuses_to_rename_an_existing_project(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        paths = {"prefs_path": os.path.join(tmp.name, "p.toml"), "token_base": os.path.join(tmp.name, "h", ".minu_teadmised")}
        folder = os.path.join(tmp.name, "proj")
        self.assertEqual(run_main(["--no-effects", "--vaikimisi", "--nimi", "d", "--kaust", folder], today="2026-10-28", **paths)[0], 0)
        path = os.path.join(folder, config.METADATA_FILE)
        before = read_text(path)
        code, out, _, _ = run_main(["--no-effects", "--vaikimisi", "--nimi", "e", "--kaust", folder], today="2026-10-28", **paths)
        self.assertEqual(code, 1)
        self.assertTrue(any("ei nimeta seda ümber" in line for line in out))
        self.assertEqual(read_text(path), before)

    def test_token_shaped_gitlab_host_is_refused_on_the_spot(self):
        h = make(self, ["huxley", "2", "3", "glpat-abcdefghijklmnopqrstu", "git.x.ee", "me", "1", "", "k", "p", "e"])
        h.run()
        self.assertIn("näeb välja nagu token", h.text)
        self.assertNotIn("git@glpat", h.text)

    def test_new_work_repo_next_to_an_existing_one_gets_a_free_remote(self):
        first = make(self, ["huxley", "1", "me", "1", "", "k", "p", "j"])
        first.run()
        second = Harness(self, ["huxley", "1", "2", "acme", "", "k", "p", "j", "j"], auto=False, lookup=lambda k: "me")
        second.prefs_path, second.base, second.folder = first.prefs_path, first.base, first.folder
        self.assertEqual(second.run(), 0, second.text)
        repos = config.load(os.path.join(first.folder, config.METADATA_FILE))["repo"]
        self.assertEqual([r["remote"] for r in repos], ["origin", "github"])
        self.assertEqual(len({r["nimi"] for r in repos}), 2)

    def test_unhashable_subfolder_is_a_validation_error_not_a_crash(self):
        data = {"projekt": {"nimi": "a", "kaust": "/x", "loodud": "2026-10-28"},
                "repo": [{"nimi": "a", "url": "https://h/x", "alamkaust": ["a"], "remote": "o"}]}
        self.assertTrue(config.validate(data))

    def test_warnings_appear_after_the_first_page_clear(self):
        h = Harness(self, ["huxley", "4", "p", "e"], auto=False)
        with open(h.prefs_path, "w", encoding="utf-8") as handle:
            handle.write("not valid [")
        h.run()
        self.assertLess(h.text.index("HUXLEY ▸ UUS PROJEKT   samm 1/4"), h.text.index("HOIATUS:"))

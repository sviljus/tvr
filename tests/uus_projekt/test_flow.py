import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import cli, config, flow, permissions, prefs, secrets_store
from uus_projekt_lib.ui import Aborted, Terminal

SECRETS = {"github": "gh-secret-value-1", "gitlab": "gl-secret-value-2", "confluence": "cf-secret-value-3"}


def read_text(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


AUTO_ANSWERS = {
    "Milline on töörepo?": "4",              # no repo yet: the old scenarios ask for repos in the manual path
    "Kuhu kohalikku kausta projekt tuleb?": "m",
    "Kuidas edasi?": "m",                    # step by step
}


AUTO_PROMPTS = {"Klooni repod": "e", "Kopeeri harness": "e", "Kontrolli ligipääse": "e", "Käivita claude": "e"}    # stage 3 and 4 questions: older scenarios decline them


class Harness:
    """Runs flow.run with scripted answers in a temp dir; collects output and paths.

    With auto=True the three new screens (work repo, folder choice, suggestion) answer themselves so that the older
    scenarios keep describing the step-by-step path; new tests pass auto=False and script every answer.
    """

    def __init__(self, test, inputs, secrets=(), auto=True, lookup=None, decline_setup=True):
        self.tmp = tempfile.TemporaryDirectory()
        test.addCleanup(self.tmp.cleanup)
        root = self.tmp.name
        self.folder = os.path.join(root, "code", "huxley")
        self.prefs_path = os.path.join(root, ".uus_projekt.toml")
        self.base = os.path.join(root, "home", ".minu_teadmised")
        # The default base folder points into the temp dir, so no scenario can ever write into the real ~/code.
        prefs.save(self.prefs_path, {"projektide_kaust": os.path.join(root, "code")})
        self.out = []
        self.lookup = lookup or (lambda kind: None)
        self.services = None
        answers, hidden = iter(inputs), iter(secrets)

        def question():
            return next((line for line in reversed(self.out) if line and not line.startswith(("  ", "\x1b"))), "")

        def read(prompt):
            asked = question()
            self.out.append(prompt)
            if auto and asked in AUTO_ANSWERS:
                return AUTO_ANSWERS[asked]
            if decline_setup and prompt.startswith(tuple(AUTO_PROMPTS)):
                return next(answer for start, answer in AUTO_PROMPTS.items() if prompt.startswith(start))
            try:
                return next(answers).replace("{folder}", self.folder)
            except StopIteration:
                raise EOFError from None

        def read_secret(prompt):
            self.out.append(prompt)
            try:
                return next(hidden)
            except StopIteration:
                raise EOFError from None

        self.term = Terminal(input_fn=read, secret_fn=read_secret, out=self.out.append)

    def run(self):
        return flow.run(self.term, self.prefs_path, self.base, "2026-10-28", self.lookup, services=self.services)

    @property
    def text(self):
        return "\n".join(self.out)


FULL_INPUTS = [
    "huxley", "{folder}",
    "1,2,3,4",
    "",                                  # GitHub API URL (default)
    "2",                                 # GitLab host: gitlab.sise.envir.ee
    "https://wiki.example.ee",           # Confluence
    "https://jira.example.ee",           # Jira
    "j", "git@github.com:sviljus/huxley.git", "", "", "", "",   # repo: name, subfolder, remote, type defaults
    "e",                                 # no more repos
    "j",                                 # write files
]
FULL_SECRETS = [SECRETS["github"], SECRETS["gitlab"], SECRETS["confluence"], ""]


class FullRunTest(unittest.TestCase):
    def setUp(self):
        self.h = Harness(self, FULL_INPUTS, FULL_SECRETS)
        self.code = self.h.run()

    def test_exit_code_ok_and_checks_pass(self):
        self.assertEqual(self.code, 0, self.h.text)
        errors, _ = cli.check_project(self.h.folder)
        self.assertEqual(errors, [])

    def test_metadata_is_valid_and_complete(self):
        data = config.load(os.path.join(self.h.folder, config.METADATA_FILE))
        self.assertEqual(config.validate(data), [])
        self.assertEqual(data["projekt"], {"nimi": "huxley", "kaust": self.h.folder, "loodud": "2026-10-28"})
        self.assertEqual(sorted(data["ligipaas"]), ["confluence", "github", "gitlab", "jira"])
        self.assertEqual(data["ligipaas"]["github"]["url"], "https://api.github.com")
        self.assertEqual(data["ligipaas"]["gitlab"]["url"], "https://gitlab.sise.envir.ee")
        self.assertEqual(data["repo"], [{"nimi": "huxley", "url": "git@github.com:sviljus/huxley.git", "alamkaust": "huxley",
                                         "remote": "origin", "tyyp": "github"}])

    def test_tokens_saved_only_for_given_values_and_never_in_metadata(self):
        for key in ("github", "gitlab", "confluence"):
            self.assertEqual(secrets_store.load_token(self.h.base, "huxley", key).reveal(), SECRETS[key])
        with self.assertRaises(KeyError):
            secrets_store.load_token(self.h.base, "huxley", "jira")
        with open(os.path.join(self.h.folder, config.METADATA_FILE), encoding="utf-8") as handle:
            metadata_text = handle.read()
        for value in SECRETS.values():
            self.assertNotIn(value, metadata_text)

    def test_no_token_value_in_any_output(self):
        for value in SECRETS.values():
            self.assertNotIn(value, self.h.text)

    def test_gitignore_and_modes(self):
        with open(os.path.join(self.h.folder, ".gitignore"), encoding="utf-8") as handle:
            self.assertIn(config.METADATA_FILE, handle.read().splitlines())
        for path in (os.path.join(self.h.folder, config.METADATA_FILE), self.h.prefs_path):
            self.assertEqual(oct(os.stat(path).st_mode & 0o777), "0o600")

    def test_preferences_remember_urls_and_folder(self):
        saved, _ = prefs.load(self.h.prefs_path)
        self.assertEqual(saved["confluence_url"], "https://wiki.example.ee")
        self.assertEqual(saved["jira_url"], "https://jira.example.ee")
        self.assertEqual(saved["gitlab_host"], "gitlab.sise.envir.ee")
        self.assertEqual(saved["projektide_kaust"], os.path.dirname(self.h.folder))

    def test_summary_names_token_state(self):
        self.assertIn("GitHub: https://api.github.com (token salvestatakse)", self.h.text)
        self.assertIn("Jira: https://jira.example.ee (tokenit pole (lisa hiljem))", self.h.text)


class AbortTest(unittest.TestCase):
    def test_no_at_final_confirmation_writes_nothing(self):
        inputs = ["huxley", "{folder}", "", "e", "n"]
        h = Harness(self, inputs)
        before = read_text(h.prefs_path)
        self.assertEqual(h.run(), 1)
        self.assertFalse(os.path.exists(h.folder))
        self.assertEqual(read_text(h.prefs_path), before)
        self.assertFalse(os.path.exists(h.base))
        self.assertIn("Katkestatud, midagi ei kirjutatud.", h.out)

    def test_eof_in_the_middle_raises_aborted_and_writes_nothing(self):
        h = Harness(self, ["huxley", "{folder}", "1"], [])
        with self.assertRaises(Aborted):
            h.run()
        self.assertFalse(os.path.exists(h.folder))

    def test_declining_to_update_existing_metadata_writes_nothing_new(self):
        h = Harness(self, FULL_INPUTS, FULL_SECRETS)
        h.run()
        before = read_text(os.path.join(h.folder, config.METADATA_FILE))
        second = Harness(self, ["huxley", h.folder, "e"])
        second.prefs_path, second.base = h.prefs_path, h.base
        self.assertEqual(second.run(), 1)
        self.assertEqual(read_text(os.path.join(h.folder, config.METADATA_FILE)), before)


class MinimalAndUpdateTest(unittest.TestCase):
    def test_no_accesses_and_no_repos_is_valid(self):
        h = Harness(self, ["huxley", "{folder}", "", "e", "j"])
        self.assertEqual(h.run(), 0, h.text)
        data = config.load(os.path.join(h.folder, config.METADATA_FILE))
        self.assertEqual(sorted(data), ["projekt"])
        self.assertFalse(os.path.exists(h.base))

    def test_rerun_updates_existing_keeps_repos_and_existing_token_on_skip(self):
        h = Harness(self, FULL_INPUTS, FULL_SECRETS)
        h.run()
        second = Harness(self, ["huxley", h.folder, "j", "1", "https://api.github.com", "e", "j"], [""])
        second.prefs_path, second.base = h.prefs_path, h.base
        self.assertEqual(second.run(), 0, second.text)
        data = config.load(os.path.join(h.folder, config.METADATA_FILE))
        self.assertEqual(sorted(data["ligipaas"]), ["github"])
        self.assertEqual(len(data["repo"]), 1)
        self.assertEqual(data["projekt"]["loodud"], "2026-10-28")
        self.assertEqual(secrets_store.load_token(h.base, "huxley", "github").reveal(), SECRETS["github"])
        self.assertIn("Olemasolevaid repo kirjeid: 1", second.text)

    def test_rerun_with_unreadable_old_metadata_starts_fresh(self):
        h = Harness(self, ["huxley", "{folder}", "j", "", "e", "j"])
        os.makedirs(h.folder)
        with open(os.path.join(h.folder, config.METADATA_FILE), "w", encoding="utf-8") as handle:
            handle.write("[[[")
        self.assertEqual(h.run(), 0, h.text)
        self.assertEqual(config.validate(config.load(os.path.join(h.folder, config.METADATA_FILE))), [])

    def test_unknown_gitlab_host_and_second_repo_defaults(self):
        inputs = ["huxley", "{folder}", "2", "3", "gitlab.example.ee",
                  "j", "https://gitlab.example.ee/team/app.git", "", "", "", "",
                  "j", "ssh://git@github.com/o/second.git", "", "", "", "",
                  "e", "j"]
        h = Harness(self, inputs, [""])
        self.assertEqual(h.run(), 0, h.text)
        data = config.load(os.path.join(h.folder, config.METADATA_FILE))
        self.assertEqual(data["ligipaas"]["gitlab"]["url"], "https://gitlab.example.ee")
        self.assertEqual([r["remote"] for r in data["repo"]], ["origin", "github"])
        self.assertEqual([r["tyyp"] for r in data["repo"]], ["gitlab", "github"])

    def test_remembered_gitlab_host_is_the_default_choice(self):
        h = Harness(self, ["huxley", "{folder}", "2", "", "e", "j"], [""])
        prefs.save(h.prefs_path, {"gitlab_host": "gitlab.sise.envir.ee"})
        self.assertEqual(h.run(), 0, h.text)
        data = config.load(os.path.join(h.folder, config.METADATA_FILE))
        self.assertEqual(data["ligipaas"]["gitlab"]["url"], "https://gitlab.sise.envir.ee")

    def test_remembered_urls_are_offered_as_defaults(self):
        h = Harness(self, ["huxley", "{folder}", "3", "", "e", "j"], [""])
        prefs.save(h.prefs_path, {"confluence_url": "https://wiki.old.example.ee"})
        self.assertEqual(h.run(), 0, h.text)
        data = config.load(os.path.join(h.folder, config.METADATA_FILE))
        self.assertEqual(data["ligipaas"]["confluence"]["url"], "https://wiki.old.example.ee")

    def test_bad_preferences_file_gives_a_warning_and_the_run_continues(self):
        h = Harness(self, ["huxley", "{folder}", "", "e", "j"])
        with open(h.prefs_path, "w", encoding="utf-8") as handle:
            handle.write("[[[")
        self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(any(line.startswith("HOIATUS: Eelistuste fail") for line in h.out))


class GarbageInputTest(unittest.TestCase):
    def test_invalid_answers_reprompt_and_never_write_garbage(self):
        inputs = ["Bad Name", "../x", "a b", "huxley",
                  "relative/path", "/tmp/\x00evil" if False else "rel", "{folder}",
                  "9", "x", "1,2", "",
                  "1", "https://api.github.com",
                  "", "j", "-oProxyCommand=x", "http://x/y.git", "git@github.com:o/r.git", "bad name!", "r1", "../up", "r1", "bad remote!", "origin", "",
                  "e", "j"]
        h = Harness(self, inputs, ["", ""])
        self.assertEqual(h.run(), 0, h.text)
        self.assertGreaterEqual(sum(line.startswith("  !") for line in h.out), 8)
        data = config.load(os.path.join(h.folder, config.METADATA_FILE))
        self.assertEqual(config.validate(data), [])
        self.assertEqual(data["projekt"]["nimi"], "huxley")

    def test_folder_that_is_a_file_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "afile")
            open(target, "w").close()
            self.assertIn("pole kaust", flow.folder_problem(target))

    def test_garbage_url_text_is_rejected_in_every_url_question(self):
        for url in ("javascript:alert(1)", "https://u:p@host.example", "https://", "ftp://x", "'; DROP TABLE", "https://a b"):
            with self.subTest(url=url):
                self.assertTrue(config.access_url_problem(url))


class ProblemFunctionsTest(unittest.TestCase):
    def test_name_problem(self):
        self.assertIsNone(flow.name_problem("huxley"))
        for bad in ("", "Huxley", "a b", "-x", "x" * 64):
            self.assertTrue(flow.name_problem(bad))

    def test_folder_problem(self):
        self.assertIsNone(flow.folder_problem("~/code/x"))
        self.assertIsNone(flow.folder_problem("/tmp/new-folder-xyz"))
        self.assertTrue(flow.folder_problem("relative"))

    def test_host_problem(self):
        self.assertIsNone(flow.host_problem("gitlab.example.ee"))
        for bad in ("", "-x", "a b", "a/b", "a:443"):
            self.assertTrue(flow.host_problem(bad))

    def test_repo_name_from_url(self):
        cases = {"git@github.com:sviljus/huxley.git": "huxley", "https://github.com/o/r.git": "r", "https://h/o/r/": "r",
                 "ssh://git@h/o/My Repo.git": "my-repo", "git@h:x": "x", "https://h/.git": "repo",
                 "https://github.com/org/My_Repo.git": "my-repo", "https://h/o/foo.js": "foo-js", "https://h/o/" + "a" * 100: "a" * 63}
        for url, expected in cases.items():
            self.assertEqual(flow.repo_name_from_url(url), expected, url)

    def test_guess_remote_type(self):
        self.assertEqual(flow.guess_remote_type("git@github.com:a/b"), "github")
        self.assertEqual(flow.guess_remote_type("https://gitlab.x.ee/a/b"), "gitlab")
        self.assertEqual(flow.guess_remote_type("https://example.com/a/b"), "muu")

    def test_display_path_uses_tilde_only_under_home(self):
        home = os.path.expanduser("~")
        self.assertEqual(flow.display_path(home + "/.minu_teadmised/x"), "~/.minu_teadmised/x")
        self.assertEqual(flow.display_path("/other/place"), "/other/place")


class FailureModesTest(unittest.TestCase):
    def test_token_store_inside_project_folder_is_refused_before_writing(self):
        h = Harness(self, ["huxley", "{folder}", "1", "", "e", "j"], [SECRETS["github"]])
        h.base = os.path.join(h.folder, config.METADATA_FILE)
        os.makedirs(h.folder)
        self.assertEqual(h.run(), 1)
        self.assertTrue(any(line.startswith("VIGA:") and "projekti kaustas" in line for line in h.out))
        self.assertFalse(os.path.exists(os.path.join(h.folder, config.METADATA_FILE)))

    def test_post_write_check_failure_returns_1(self):
        h = Harness(self, ["huxley", "{folder}", "", "e", "j"])
        os.makedirs(os.path.join(h.folder, ".git"))
        with open(os.path.join(h.folder, ".git", "HEAD"), "w", encoding="utf-8") as handle:
            handle.write("garbage")
        self.assertEqual(h.run(), 1)
        self.assertIn("Failid on kirjutatud, aga kontroll andis vigu.", h.out)

    def test_symlinked_metadata_file_is_refused(self):
        h = Harness(self, ["huxley", "{folder}", "j", "", "e", "j"])
        os.makedirs(h.folder)
        real = os.path.join(h.tmp.name, "elsewhere")
        open(real, "w").close()
        os.symlink(real, os.path.join(h.folder, config.METADATA_FILE))
        with self.assertRaises(permissions.SecurityError):
            h.run()
        self.assertEqual(read_text(real), "")


class RerunAccessTest(unittest.TestCase):
    def first_run(self):
        h = Harness(self, FULL_INPUTS, FULL_SECRETS)
        self.assertEqual(h.run(), 0, h.text)
        return h

    def rerun(self, first, inputs, secrets=()):
        second = Harness(self, inputs, secrets)
        second.prefs_path, second.base = first.prefs_path, first.base
        return second

    def test_enter_on_the_access_question_keeps_every_existing_access(self):
        first = self.first_run()
        # name, folder, update?, accesses (Enter keeps), GitHub URL, GitLab host (Enter), Confluence URL, Jira URL, repos: no, write
        inputs = ["huxley", first.folder, "j", "", "", "", "", "", "e", "j"]
        second = self.rerun(first, inputs, ["", "", "", ""])
        self.assertEqual(second.run(), 0, second.text)
        data = config.load(os.path.join(first.folder, config.METADATA_FILE))
        self.assertEqual(sorted(data["ligipaas"]), ["confluence", "github", "gitlab", "jira"])
        self.assertEqual(data["ligipaas"]["gitlab"]["url"], "https://gitlab.sise.envir.ee")
        self.assertEqual(data["ligipaas"]["confluence"]["url"], "https://wiki.example.ee")
        self.assertIn("[x] GitHub", second.text)

    def test_zero_removes_accesses_visibly_and_keeps_their_tokens_in_the_store(self):
        first = self.first_run()
        inputs = ["huxley", first.folder, "j", "1", "", "e", "j"]
        second = self.rerun(first, inputs, [""])
        self.assertEqual(second.run(), 0, second.text)
        self.assertIn("EEMALDATAKSE ligipääs GitLab", second.text)
        data = config.load(os.path.join(first.folder, config.METADATA_FILE))
        self.assertEqual(sorted(data["ligipaas"]), ["github"])
        self.assertEqual(secrets_store.load_token(first.base, "huxley", "gitlab").reveal(), SECRETS["gitlab"])

    def test_existing_token_is_reported_as_kept(self):
        first = self.first_run()
        inputs = ["huxley", first.folder, "j", "1", "", "e", "j"]
        second = self.rerun(first, inputs, [""])
        second.run()
        self.assertIn("(olemasolev token jääb)", second.text)

    def test_existing_gitlab_host_is_the_default_not_the_global_preference(self):
        first = self.first_run()
        prefs.save(first.prefs_path, {"gitlab_host": "gitlab.kemitaws.ee"})
        inputs = ["huxley", first.folder, "j", "2", "", "e", "j"]
        second = self.rerun(first, inputs, [""])
        second.run()
        data = config.load(os.path.join(first.folder, config.METADATA_FILE))
        self.assertEqual(data["ligipaas"]["gitlab"]["url"], "https://gitlab.sise.envir.ee")

    def test_custom_gitlab_host_is_offered_again_as_default(self):
        inputs = ["huxley", "{folder}", "2", "3", "gitlab.example.ee", "e", "j"]
        first = Harness(self, inputs, [""])
        self.assertEqual(first.run(), 0, first.text)
        again = self.rerun(first, ["huxley", first.folder, "j", "", "", "", "e", "j"], [""])
        self.assertEqual(again.run(), 0, again.text)
        data = config.load(os.path.join(first.folder, config.METADATA_FILE))
        self.assertEqual(data["ligipaas"]["gitlab"]["url"], "https://gitlab.example.ee")

    def test_first_run_without_token_says_so(self):
        h = Harness(self, ["huxley", "{folder}", "1", "", "e", "j"], [""])
        h.run()
        self.assertIn("GitHub: https://api.github.com (tokenit pole (lisa hiljem))", h.text)


class WriteFailureTest(unittest.TestCase):
    def test_loose_token_store_is_caught_before_anything_is_written(self):
        first = Harness(self, ["huxley", "{folder}", "1", "", "e", "j"], [SECRETS["github"]])
        first.run()
        before = read_text(os.path.join(first.folder, config.METADATA_FILE))
        os.chmod(secrets_store.token_path(first.base, "huxley"), 0o644)
        second = Harness(self, ["huxley", first.folder, "j", "", "", "e"], ["new-secret-value-9"])
        second.prefs_path, second.base = first.prefs_path, first.base
        self.assertEqual(second.run(), 1)
        self.assertIn("Midagi ei kirjutatud.", second.out)
        self.assertEqual(read_text(os.path.join(first.folder, config.METADATA_FILE)), before)

    def test_unwritable_location_is_reported_before_confirmation(self):
        h = Harness(self, ["huxley", "{folder}", "", "e"])
        with unittest.mock.patch("os.access", return_value=False):
            self.assertEqual(h.run(), 1)
        self.assertTrue(any(line.startswith("VIGA: kausta ei saa luua") for line in h.out))
        self.assertFalse(os.path.exists(h.folder))

    def test_os_error_while_writing_is_a_clean_message_through_the_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = os.path.join(tmp, "p")
            out, answers = [], iter(["huxley", "4", "m", folder, "m", "", "e", "j", "e", "e"])
            with unittest.mock.patch.object(permissions, "write_private_file_replace", side_effect=OSError(30, "Read-only file system")):
                code = cli.main(["--no-effects"], out=out.append, env={}, is_tty=False, input_fn=lambda _p: next(answers),
                                prefs_path=os.path.join(tmp, "prefs.toml"), token_base=os.path.join(tmp, "h", ".minu_teadmised"),
                                today="2026-10-28")
        self.assertEqual(code, 1)
        self.assertTrue(any("Read-only file system" in line for line in out))

    def test_token_is_written_before_metadata(self):
        h = Harness(self, ["huxley", "{folder}", "1", "", "e", "j"], [SECRETS["github"]])
        order = []
        real_save = secrets_store.save_token
        real_write = permissions.write_private_file_replace
        with unittest.mock.patch.object(secrets_store, "save_token", side_effect=lambda *a, **k: (order.append("token"), real_save(*a, **k))[1]), \
             unittest.mock.patch.object(permissions, "write_private_file_replace", side_effect=lambda *a, **k: (order.append("metadata"), real_write(*a, **k))[1]):
            self.assertEqual(h.run(), 0, h.text)
        self.assertEqual(order, ["token", "metadata"])

    def test_component_longer_than_255_is_refused(self):
        self.assertIn("pikem", flow.folder_problem("/tmp/" + "a" * 300))
        self.assertIn("juhtmärke", flow.folder_problem("/tmp/p\x1b[31mX"))


class UnsafeValuesTest(unittest.TestCase):
    def test_git_option_like_and_hidden_values_are_refused_in_questions(self):
        for bad in ("--upload-pack=touch x", "-c", ".git", "a/.git", ".", "..", "a/../b", "/abs", "a\x1bb", "-x/y", "a b"):
            with self.subTest(bad=bad):
                self.assertTrue(flow.subpath_problem(bad), bad)
        for good in ("huxley", "a/b", "my_repo-2", "v1.2"):
            self.assertIsNone(flow.subpath_problem(good), good)
        for bad in ("-c", "--x", "a b", "a/b", "", "x" * 64):
            self.assertTrue(flow.remote_problem(bad), bad)
        self.assertIsNone(flow.remote_problem("origin"))

    def test_metadata_validation_refuses_the_same_values(self):
        data = flow.build_metadata("huxley", "/work/huxley", {}, [{"nimi": "r", "url": "https://github.com/o/r.git", "alamkaust": "--upload-pack=x",
                                                                    "remote": "-c", "tyyp": "github"}], "/h/.minu_teadmised", "2026-10-28")
        errors = config.validate(data)
        self.assertTrue(any("alamkaust" in e for e in errors))
        self.assertTrue(any("remote" in e for e in errors))
        data["projekt"]["kaust"] = "/work/p\x1b[31mX"
        self.assertTrue(any("juhtmärkideta" in e for e in config.validate(data)))

    def test_token_shaped_answers_are_refused_in_every_non_secret_question(self):
        shaped = "ghp_abcdefghijklmnopqrstuvwxyz0123456789"
        inputs = ["huxley", "{folder}", "", "j", f"ssh://{shaped}@host.example/a.git", "git@github.com:o/r.git", "", "", "", "",
                  "e", "j"]
        h = Harness(self, inputs)
        self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(any("näeb välja nagu token" in line for line in h.out))
        self.assertNotIn(shaped, read_text(os.path.join(h.folder, config.METADATA_FILE)))

    def test_token_shaped_folder_and_name_are_refused(self):
        shaped = "ghp_abcdefghijklmnopqrstuvwxyz0123456789"
        h = Harness(self, ["huxley", shaped, "{folder}", "", "e", "j"])
        self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(any("näeb välja nagu token" in line for line in h.out))


class ExistingFileHandlingTest(unittest.TestCase):
    def test_invalid_toml_warns_and_declining_leaves_the_file_untouched(self):
        h = Harness(self, ["huxley", "{folder}", "e"])
        os.makedirs(h.folder)
        path = os.path.join(h.folder, config.METADATA_FILE)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('[[repo]]\nnimi = "x"\n[[[')
        self.assertEqual(h.run(), 1)
        self.assertTrue(any("loetamatu või vigane" in line for line in h.out))
        self.assertIn("[[[", read_text(path))

    def test_invalid_toml_can_be_overwritten_when_the_user_agrees(self):
        h = Harness(self, ["huxley", "{folder}", "j", "", "e", "j"])
        os.makedirs(h.folder)
        with open(os.path.join(h.folder, config.METADATA_FILE), "w", encoding="utf-8") as handle:
            handle.write("[[[")
        self.assertEqual(h.run(), 0, h.text)

    def test_unreadable_file_is_treated_like_an_invalid_one(self):
        h = Harness(self, ["huxley", "{folder}", "e"])
        os.makedirs(h.folder)
        open(os.path.join(h.folder, config.METADATA_FILE), "w", encoding="utf-8").close()
        with unittest.mock.patch.object(config, "load", side_effect=OSError("denied")):
            self.assertEqual(h.run(), 1)

    def test_wrongly_shaped_existing_values_do_not_crash(self):
        shapes = ['projekt = "x"\nligipaas = ["a"]\nrepo = "x"\n', 'ligipaas = {github = "x", unknown = {tyyp = "github"}}\nrepo = ["a", {nimi = "r"}]\n']
        for text in shapes:
            with self.subTest(text=text):
                h = Harness(self, ["huxley", "{folder}", "j", "", "e", "j"])
                os.makedirs(h.folder, exist_ok=True)
                with open(os.path.join(h.folder, config.METADATA_FILE), "w", encoding="utf-8") as handle:
                    handle.write(text)
                self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(any("vigast repo kirjet" in line for line in h.out))
        self.assertTrue(any("2 ligipääsu kirjet jäetakse välja" in line for line in h.out), h.out)

    def test_symlinked_or_non_file_metadata_is_refused_before_any_question(self):
        h = Harness(self, ["huxley", "{folder}"])
        os.makedirs(h.folder)
        target = os.path.join(h.tmp.name, "target")
        open(target, "w").close()
        os.symlink(target, os.path.join(h.folder, config.METADATA_FILE))
        with self.assertRaises(permissions.SecurityError):
            h.run()
        self.assertEqual(sum(1 for line in h.out if "Millised ligipääsud" in line), 0)
        directory = Harness(self, ["huxley", "{folder}"])
        os.makedirs(os.path.join(directory.folder, config.METADATA_FILE))
        with self.assertRaises(permissions.SecurityError):
            directory.run()


class DefaultsAndInterruptTest(unittest.TestCase):
    def test_every_derived_repo_name_passes_the_name_rule(self):
        for url in ("https://github.com/org/My_Repo.git", "git@h:o/Foo.git", "https://h/o/foo.js", "https://h/o/-x-", "https://h/o/__", "ssh://h/ÄÖ"):
            with self.subTest(url=url):
                self.assertIsNone(flow.name_problem(flow.repo_name_from_url(url)), url)

    def test_enter_accepts_the_derived_repo_name_for_a_mixed_case_repo(self):
        h = Harness(self, ["huxley", "{folder}", "", "j", "https://github.com/org/My_Repo.git", "", "", "", "", "e", "j"])
        self.assertEqual(h.run(), 0, h.text)
        data = config.load(os.path.join(h.folder, config.METADATA_FILE))
        self.assertEqual((data["repo"][0]["nimi"], data["repo"][0]["alamkaust"]), ("my-repo", "my-repo"))

    def test_wrongly_typed_stored_urls_and_date_do_not_crash(self):
        text = '[projekt]\nloodud = 5\n[ligipaas.github]\nurl = 123\n[ligipaas.confluence]\nurl = 7\n[ligipaas.jira]\nurl = ["x"]\n'
        h = Harness(self, ["huxley", "{folder}", "j", "", "", "https://wiki.example.ee", "https://jira.example.ee", "e", "j"], ["", "", ""])
        os.makedirs(h.folder)
        with open(os.path.join(h.folder, config.METADATA_FILE), "w", encoding="utf-8") as handle:
            handle.write(text)
        self.assertEqual(h.run(), 0, h.text)
        data = config.load(os.path.join(h.folder, config.METADATA_FILE))
        self.assertEqual(data["ligipaas"]["github"]["url"], "https://api.github.com")
        self.assertEqual(data["projekt"]["loodud"], "2026-10-28")

    def test_interrupt_while_writing_reports_partial_progress_and_returns_130(self):
        h = Harness(self, ["huxley", "{folder}", "1", "", "e", "j"], [SECRETS["github"]])
        with unittest.mock.patch.object(permissions, "write_private_file_replace", side_effect=KeyboardInterrupt):
            code = h.run()
        self.assertEqual(code, 130)
        self.assertTrue(any("Katkestatud kirjutamise ajal (tehtud: token github, tokenid; tegemata: metaandmed" in line for line in h.out))
        self.assertFalse(any("midagi ei kirjutatud" in line for line in h.out))

    def test_os_error_mid_write_names_what_was_done_and_what_was_not(self):
        h = Harness(self, ["huxley", "{folder}", "1", "", "e", "j"], [SECRETS["github"]])
        with unittest.mock.patch.object(prefs, "save", side_effect=OSError(2, "No such file or directory")):
            code = h.run()
        self.assertEqual(code, 1)
        text = h.text
        self.assertIn("tehtud: token github, tokenid, metaandmed, .gitignore; tegemata: eelistused", text)
        self.assertIn(f"uus_projekt.py --kontrolli {h.folder}", text)
        self.assertNotIn(SECRETS["github"], text)

    def test_a_failed_second_token_names_the_first_as_done(self):
        h = Harness(self, ["huxley", "{folder}", "1,3", "", "https://wiki.example.ee", "e", "j"], [SECRETS["github"], SECRETS["confluence"]])
        real = secrets_store.save_token
        calls = []

        def flaky(*args, **kwargs):
            calls.append(args[2])
            if len(calls) == 2:
                raise OSError(28, "No space left on device")
            return real(*args, **kwargs)

        with unittest.mock.patch.object(secrets_store, "save_token", side_effect=flaky):
            self.assertEqual(h.run(), 1)
        self.assertTrue(any("tehtud: token github; tegemata: tokenid, metaandmed" in line for line in h.out))

    def test_value_error_from_preferences_is_reported_like_any_write_failure(self):
        h = Harness(self, ["huxley", "{folder}", "", "e", "j"])
        with unittest.mock.patch.object(prefs, "save", side_effect=ValueError("vigane eelistus")):
            self.assertEqual(h.run(), 1)
        self.assertTrue(any("vigane eelistus" in line and "tegemata: eelistused" in line for line in h.out))

    def test_ctrl_c_during_the_final_check_does_not_claim_that_nothing_was_written(self):
        h = Harness(self, ["huxley", "{folder}", "", "e", "j"])
        with unittest.mock.patch.object(flow, "check_project", side_effect=KeyboardInterrupt):
            self.assertEqual(h.run(), 130)
        self.assertTrue(any("Failid on kirjutatud, lõppkontroll katkestati" in line for line in h.out))
        self.assertTrue(os.path.isfile(os.path.join(h.folder, config.METADATA_FILE)))

    def test_security_error_mid_write_is_reported_with_progress(self):
        h = Harness(self, ["huxley", "{folder}", "1", "", "e", "j"], [SECRETS["github"]])
        with unittest.mock.patch.object(secrets_store, "save_token", side_effect=permissions.SecurityError("hoidla lõtv")):
            code = h.run()
        self.assertEqual(code, 1)
        self.assertTrue(any("hoidla lõtv" in line and "tehtud: midagi; tegemata: tokenid" in line for line in h.out))


class BuildMetadataTest(unittest.TestCase):
    def test_token_reference_points_into_the_store_and_validates(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = os.path.join(tmp, "h", ".minu_teadmised")
            data = flow.build_metadata("huxley", "/work/huxley", {"github": {"tyyp": "github", "url": "https://api.github.com"}},
                                       [], base, "2026-10-28")
            self.assertEqual(config.validate(data), [])
            self.assertTrue(data["ligipaas"]["github"]["token_viide"].endswith("/.minu_teadmised/huxley/tokenid#github"))


class NoImportCycleTest(unittest.TestCase):
    def test_placement_works_without_importing_flow(self):
        code = ("import sys; sys.path.insert(0, %r); import uus_projekt_lib.placement as p; "
                "assert p.repo_name_from_url('git@x.org:a/My_Repo.git') == 'my-repo'; "
                "assert p.repo_entry('https://gitlab.x.ee/a', 'gitlab')['nimi'] == 'a'; "
                "assert p.guess_remote_type('https://gitlab.x.ee/a') == 'gitlab'; "
                "assert 'uus_projekt_lib.flow' not in sys.modules") % SCRIPTS
        result = subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()

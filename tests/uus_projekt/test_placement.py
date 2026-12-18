import os
import subprocess
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from test_flow import Harness, read_text
from uus_projekt_lib import config, placement, prefs

# Answers for the new screens, in order. Menus: "Milline on töörepo?" 1 GitHub, 2 GitLab, 3 other URL, 4 no repo.
GITHUB_OWN = ["1", "1", "", "k"]        # kind, "mine", repo name default, "only place"
FOLDER_DEFAULT_AND_WRITE = ["p", "j"]   # folder = project name, write as suggested


def metadata(h):
    return config.load(os.path.join(h.folder, config.METADATA_FILE))


def make(test, inputs, lookup=None, remembered=None):
    h = Harness(test, inputs, auto=False, lookup=lookup)
    h.folder = os.path.join(h.tmp.name, "code", "huxley")
    prefs.save(h.prefs_path, {"projektide_kaust": os.path.join(h.tmp.name, "code"), **(remembered or {})})
    return h


class OwnAccountTest(unittest.TestCase):
    def test_username_from_lookup_builds_the_url_and_is_not_asked(self):
        h = make(self, ["huxley", *GITHUB_OWN, *FOLDER_DEFAULT_AND_WRITE], lookup=lambda kind: "sviljus")
        self.assertEqual(h.run(), 0, h.text)
        repo = metadata(h)["repo"][0]
        self.assertEqual((repo["url"], repo["remote"], repo["tyyp"]), ("git@github.com:sviljus/huxley.git", "origin", "github"))
        self.assertNotIn("Sinu kasutajanimi", h.text)

    def test_unknown_username_is_asked_once_and_remembered(self):
        h = make(self, ["huxley", "1", "sviljus", "1", "", "k", *FOLDER_DEFAULT_AND_WRITE])
        self.assertEqual(h.run(), 0, h.text)
        self.assertEqual(prefs.load(h.prefs_path)[0]["github_kasutaja"], "sviljus")

    def test_remembered_username_is_used_without_asking(self):
        h = make(self, ["huxley", *GITHUB_OWN, *FOLDER_DEFAULT_AND_WRITE], remembered={"github_kasutaja": "sviljus"})
        self.assertEqual(h.run(), 0, h.text)
        self.assertNotIn("Sinu kasutajanimi", h.text)

    def test_elsewhere_asks_owner_and_repo_name_and_remembers_the_owner(self):
        h = make(self, ["huxley", "1", "2", "acme", "tool", "k", "r", "j"], lookup=lambda kind: "sviljus")
        self.assertEqual(h.run(), 0, h.text)
        h.folder = os.path.join(h.tmp.name, "code", "tool")      # "r" = folder named after the repo
        self.assertEqual(metadata(h)["repo"][0]["url"], "git@github.com:acme/tool.git")
        self.assertEqual(prefs.load(h.prefs_path)[0]["github_omanik"], "acme")

    def test_dot_git_suffix_is_removed_from_the_repo_name(self):
        h = make(self, ["huxley", "1", "1", "x.git", "k", "m", "{folder}", "j"], lookup=lambda kind: "sviljus")
        self.assertEqual(h.run(), 0, h.text)
        self.assertEqual(metadata(h)["repo"][0]["url"], "git@github.com:sviljus/x.git")
        self.assertEqual(metadata(h)["repo"][0]["nimi"], "x")

    def test_invalid_owner_and_slug_are_reprompted(self):
        h = make(self, ["huxley", "1", "2", "bad owner", "acme", "-bad", "tool", "k", "p", "j"], lookup=lambda kind: "sviljus")
        self.assertEqual(h.run(), 0, h.text)
        self.assertEqual(h.text.count("tähed, numbrid"), 2)

    def test_token_shaped_username_is_refused(self):
        h = make(self, ["huxley", "1", "ghp_" + "a" * 36, "sviljus", "1", "", "k", *FOLDER_DEFAULT_AND_WRITE])
        self.assertEqual(h.run(), 0, h.text)
        self.assertIn("näeb välja nagu token", h.text)


class OtherKindsTest(unittest.TestCase):
    def test_no_repo_yet_writes_a_project_without_repos(self):
        h = make(self, ["huxley", "4", *FOLDER_DEFAULT_AND_WRITE])
        self.assertEqual(h.run(), 0, h.text)
        self.assertNotIn("repo", metadata(h))
        self.assertIn("pole veel", h.text)

    def test_arbitrary_git_url_is_type_other(self):
        h = make(self, ["huxley", "3", "https://git.example.org/team/proj.git", "k", "m", "{folder}", "j"])
        self.assertEqual(h.run(), 0, h.text)
        repo = metadata(h)["repo"][0]
        self.assertEqual((repo["tyyp"], repo["nimi"]), ("muu", "proj"))

    def test_gitlab_known_host(self):
        h = make(self, ["huxley", "2", "2", "ville", "1", "", "k", *FOLDER_DEFAULT_AND_WRITE])
        self.assertEqual(h.run(), 0, h.text)
        self.assertEqual(metadata(h)["repo"][0]["url"], "git@gitlab.sise.envir.ee:ville/huxley.git")
        self.assertEqual(metadata(h)["repo"][0]["tyyp"], "gitlab")

    def test_gitlab_other_host_is_typed_and_validated(self):
        h = make(self, ["huxley", "2", "3", "-bad host", "git.x.ee", "ville", "1", "", "k", *FOLDER_DEFAULT_AND_WRITE])
        self.assertEqual(h.run(), 0, h.text)
        self.assertEqual(metadata(h)["repo"][0]["url"], "git@git.x.ee:ville/huxley.git")


class MultipleReposTest(unittest.TestCase):
    def test_extra_places_share_the_clone_with_unique_remotes_and_names(self):
        inputs = ["huxley",
                  "1", "1", "", "l",                        # work repo on GitHub, add one more
                  "2", "1", "ville", "1", "", "l",          # GitLab (kemitaws), another
                  "3", "https://git.example.org/a/huxley.git", "l",   # arbitrary git
                  "3", "https://git2.example.org/b/huxley.git", "k",  # another arbitrary git, done
                  *FOLDER_DEFAULT_AND_WRITE]
        h = make(self, inputs, lookup=lambda kind: "sviljus")
        self.assertEqual(h.run(), 0, h.text)
        repos = metadata(h)["repo"]
        self.assertEqual([r["remote"] for r in repos], ["origin", "gitlab", "sync", "sync-2"])
        self.assertEqual({r["alamkaust"] for r in repos}, {"huxley"})
        self.assertEqual(len({r["nimi"] for r in repos}), 4)
        self.assertEqual(config.validate(metadata(h)), [])

    def test_further_menu_does_not_offer_no_repo(self):
        h = make(self, ["huxley", *GITHUB_OWN[:-1], "l", "3", "https://g.example.org/a/b.git", "k", *FOLDER_DEFAULT_AND_WRITE],
                 lookup=lambda kind: "sviljus")
        self.assertEqual(h.run(), 0, h.text)
        later = h.text.split("Kuhu veel sünkida?")[1].split("Number")[0]
        self.assertNotIn("Repot veel pole", later)

    def test_adding_the_same_url_twice_is_refused_visibly(self):
        h = make(self, ["huxley", *GITHUB_OWN[:-1], "l", "1", "1", "", "k", *FOLDER_DEFAULT_AND_WRITE], lookup=lambda kind: "sviljus")
        self.assertEqual(h.run(), 0, h.text)
        self.assertIn("See repo on juba lisatud.", h.text)
        self.assertEqual(len(metadata(h)["repo"]), 1)

    def test_every_added_place_is_shown_before_the_confirm_question(self):
        h = make(self, ["huxley", *GITHUB_OWN, *FOLDER_DEFAULT_AND_WRITE], lookup=lambda kind: "sviljus")
        h.run()
        self.assertLess(h.text.index("+ git@github.com:sviljus/huxley.git"), h.text.index("Kas see on ainus koht"))

    def test_unique_helper_keeps_the_first_entry_unchanged(self):
        entry = placement.repo_entry("git@github.com:a/b.git", "github")
        self.assertEqual(placement.unique(entry, []), entry)


class LookupTest(unittest.TestCase):
    def test_only_github_is_looked_up(self):
        self.assertIsNone(placement.default_lookup("gitlab"))

    def test_missing_gh_returns_none(self):
        with mock.patch.object(placement.shutil, "which", return_value=None):
            self.assertIsNone(placement.default_lookup("github"))

    def _run(self, **result):
        with mock.patch.object(placement.shutil, "which", return_value="/usr/bin/gh"), \
             mock.patch.object(placement.subprocess, "run", **result) as run:
            return placement.default_lookup("github"), run

    def test_login_is_returned_and_the_call_is_read_only_with_a_timeout(self):
        login, run = self._run(return_value=subprocess.CompletedProcess([], 0, stdout="sviljus\n", stderr=""))
        self.assertEqual(login, "sviljus")
        self.assertEqual(run.call_args.args[0], ["gh", "api", "user", "--jq", ".login"])
        self.assertEqual(run.call_args.kwargs["timeout"], 10)

    def test_failure_and_garbage_return_none(self):
        self.assertIsNone(self._run(return_value=subprocess.CompletedProcess([], 1, stdout="x", stderr=""))[0])
        self.assertIsNone(self._run(return_value=subprocess.CompletedProcess([], 0, stdout="bad login!\n", stderr=""))[0])
        self.assertIsNone(self._run(side_effect=OSError("no"))[0])
        self.assertIsNone(self._run(side_effect=subprocess.TimeoutExpired("gh", 10))[0])

    def test_known_username_ignores_invalid_stored_and_found_values(self):
        self.assertIsNone(placement.known_username("github", {"github_kasutaja": "bad name"}, lambda k: "worse name"))
        self.assertEqual(placement.known_username("github", {"github_kasutaja": "bad name"}, lambda k: "good"), "good")

    def test_validators(self):
        self.assertIsNone(placement.owner_problem("acme/sub-group"))
        self.assertIsNotNone(placement.owner_problem("a b"))
        self.assertIsNone(placement.slug_problem("repo.git"))
        self.assertIsNotNone(placement.slug_problem("-x"))


class ConfigUniquenessTest(unittest.TestCase):
    def test_same_subfolder_and_remote_twice_is_an_error(self):
        repo = {"nimi": "a", "url": "git@github.com:a/b.git", "alamkaust": "a", "remote": "origin", "tyyp": "github"}
        errors = config.validate({"projekt": {"nimi": "p", "kaust": "/tmp/p", "loodud": "2026-10-28"}, "repo": [repo, {**repo, "nimi": "b"}]})
        self.assertTrue(any("juba kasutusel" in e for e in errors))


class UniqueNameTest(unittest.TestCase):
    def test_name_clash_gets_a_numbered_suffix(self):
        first = placement.repo_entry("git@github.com:a/huxley.git", "github")
        clash = {**first, "nimi": "huxley-gitlab", "remote": "other"}
        second = placement.unique(placement.repo_entry("git@gitlab.x.ee:a/huxley.git", "gitlab"), [first, clash])
        self.assertEqual((second["remote"], second["nimi"]), ("gitlab", "huxley-gitlab-2"))

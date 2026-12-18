import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from test_cli_main import run_main
from test_flow import Harness
from test_repos import FAKE_URL, GIT_ID, git
from uus_projekt_lib import check, cli, config, flow, harness, prefs, repos


def make_bare(parent, files):
    work = os.path.join(parent, "seed")
    git("init", "-q", work)
    for rel, text in files.items():
        pathlib.Path(work, rel).write_text(text, encoding="utf-8")
        git("add", rel, cwd=work)
    git(*GIT_ID, "commit", "-q", "-m", "init", cwd=work)
    bare = os.path.join(parent, "seed.git")
    git("clone", "-q", "--bare", work, bare)
    return bare


class Stage3Base(unittest.TestCase):
    FILES = {"README.md": "hello\n"}

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bare = make_bare(self.tmp.name, self.FILES)
        self.services = {"extra_config": ("-c", f"url.{self.bare}.insteadOf={FAKE_URL}", "-c", "protocol.file.allow=always")}

    def make(self, inputs):
        h = Harness(self, inputs, auto=False, decline_setup=False)
        h.folder = os.path.join(h.tmp.name, "code", "proj")
        h.services = self.services
        prefs.save(h.prefs_path, {"projektide_kaust": os.path.join(h.tmp.name, "code")})
        h.tree = os.path.join(h.folder, "b")
        return h

    # name, "other git URL", url, confirm, folder = project name, write as suggested
    def answers(self, clone="j", copy="j", extra=()):
        return ["proj", "3", FAKE_URL, "k", "p", "j", clone, copy, *extra]


class FullSetupTest(Stage3Base):
    def test_clone_and_harness_end_to_end(self):
        h = self.make(self.answers())
        self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(os.path.isfile(os.path.join(h.tree, "README.md")))
        self.assertTrue(os.path.isfile(os.path.join(h.tree, "AGENTS.md")))
        self.assertTrue(os.path.isfile(os.path.join(h.tree, "docs", "harness", "04-turvalisus.md")))
        self.assertTrue(os.path.isfile(os.path.join(h.folder, config.METADATA_FILE)))
        self.assertFalse(os.path.exists(os.path.join(h.tree, config.METADATA_FILE)))
        self.assertIn("klooni " + FAKE_URL, h.text)
        self.assertIn("Harness kausta", h.text)
        self.assertIn("Harness kopeeritud", h.text)
        self.assertEqual(check.check_project(h.folder)[0], [])

    def test_declining_both_questions_leaves_only_the_metadata(self):
        h = self.make(self.answers("e", "e"))
        self.assertEqual(h.run(), 0, h.text)
        self.assertFalse(os.path.exists(h.tree))
        self.assertIn("Harness'i ei kopeeritud", h.text)

    def test_clone_without_harness(self):
        h = self.make(self.answers("j", "e"))
        self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(os.path.isfile(os.path.join(h.tree, "README.md")))
        self.assertFalse(os.path.exists(os.path.join(h.tree, "AGENTS.md")))

    def test_a_project_without_repos_gets_git_init_and_the_harness_in_its_folder(self):
        h = Harness(self, ["proj", "4", "p", "j", "j", "j"], auto=False, decline_setup=False)
        h.folder = os.path.join(h.tmp.name, "code", "proj")
        prefs.save(h.prefs_path, {"projektide_kaust": os.path.join(h.tmp.name, "code")})
        self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(os.path.isdir(os.path.join(h.folder, ".git")))
        self.assertTrue(os.path.isfile(os.path.join(h.folder, "AGENTS.md")))

    def test_step_by_step_path_also_offers_the_setup(self):
        h = self.make(["proj", "3", FAKE_URL, "k", "p", "m", "", "e", "j", "j", "j", "e"])
        self.assertEqual(h.run(), 0, h.text)
        self.assertTrue(os.path.isfile(os.path.join(h.tree, "AGENTS.md")))


class ExistingAgentsInClonedRepoTest(Stage3Base):
    FILES = {"README.md": "x\n", "AGENTS.md": "# Their rules\n\nKeep this.\n", "Makefile": "their: target\n"}

    def test_their_files_survive_and_the_hybrid_entry_is_added(self):
        h = self.make(self.answers())
        self.assertEqual(h.run(), 0, h.text)
        agents = pathlib.Path(h.tree, "AGENTS.md").read_text(encoding="utf-8")
        self.assertTrue(agents.startswith("# Their rules\n\nKeep this.\n"))
        self.assertIn(harness.BEGIN, agents)
        self.assertTrue(os.path.isfile(os.path.join(h.tree, "AGENTS.harness.md")))
        self.assertEqual(pathlib.Path(h.tree, "Makefile").read_text(encoding="utf-8"), "their: target\n")
        self.assertIn("`Makefile`", pathlib.Path(h.tree, "docs", "harness", "KOHANDUSED.md").read_text(encoding="utf-8"))
        self.assertIn("alles", h.text)
        self.assertIn("plokk", h.text)


class FailureTest(Stage3Base):
    def test_an_unreachable_repo_fails_the_step_but_keeps_the_metadata(self):
        self.services = {}
        h = self.make(["proj", "3", "https://127.0.0.1:1/none.git", "k", "p", "j", "j", "j"])
        self.assertEqual(h.run(), 1, h.text)
        self.assertTrue(os.path.isfile(os.path.join(h.folder, config.METADATA_FILE)))
        self.assertIn("VIGA", h.text)
        self.assertIn("puudub", h.text)
        self.assertIn("ebaõnnestus", h.text)

    def test_a_blocking_harness_error_stops_before_writing(self):
        h = self.make(self.answers("j", "j"))
        real_plan = harness.run

        def plan_then_block(source, target, ctx, apply=False):
            return [harness.Action("viga", "AGENTS.md", "test")] if not apply else real_plan(source, target, ctx, apply)

        with mock.patch.object(flow.harness, "run", plan_then_block):
            self.assertEqual(h.run(), 1, h.text)
        self.assertIn("lahenda VIGA read", h.text)
        self.assertFalse(os.path.exists(os.path.join(h.tree, "AGENTS.md")))

    def test_ctrl_c_in_the_setup_is_a_clean_130(self):
        h = self.make(self.answers())
        with mock.patch.object(flow.repos, "apply_repos", side_effect=KeyboardInterrupt):
            self.assertEqual(h.run(), 130, h.text)
        self.assertIn("Katkestatud repode või harness'i sammus", h.text)

    def test_an_os_error_in_the_setup_is_a_message_not_a_traceback(self):
        h = self.make(self.answers())
        with mock.patch.object(flow.harness, "run", side_effect=OSError(28, "No space left on device")):
            self.assertEqual(h.run(), 1, h.text)
        self.assertIn("No space left on device", h.text)


class AfterFailureTest(Stage3Base):
    def test_no_harness_is_copied_into_a_folder_whose_clone_failed_and_a_later_run_still_works(self):
        working = self.services
        self.services = {}
        h = self.make(["proj", "3", "https://127.0.0.1:1/none.git", "k", "p", "j", "j", "j"])
        os.makedirs(h.tree)
        self.assertEqual(h.run(), 1, h.text)
        self.assertEqual(os.listdir(h.tree), [])
        self.assertIn("Harness'i ei kopeeritud", h.text)
        self.services = working
        os.remove(os.path.join(h.folder, config.METADATA_FILE))
        second = Harness(self, ["proj", "3", FAKE_URL, "k", "p", "j", "j", "j", "j"], auto=False, decline_setup=False)
        second.prefs_path, second.base, second.folder, second.services = h.prefs_path, h.base, h.folder, working
        self.assertEqual(second.run(), 0, second.text)
        self.assertTrue(os.path.isfile(os.path.join(h.tree, "README.md")))
        self.assertTrue(os.path.isfile(os.path.join(h.tree, "AGENTS.md")))

    def test_a_blocked_clone_target_also_blocks_the_harness(self):
        h = self.make(self.answers())
        os.makedirs(h.tree)
        pathlib.Path(h.tree, "x.txt").write_text("x", encoding="utf-8")
        self.assertEqual(h.run(), 1, h.text)
        self.assertFalse(os.path.exists(os.path.join(h.tree, "AGENTS.md")))
        self.assertIn("repo samm ebaõnnestus", h.text)

    def test_a_failed_step_is_reported_once_without_a_doubled_label(self):
        h = self.make(self.answers("j", "e"))
        os.makedirs(h.tree)
        pathlib.Path(h.tree, "x.txt").write_text("x", encoding="utf-8")
        h.run()
        self.assertNotIn("VIGA VIGA", h.text)
        self.assertIn("ei saa teha: kaust on olemas", h.text)

    def test_harness_only_works_in_a_non_empty_folder_and_shows_no_repo_plan(self):
        folder = os.path.join(self.tmp.name, "out", "proj")
        os.makedirs(os.path.join(folder, "b"))
        pathlib.Path(folder, "b", "keep.txt").write_text("k", encoding="utf-8")
        data = flow.build_metadata("proj", folder, {}, [{"nimi": "b", "url": FAKE_URL, "alamkaust": "b", "remote": "origin", "tyyp": "muu"}],
                                   os.path.join(self.tmp.name, "h"), "2026-10-28")
        meta = pathlib.Path(folder, config.METADATA_FILE)
        meta.write_text(config.dumps(data), encoding="utf-8")
        os.chmod(meta, 0o600)
        code, out, _, _ = run_main(["--no-effects", "--vaikimisi", "--nimi", "proj", "--kaust", folder, "--harness"], today="2026-10-28",
                                   services=self.services, prefs_path=os.path.join(self.tmp.name, "p.toml"),
                                   token_base=os.path.join(self.tmp.name, "h2", ".t"))
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(folder, "b", "AGENTS.md")))
        self.assertEqual(pathlib.Path(folder, "b", "keep.txt").read_text(encoding="utf-8"), "k")
        self.assertFalse(any(line.startswith("Repod:") for line in out))


class DefaultsFlagsTest(Stage3Base):
    def args(self, *flags):
        folder = os.path.join(self.tmp.name, "out", "proj")
        paths = {"prefs_path": os.path.join(self.tmp.name, "p.toml"), "token_base": os.path.join(self.tmp.name, "h", ".minu_teadmised")}
        return folder, run_main(["--no-effects", "--vaikimisi", "--nimi", "proj", "--kaust", folder, *flags], today="2026-10-28",
                                services=self.services, **paths)

    def test_klooni_and_harness_need_no_questions(self):
        folder, (code, out, _, _) = self.args("--klooni", "--harness")
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isdir(os.path.join(folder, ".git")))        # no repos in the metadata: git init
        self.assertTrue(os.path.isfile(os.path.join(folder, "AGENTS.md")))

    def test_harness_alone_does_not_init_a_repository(self):
        folder, (code, out, _, _) = self.args("--harness")
        self.assertEqual(code, 0, out)
        self.assertFalse(os.path.exists(os.path.join(folder, ".git")))
        self.assertTrue(os.path.isfile(os.path.join(folder, "AGENTS.md")))

    def test_without_the_flags_nothing_is_cloned_or_copied(self):
        folder, (code, out, _, _) = self.args()
        self.assertEqual(code, 0, out)
        self.assertEqual(sorted(os.listdir(folder)), [".gitignore", config.METADATA_FILE])

    def test_the_flags_alone_are_usage_errors(self):
        for flag in ("--klooni", "--harness"):
            with self.assertRaises(SystemExit) as caught:
                run_main(["--no-effects", flag])
            self.assertEqual(caught.exception.code, 2)

    def test_defaults_mode_clones_the_metadata_repos(self):
        folder = os.path.join(self.tmp.name, "out2", "proj")
        os.makedirs(folder)
        data = flow.build_metadata("proj", folder, {}, [{"nimi": "b", "url": FAKE_URL, "alamkaust": "b", "remote": "origin", "tyyp": "muu"}],
                                   os.path.join(self.tmp.name, "h"), "2026-10-28")
        pathlib.Path(folder, config.METADATA_FILE).write_text(config.dumps(data), encoding="utf-8")
        os.chmod(os.path.join(folder, config.METADATA_FILE), 0o600)
        code, out, _, _ = run_main(["--no-effects", "--vaikimisi", "--nimi", "proj", "--kaust", folder, "--klooni", "--harness"],
                                   today="2026-10-28", services=self.services,
                                   prefs_path=os.path.join(self.tmp.name, "p2.toml"), token_base=os.path.join(self.tmp.name, "h2", ".t"))
        self.assertEqual(code, 0, out)
        self.assertTrue(os.path.isfile(os.path.join(folder, "b", "README.md")))
        self.assertTrue(os.path.isfile(os.path.join(folder, "b", "AGENTS.md")))


class HelpersTest(unittest.TestCase):
    def test_work_tree_is_the_first_repos_folder_or_the_project_folder(self):
        self.assertEqual(flow.work_tree("/p", [{"alamkaust": "a/b"}, {"alamkaust": "c"}]), "/p/a/b")
        self.assertEqual(flow.work_tree("/p", []), "/p")

    def test_services_default_to_nothing(self):
        self.assertIsNone(flow._service({}, "runner"))
        self.assertEqual(flow._service({"services": {"a": 1}}, "a"), 1)
        self.assertEqual(flow._service({"services": None}, "a", 5), 5)


if __name__ == "__main__":
    unittest.main()


class HarnessWarningTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def warnings(self, repos_data):
        return check._harness_warnings(self.tmp.name, repos_data)

    def test_no_working_tree_means_no_warning(self):
        self.assertEqual(self.warnings([{"alamkaust": "missing"}]), [])

    def test_missing_agents_file_and_missing_block_are_warnings(self):
        tree = os.path.join(self.tmp.name, "b")
        os.makedirs(tree)
        self.assertIn("AGENTS.md puudub", self.warnings([{"alamkaust": "b"}])[0])
        pathlib.Path(tree, "AGENTS.md").write_text("# Mine\n", encoding="utf-8")
        self.assertIn("plokk puudub", self.warnings([{"alamkaust": "b"}])[0])
        pathlib.Path(tree, "AGENTS.md").write_text(f"# Mine\n{harness.BEGIN}\n{harness.END}\n", encoding="utf-8")
        self.assertEqual(self.warnings([{"alamkaust": "b"}]), [])

    def test_unreadable_agents_file_is_a_warning(self):
        tree = os.path.join(self.tmp.name, "b")
        os.makedirs(tree)
        pathlib.Path(tree, "AGENTS.md").write_bytes(b"\xff\xfe")
        self.assertIn("ei saa lugeda", self.warnings([{"alamkaust": "b"}])[0])

    def test_no_repos_or_odd_data_checks_the_project_folder(self):
        for odd in (None, [], ["x"], [{"alamkaust": 5}], [{"alamkaust": "../out"}]):
            self.assertIn("AGENTS.md puudub", self.warnings(odd)[0], odd)

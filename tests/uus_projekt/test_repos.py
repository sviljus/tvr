import os
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import repos

GIT_ID = ["-c", "user.name=t", "-c", "user.email=t@example.org", "-c", "commit.gpgsign=false"]
FAKE_URL = "https://git.example.org/a/b.git"


def git(*args, cwd=None):
    result = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def repo(alamkaust="proj", remote="origin", url=FAKE_URL):
    return {"nimi": alamkaust, "url": url, "alamkaust": alamkaust, "remote": remote, "tyyp": "muu"}


class Plain(unittest.TestCase):
    """A temp dir with an empty project folder."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "project")
        os.makedirs(self.folder)


class GitFixture(Plain):
    """Adds a local bare repository (built once per class) that stands in for FAKE_URL (url.<path>.insteadOf)."""

    @classmethod
    def setUpClass(cls):
        cls.shared = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.shared.cleanup)
        work = os.path.join(cls.shared.name, "work")
        git("init", "-q", work)
        with open(os.path.join(work, "README.md"), "w", encoding="utf-8") as handle:
            handle.write("hello\n")
        git("add", "README.md", cwd=work)
        git(*GIT_ID, "commit", "-q", "-m", "init", cwd=work)
        cls.bare = os.path.join(cls.shared.name, "bare.git")
        git("clone", "-q", "--bare", work, cls.bare)

    def setUp(self):
        super().setUp()
        self.config = ("-c", f"url.{self.bare}.insteadOf={FAKE_URL}", "-c", "protocol.file.allow=always")

    def apply(self, steps, **kwargs):
        return repos.apply_repos(steps, extra_config=self.config, **kwargs)


class PlanTest(Plain):
    def test_no_repos_means_git_init_in_the_project_folder(self):
        self.assertEqual(repos.plan_repos(self.folder, []), [repos.Step("init", self.folder, note="repot pole: git init")])

    def test_first_repo_is_cloned_and_further_ones_become_remotes_of_the_same_clone(self):
        steps = repos.plan_repos(self.folder, [repo(), repo(remote="gitlab", url="https://gitlab.example.org/a/b.git")])
        self.assertEqual([s.kind for s in steps], ["clone", "remote"])
        self.assertEqual({s.path for s in steps}, {os.path.join(self.folder, "proj")})

    def test_two_sub_folders_are_two_clones(self):
        steps = repos.plan_repos(self.folder, [repo("a"), repo("b")])
        self.assertEqual([(s.kind, os.path.basename(s.path)) for s in steps], [("clone", "a"), ("clone", "b")])

    def test_an_empty_folder_is_cloned_into(self):
        os.makedirs(os.path.join(self.folder, "proj"))
        self.assertEqual(repos.plan_repos(self.folder, [repo()])[0].kind, "clone")

    def test_an_existing_git_repo_only_gets_remotes(self):
        git("init", "-q", os.path.join(self.folder, "proj"))
        step = repos.plan_repos(self.folder, [repo()])[0]
        self.assertEqual(step.kind, "remote")

    def test_a_non_empty_non_git_folder_is_an_error_and_its_extra_remotes_are_dropped(self):
        os.makedirs(os.path.join(self.folder, "proj"))
        with open(os.path.join(self.folder, "proj", "x.txt"), "w", encoding="utf-8") as handle:
            handle.write("x")
        steps = repos.plan_repos(self.folder, [repo(), repo(remote="second", url="https://h.example.org/x.git")])
        self.assertEqual([s.kind for s in steps], ["viga"])

    def test_a_symlinked_target_or_parent_is_refused(self):
        outside = os.path.join(self.tmp.name, "outside")
        os.makedirs(outside)
        os.symlink(outside, os.path.join(self.folder, "proj"))
        self.assertEqual(repos.plan_repos(self.folder, [repo()])[0].kind, "viga")
        os.symlink(outside, os.path.join(self.folder, "dir"))
        self.assertEqual(repos.plan_repos(self.folder, [repo("dir/inner")])[0].kind, "viga")

    def test_a_symlinked_project_folder_is_refused(self):
        link = os.path.join(self.tmp.name, "link")
        os.symlink(self.folder, link)
        self.assertEqual(repos.plan_repos(link, [repo()])[0].kind, "viga")

    def test_describe_names_every_kind(self):
        for kind in ("init", "clone", "remote", "viga"):
            self.assertIn("proj", repos.describe(repos.Step(kind, "/p/proj", "origin", FAKE_URL, "miks")))


class ApplyTest(GitFixture):
    def test_clone_fetches_the_files_and_names_the_remote(self):
        steps = repos.plan_repos(self.folder, [repo(remote="upstream")])
        [(step, ok, message)] = self.apply(steps)
        self.assertTrue(ok, message)
        self.assertTrue(os.path.isfile(os.path.join(self.folder, "proj", "README.md")))
        self.assertEqual(git("-C", step.path, "remote"), "upstream")

    def test_extra_remote_is_added_and_a_rerun_is_idempotent(self):
        other = "https://gitlab.example.org/a/b.git"
        steps = repos.plan_repos(self.folder, [repo(), repo(remote="gitlab", url=other)])
        self.assertTrue(all(ok for _, ok, _ in self.apply(steps)))
        self.assertEqual(git("-C", os.path.join(self.folder, "proj"), "remote").split(), ["gitlab", "origin"])
        again = self.apply(repos.plan_repos(self.folder, [repo(), repo(remote="gitlab", url=other)]))
        self.assertTrue(all(ok for _, ok, _ in again), again)

    def test_a_remote_pointing_elsewhere_is_reported_and_left_alone(self):
        target = os.path.join(self.folder, "proj")
        git("init", "-q", target)
        git("-C", target, "remote", "add", "origin", "https://other.example.org/x.git")
        [(_, ok, message)] = self.apply(repos.plan_repos(self.folder, [repo()]))
        self.assertFalse(ok)
        self.assertIn("viitab mujale", message)
        self.assertEqual(git("-C", target, "remote", "get-url", "origin"), "https://other.example.org/x.git")

    def test_init_creates_a_repository(self):
        [(_, ok, _)] = repos.apply_repos(repos.plan_repos(self.folder, []))
        self.assertTrue(ok)
        self.assertTrue(os.path.isdir(os.path.join(self.folder, ".git")))

    def test_an_error_step_is_reported_not_run_and_does_not_stop_the_others(self):
        os.makedirs(os.path.join(self.folder, "a"))
        with open(os.path.join(self.folder, "a", "x"), "w", encoding="utf-8") as handle:
            handle.write("x")
        results = self.apply(repos.plan_repos(self.folder, [repo("a"), repo("b")]))
        self.assertEqual([ok for _, ok, _ in results], [False, True])

    def test_a_failing_clone_is_a_failed_step_with_a_message(self):
        [(_, ok, message)] = repos.apply_repos(repos.plan_repos(self.folder, [repo(url="https://127.0.0.1:1/none.git")]))
        self.assertFalse(ok)
        self.assertTrue(message)

    def test_hooks_from_a_template_do_not_run_during_clone(self):
        template = os.path.join(self.tmp.name, "template")
        os.makedirs(os.path.join(template, "hooks"))
        marker = os.path.join(self.tmp.name, "hook-ran")
        hook = os.path.join(template, "hooks", "post-checkout")
        with open(hook, "w", encoding="utf-8") as handle:
            handle.write(f"#!/bin/sh\ntouch '{marker}'\n")
        os.chmod(hook, 0o755)
        extra = (*self.config, "-c", f"init.templateDir={template}")
        [(_, ok, message)] = repos.apply_repos(repos.plan_repos(self.folder, [repo()]), extra_config=extra)
        self.assertTrue(ok, message)
        self.assertFalse(os.path.exists(marker))

    def test_the_ext_transport_is_refused(self):
        marker = os.path.join(self.tmp.name, "ext-ran")
        step = repos.Step("clone", os.path.join(self.folder, "x"), "origin", f"ext::sh -c 'touch {marker}'")
        [(_, ok, _)] = repos.apply_repos([step])
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(marker))


class ReviewFixesTest(GitFixture):
    def test_extra_remote_is_skipped_when_the_clone_of_its_folder_failed(self):
        git("init", "-q", self.folder)
        os.makedirs(os.path.join(self.folder, "app"))
        broken = repo("app", url="https://127.0.0.1:1/x.git")
        extra = repo("app", remote="up", url=FAKE_URL)
        results = self.apply(repos.plan_repos(self.folder, [broken, extra]))
        self.assertEqual([ok for _, ok, _ in results], [False, False])
        self.assertIn("jäetud", results[1][2])
        self.assertNotIn("remote.up", git("-C", self.folder, "config", "--list"))

    def test_a_fake_empty_dot_git_is_not_a_repository(self):
        git("init", "-q", self.folder)
        os.makedirs(os.path.join(self.folder, "app", ".git"))
        steps = repos.plan_repos(self.folder, [repo("app")])
        self.assertEqual(steps[0].kind, "viga")

    def test_a_gitfile_counts_as_a_repository(self):
        os.makedirs(os.path.join(self.folder, "app"))
        pathlib.Path(self.folder, "app", ".git").write_text("gitdir: /elsewhere\n", encoding="utf-8")
        self.assertEqual(repos.plan_repos(self.folder, [repo("app")])[0].kind, "remote")

    def test_a_remote_is_never_added_to_a_parent_repository(self):
        git("init", "-q", self.folder)
        inner = os.path.join(self.folder, "app")
        os.makedirs(inner)
        [(_, ok, message)] = repos.apply_repos([repos.Step("remote", inner, "up", FAKE_URL)])
        self.assertFalse(ok)
        self.assertIn("pole oma git-repo", message)
        self.assertNotIn("remote.up", git("-C", self.folder, "config", "--list"))

    def test_rerun_is_idempotent_even_with_a_global_insteadof_rule(self):
        home = os.path.join(self.tmp.name, "home")
        os.makedirs(home)
        pathlib.Path(home, ".gitconfig").write_text('[url "git@github.com:"]\n\tinsteadOf = https://github.com/\n', encoding="utf-8")
        target = os.path.join(self.folder, "proj")
        git("init", "-q", target)
        step = repos.Step("remote", target, "origin", "https://github.com/a/b.git")
        with mock.patch.dict(os.environ, {"HOME": home}):
            self.assertTrue(repos.apply_repos([step])[0][1])
            again = repos.apply_repos([step])
        self.assertTrue(again[0][1], again)


class RunGitTest(unittest.TestCase):
    def run_with_env(self):
        captured = {}

        def fake_run(command, **kwargs):
            captured.update(kwargs, command=command)
            return subprocess.CompletedProcess(command, 0, stdout="ok\n", stderr="")

        with mock.patch.dict(os.environ, {"GIT_DIR": "/elsewhere", "GIT_SSH_COMMAND": "evil", "KEEP": "1"}), \
             mock.patch.object(repos.subprocess, "run", fake_run):
            result = repos.run_git(["status"], cwd="/tmp")
        return result, captured

    def test_environment_is_clean_non_interactive_and_has_a_timeout(self):
        result, captured = self.run_with_env()
        env = captured["env"]
        self.assertEqual(result, (0, "ok"))
        self.assertNotIn("GIT_DIR", env)
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(env["GIT_SSH_COMMAND"], "ssh -o BatchMode=yes")
        self.assertEqual(env["KEEP"], "1")
        self.assertEqual(captured["timeout"], repos.CLONE_TIMEOUT)
        self.assertEqual(captured["command"], ["git", "status"])

    def test_missing_git_and_timeout_are_exit_codes_not_crashes(self):
        with mock.patch.object(repos.subprocess, "run", side_effect=FileNotFoundError):
            self.assertEqual(repos.run_git(["x"])[0], 127)
        with mock.patch.object(repos.subprocess, "run", side_effect=subprocess.TimeoutExpired("git", 1)):
            self.assertEqual(repos.run_git(["x"], timeout=1)[0], 124)

    def test_last_line_skips_blank_lines_and_is_empty_for_no_output(self):
        self.assertEqual(repos._last_line("a\n\nb  \n\n"), "b")
        self.assertEqual(repos._last_line("ssh: Could not resolve hostname x\nfatal: Could not read from remote repository.\n\nPlease make sure\nand the repository exists.\n"),
                         "ssh: Could not resolve hostname x / fatal: Could not read from remote repository.")
        self.assertEqual(len(repos._last_line("fatal: " + "x" * 500)), 300)
        self.assertEqual(repos._last_line(""), "")
        self.assertEqual(repos._last_line(None), "")


if __name__ == "__main__":
    unittest.main()

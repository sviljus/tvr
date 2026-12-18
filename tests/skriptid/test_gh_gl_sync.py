import os
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from skriptid_lib import gh_gl_sync as sync

MR_URL = "https://gl.example.org/g/p/-/merge_requests/7"


class FakeRunner:
    """Scripted runner: answers by command prefix; records every call."""

    def __init__(self, answers=None):
        self.calls = []
        self.answers = answers or {}

    def __call__(self, cmd):
        self.calls.append(cmd)
        text = " ".join(cmd)
        for prefix, answer in self.answers.items():
            if text.startswith(prefix):
                return answer
        return (0, "", "")

    def ran(self, prefix):
        return any(" ".join(c).startswith(prefix) for c in self.calls)


def answers(**over):
    base = {
        "git remote get-url": (0, "git@gl.example.org:g/p.git", ""),
        "git log": (0, "abc123 new commit", ""),
        "git rev-parse": (0, "0123456789abcdef", ""),
        "glab mr list": (0, "[]", ""),
        "glab mr create": (0, f"Creating MR\n{MR_URL}", ""),
    }
    base.update(over)
    return base


def run(argv, runner, out=None):
    lines = [] if out is None else out
    code = sync.main(argv, runner, lines.append)
    return code, lines


class ParseRemoteTest(unittest.TestCase):
    def test_forms(self):
        self.assertEqual(sync.parse_remote_url("git@gl.example.org:g/sub/p.git"), ("gl.example.org", "g/sub/p"))
        self.assertEqual(sync.parse_remote_url("ssh://git@gl.example.org/g/p.git"), ("gl.example.org", "g/p"))
        self.assertEqual(sync.parse_remote_url("https://user@gl.example.org/g/p"), ("gl.example.org", "g/p"))

    def test_unparseable_fails(self):
        with self.assertRaises(sync.SyncError):
            sync.parse_remote_url("not a url")


class ValidateTest(unittest.TestCase):
    def check(self, *argv):
        args = sync.build_parser().parse_args(list(argv))
        args.sync_branch = args.sync_branch or "sync/dev-to-main"
        sync.validate(args)

    def test_defaults_ok(self):
        self.check()

    def test_bad_names_fail_closed(self):
        for bad in (["--branch=-x"], ["--branch", "a..b"], ["--mr-target", "a b"], ["--branch", "main"]):
            with self.assertRaises(sync.SyncError, msg=bad):
                self.check(*bad)

    def test_sync_branch_rules(self):
        for bad in (["--sync-branch", "dev"], ["--sync-branch", "main"], ["--sync-branch", "feature/x"]):
            with self.assertRaises(sync.SyncError, msg=bad):
                self.check(*bad)

    def test_env_defaults(self):
        with mock.patch.dict(os.environ, {"SYNC_BRANCH": "release"}):
            self.assertEqual(sync.build_parser().parse_args([]).branch, "release")


class SyncFlowTest(unittest.TestCase):
    def test_up_to_date_does_nothing_else(self):
        runner = FakeRunner(answers(**{"git log": (0, "", "")}))
        code, lines = run([], runner)
        self.assertEqual(code, 0)
        self.assertIn("ajakohane", lines[0])
        self.assertFalse(runner.ran("git push"))

    def test_dry_run_is_default_and_pushes_nothing(self):
        runner = FakeRunner(answers())
        code, lines = run([], runner)
        self.assertEqual(code, 0)
        self.assertIn("kuivjooks", lines[-1])
        self.assertFalse(runner.ran("git push"))
        self.assertFalse(runner.ran("glab"))

    def test_diverged_target_refuses(self):
        runner = FakeRunner(answers(**{"git merge-base": (1, "", "")}))
        code, _ = run(["--execute"], runner)
        self.assertEqual(code, 1)
        self.assertFalse(runner.ran("git push"))

    def test_execute_creates_mr_and_never_force_pushes_dev(self):
        runner = FakeRunner(answers())
        code, lines = run(["--execute"], runner)
        self.assertEqual(code, 0)
        self.assertIn(MR_URL, lines[-1])
        pushes = [c for c in runner.calls if c[:2] == ["git", "push"]]
        self.assertEqual(len(pushes), 2)
        self.assertNotIn("--force", pushes[0])
        self.assertIn("--force", pushes[1])
        self.assertTrue(pushes[1][-1].endswith("refs/heads/sync/dev-to-main"))
        self.assertTrue(runner.ran("glab mr create --repo gl.example.org/g/p"))

    def test_existing_mr_is_not_duplicated(self):
        listing = '[{"web_url": "%s"}]' % MR_URL
        runner = FakeRunner(answers(**{"glab mr list": (0, listing, "")}))
        code, lines = run(["--execute"], runner)
        self.assertEqual(code, 0)
        self.assertIn(MR_URL, lines[-1])
        self.assertFalse(runner.ran("glab mr create"))

    def test_existing_mr_without_url(self):
        runner = FakeRunner(answers(**{"glab mr list": (0, '[{"iid": 1}]', "")}))
        code, lines = run(["--execute"], runner)
        self.assertEqual(code, 0)
        self.assertIn("URL puudub", lines[-1])

    def test_no_mr_flag_stops_after_push(self):
        runner = FakeRunner(answers())
        code, _ = run(["--execute", "--no-mr"], runner)
        self.assertEqual(code, 0)
        self.assertFalse(runner.ran("glab"))

    def test_missing_glab_login_fails_closed(self):
        runner = FakeRunner(answers(**{"glab auth status": (1, "", "no")}))
        code, _ = run(["--execute"], runner)
        self.assertEqual(code, 1)
        self.assertFalse(runner.ran("glab mr create"))

    def test_glab_list_and_create_errors(self):
        for key in ("glab mr list", "glab mr create"):
            runner = FakeRunner(answers(**{key: (1, "", "boom")}))
            self.assertEqual(run(["--execute"], runner)[0], 1, key)

    def test_git_failure_reports_error(self):
        runner = FakeRunner(answers(**{"git fetch": (128, "", "fatal")}))
        self.assertEqual(run([], runner)[0], 1)

    def test_explicit_repo_skips_remote_lookup_and_mr_without_url_prints_output(self):
        runner = FakeRunner(answers(**{"glab mr create": (0, "created", "")}))
        code, lines = run(["--execute", "--gitlab-repo", "h.example/g/p"], runner)
        self.assertEqual(code, 0)
        self.assertFalse(runner.ran("git remote get-url"))
        self.assertIn("created", lines[-1])


class SystemRunnerTest(unittest.TestCase):
    def test_returns_code_and_output(self):
        code, out, _ = sync.system_runner(["echo", "hi"])
        self.assertEqual((code, out), (0, "hi"))


if __name__ == "__main__":
    unittest.main()

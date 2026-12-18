import contextlib
import io
import os
import tempfile
import unittest

from _setup import SCRIPTS  # noqa: F401
from skriptid_lib import pr_loo

URL = "https://github.com/o/r/pull/9"
TITLE = "feat(scripts): lisa asi"
BODY = "## Mis ja miks\nx\n\n## Testitav kirjeldus\n1. y\n"


class Runner:
    def __init__(self, branch="feat/x", status="", head="abc", remote=(0, "abc", ""), create=(0, URL, "")):
        self.calls = []
        self.answers = {
            "git symbolic-ref --short -q HEAD": (0, branch, ""),
            "git status --porcelain": (0, status, ""),
            "git rev-parse HEAD": (0, head, ""),
            f"git rev-parse refs/remotes/origin/{branch}": remote,
        }
        self.create = create

    def __call__(self, cmd):
        self.calls.append(cmd)
        text = " ".join(cmd)
        if text.startswith("gh pr create"):
            return self.create
        return self.answers.get(text, (1, "", "unexpected " + text))


class PrLooTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.body = os.path.join(self.tmp.name, "body.md")
        with open(self.body, "w", encoding="utf-8") as handle:
            handle.write(BODY)

    def run_main(self, runner, *extra, title=TITLE, body=None):
        out = []
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            code = pr_loo.main(["--title", title, "--body-file", body or self.body, *extra], runner, out.append)
        return code, out, err.getvalue()

    def test_dry_run_checks_but_creates_nothing(self):
        runner = Runner()
        code, out, _ = self.run_main(runner)
        self.assertEqual(code, 0)
        self.assertTrue(any("Kuivjooks" in line for line in out))
        self.assertFalse(any(call[:3] == ["gh", "pr", "create"] for call in runner.calls))

    def test_execute_creates_the_pr_and_prints_url_and_next_step(self):
        runner = Runner()
        code, out, _ = self.run_main(runner, "--execute")
        self.assertEqual(code, 0)
        self.assertIn(URL, out)
        self.assertTrue(any("CI-jälgimine" in line for line in out))
        create = [call for call in runner.calls if call[:3] == ["gh", "pr", "create"]][0]
        self.assertEqual(create[create.index("--base") + 1], "main")
        self.assertEqual(create[create.index("--head") + 1], "feat/x")
        self.assertEqual(create[create.index("--title") + 1], TITLE)
        self.assertEqual(create[create.index("--body-file") + 1], self.body)

    def test_bad_titles_are_refused(self):
        for title in ("lisa asi", "feat: ", "Feat(x): a", "feat(x) a", "feat(x): a\n"):
            with self.subTest(title=title):
                code, _, err = self.run_main(Runner(), "--execute", title=title)
                self.assertEqual(code, 1)
                self.assertIn("Pealkiri", err)

    def test_every_conventional_type_is_accepted(self):
        for kind in ("feat", "fix", "docs", "test", "refactor", "chore", "ci", "build", "perf", "style", "revert"):
            with self.subTest(kind=kind):
                self.assertEqual(self.run_main(Runner(), title=f"{kind}(x): a")[0], 0)
        self.assertEqual(self.run_main(Runner(), title="chore: a")[0], 0)

    def test_protected_list_is_trimmed_and_ignores_empty_items(self):
        code, _, err = self.run_main(Runner(branch="feat/x"), "--protected", " dev , ,feat/x")
        self.assertEqual(code, 1)
        self.assertIn("kaitstud", err)

    def test_ai_attribution_in_title_or_body_is_refused(self):
        with open(self.body, "w", encoding="utf-8") as handle:
            handle.write(BODY + "\nCo-Authored-By: Claude <noreply@anthropic.com>\n")
        code, _, err = self.run_main(Runner())
        self.assertEqual(code, 1)
        self.assertIn("AI-omistuse", err)
        with open(self.body, "w", encoding="utf-8") as handle:
            handle.write(BODY)
        code, _, err = self.run_main(Runner(), title="feat(x): Generated with a tool")
        self.assertEqual(code, 1)
        self.assertIn("AI-omistuse", err)

    def test_a_branch_that_collides_with_a_tag_is_normalised_before_the_protected_check(self):
        code, _, err = self.run_main(Runner(branch="heads/main"), "--execute")
        self.assertEqual(code, 1)
        self.assertIn("kaitstud", err)

    def test_detached_head_is_refused(self):
        runner = Runner()
        runner.answers["git symbolic-ref --short -q HEAD"] = (1, "", "")
        code, _, err = self.run_main(runner)
        self.assertEqual(code, 1)
        self.assertIn("eraldatud", err)

    def test_body_without_the_test_section_is_refused(self):
        with open(self.body, "w", encoding="utf-8") as handle:
            handle.write("## Mis ja miks\nx\n")
        code, _, err = self.run_main(Runner(), "--execute")
        self.assertEqual(code, 1)
        self.assertIn("Testitav kirjeldus", err)

    def test_missing_body_file_is_a_short_error(self):
        code, _, err = self.run_main(Runner(), body=os.path.join(self.tmp.name, "no.md"))
        self.assertEqual(code, 1)
        self.assertIn("Ei saa lugeda", err)

    def test_protected_base_and_detached_branches_are_refused(self):
        for branch in ("main", "dev"):
            with self.subTest(branch=branch):
                code, _, err = self.run_main(Runner(branch=branch), "--execute")
                self.assertEqual(code, 1)
                self.assertIn("kaitstud", err)

    def test_the_base_branch_is_refused_even_when_not_in_the_protected_list(self):
        code, _, err = self.run_main(Runner(branch="release"), "--base", "release", "--protected", "x")
        self.assertEqual(code, 1)
        self.assertIn("kaitstud", err)

    def test_dirty_tree_is_refused(self):
        code, _, err = self.run_main(Runner(status=" M a.py"), "--execute")
        self.assertEqual(code, 1)
        self.assertIn("ei ole puhas", err)

    def test_unpushed_or_diverged_head_is_refused(self):
        for remote in ((1, "", "no ref"), (0, "other", "")):
            with self.subTest(remote=remote):
                code, _, err = self.run_main(Runner(remote=remote), "--execute")
                self.assertEqual(code, 1)
                self.assertIn("push'i", err)

    def test_bad_base_or_remote_names_are_refused(self):
        for flag in ("--base", "--remote"):
            for value in ("a b", "a..b", "x/", "x.lock", "x."):
                with self.subTest(flag=flag, value=value):
                    code, _, err = self.run_main(Runner(), flag, value)
                    self.assertEqual(code, 1)
                    self.assertIn("lihtsad", err)

    def test_git_failure_is_reported(self):
        runner = Runner()
        runner.answers["git status --porcelain"] = (128, "", "boom")
        code, _, err = self.run_main(runner)
        self.assertEqual(code, 1)
        self.assertIn("boom", err)

    def test_gh_failure_and_missing_url_are_reported(self):
        for create, text in (((1, "", "denied"), "denied"), ((0, "created", ""), "URL")):
            with self.subTest(text=text):
                code, _, err = self.run_main(Runner(create=create), "--execute")
                self.assertEqual(code, 1)
                self.assertIn(text, err)

    def test_system_runner_returns_code_and_stripped_output(self):
        code, out, _ = pr_loo.system_runner(["python3", "-c", "print('hi')"])
        self.assertEqual((code, out), (0, "hi"))


if __name__ == "__main__":
    unittest.main()

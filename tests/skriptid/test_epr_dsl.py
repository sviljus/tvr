import contextlib
import io
import os
import tempfile
import unittest

from _setup import SCRIPTS  # noqa: F401
from skriptid_lib import epr_dsl

GOOD = """declaration:
  description: "Registreerimine. Issue #6."
  returns:
    - field: id
      type: string

step:
  return:
    id: "R-1"
  status: 201
  next: end

fail:
  return:
    error: "BAD"
  status: 400
  next: end
"""


def write(root, relative, text):
    path = os.path.join(root, relative)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    return path


class FileChecks(unittest.TestCase):
    def test_good_file_passes(self):
        self.assertEqual(epr_dsl.check_file("f.yml", GOOD), [])

    def test_technical_issue_marker_passes(self):
        text = GOOD.replace("Issue #6.", "Issue: tehniline.")
        self.assertEqual(epr_dsl.check_file("f.yml", text), [])

    def test_missing_declaration(self):
        self.assertEqual(epr_dsl.check_file("f.yml", "step:\n  status: 200\n"), ["f.yml: missing `declaration:` block"])

    def test_declaration_without_description(self):
        text = GOOD.replace('  description: "Registreerimine. Issue #6."\n', "")
        self.assertIn("f.yml: declaration has no `description:`", epr_dsl.check_file("f.yml", text))

    def test_description_without_issue(self):
        text = GOOD.replace("Issue #6.", "ilma viiteta.")
        problems = epr_dsl.check_file("f.yml", text)
        self.assertTrue(any("names no issue" in problem for problem in problems))

    def test_declaration_without_returns(self):
        text = GOOD.replace("  returns:\n    - field: id\n      type: string\n", "")
        self.assertIn("f.yml: declaration has no `returns:` list", epr_dsl.check_file("f.yml", text))

    def test_only_success_is_not_enough(self):
        text = GOOD.replace("status: 400", "status: 200")
        self.assertIn("f.yml: no failure (4xx/5xx) response", epr_dsl.check_file("f.yml", text))

    def test_only_failure_is_not_enough(self):
        text = GOOD.replace("status: 201", "status: 404")
        self.assertIn("f.yml: no success (2xx) response", epr_dsl.check_file("f.yml", text))

    def test_declaration_block_stops_at_next_top_level_key_and_keeps_comments(self):
        block = epr_dsl.declaration_block("declaration:\n  a: 1\n# c\n  b: 2\nnext:\n  x: 1\n")
        self.assertEqual(block, ["  a: 1", "# c", "  b: 2"])


class TreeChecks(unittest.TestCase):
    def test_endpoints_walk_skips_guards_and_other_files(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "epr/GET/v1/ping.yml", GOOD)
            write(root, "epr/POST/v1/a/b.yml", GOOD)
            write(root, "epr/GET/.guard.yml", GOOD)
            write(root, "epr/GET/v1/notes.txt", "x")
            write(root, "epr/OTHER/x.yml", GOOD)
            write(root, "stray.txt", "x")
            found = [(method, route) for method, route, _path in epr_dsl.endpoints(root)]
            self.assertEqual(found, [("get", "/epr/v1/ping"), ("post", "/epr/v1/a/b")])

    def test_check_tree_reports_problems_per_file(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "epr/GET/v1/ok.yml", GOOD)
            write(root, "epr/GET/v1/bad.yml", "step:\n  status: 200\n")
            problems = epr_dsl.check_tree(root)
            self.assertEqual(len(problems), 1)
            self.assertIn("bad.yml", problems[0])

    def test_missing_root_fails_cleanly(self):
        self.assertEqual(len(epr_dsl.check_tree("/nonexistent/epr-dsl")), 1)

    def test_empty_tree_fails(self):
        with tempfile.TemporaryDirectory() as root:
            self.assertEqual(len(epr_dsl.check_tree(root)), 1)

    def test_main_ok_and_fail(self):
        with tempfile.TemporaryDirectory() as root:
            write(root, "epr/GET/v1/ok.yml", GOOD)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(epr_dsl.main([root]), 0)
            self.assertIn("OK", out.getvalue())
            write(root, "epr/GET/v1/bad.yml", "x: 1\n")
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertEqual(epr_dsl.main([root]), 1)
            self.assertIn("FAIL", err.getvalue())

    def test_main_defaults_to_dsl_directory(self):
        cwd = os.getcwd()
        with tempfile.TemporaryDirectory() as root:
            write(root, "DSL/epr/GET/v1/ok.yml", GOOD)
            os.chdir(root)
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(epr_dsl.main([]), 0)
            finally:
                os.chdir(cwd)


if __name__ == "__main__":
    unittest.main()

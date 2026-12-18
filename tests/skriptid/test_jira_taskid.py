import copy
import json
import os
import tempfile
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from skriptid_lib import jira_taskid as jt

SHA = "0123456789abcdef0123456789abcdef01234567"
PR_URL = "https://github.com/o/r/pull/7"


def good_spec():
    link = {"url": "https://wiki.example.org/x", "note": "loe nõue"}
    return {
        "id": "demo",
        "epic": {
            "summary": "Demo EPIC", "goal": "Eesmärk", "why": "Põhjus", "context": [link],
            "scope_in": ["a"], "scope_out": ["b"], "risks": ["r"],
            "acs": [{"id": "AC-1", "text": "Kui X, siis Y.", "example": "x -> y"}],
        },
        "tasks": [
            {"id": "T1", "summary": "Tee üks", "covers": ["AC-1"], "context": "Miks",
             "confluence": [link], "prerequisites": [{"what": "DB", "check": "make db"}],
             "scope_in": ["i"], "scope_out": ["o"],
             "implementation": {"component": "Ruuter", "files": ["a.yml"], "notes": "märkus"},
             "acs": [{"id": "AC-1", "text": "Kui A, siis B.", "example": "a -> b"},
                     {"id": "AC-2", "text": "Kui vigane, siis 400.", "example": "x -> 400", "negative": True}],
             "testing": [{"what": "ühik", "command": "make test T=a", "expected": "1 passed"}],
             "open_questions": [], "dod_extra": ["lisa"]},
            {"id": "T2", "summary": "Tee kaks", "covers": ["AC-1"], "context": "Miks", "blocked_by": ["T1"],
             "confluence": [link], "prerequisites": [], "scope_in": ["i"], "scope_out": ["o"],
             "implementation": {"component": "Resql", "files": ["b.sql"], "notes": "n"},
             "acs": [{"id": "AC-1", "text": "Kui A, siis B.", "example": "a -> b", "negative": True}],
             "testing": [{"what": "t", "command": "c", "expected": "e"}], "open_questions": ["küsimus"]},
        ],
    }


def problems_of(mutate):
    spec = good_spec()
    mutate(spec)
    return jt.lint(spec)


class LintTest(unittest.TestCase):
    def test_good_spec_passes(self):
        self.assertEqual(jt.lint(good_spec()), [])

    def test_not_object(self):
        self.assertEqual(jt.lint([]), ["spec peab olema JSON objekt"])

    def has(self, mutate, text):
        self.assertTrue(any(text in p for p in problems_of(mutate)), problems_of(mutate))

    def test_spec_id(self):
        self.has(lambda s: s.update(id="Bad Id"), "spec: id")

    def test_epic_missing(self):
        self.has(lambda s: s.pop("epic"), "epic: puudub")

    def test_epic_fields(self):
        self.has(lambda s: s["epic"].pop("goal"), "goal puudub")
        self.has(lambda s: s["epic"].pop("scope_out"), "scope_out puudub")
        self.has(lambda s: s["epic"].pop("context"), "Confluence'i viited puuduvad")

    def test_link_needs_https_and_note(self):
        self.has(lambda s: s["epic"]["context"].append({"url": "http://x", "note": ""}), "viide 2")

    def test_no_tasks(self):
        self.has(lambda s: s.update(tasks=[]), "taskid puuduvad")

    def test_task_not_object(self):
        self.has(lambda s: s["tasks"].append("x"), "task peab olema objekt")

    def test_duplicate_task_id(self):
        self.has(lambda s: s["tasks"][1].update(id="T1"), "id kordub")

    def test_task_bad_id(self):
        self.has(lambda s: s["tasks"][0].update(id="X1"), "id peab olema kujul T")

    def test_task_fields(self):
        self.has(lambda s: s["tasks"][0].pop("summary"), "summary puudub")
        self.has(lambda s: s["tasks"][0].pop("scope_in"), "scope_in puudub")
        self.has(lambda s: s["tasks"][0].pop("open_questions"), "open_questions puudub")
        self.has(lambda s: s["tasks"][0].pop("testing"), "testing vajab")
        self.has(lambda s: s["tasks"][0].update(implementation={"component": "x"}), "implementation vajab")

    def test_covers(self):
        self.has(lambda s: s["tasks"][0].update(covers=[]), "covers puudub")
        self.has(lambda s: s["tasks"][0].update(covers=["AC-9"]), "tundmatule AC-le")

    def test_uncovered_ac(self):
        def add(spec):
            spec["epic"]["acs"].append({"id": "AC-2", "text": "Kui Z, siis W.", "example": "z -> w"})
        self.has(add, "ükski task ei kata")

    def test_prerequisites(self):
        self.has(lambda s: s["tasks"][0].pop("prerequisites"), "prerequisites puudub")
        self.has(lambda s: s["tasks"][0].update(prerequisites=[{"what": "x"}]), "eeldus vajab")

    def test_ac_rules(self):
        self.has(lambda s: s["tasks"][0]["acs"][0].update(id="X"), "AC-<number>")
        self.has(lambda s: s["tasks"][0]["acs"][1].update(id="AC-1"), "kordub")
        self.has(lambda s: s["tasks"][0]["acs"][0].pop("text"), "tekst puudub")
        self.has(lambda s: s["tasks"][0]["acs"][0].update(text="Töötab hästi"), "ebamäärane sõna")
        self.has(lambda s: s["tasks"][0]["acs"][0].pop("example"), "näide")
        self.has(lambda s: s["tasks"][0].update(acs=[]), "AC-d puuduvad")
        self.has(lambda s: s["tasks"][0]["acs"][1].pop("negative"), "negatiivne juhtum")

    def test_blocked_by(self):
        self.has(lambda s: s["tasks"][1].update(blocked_by=["T9"]), "tundmatu")
        self.has(lambda s: s["tasks"][1].update(blocked_by=["T2"]), "tundmatu või ta ise")

    def test_cycle(self):
        self.has(lambda s: s["tasks"][0].update(blocked_by=["T2"]), "tsükkel")

    def test_secret(self):
        self.has(lambda s: s["tasks"][0].update(context="token: abc123"), "saladusele")


class RenderTest(unittest.TestCase):
    def test_epic(self):
        text = jt.render_epic(good_spec())
        for part in ("h2. Eesmärk", "AC-1: Kui X, siis Y.", "https://wiki.example.org/x - loe nõue"):
            self.assertIn(part, text)

    def test_task(self):
        spec = good_spec()
        text = jt.render_task(spec, spec["tasks"][0], "PRJ-1")
        for part in ("EPIC: PRJ-1. Katab: AC-1.", "AC-2 (negatiivne)", "* lisa", "{{make test T=a}}", "* Commit: -", "Puuduvad"):
            self.assertIn(part, text)
        self.assertIn("* küsimus", jt.render_task(spec, spec["tasks"][1], "PRJ-1"))


class FakeHttp:
    def __init__(self, existing=None, fail_on=None):
        self.calls = []
        self.existing = existing or {}
        self.fail_on = fail_on
        self.counter = 0

    def __call__(self, method, url, headers, body):
        self.calls.append((method, url, headers, body))
        if self.fail_on and self.fail_on in url:
            return 500, None
        if method == "GET":
            for label, key in self.existing.items():
                if label in url:
                    return 200, {"issues": [{"key": key}]}
            return 200, {"issues": []}
        if url.endswith("/issue"):
            self.counter += 1
            return 201, {"key": f"PRJ-{self.counter}"}
        return 204, None


def run_main(argv, runner=None, http=None, env=None):
    lines = []
    with mock.patch.dict(os.environ, env or {}, clear=False):
        code = jt.main(argv, runner or (lambda c: (0, "", "")), http or FakeHttp(), lines.append)
    return code, lines


class SpecFile:
    def __init__(self, spec):
        self.spec = spec

    def __enter__(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.dir.name, "spec.json")
        with open(self.path, "w", encoding="utf-8") as handle:
            json.dump(self.spec, handle)
        return self.path

    def __exit__(self, *exc):
        self.dir.cleanup()


class CliTest(unittest.TestCase):
    def test_lint_ok_and_fail(self):
        with SpecFile(good_spec()) as path:
            code, lines = run_main(["lint", path])
        self.assertEqual((code, lines[0][:2]), (0, "OK"))
        bad = good_spec()
        bad["tasks"] = []
        with SpecFile(bad) as path:
            code, lines = run_main(["lint", path])
        self.assertEqual(code, 1)
        self.assertTrue(lines[0].startswith("FAIL"))

    def test_unreadable_spec(self):
        code, lines = run_main(["lint", "/nonexistent/spec.json"])
        self.assertEqual(code, 1)
        self.assertIn("ei saa lugeda", lines[0])

    def test_create_dry_run_writes_nothing(self):
        http = FakeHttp()
        with SpecFile(good_spec()) as path:
            code, lines = run_main(["create", path], http=http)
        self.assertEqual(code, 0)
        self.assertEqual(http.calls, [])
        self.assertIn("kuivjooks", lines[0])

    def test_create_refuses_bad_spec(self):
        http = FakeHttp()
        bad = good_spec()
        bad["tasks"][0].pop("covers")
        with SpecFile(bad) as path:
            code, lines = run_main(["create", path, "--execute"], http=http)
        self.assertEqual(code, 1)
        self.assertEqual(http.calls, [])
        self.assertIn("midagi ei loodud", lines[0])

    def test_execute_needs_token_base_project(self):
        env = {"JIRA_TOKEN": ""}
        with SpecFile(good_spec()) as path:
            code, lines = run_main(["create", path, "--execute"], env=env)
            self.assertIn("--base ja --project", lines[0])
            code, lines = run_main(["create", path, "--execute", "--base", "https://j.example.org", "--project", "PRJ"], env=env)
            self.assertIn("JIRA_TOKEN puudub", lines[0])
            code, lines = run_main(["create", path, "--execute", "--base", "http://j", "--project", "PRJ"], env={"JIRA_TOKEN": "t"})
            self.assertIn("https://", lines[0])

    def test_execute_creates_epic_tasks_and_links(self):
        http = FakeHttp()
        argv = ["--execute", "--base", "https://j.example.org/", "--project", "PRJ", "--epic-name-field", "customfield_1"]
        with SpecFile(good_spec()) as path:
            code, lines = run_main(["create", path, *argv], http=http, env={"JIRA_TOKEN": "tok", "JIRA_EMAIL": ""})
        self.assertEqual(code, 0)
        posts = [c for c in http.calls if c[0] == "POST"]
        self.assertEqual(len(posts), 4)
        epic_fields = posts[0][3]["fields"]
        self.assertEqual(epic_fields["issuetype"], {"name": "Epic"})
        self.assertEqual(epic_fields["customfield_1"], "Demo EPIC")
        self.assertEqual(posts[1][3]["fields"]["parent"], {"key": "PRJ-1"})
        self.assertEqual(posts[3][3]["inwardIssue"], {"key": "PRJ-3"})
        self.assertEqual(posts[3][3]["outwardIssue"], {"key": "PRJ-2"})
        self.assertEqual(http.calls[0][2]["Authorization"], "Bearer tok")
        self.assertNotIn("tok", "\n".join(lines))

    def test_basic_auth_and_epic_link_field(self):
        http = FakeHttp()
        argv = ["--execute", "--base", "https://j.example.org", "--project", "PRJ", "--epic-link-field", "customfield_2"]
        with SpecFile(good_spec()) as path:
            run_main(["create", path, *argv], http=http, env={"JIRA_TOKEN": "tok", "JIRA_EMAIL": "a@b.c"})
        self.assertTrue(http.calls[0][2]["Authorization"].startswith("Basic "))
        task_fields = [c for c in http.calls if c[0] == "POST"][1][3]["fields"]
        self.assertEqual(task_fields["customfield_2"], "PRJ-1")
        self.assertNotIn("parent", task_fields)

    def test_idempotent_skips_existing(self):
        http = FakeHttp(existing={"jira-demo-epic": "PRJ-90", "jira-demo-t1": "PRJ-91", "jira-demo-t2": "PRJ-92"})
        argv = ["--execute", "--base", "https://j.example.org", "--project", "PRJ"]
        with SpecFile(good_spec()) as path:
            code, lines = run_main(["create", path, *argv], http=http, env={"JIRA_TOKEN": "tok"})
        self.assertEqual(code, 0)
        self.assertEqual([c for c in http.calls if c[0] == "POST"], [])
        self.assertIn("Olemas: T1 -> PRJ-91", lines)

    def test_http_failure_is_reported(self):
        http = FakeHttp(fail_on="/rest/api/2/issue")
        argv = ["--execute", "--base", "https://j.example.org", "--project", "PRJ"]
        with SpecFile(good_spec()) as path:
            code, lines = run_main(["create", path, *argv], http=http, env={"JIRA_TOKEN": "tok"})
        self.assertEqual(code, 1)
        self.assertIn("HTTP 500", lines[0])


class GhFake:
    def __init__(self, pr=None, runs=None, message="feat: PRJ-5 tee", code=0):
        self.pr = pr if pr is not None else {
            "state": "MERGED", "reviewDecision": "", "url": PR_URL, "title": "t",
            "commits": [{"oid": SHA}]}
        self.runs = runs if runs is not None else [{"name": "make ci", "conclusion": "success"}]
        self.message = message
        self.code = code

    def __call__(self, cmd):
        if self.code:
            return self.code, "", "boom"
        text = " ".join(cmd)
        if text.startswith("gh pr view"):
            return 0, json.dumps(self.pr), ""
        if text.endswith("/check-runs"):
            return 0, json.dumps({"check_runs": self.runs}), ""
        return 0, json.dumps({"commit": {"message": self.message}}), ""


def evidence_args(*extra, check="make ci -> ok"):
    return ["evidence", "--pr", "7", "--commit", SHA[:9], "--check", check, *extra]


class EvidenceTest(unittest.TestCase):
    def test_dry_run_prints_block(self):
        code, lines = run_main(evidence_args("--task", "PRJ-5"), runner=GhFake())
        self.assertEqual(code, 0)
        text = "\n".join(lines)
        for part in (f"Commit: {SHA}", f"PR: {PR_URL} (MERGED)", "1 kontrolli", "Kontroll: make ci -> ok", "kuivjooks"):
            self.assertIn(part, text)

    def test_approved_open_pr_is_accepted(self):
        pr = {"state": "OPEN", "reviewDecision": "APPROVED", "url": PR_URL, "title": "PRJ-5", "commits": [{"oid": SHA}]}
        code, _ = run_main(evidence_args(), runner=GhFake(pr=pr))
        self.assertEqual(code, 0)

    def refused(self, argv, runner, text):
        http = FakeHttp()
        code, lines = run_main(argv, runner=runner, http=http, env={"JIRA_TOKEN": "t"})
        self.assertEqual(code, 1)
        self.assertIn(text, lines[-1])
        self.assertEqual(http.calls, [])

    def test_input_validation(self):
        self.refused(["evidence", "--pr", "7", "--commit", "zz", "--check", "x"], GhFake(), "--commit")
        self.refused(evidence_args(check=" "), GhFake(), "--check puudub")
        self.refused(evidence_args("--task", "abc"), GhFake(), "--task")

    def test_gh_failures(self):
        self.refused(evidence_args(), GhFake(code=1), "ebaõnnestus")
        bad = mock.Mock(side_effect=lambda cmd: (0, "not json", ""))
        self.refused(evidence_args(), bad, "ei ole JSON")

    def test_pr_rules(self):
        self.refused(evidence_args(), GhFake(pr={"url": "https://x/y", "commits": []}), "repot")
        pr = {"state": "MERGED", "url": PR_URL, "title": "t", "commits": [{"oid": "f" * 40}]}
        self.refused(evidence_args(), GhFake(pr=pr), "ei kuulu PR-i")
        pr = {"state": "OPEN", "reviewDecision": "", "url": PR_URL, "title": "t", "commits": [{"oid": SHA}]}
        self.refused(evidence_args(), GhFake(pr=pr), "ei ole merge'itud")

    def test_ci_rules(self):
        self.refused(evidence_args(), GhFake(runs=[{"name": "make ci", "conclusion": "failure"}]), "make ci")
        runs = mock.Mock(side_effect=GhFake(runs=[]))
        self.refused(evidence_args(), runs, "kontrolle ei leitud")

    def test_task_must_be_referenced(self):
        self.refused(evidence_args("--task", "PRJ-9"), GhFake(), "ei viita taskile")

    def test_execute_posts_comment(self):
        http = FakeHttp()
        code, lines = run_main(evidence_args("--task", "PRJ-5", "--execute", "--base", "https://j.example.org"),
                               runner=GhFake(), http=http, env={"JIRA_TOKEN": "t"})
        self.assertEqual(code, 0)
        method, url, _, body = http.calls[0]
        self.assertEqual((method, url), ("POST", "https://j.example.org/rest/api/2/issue/PRJ-5/comment"))
        self.assertIn(SHA, body["body"])
        self.assertIn("AC-d ei sulgunud", lines[-1])

    def test_execute_needs_task_and_base(self):
        self.refused(evidence_args("--execute"), GhFake(), "--execute vajab")


class DefaultsTest(unittest.TestCase):
    def test_system_runner(self):
        code, out, _ = jt.system_runner(["echo", "hi"])
        self.assertEqual((code, out), (0, "hi"))

    def test_system_http(self):
        response = mock.MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.read.return_value = b'{"a": 1}'
        with mock.patch("urllib.request.urlopen", return_value=response):
            self.assertEqual(jt.system_http("GET", "https://x", {}, None), (200, {"a": 1}))
            response.read.return_value = b""
            self.assertEqual(jt.system_http("POST", "https://x", {}, {"b": 1}), (200, None))
        error = jt.urllib.error.HTTPError("https://x", 404, "nf", {}, None)
        with mock.patch("urllib.request.urlopen", side_effect=error):
            self.assertEqual(jt.system_http("GET", "https://x", {}, None), (404, None))

    def test_example_spec_passes_lint(self):
        path = os.path.join(SCRIPTS, "..", "docs", "harness", "jira-spec-naide.json")
        code, lines = run_main(["lint", path])
        self.assertEqual((code, lines[0][:2]), (0, "OK"))


class SkillTest(unittest.TestCase):
    def test_skill_has_frontmatter_and_calls_the_script(self):
        path = os.path.join(SCRIPTS, "..", ".claude", "skills", "jira-taskid", "SKILL.md")
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        self.assertTrue(text.startswith("---\nname: jira-taskid\ndescription: "))
        for command in ("jira_taskid.py lint", "jira_taskid.py create", "jira_taskid.py evidence"):
            self.assertIn(command, text)


if __name__ == "__main__":
    unittest.main()

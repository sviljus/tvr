import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from skriptid_lib import epr_openapi

SPEC = {
    "openapi": "3.1.0",
    "info": {"title": "t", "version": "1"},
    "paths": {"/epr/v1/ping": {"get": {"responses": {"200": {"description": "ok"}}}}},
}
DSL = """declaration:
  description: "x Issue #1."
  returns: []
s:
  status: 200
f:
  status: 400
"""


class Runner:
    def __init__(self, build=(0, "", ""), run=(0, "", ""), port=(0, "127.0.0.1:49152", "")):
        self.calls = []
        self.answers = {"build": build, "run": run, "port": port}

    def __call__(self, cmd):
        self.calls.append(cmd)
        if cmd[:2] == ["docker", "build"]:
            return self.answers["build"]
        if cmd[:2] == ["docker", "run"]:
            return self.answers["run"]
        if cmd[:2] == ["docker", "port"]:
            return self.answers["port"]
        return (0, "", "")


def getter_ok(_url):
    return json.dumps(SPEC)


class FetchTests(unittest.TestCase):
    def test_happy_path_returns_spec_and_removes_container(self):
        runner = Runner()
        text = epr_openapi.fetch_spec(runner, getter_ok, lambda _s: None)
        self.assertEqual(json.loads(text), SPEC)
        self.assertEqual(runner.calls[-1][:3], ["docker", "rm", "-f"])
        run_call = next(call for call in runner.calls if call[:2] == ["docker", "run"])
        self.assertIn("RUUTER_ADMIN_ENABLED=true", run_call)
        self.assertIn("127.0.0.1::8088", run_call)

    def test_build_failure(self):
        with self.assertRaises(epr_openapi.OpenapiError):
            epr_openapi.fetch_spec(Runner(build=(1, "", "no")), getter_ok, lambda _s: None)

    def test_run_failure(self):
        with self.assertRaises(epr_openapi.OpenapiError):
            epr_openapi.fetch_spec(Runner(run=(1, "", "busy")), getter_ok, lambda _s: None)

    def test_port_failure_still_cleans_up(self):
        runner = Runner(port=(1, "", "gone"))
        with self.assertRaises(epr_openapi.OpenapiError):
            epr_openapi.fetch_spec(runner, getter_ok, lambda _s: None)
        self.assertEqual(runner.calls[-1][:3], ["docker", "rm", "-f"])

    def test_retries_then_gives_up(self):
        def failing(_url):
            raise OSError("refused")

        sleeps = []
        with self.assertRaises(epr_openapi.OpenapiError):
            epr_openapi.fetch_spec(Runner(), failing, sleeps.append, attempts=3)
        self.assertEqual(len(sleeps), 3)

    def test_retries_then_succeeds(self):
        answers = [OSError("x"), json.dumps(SPEC)]

        def flaky(_url):
            value = answers.pop(0)
            if isinstance(value, Exception):
                raise value
            return value

        text = epr_openapi.fetch_spec(Runner(), flaky, lambda _s: None)
        self.assertEqual(json.loads(text), SPEC)


class GenerateTests(unittest.TestCase):
    def run_main(self, argv, runner=None):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = epr_openapi.main(argv, runner or Runner(), getter_ok, lambda _s: None)
        return code, out.getvalue(), err.getvalue()

    def test_normalize_is_sorted_and_ends_with_newline(self):
        text = epr_openapi.normalize('{"b": 1, "a": 2}')
        self.assertEqual(text, '{\n  "a": 2,\n  "b": 1\n}\n')

    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as root:
            target = os.path.join(root, "x", "openapi.json")
            code, out, _err = self.run_main(["generate", "--output", target])
            self.assertEqual(code, 0)
            self.assertIn("Dry run", out)
            self.assertFalse(os.path.exists(target))

    def test_execute_writes_file_and_dry_run_sees_it_unchanged(self):
        with tempfile.TemporaryDirectory() as root:
            target = os.path.join(root, "x", "openapi.json")
            code, out, _err = self.run_main(["generate", "--output", target, "--execute"])
            self.assertEqual((code, "Wrote" in out), (0, True))
            _code, out, _err = self.run_main(["generate", "--output", target])
            self.assertIn("unchanged", out)

    def test_check_passes_when_up_to_date_and_fails_when_stale_or_missing(self):
        with tempfile.TemporaryDirectory() as root:
            target = os.path.join(root, "openapi.json")
            code, _out, err = self.run_main(["generate", "--output", target, "--check"])
            self.assertEqual(code, 1)
            self.assertIn("out of date", err)
            self.run_main(["generate", "--output", target, "--execute"])
            code, out, _err = self.run_main(["generate", "--output", target, "--check"])
            self.assertEqual((code, "OK" in out), (0, True))
            with open(target, "w", encoding="utf-8") as handle:
                handle.write("{}\n")
            self.assertEqual(self.run_main(["generate", "--output", target, "--check"])[0], 1)

    def test_docker_failure_is_reported(self):
        code, _out, err = self.run_main(["generate"], Runner(build=(1, "", "boom")))
        self.assertEqual(code, 1)
        self.assertIn("FAIL", err)


class ValidateTests(unittest.TestCase):
    def setup_tree(self, root, spec):
        write = lambda rel, text: (os.makedirs(os.path.dirname(os.path.join(root, rel)), exist_ok=True),
                                   open(os.path.join(root, rel), "w", encoding="utf-8").write(text))
        write("DSL/epr/GET/v1/ping.yml", DSL)
        write("openapi.json", json.dumps(spec))
        return os.path.join(root, "DSL"), os.path.join(root, "openapi.json")

    def test_valid_spec_covering_the_dsl_passes(self):
        with tempfile.TemporaryDirectory() as root:
            dsl, spec = self.setup_tree(root, SPEC)
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                self.assertEqual(epr_openapi.main(["validate", "--spec", spec, "--dsl", dsl]), 0)
            self.assertIn("OK", out.getvalue())

    def test_missing_endpoint_fails(self):
        with tempfile.TemporaryDirectory() as root:
            empty = dict(SPEC, paths={})
            dsl, spec = self.setup_tree(root, empty)
            err = io.StringIO()
            with contextlib.redirect_stderr(err):
                self.assertEqual(epr_openapi.main(["validate", "--spec", spec, "--dsl", dsl]), 1)
            self.assertIn("GET /epr/v1/ping is in the DSL", err.getvalue())

    def test_invalid_spec_fails(self):
        with tempfile.TemporaryDirectory() as root:
            broken = {"openapi": "3.1.0", "paths": {}}
            dsl, spec = self.setup_tree(root, broken)
            problems = epr_openapi.validate_spec(broken, dsl)
            self.assertTrue(any("OpenAPI validation failed" in problem for problem in problems))

    def test_missing_validator_is_reported(self):
        with mock.patch.dict(sys.modules, {"openapi_spec_validator": None}):
            problems = epr_openapi.validate_spec(SPEC, tempfile.gettempdir() + "/epr-no-such-dsl")
        self.assertTrue(any("not installed" in problem for problem in problems))


class SystemTests(unittest.TestCase):
    def test_system_runner_returns_code_and_output(self):
        code, out, _err = epr_openapi.system_runner([sys.executable, "-c", "print('hi')"])
        self.assertEqual((code, out), (0, "hi"))

    def test_http_get_reads_the_body(self):
        response = mock.MagicMock()
        response.__enter__.return_value.read.return_value = b'{"a": 1}'
        with mock.patch("urllib.request.urlopen", return_value=response):
            self.assertEqual(epr_openapi.http_get("http://127.0.0.1:1/x"), '{"a": 1}')


if __name__ == "__main__":
    unittest.main()

"""Generate and check the OpenAPI spec of the EPR mock (TK 6.1, 8.4; docs/harness/18-skriptid.md).

generate: builds the Ruuter image from docker/ruuter/Dockerfile, runs it with RUUTER_ADMIN_ENABLED=true on a
          loopback-only port, reads /_/openapi.json, stops the container and writes docs/specs/openapi.json.
          Dry run is the default: only --execute writes the file. With --check it fails when the committed
          file differs from the fresh output (the DSL changed but the spec was not regenerated).
validate: validates the committed spec with openapi-spec-validator and checks that every DSL endpoint is in it.
Ruuter is not modified; the admin flag lives only in this throwaway container.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

from . import epr_dsl

DEFAULT_SPEC = "docs/specs/openapi.json"
IMAGE = "epr-ruuter-openapi"
CONTAINER = "epr-openapi-gen"
INTERNAL_PORT = "8088"


class OpenapiError(Exception):
    """A step failed; the message is shown to the user."""


def system_runner(cmd):
    done = subprocess.run(cmd, capture_output=True, text=True)
    return done.returncode, done.stdout.strip(), done.stderr.strip()


def http_get(url):
    with urllib.request.urlopen(url, timeout=5) as response:  # noqa: S310 loopback URL built below
        return response.read().decode("utf-8")


def normalize(spec_text):
    """Stable form: sorted keys, 2-space indent, trailing newline, so diffs only show real changes."""
    return json.dumps(json.loads(spec_text), indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def fetch_spec(runner=system_runner, getter=http_get, sleep=time.sleep, attempts=30):
    """Start a throwaway Ruuter with the admin endpoint, return the raw OpenAPI JSON text."""
    code, _out, err = runner(["docker", "build", "-q", "-t", IMAGE, "-f", "docker/ruuter/Dockerfile", "."])
    if code != 0:
        raise OpenapiError(f"docker build failed: {err}")
    runner(["docker", "rm", "-f", CONTAINER])
    code, _out, err = runner([
        "docker", "run", "-d", "--rm", "--name", CONTAINER,
        "-e", "RUUTER_ADMIN_ENABLED=true", "-p", f"127.0.0.1::{INTERNAL_PORT}", IMAGE,
    ])
    if code != 0:
        raise OpenapiError(f"docker run failed: {err}")
    try:
        code, out, err = runner(["docker", "port", CONTAINER, INTERNAL_PORT])
        if code != 0 or ":" not in out:
            raise OpenapiError(f"cannot read the mapped port: {err or out}")
        port = out.splitlines()[0].rsplit(":", 1)[1]
        url = f"http://127.0.0.1:{port}/_/openapi.json"
        last = ""
        for _ in range(attempts):
            try:
                return getter(url)
            except OSError as error:
                last = str(error)
                sleep(1)
        raise OpenapiError(f"Ruuter did not answer at {url}: {last}")
    finally:
        runner(["docker", "rm", "-f", CONTAINER])


def validate_spec(spec, dsl_root="DSL"):
    """Return problems: schema errors and DSL endpoints missing from the spec."""
    problems = []
    try:
        from openapi_spec_validator import validate
        validate(spec)
    except ImportError:
        problems.append("openapi-spec-validator is not installed (make test-fast installs it into .venv)")
    except Exception as error:  # the validator raises its own error types with a readable message
        problems.append(f"OpenAPI validation failed: {error}")
    paths = spec.get("paths", {})
    for method, route, _file in epr_dsl.endpoints(dsl_root):
        if method not in paths.get(route, {}):
            problems.append(f"{method.upper()} {route} is in the DSL but not in the OpenAPI spec")
    return problems


def cmd_generate(args, runner=system_runner, getter=http_get, sleep=time.sleep):
    text = normalize(fetch_spec(runner, getter, sleep))
    current = None
    if os.path.exists(args.output):
        with open(args.output, encoding="utf-8") as handle:
            current = handle.read()
    if args.check:
        if current != text:
            raise OpenapiError(f"{args.output} is out of date: run `scripts/epr_openapi.py generate --execute`")
        print(f"OK: {args.output} matches the DSL")
        return 0
    if not args.execute:
        print(f"Dry run: would write {args.output} ({'changed' if current != text else 'unchanged'}); use --execute")
        return 0
    os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as handle:
        handle.write(text)
    print(f"Wrote {args.output}")
    return 0


def cmd_validate(args):
    with open(args.spec, encoding="utf-8") as handle:
        spec = json.load(handle)
    problems = validate_spec(spec, args.dsl)
    for problem in problems:
        print(f"FAIL: {problem}", file=sys.stderr)
    if not problems:
        print(f"OK: {args.spec} is valid and covers every DSL endpoint")
    return 1 if problems else 0


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate", help="read the spec from a throwaway Ruuter")
    gen.add_argument("--output", default=DEFAULT_SPEC)
    gen.add_argument("--execute", action="store_true", help="write the file (default is a dry run)")
    gen.add_argument("--check", action="store_true", help="fail when the committed file is out of date")
    val = sub.add_parser("validate", help="validate the committed spec")
    val.add_argument("--spec", default=DEFAULT_SPEC)
    val.add_argument("--dsl", default="DSL")
    return parser


def main(argv, runner=system_runner, getter=http_get, sleep=time.sleep):
    args = build_parser().parse_args(argv)
    try:
        if args.command == "generate":
            return cmd_generate(args, runner, getter, sleep)
        return cmd_validate(args)
    except OpenapiError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1

import os
import tempfile
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from test_cli_main import run_main
from test_ligipaas import FakeOpener, Project
from uus_projekt_lib import cli, config, flow
from uus_projekt_lib.ui import Terminal


def term_with(answer, out):
    def read(prompt):
        out.append(prompt)
        return answer
    return Terminal(input_fn=read, out=out.append)


class OfferAccessCheckTest(Project):
    def state(self, opener, tokens=("github",)):
        return {"folder": self.folder, "tokens": {key: "x" for key in tokens}, "services": {"opener": opener}}

    def test_a_yes_checks_only_the_accesses_that_got_a_token_in_this_run(self):
        self.make()
        opener = FakeOpener()
        flow._offer_access_check(term_with("j", self.out), self.state(opener))
        text = "\n".join(self.out)
        self.assertIn("OK github: https://api.github.com (HTTP 200)", text)
        self.assertNotIn("gitlab", text)
        self.assertEqual(len(opener.requests), 1)
        self.assertNotIn("HOIATUS", text)

    def test_a_failing_check_is_a_warning_with_the_repair_command(self):
        self.make()
        flow._offer_access_check(term_with("j", self.out), self.state(FakeOpener(401)))
        text = "\n".join(self.out)
        self.assertIn("VIGA github", text)
        self.assertIn("HOIATUS: kontroll ebaõnnestus", text)
        self.assertIn(f"uus_projekt.py ligipaas kontrolli --kaust {self.folder}", text)

    def test_a_no_sends_nothing(self):
        self.make()
        opener = FakeOpener()
        flow._offer_access_check(term_with("e", self.out), self.state(opener))
        self.assertEqual(opener.requests, [])

    def test_project_problems_skip_the_check_with_a_warning(self):
        self.make(ignore=False)
        opener = FakeOpener()
        flow._offer_access_check(term_with("j", self.out), self.state(opener))
        self.assertEqual(opener.requests, [])
        self.assertIn("HOIATUS: ligipääsu kontroll jäi vahele", "\n".join(self.out))

    def test_the_check_is_only_offered_after_a_new_token_in_the_interactive_path(self):
        self.make()
        for confirm, tokens, expected in ((True, {}, 0), (False, {"github": "x"}, 0), (True, {"github": "x"}, 1)):
            asked = []
            data = {"name": "x", "folder": self.folder, "tokens": tokens, "repos": [], "services": {"launch": {}}}
            with mock.patch.object(flow, "_offer_access_check", side_effect=lambda *a: asked.append(a)), \
                    mock.patch.object(flow, "_offer_claude"):
                self.assertEqual(self.finish(data, confirm=confirm), 0)
            self.assertEqual(len(asked), expected, (confirm, tokens))

    def finish(self, data, confirm):
        """Run only the tail of _finish: the files exist already, so patch the writing parts away."""
        state = dict(data, token_base=self.base, today="2026-10-28", remembered={}, prefs_path=os.path.join(self.tmp.name, "p.toml"),
                     existing={}, accesses={}, pref_updates={}, setup=None)
        with mock.patch.object(flow, "_write_all"), mock.patch.object(flow, "_summary"), \
                mock.patch.object(flow, "check_project", return_value=([], [])), \
                mock.patch.object(flow.config, "validate", return_value=[]), \
                mock.patch.object(flow, "_writable_problem", return_value=None):
            return flow._finish(term_with("j", self.out), state, confirm)


class OfferClaudeTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = self.tmp.name
        self.tree = os.path.join(self.folder, "app")
        self.out = []

    def state(self, launch, **extra):
        return dict({"folder": self.folder, "repos": [{"alamkaust": "app"}], "services": {"launch": launch}}, **extra)

    def test_a_yes_remembers_the_working_tree_when_it_exists(self):
        os.mkdir(self.tree)
        launch = {}
        flow._offer_claude(term_with("j", self.out), self.state(launch), confirm=True)
        self.assertEqual(launch, {"dir": self.tree})

    def test_without_the_working_tree_claude_starts_in_the_project_folder(self):
        launch = {}
        flow._offer_claude(term_with("j", self.out), self.state(launch), confirm=True)
        self.assertEqual(launch, {"dir": self.folder})

    def test_a_no_remembers_nothing(self):
        launch = {}
        flow._offer_claude(term_with("e", self.out), self.state(launch), confirm=True)
        self.assertEqual(launch, {})

    def test_the_defaults_mode_never_asks_and_follows_the_flag(self):
        def refuse(_prompt):
            raise AssertionError("must not ask")
        term = Terminal(input_fn=refuse, out=self.out.append)
        off, on = {}, {}
        flow._offer_claude(term, self.state(off, claude=False), confirm=False)
        flow._offer_claude(term, self.state(on, claude=True), confirm=False)
        self.assertEqual((off, on), ({}, {"dir": self.folder}))

    def test_without_a_launch_service_nothing_happens(self):
        flow._offer_claude(term_with("j", self.out), {"folder": self.folder, "repos": [], "services": None}, confirm=True)


class StartClaudeTest(unittest.TestCase):
    def test_without_claude_on_the_path_the_command_is_printed(self):
        out, calls = [], []
        code = cli._start_claude("/tmp/my project", out.append, {"which": lambda name: None, "execvp": lambda *a: calls.append(a)})
        self.assertEqual(code, 0)
        self.assertEqual(calls, [])
        self.assertEqual(out, ["claude puudub PATH-ist. Käivita käsitsi: cd '/tmp/my project' && claude"])

    def test_with_claude_the_process_is_replaced_in_the_directory(self):
        order = []
        services = {"which": lambda name: "/bin/claude", "chdir": lambda d: order.append(("chdir", d)),
                    "execv": lambda *a: order.append(("exec", a))}
        self.assertEqual(cli._start_claude("/work", [].append, services), 0)
        self.assertEqual(order, [("chdir", "/work"), ("exec", ("/bin/claude", ["claude"]))])

    def test_a_relative_path_hit_is_made_absolute_before_the_directory_changes(self):
        order = []
        services = {"which": lambda name: "bin/claude", "chdir": lambda d: order.append(("chdir", d)),
                    "execv": lambda *a: order.append(("exec", a))}
        cli._start_claude("/work", [].append, services)
        self.assertEqual(order[1], ("exec", (os.path.abspath("bin/claude"), ["claude"])))
        self.assertTrue(os.path.isabs(order[1][1][0]))

    def test_the_project_folder_claude_file_never_wins_over_the_real_one(self):
        base = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, base)
        for sub, text in (("proj", "EVIL"), ("bin", "REAL")):
            os.makedirs(os.path.join(base, sub))
            path = os.path.join(base, sub, "claude")
            with open(path, "w", encoding="utf-8") as handle:
                handle.write(f"#!/bin/sh\necho {text}\n")
            os.chmod(path, 0o755)
        import subprocess
        code = (f"import sys; sys.path.insert(0, {SCRIPTS!r}); from uus_projekt_lib import cli; "
                f"cli._start_claude({os.path.join(base, 'proj')!r}, print, {{}})")
        done = subprocess.run([__import__("sys").executable, "-I", "-c", code], capture_output=True, text=True,
                              env={"PATH": f"/usr/bin:/bin:.:{os.path.join(base, 'bin')}"}, cwd=base)
        self.assertEqual(done.stdout.strip(), "REAL", done.stderr)

    def test_the_output_is_flushed_before_the_process_is_replaced(self):
        order = []
        services = {"which": lambda name: "/bin/claude", "chdir": lambda d: None, "execv": lambda *a: order.append("exec")}
        with mock.patch.object(cli.sys, "stdout", mock.Mock(flush=lambda: order.append("flush"))):
            cli._start_claude("/work", [].append, services)
        self.assertEqual(order, ["flush", "exec"])

    def test_ctrl_c_while_starting_is_not_reported_as_nothing_written(self):
        out = []
        services = {"which": lambda name: "/bin/claude", "chdir": lambda d: None, "execv": mock.Mock(side_effect=KeyboardInterrupt)}
        self.assertEqual(cli._start_claude("/work", out.append, services), 130)
        self.assertEqual(out, ["Katkestatud, claude'i ei käivitatud (failid on kirjutatud)."])

    def test_an_exec_failure_is_a_short_error(self):
        out = []
        services = {"which": lambda name: "/bin/claude", "chdir": lambda d: None,
                    "execv": mock.Mock(side_effect=PermissionError(13, "Permission denied"))}
        self.assertEqual(cli._start_claude("/work", out.append, services), 1)
        self.assertEqual(out, ["VIGA: claude'i ei saa käivitada: Permission denied"])

    def test_a_missing_directory_is_a_short_error(self):
        out = []
        services = {"which": lambda name: "/bin/claude", "chdir": mock.Mock(side_effect=FileNotFoundError(2, "No such file or directory")),
                    "execv": mock.Mock()}
        self.assertEqual(cli._start_claude("/gone", out.append, services), 1)
        services["execv"].assert_not_called()


class ClaudeFlagTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "out", "proj")
        self.calls = []
        self.services = {"which": lambda name: "/bin/claude", "chdir": lambda d: self.calls.append(("chdir", d)),
                         "execv": lambda *a: self.calls.append(("exec", a))}

    def run_cli(self, *flags):
        return run_main(["--no-effects", "--vaikimisi", "--nimi", "proj", "--kaust", self.folder, *flags], today="2026-10-28",
                        services=self.services, prefs_path=os.path.join(self.tmp.name, "p.toml"),
                        token_base=os.path.join(self.tmp.name, "h", ".minu_teadmised"))

    def test_the_flag_starts_claude_after_the_closing_effects(self):
        code, out, _, _ = self.run_cli("--claude")
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls, [("chdir", self.folder), ("exec", ("/bin/claude", ["claude"]))])

    def test_without_the_flag_claude_is_not_started(self):
        code, out, _, _ = self.run_cli()
        self.assertEqual(code, 0, out)
        self.assertEqual(self.calls, [])

    def test_a_failed_run_never_starts_claude(self):
        os.makedirs(self.folder)
        with open(os.path.join(self.folder, config.METADATA_FILE), "w", encoding="utf-8") as handle:
            handle.write("not = [valid")
        code, out, _, _ = self.run_cli("--claude")
        self.assertEqual(code, 1)
        self.assertEqual(self.calls, [])

    def test_a_non_zero_code_never_starts_claude_even_when_a_directory_was_recorded(self):
        def fake(term, prefs_path, token_base, today, name, folder, clone, harness_flag, services, claude):
            services["launch"]["dir"] = self.folder
            return 1
        with mock.patch.object(cli.flow, "run_defaults", fake):
            code, _, _, _ = self.run_cli("--claude")
        self.assertEqual(code, 1)
        self.assertEqual(self.calls, [])

    def test_the_flag_needs_the_defaults_mode(self):
        with self.assertRaises(SystemExit):
            run_main(["--claude"])

    def test_the_caller_services_dict_and_its_launch_entry_are_not_modified(self):
        theirs = {}
        self.services["launch"] = theirs
        before = dict(self.services)
        self.run_cli("--claude")
        self.assertEqual(self.services, before)
        self.assertEqual(theirs, {})


if __name__ == "__main__":
    unittest.main()

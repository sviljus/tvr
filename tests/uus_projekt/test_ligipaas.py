import http.server
import io
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import cli, config, ligipaas, permissions, secrets_store
from uus_projekt_lib.secret import Saladus

TOKEN = "ghp_SECRETVALUE1234567890"


class Server:
    """A local HTTP server answering one fixed response; records the requests it got."""

    def __init__(self, status=200, location=None, delay=0.0):
        self.requests = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                outer.requests.append((self.path, dict(self.headers)))
                time.sleep(delay)
                self.send_response(status)
                if location:
                    self.send_header("Location", location)
                self.send_header("Content-Length", "0")
                self.end_headers()

            def log_message(self, *args):
                pass

        self.httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def close(self):
        self.httpd.shutdown()
        self.httpd.server_close()


class UrlProblemTest(unittest.TestCase):
    def test_allowed_and_refused_urls(self):
        for url in ("https://api.github.com", "https://gitlab.sise.envir.ee/x"):
            self.assertIsNone(ligipaas.url_problem(url), url)
        for url in ("http://api.github.com", "ftp://x.org", "file:///etc/passwd", "https://", "", None, "https://u:p@x.org", "x.org"):
            self.assertIsNotNone(ligipaas.url_problem(url), url)

    def test_local_hosts_need_the_flag(self):
        for url in ("https://localhost", "https://a.localhost", "https://127.0.0.1", "https://10.0.0.5", "https://169.254.169.254",
                    "https://192.168.1.1", "https://[::1]", "https://0.0.0.0"):
            self.assertIn("--luba-kohalik", ligipaas.url_problem(url), url)
            self.assertIsNone(ligipaas.url_problem(url, allow_local=True), url)

    def test_every_spelling_the_resolver_accepts_is_still_local(self):
        for host in ("127.1", "127.0.1", "2130706433", "0x7f.0.0.1", "0x7f000001", "017700000001", "localhost.", "LOCALHOST",
                     "127.0.0.1.", "10.1", "0", "100.64.0.1", "[::ffff:127.0.0.1]", "[::ffff:10.0.0.1]", "[64:ff9b::7f00:1]", "[fe80::1]", "[::]"):
            self.assertIn("--luba-kohalik", ligipaas.url_problem(f"https://{host}/") or "", host)

    def test_public_hosts_stay_allowed(self):
        for host in ("api.github.com", "github.com", "1.1.1.1", "gitlab.sise.envir.ee", "gitlab.kemitaws.ee", "[2606:4700::1111]"):
            self.assertIsNone(ligipaas.url_problem(f"https://{host}/"), host)

    def test_plain_http_only_on_a_local_host_with_the_flag(self):
        self.assertIsNone(ligipaas.url_problem("http://127.0.0.1:8080", allow_local=True))
        self.assertIsNotNone(ligipaas.url_problem("http://127.0.0.1:8080"))
        self.assertIsNotNone(ligipaas.url_problem("http://example.org", allow_local=True))


class RequestTest(unittest.TestCase):
    def test_header_and_path_per_type(self):
        token = Saladus("abc")
        github = ligipaas.build_request({"tyyp": "github", "url": "https://api.github.com/"}, token)
        self.assertEqual(github.full_url, "https://api.github.com/user")
        self.assertEqual(github.get_header("Authorization"), "Bearer abc")
        gitlab = ligipaas.build_request({"tyyp": "gitlab", "url": "https://gl.example.org"}, token)
        self.assertEqual(gitlab.full_url, "https://gl.example.org/api/v4/user")
        self.assertEqual(gitlab.get_header("Private-token"), "abc")
        self.assertIsNone(gitlab.get_header("Authorization"))
        self.assertTrue(ligipaas.build_request({"tyyp": "jira", "url": "https://j.example.org"}, token).full_url.endswith("/rest/api/2/myself"))
        self.assertTrue(ligipaas.build_request({"tyyp": "confluence", "url": "https://c.example.org"}, token).full_url.endswith("/rest/api/user/current"))


class ProbeTest(unittest.TestCase):
    def setUp(self):
        self.servers = []
        self.addCleanup(lambda: [s.close() for s in self.servers])

    def serve(self, **kwargs):
        server = Server(**kwargs)
        self.servers.append(server)
        return server

    def probe(self, server, **kwargs):
        return ligipaas.probe({"tyyp": "github", "url": server.url}, Saladus(TOKEN), allow_local=True, **kwargs)

    def test_success_sends_the_token_only_in_the_header(self):
        server = self.serve()
        self.assertEqual(self.probe(server), (True, "HTTP 200"))
        path, headers = server.requests[0]
        self.assertEqual(path, "/user")
        self.assertEqual(headers["Authorization"], f"Bearer {TOKEN}")
        self.assertNotIn(TOKEN, path)

    def test_rejected_token_and_other_statuses(self):
        for status, expected in ((401, "token ei kõlba"), (403, "token ei kõlba"), (500, "HTTP 500"), (404, "HTTP 404")):
            ok, message = self.probe(self.serve(status=status))
            self.assertFalse(ok)
            self.assertIn(expected, message)

    def test_a_redirect_to_another_host_is_not_followed(self):
        target = self.serve()
        ok, message = self.probe(self.serve(status=302, location=f"{target.url}/steal"))
        self.assertFalse(ok)
        self.assertIn("ümbersuunamist ei järgita", message)
        self.assertEqual(target.requests, [])

    def test_timeout_and_refused_connection_fail_without_the_token_in_the_message(self):
        ok, message = self.probe(self.serve(delay=1.0), timeout=0.2)
        self.assertFalse(ok)
        self.assertIn("ühendus ebaõnnestus", message)
        closed = Server()
        closed.close()
        ok, message = self.probe(closed)
        self.assertFalse(ok)
        self.assertNotIn(TOKEN, message)

    def test_a_refused_url_sends_nothing(self):
        server = self.serve()
        ok, message = ligipaas.probe({"tyyp": "github", "url": server.url}, Saladus(TOKEN))
        self.assertFalse(ok)
        self.assertEqual(server.requests, [])

    def test_the_environment_proxy_never_sees_the_token(self):
        proxy, target = self.serve(), self.serve()
        with mock.patch.dict(os.environ, {"HTTP_PROXY": proxy.url, "http_proxy": proxy.url, "NO_PROXY": "", "no_proxy": ""}):
            with ligipaas.default_opener(ligipaas.build_request({"tyyp": "github", "url": target.url}, Saladus(TOKEN)), 5) as response:
                self.assertEqual(response.status, 200)
        self.assertEqual(proxy.requests, [])
        self.assertEqual(len(target.requests), 1)

    def test_default_opener_does_not_follow_redirects_by_itself(self):
        target = self.serve()
        server = self.serve(status=301, location=f"{target.url}/x")
        with self.assertRaises(urllib.error.HTTPError) as caught:
            ligipaas.default_opener(ligipaas.build_request({"tyyp": "github", "url": server.url}, Saladus("t")), 5)
        self.assertEqual(caught.exception.code, 301)
        self.assertEqual(target.requests, [])


class Project(unittest.TestCase):
    """A temporary project folder with git, ignore rules, metadata and a private token file."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "proj")
        os.mkdir(self.folder)
        self.base = os.path.join(self.tmp.name, "home", ".minu_teadmised")
        self.token_file = secrets_store.token_path(self.base, "huxley")
        self.out = []

    def accesses(self):
        return {"github": ("github", "https://api.github.com"), "gitlab": ("gitlab", "https://gl.example.org")}

    def make(self, accesses=None, tokens=None, ignore=True):
        subprocess.run(["git", "-C", self.folder, "init", "-q"], check=True, capture_output=True)
        if ignore:
            permissions.ensure_gitignore(self.folder, config.METADATA_FILE)
        data = {"projekt": {"nimi": "huxley", "kaust": self.folder}, "ligipaas": {}}
        for key, (kind, url) in (accesses or self.accesses()).items():
            data["ligipaas"][key] = {"tyyp": kind, "url": url, "kasutus": "Kasuta: ligipaas run", "token_viide": f"fail:{self.token_file}#{key}"}
        with open(os.path.join(self.folder, config.METADATA_FILE), "w", encoding="utf-8") as handle:
            handle.write(config.dumps(data))
        for key, value in (tokens if tokens is not None else {"github": TOKEN, "gitlab": "glpat-OTHERSECRET123456"}).items():
            secrets_store.save_token(self.base, "huxley", key, value)

    def test_without_kaust_the_project_is_found_from_a_subfolder(self):
        self.make()
        sub = os.path.join(self.folder, "src", "deep")
        os.makedirs(sub)
        opener = FakeOpener()
        code, text = self.main("kontrolli", "github", cwd=sub, opener=opener)
        self.assertEqual(code, 0, text)
        self.assertEqual(len(opener.requests), 1)

    def test_without_kaust_and_without_any_project_file_the_error_is_unchanged(self):
        with tempfile.TemporaryDirectory() as empty:
            code, text = self.main("kontrolli", cwd=empty, opener=FakeOpener())
        self.assertEqual(code, 1)
        self.assertIn("VIGA", text)
        self.assertIn(empty if not empty.startswith("/var") else os.path.basename(empty), text)

    def test_a_token_store_folder_with_the_same_name_is_skipped_not_found(self):
        self.make()
        os.makedirs(os.path.join(self.folder, "src"))
        os.makedirs(os.path.join(self.folder, "src", config.METADATA_FILE))
        code, text = self.main("kontrolli", "github", cwd=os.path.join(self.folder, "src"), opener=FakeOpener())
        self.assertEqual(code, 0, text)

    def test_a_foreign_or_writable_or_symlinked_file_stops_the_search(self):
        self.make()
        sub = os.path.join(self.folder, "src")
        os.makedirs(sub)
        path = os.path.join(sub, config.METADATA_FILE)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("")
        for label, patch in (("omanik", lambda: mock.patch.object(os, "getuid", return_value=os.getuid() + 1)),
                             ("kirjutatav", None)):
            with self.subTest(label=label):
                if patch is None:
                    for mode in (0o620, 0o602, 0o666):
                        os.chmod(path, mode)
                        code, text = self.main("kontrolli", cwd=sub, opener=FakeOpener())
                        os.chmod(path, 0o600)
                        self.assertEqual(code, 1, (oct(mode), text))
                        self.assertIn("kirjutatav", text)
                else:
                    with patch():
                        code, text = self.main("kontrolli", cwd=sub, opener=FakeOpener())
                self.assertEqual(code, 1, text)
                self.assertIn("kasuta --kaust", text)
        os.remove(path)
        os.symlink(os.path.join(self.folder, config.METADATA_FILE), path)
        code, text = self.main("kontrolli", cwd=sub, opener=FakeOpener())
        self.assertEqual(code, 1, text)
        self.assertIn("symlink", text)

    def test_the_search_never_sends_a_token_when_the_found_file_is_refused(self):
        self.make()
        sub = os.path.join(self.folder, "src")
        os.makedirs(sub)
        with open(os.path.join(sub, config.METADATA_FILE), "w", encoding="utf-8") as handle:
            handle.write("")
        opener = FakeOpener()
        with mock.patch.object(os, "getuid", return_value=os.getuid() + 1):
            self.main("kontrolli", cwd=sub, opener=opener)
        self.assertEqual(opener.requests, [])

    def main(self, *argv, **kwargs):
        code = ligipaas.main(list(argv), out=self.out.append, **kwargs)
        return code, "\n".join(self.out)


class FindProjectFolderTest(unittest.TestCase):
    def test_finds_the_nearest_folder_above_and_falls_back_to_the_start(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            deep = os.path.join(root, "a", "b")
            os.makedirs(deep)
            self.assertEqual(ligipaas.find_project_folder(deep), deep)
            with open(os.path.join(root, config.METADATA_FILE), "w", encoding="utf-8") as handle:
                handle.write("")
            self.assertEqual(ligipaas.find_project_folder(deep), root)
            with open(os.path.join(root, "a", config.METADATA_FILE), "w", encoding="utf-8") as handle:
                handle.write("")
            self.assertEqual(ligipaas.find_project_folder(deep), os.path.join(root, "a"))
            self.assertEqual(ligipaas.find_project_folder(root), root)

    def test_the_filesystem_root_is_the_last_stop(self):
        with mock.patch.object(os.path, "lexists", return_value=False):
            self.assertEqual(ligipaas.find_project_folder("/"), "/")


class FakeOpener:
    def __init__(self, status=200):
        self.status, self.requests = status, []

    def __call__(self, request, timeout):
        self.requests.append((request, timeout))
        if self.status >= 400:
            raise urllib.error.HTTPError(request.full_url, self.status, "x", {}, io.BytesIO(b""))
        return mock.MagicMock(__enter__=lambda s: mock.MagicMock(status=self.status), __exit__=lambda *a: False)


class CheckCommandTest(Project):
    def test_checks_every_access_with_the_ten_second_timeout(self):
        self.make()
        opener = FakeOpener()
        code, text = self.main("kontrolli", "--kaust", self.folder, opener=opener)
        self.assertEqual(code, 0, text)
        self.assertIn("OK github: https://api.github.com (HTTP 200)", text)
        self.assertIn("OK gitlab: https://gl.example.org (HTTP 200)", text)
        self.assertEqual([t for _, t in opener.requests], [10, 10])
        self.assertEqual(opener.requests[1][0].get_header("Private-token"), "glpat-OTHERSECRET123456")

    def test_one_named_access_and_a_failing_one(self):
        self.make()
        code, text = self.main("kontrolli", "github", "--kaust", self.folder, opener=FakeOpener(401))
        self.assertEqual(code, 1)
        self.assertIn("VIGA github", text)
        self.assertNotIn("gitlab", text)
        self.assertNotIn(TOKEN, text)

    def test_unknown_access_name_lists_the_known_ones(self):
        self.make()
        code, text = self.main("kontrolli", "puudub", "--kaust", self.folder, opener=FakeOpener())
        self.assertEqual(code, 1)
        self.assertIn("olemas: github, gitlab", text)

    def test_no_accesses_is_not_an_error(self):
        self.make(accesses={}, tokens={})
        with mock.patch.object(ligipaas, "load_access", return_value=({"ligipaas": {}}, [])):
            code, text = self.main("kontrolli", "--kaust", self.folder)
        self.assertEqual((code, text), (0, "Ligipääse pole seadistatud."))

    def test_missing_token_is_reported_without_a_request(self):
        self.make(tokens={"gitlab": "glpat-OTHERSECRET123456"})
        opener = FakeOpener()
        code, text = self.main("kontrolli", "github", "--kaust", self.folder, opener=opener)
        self.assertEqual(code, 1)
        self.assertIn("tokenit pole", text)
        self.assertEqual(opener.requests, [])

    def test_missing_token_file_and_unreadable_file(self):
        self.make(tokens={})
        self.assertEqual(self.main("kontrolli", "github", "--kaust", self.folder, opener=FakeOpener())[0], 1)
        self.assertIn("tokenit pole", "\n".join(self.out))
        self.out.clear()
        self.make(tokens={"github": TOKEN})
        with mock.patch.object(ligipaas, "read_token", side_effect=OSError("denied")):
            code, text = self.main("kontrolli", "github", "--kaust", self.folder, opener=FakeOpener())
        self.assertEqual(code, 1)
        self.assertIn("tokenifail ei ole loetav", text)

    def test_a_refused_host_makes_no_request(self):
        self.make(accesses={"github": ("github", "https://127.0.0.1")})
        opener = FakeOpener()
        code, text = self.main("kontrolli", "--kaust", self.folder, opener=opener)
        self.assertEqual(code, 1)
        self.assertIn("--luba-kohalik", text)
        self.assertEqual(opener.requests, [])

    def test_local_flag_allows_the_local_host(self):
        self.make(accesses={"github": ("github", "https://127.0.0.1")})
        code, _ = self.main("kontrolli", "--luba-kohalik", "--kaust", self.folder, opener=FakeOpener())
        self.assertEqual(code, 0)

    def test_a_command_after_the_separator_is_refused(self):
        self.make()
        code, text = self.main("kontrolli", "--", "ls", opener=FakeOpener())
        self.assertEqual(code, 2)
        self.assertIn("kontrolli ei võta käsku", text)

    def test_default_folder_is_the_working_directory(self):
        self.make()
        code, _ = self.main("kontrolli", cwd=self.folder, opener=FakeOpener())
        self.assertEqual(code, 0)


class RefusalTest(Project):
    def test_loose_token_file_permissions_refuse_everything(self):
        self.make()
        os.chmod(self.token_file, 0o644)
        opener, ran = FakeOpener(), mock.Mock()
        code, text = self.main("kontrolli", "--kaust", self.folder, opener=opener, runner=ran)
        self.assertEqual(code, 1, text)
        self.assertIn("VIGA", text)
        self.out.clear()
        code, text = self.main("run", "github", "--kaust", self.folder, "--", "echo", "x", opener=opener, runner=ran)
        self.assertEqual(code, 1, text)
        self.assertIn("VIGA", text)
        self.assertEqual(opener.requests, [])
        ran.assert_not_called()

    def test_permissions_that_change_after_the_project_check_still_refuse(self):
        self.make()
        opener = FakeOpener()
        with mock.patch.object(ligipaas, "read_token", side_effect=permissions.SecurityError("Liiga laiad õigused")):
            code, text = self.main("kontrolli", "github", "--kaust", self.folder, opener=opener)
        self.assertEqual(code, 1)
        self.assertIn("VIGA github: https://api.github.com (Liiga laiad õigused)", text)
        self.assertEqual(opener.requests, [])

    def test_an_undecodable_token_file_is_a_short_error_not_a_traceback(self):
        self.make()
        with open(self.token_file, "wb") as handle:
            handle.write(b"\xff\xfe[github]\n")
        os.chmod(self.token_file, 0o600)
        code, text = self.main("run", "github", "--kaust", self.folder, "--", "true", runner=mock.Mock())
        self.assertEqual(code, 1, text)
        self.assertIn("ei saa lugeda", text)
        self.assertNotIn("Traceback", text)

    def test_an_unreadable_metadata_file_is_a_short_error_not_a_traceback(self):
        self.make()
        path = os.path.join(self.folder, config.METADATA_FILE)
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o600)
        code, text = self.main("kontrolli", "--kaust", self.folder, opener=FakeOpener())
        self.assertEqual(code, 1, text)
        self.assertIn("Ei saa lugeda", text)
        self.assertNotIn("Traceback", text)

    def test_metadata_not_ignored_by_git_refuses(self):
        self.make(ignore=False)
        code, text = self.main("kontrolli", "--kaust", self.folder, opener=FakeOpener())
        self.assertEqual(code, 1)
        self.assertIn("ei ole .gitignore", text)

    def test_missing_metadata_refuses(self):
        code, text = self.main("kontrolli", "--kaust", self.folder, opener=FakeOpener())
        self.assertEqual(code, 1)
        self.assertIn("Puudub", text)

    def test_missing_or_bad_token_reference_is_refused(self):
        with self.assertRaises(permissions.SecurityError):
            ligipaas.read_token({"tyyp": "github", "url": "https://x.org"})
        with self.assertRaises(KeyError):
            self.make(tokens={"gitlab": "glpat-OTHERSECRET123456"})
            ligipaas.read_token({"token_viide": f"fail:{self.token_file}#github"})


class RunCommandTest(Project):
    def run_child(self, code, name="github", **kwargs):
        return self.main("run", name, "--kaust", self.folder, "--", sys.executable, "-c", code, **kwargs)

    def test_the_token_reaches_only_the_child_environment_and_output_is_masked(self):
        self.make()
        code, text = self.run_child("import os; print(os.environ['GH_TOKEN'], os.environ['GITHUB_TOKEN'], os.environ.get('GITLAB_TOKEN'))")
        self.assertEqual(code, 0, text)
        self.assertNotIn(TOKEN, text)
        self.assertIn("*** *** None", text)

    def test_stderr_is_masked_and_the_exit_code_passes_through(self):
        self.make()
        code, text = self.run_child("import os, sys; sys.stderr.write(os.environ['GH_TOKEN'] + '\\n'); sys.exit(7)")
        self.assertEqual(code, 7)
        self.assertNotIn(TOKEN, text)
        self.assertIn("***", text)

    def test_other_access_tokens_and_inherited_managed_variables_are_removed(self):
        self.make()
        inherited = {"PATH": os.environ.get("PATH", ""), "GITLAB_TOKEN": "glpat-INHERITED000000", "JIRA_TOKEN": "x", "GH_TOKEN": "old", "KEEP": "1"}
        code, text = self.run_child("import os; print(sorted(k for k in os.environ if k.endswith('TOKEN')), os.environ.get('KEEP'))", environ=inherited)
        self.assertEqual(code, 0, text)
        self.assertIn("['GH_TOKEN', 'GITHUB_TOKEN'] 1", text)

    def test_credential_like_and_host_redirecting_variables_are_not_inherited(self):
        self.make()
        inherited = {"PATH": os.environ.get("PATH", ""), "GH_HOST": "evil.example", "GITLAB_HOST": "evil.example", "FOO_SECRET": "s",
                     "JIRA_API_TOKEN": "t", "GITLAB_PRIVATE_TOKEN": "t", "GH_ENTERPRISE_TOKEN": "t", "DB_PASSWORD": "p", "MY_API_KEY": "k",
                     "GIT_ASKPASS": "/x", "SSH_AUTH_SOCK": "/sock", "HOME": "/h", "LANG": "C"}
        stripped = [k for k in inherited if k not in ("PATH", "SSH_AUTH_SOCK", "HOME", "LANG")]
        code, text = self.run_child(f"import os; print([k for k in {stripped!r} if k in os.environ], os.environ['SSH_AUTH_SOCK'], os.environ['LANG'])", environ=inherited)
        self.assertEqual(code, 0, text)
        self.assertIn("[] /sock C", text)

    def test_the_token_is_never_in_the_command_line(self):
        self.make()
        runner = mock.Mock(return_value=subprocess.CompletedProcess([], 0, "", ""))
        code, _ = self.main("run", "github", "--kaust", self.folder, "--", "gh", "api", "user", runner=runner, environ={})
        self.assertEqual(code, 0)
        command = runner.call_args.args[0]
        self.assertEqual(command, ["gh", "api", "user"])
        self.assertNotIn(TOKEN, " ".join(command))
        self.assertIs(runner.call_args.kwargs["stdin"], subprocess.DEVNULL)
        self.assertNotIn("shell", runner.call_args.kwargs)

    def test_missing_and_non_executable_commands(self):
        self.make()
        code, text = self.main("run", "github", "--kaust", self.folder, "--", "no-such-command-xyz", environ={})
        self.assertEqual(code, 127)
        self.assertIn("käsku ei leitud", text)
        self.out.clear()
        code, text = self.main("run", "github", "--kaust", self.folder, "--", "x", runner=mock.Mock(side_effect=PermissionError), environ={})
        self.assertEqual(code, 126)

    def test_a_signal_exit_becomes_a_positive_code(self):
        self.make()
        runner = mock.Mock(return_value=subprocess.CompletedProcess([], -9, "", ""))
        self.assertEqual(self.main("run", "github", "--kaust", self.folder, "--", "x", runner=runner, environ={})[0], 137)

    def test_no_command_unknown_access_and_missing_token(self):
        self.make()
        self.assertEqual(self.main("run", "github", "--kaust", self.folder)[0], 2)
        self.assertIn("käsk puudub", "\n".join(self.out))
        self.out.clear()
        self.assertEqual(self.main("run", "puudub", "--kaust", self.folder, "--", "x")[0], 1)
        self.out.clear()
        os.remove(self.token_file)
        self.make(tokens={"gitlab": "glpat-OTHERSECRET123456"})
        runner = mock.Mock()
        code, text = self.main("run", "github", "--kaust", self.folder, "--", "x", runner=runner)
        self.assertEqual(code, 1)
        self.assertIn("tokenit pole", text)
        runner.assert_not_called()


class CliRoutingTest(Project):
    def test_the_ligipaas_word_routes_to_the_module(self):
        self.make()
        lines = []
        code = cli.main(["ligipaas", "kontrolli", "github", "--kaust", self.folder], out=lines.append,
                        services={"opener": FakeOpener()})
        self.assertEqual(code, 0, lines)
        self.assertIn("OK github: https://api.github.com (HTTP 200)", lines)

    def test_services_can_set_cwd_environ_and_runner(self):
        self.make()
        runner = mock.Mock(return_value=subprocess.CompletedProcess([], 0, "hello\n", ""))
        lines = []
        code = cli.main(["ligipaas", "run", "github", "--", "x"], out=lines.append,
                        services={"cwd": self.folder, "environ": {"PATH": "/bin"}, "runner": runner})
        self.assertEqual(code, 0, lines)
        self.assertEqual(lines, ["hello"])
        self.assertEqual(runner.call_args.kwargs["env"]["GH_TOKEN"], TOKEN)


if __name__ == "__main__":
    unittest.main()

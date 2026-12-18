import os
import subprocess
import tempfile
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import cli, config, permissions, secrets_store


def git(folder, *args):
    subprocess.run(["git", "-C", folder, *args], check=True, capture_output=True)


def metadata(folder, token_file):
    return {
        "projekt": {"nimi": "huxley", "kaust": folder},
        "ligipaas": {
            "github": {
                "tyyp": "github",
                "url": "https://api.github.com",
                "kasutus": "gh api user",
                "token_viide": f"fail:{token_file}#github",
            }
        },
    }


class CheckProjectTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "proj")
        os.mkdir(self.folder)
        self.base = os.path.join(self.tmp.name, "home", ".minu_teadmised")
        self.token_file = secrets_store.token_path(self.base, "huxley")

    def write_meta(self, data=None):
        path = os.path.join(self.folder, config.METADATA_FILE)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(config.dumps(data or metadata(self.folder, self.token_file)))
        return path

    def init_repo(self, ignore=True):
        git(self.folder, "init", "-q")
        if ignore:
            permissions.ensure_gitignore(self.folder, config.METADATA_FILE)

    def test_missing_metadata_file(self):
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(errors and "Puudub" in errors[0])

    def test_invalid_toml_reported(self):
        with open(os.path.join(self.folder, config.METADATA_FILE), "w", encoding="utf-8") as handle:
            handle.write("[[[")
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(any("Vigane TOML" in e for e in errors))

    def test_validation_errors_reported(self):
        self.write_meta({"projekt": {"nimi": "BAD", "kaust": "x"}})
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(any("projekt.nimi" in e for e in errors))

    def test_ok_when_ignored_and_token_file_private(self):
        self.write_meta()
        self.init_repo()
        secrets_store.save_token(self.base, "huxley", "github", "tok")
        errors, warnings = cli.check_project(self.folder)
        self.assertEqual(errors, [])
        self.assertEqual(len(warnings), 1)
        self.assertIn("AGENTS.md puudub", warnings[0])           # the harness was not copied yet
        with open(os.path.join(self.folder, "AGENTS.md"), "w", encoding="utf-8") as handle:
            handle.write("<!-- HUXLEY:BEGIN (hallatav plokk, ära muuda käsitsi) -->\n")
        self.assertEqual(cli.check_project(self.folder), ([], []))

    def test_unreadable_metadata_is_a_short_error_not_a_traceback(self):
        path = self.write_meta()
        os.chmod(path, 0)
        self.addCleanup(os.chmod, path, 0o600)
        errors, _ = cli.check_project(self.folder)
        self.assertEqual(len(errors), 1)
        self.assertIn("Ei saa lugeda", errors[0])
        self.assertIn("Permission denied", errors[0])

    def test_not_a_git_repo_is_warning_only(self):
        self.write_meta()
        errors, warnings = cli.check_project(self.folder)
        self.assertEqual(errors, [])
        self.assertTrue(any("pole git-repo" in w for w in warnings))

    def test_not_ignored_is_error(self):
        self.write_meta()
        self.init_repo(ignore=False)
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(any("ei ole .gitignore" in e for e in errors))

    def test_tracked_is_error(self):
        self.write_meta()
        self.init_repo()
        git(self.folder, "add", "-f", config.METADATA_FILE)
        git(self.folder, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "x")
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(any("jälgitav" in e for e in errors))

    def test_git_failure_is_reported_as_error(self):
        self.write_meta()
        self.init_repo()
        with mock.patch.object(permissions, "is_tracked", side_effect=permissions.SecurityError("git ei vasta")):
            errors, _ = cli.check_project(self.folder)
        self.assertIn("git ei vasta", errors)

    def test_missing_token_file_is_warning(self):
        self.write_meta()
        self.init_repo()
        _, warnings = cli.check_project(self.folder)
        self.assertTrue(any("tokenifaili pole" in w for w in warnings))

    def test_loose_token_permissions_is_error(self):
        self.write_meta()
        self.init_repo()
        path = secrets_store.save_token(self.base, "huxley", "github", "tok")
        os.chmod(path, 0o644)
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(any("Liiga laiad õigused" in e for e in errors))

    def test_missing_section_is_warning(self):
        self.write_meta()
        self.init_repo()
        secrets_store.save_token(self.base, "huxley", "gitlab", "tok")
        _, warnings = cli.check_project(self.folder)
        self.assertTrue(any("tokenit sektsioonis github pole" in w for w in warnings))

    def test_bad_toml_token_file_is_error_without_content(self):
        self.write_meta()
        self.init_repo()
        path = secrets_store.save_token(self.base, "huxley", "github", "tok")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("token = SECRETVALUE [[[")
        os.chmod(path, 0o600)
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(any("kehtiv TOML" in e for e in errors))
        self.assertFalse(any("SECRETVALUE" in e for e in errors))

    def test_invalid_token_ref_is_skipped_here_but_flagged_by_validation(self):
        data = metadata(self.folder, self.token_file)
        data["ligipaas"]["github"]["token_viide"] = "env:X"
        self.write_meta(data)
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(any("token_viide" in e for e in errors))

    def test_check_never_returns_token_value(self):
        self.write_meta()
        self.init_repo()
        secrets_store.save_token(self.base, "huxley", "github", "TOPSECRETVALUE")
        errors, warnings = cli.check_project(self.folder)
        self.assertNotIn("TOPSECRETVALUE", " ".join(errors + warnings))


class CheckProjectHardeningTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = os.path.join(self.tmp.name, "proj")
        os.mkdir(self.folder)

    def write(self, data):
        with open(os.path.join(self.folder, config.METADATA_FILE), "w", encoding="utf-8") as handle:
            handle.write(config.dumps(data))

    def test_corrupt_git_is_an_error_not_a_warning(self):
        self.write({"projekt": {"nimi": "huxley", "kaust": self.folder}})
        os.mkdir(os.path.join(self.folder, ".git"))
        with open(os.path.join(self.folder, ".git", "HEAD"), "w", encoding="utf-8") as handle:
            handle.write("garbage")
        errors, warnings = cli.check_project(self.folder)
        self.assertTrue(any("rikutud" in e for e in errors), errors)
        self.assertFalse(any("pole git-repo" in w for w in warnings))

    def test_missing_git_is_an_error_not_a_crash(self):
        self.write({"projekt": {"nimi": "huxley", "kaust": self.folder}})
        with mock.patch("subprocess.run", side_effect=FileNotFoundError):
            errors, _ = cli.check_project(self.folder)
        self.assertIn("git pole paigaldatud", errors)

    def test_non_table_access_entries_do_not_crash(self):
        for access in ({"gh": "x"}, {"gh": ["a"]}, "text", ["a"]):
            with self.subTest(access=access):
                self.write({"projekt": {"nimi": "huxley", "kaust": self.folder}, "ligipaas": access})
                errors, _ = cli.check_project(self.folder)
                self.assertTrue(errors)

    def test_userinfo_url_is_reported_by_check(self):
        data = {"projekt": {"nimi": "huxley", "kaust": self.folder},
                "ligipaas": {"gh": {"tyyp": "github", "url": "https://u:ghp_SECRET@github.com", "kasutus": "x",
                                    "token_viide": "fail:~/.minu_teadmised/huxley/tokenid#gh"}}}
        self.write(data)
        errors, _ = cli.check_project(self.folder)
        self.assertTrue(any("kasutajat" in e for e in errors))
        self.assertFalse(any("ghp_SECRET" in e for e in errors))


class MainTest(unittest.TestCase):
    def run_main(self, *argv):
        lines = []
        code = cli.main(list(argv), out=lines.append)
        return code, lines

    def test_version(self):
        code, lines = self.run_main("--versioon")
        self.assertEqual(code, 0)
        self.assertTrue(lines[0].startswith("uus_projekt "))

    def test_no_args_starts_interactive_setup_and_eof_aborts(self):
        def eof(_prompt):
            raise EOFError

        lines = []
        code = cli.main(["--no-effects"], out=lines.append, is_tty=False, input_fn=eof, env={})
        self.assertEqual(code, 130)
        self.assertIn("Katkestatud, midagi ei kirjutatud.", lines)

    def test_check_of_an_unreadable_file_exits_1_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, config.METADATA_FILE)
            with open(path, "w", encoding="utf-8") as handle:
                handle.write("[projekt]\n")
            os.chmod(path, 0)
            try:
                code, lines = self.run_main("--kontrolli", tmp)
            finally:
                os.chmod(path, 0o600)
        self.assertEqual(code, 1)
        self.assertTrue(lines[0].startswith("VIGA: Ei saa lugeda"), lines)

    def test_check_ok_and_error_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, lines = self.run_main("--kontrolli", tmp)
            self.assertEqual(code, 1)
            self.assertIn("VIGA", lines[0])
            self.assertEqual(lines[-1], "1 viga")
            data = {"projekt": {"nimi": "huxley", "kaust": tmp}}
            with open(os.path.join(tmp, config.METADATA_FILE), "w", encoding="utf-8") as handle:
                handle.write(config.dumps(data))
            code, lines = self.run_main("--kontrolli", tmp)
            self.assertEqual(code, 0)
            self.assertEqual(lines[-1], "OK")
            self.assertTrue(any(line.startswith("HOIATUS") for line in lines))


if __name__ == "__main__":
    unittest.main()

import os
import tempfile
import unittest

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import permissions, prefs


class PrefsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = os.path.join(self.tmp.name, ".uus_projekt.toml")

    def test_missing_file_gives_empty_preferences(self):
        self.assertEqual(prefs.load(self.path), ({}, []))

    def test_roundtrip_and_private_mode(self):
        data = {"confluence_url": "https://wiki.example.ee", "jira_url": "https://jira.example.ee",
                "gitlab_host": "gitlab.sise.envir.ee", "projektide_kaust": "/home/u/code"}
        prefs.save(self.path, data)
        self.assertEqual(oct(os.stat(self.path).st_mode & 0o777), "0o600")
        self.assertEqual(prefs.load(self.path), (data, []))

    def test_save_ignores_unknown_keys(self):
        prefs.save(self.path, {"confluence_url": "https://w.example.ee", "token": "abc", "other": "x"})
        loaded, _ = prefs.load(self.path)
        self.assertEqual(loaded, {"confluence_url": "https://w.example.ee"})
        with open(self.path, encoding="utf-8") as handle:
            self.assertNotIn("abc", handle.read())

    def test_save_refuses_credentials_in_url(self):
        with self.assertRaises(ValueError):
            prefs.save(self.path, {"jira_url": "https://u:pw@jira.example.ee"})
        self.assertFalse(os.path.exists(self.path))

    def test_save_refuses_token_shaped_value(self):
        with self.assertRaises(ValueError):
            prefs.save(self.path, {"gitlab_host": "glpat-abcdefghij12345"})

    def test_save_refuses_symlink(self):
        real = os.path.join(self.tmp.name, "real")
        open(real, "w").close()
        os.symlink(real, self.path)
        with self.assertRaises(permissions.SecurityError):
            prefs.save(self.path, {"gitlab_host": "gitlab.example.ee"})

    def test_bad_toml_is_ignored_with_warning(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("[[[")
        loaded, warnings = prefs.load(self.path)
        self.assertEqual(loaded, {})
        self.assertEqual(len(warnings), 1)

    def test_bad_url_is_dropped_with_warning_and_good_values_kept(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write('[eelistused]\njira_url = "http://insecure"\nconfluence_url = "https://w.example.ee"\n'
                         'gitlab_host = "gitlab.example.ee"\nprojektide_kaust = 5\n')
        loaded, warnings = prefs.load(self.path)
        self.assertEqual(loaded, {"confluence_url": "https://w.example.ee", "gitlab_host": "gitlab.example.ee"})
        self.assertEqual(len(warnings), 1)

    def test_non_table_section_is_ignored_with_warning(self):
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write('eelistused = "x"\n')
        loaded, warnings = prefs.load(self.path)
        self.assertEqual((loaded, len(warnings)), ({}, 1))

    def test_default_path_is_in_home(self):
        self.assertTrue(prefs.default_path().endswith(".uus_projekt.toml"))


if __name__ == "__main__":
    unittest.main()

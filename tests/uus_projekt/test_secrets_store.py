import os
import tempfile
import unittest

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import permissions, secrets_store
from uus_projekt_lib.secret import Saladus


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = os.path.join(self.tmp.name, ".minu_teadmised")

    def test_save_and_load_roundtrip_with_private_modes(self):
        path = secrets_store.save_token(self.base, "huxley", "github", "tok-1")
        self.assertEqual(oct(os.stat(path).st_mode & 0o777), "0o600")
        self.assertEqual(oct(os.stat(os.path.dirname(path)).st_mode & 0o777), "0o700")
        self.assertEqual(oct(os.stat(self.base).st_mode & 0o777), "0o700")
        loaded = secrets_store.load_token(self.base, "huxley", "github")
        self.assertIsInstance(loaded, Saladus)
        self.assertEqual(loaded.reveal(), "tok-1")

    def test_save_accepts_saladus_and_keeps_other_sections(self):
        secrets_store.save_token(self.base, "huxley", "github", Saladus("a"))
        secrets_store.save_token(self.base, "huxley", "gitlab", "b")
        secrets_store.save_token(self.base, "huxley", "github", "c")
        self.assertEqual(secrets_store.load_token(self.base, "huxley", "github").reveal(), "c")
        self.assertEqual(secrets_store.load_token(self.base, "huxley", "gitlab").reveal(), "b")

    def test_invalid_names_and_values_refused(self):
        with self.assertRaises(ValueError):
            secrets_store.save_token(self.base, "Bad Name", "github", "x")
        with self.assertRaises(ValueError):
            secrets_store.save_token(self.base, "huxley", "bad section", "x")
        with self.assertRaises(ValueError):
            secrets_store.save_token(self.base, "huxley", "github", "")
        with self.assertRaises(ValueError):
            secrets_store.save_token(self.base, "huxley", "github", "a\nb")
        with self.assertRaises(ValueError):
            secrets_store.token_path(self.base, "../escape")

    def test_load_refuses_loose_file_and_dir_permissions(self):
        path = secrets_store.save_token(self.base, "huxley", "github", "tok")
        os.chmod(path, 0o644)
        with self.assertRaises(permissions.SecurityError):
            secrets_store.load_token(self.base, "huxley", "github")
        os.chmod(path, 0o600)
        os.chmod(os.path.dirname(path), 0o755)
        with self.assertRaises(permissions.SecurityError):
            secrets_store.load_token(self.base, "huxley", "github")

    def test_load_refuses_symlink(self):
        path = secrets_store.save_token(self.base, "huxley", "github", "tok")
        real = path + ".real"
        os.rename(path, real)
        os.symlink(real, path)
        with self.assertRaises(permissions.SecurityError):
            secrets_store.load_token(self.base, "huxley", "github")

    def test_load_missing_file_and_missing_section(self):
        with self.assertRaises(permissions.SecurityError):
            secrets_store.load_token(self.base, "huxley", "github")
        secrets_store.save_token(self.base, "huxley", "github", "tok")
        with self.assertRaises(KeyError):
            secrets_store.load_token(self.base, "huxley", "gitlab")

    def test_load_refuses_invalid_toml_without_leaking_content(self):
        path = secrets_store.save_token(self.base, "huxley", "github", "tok")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("token = SECRETVALUE [[[")
        os.chmod(path, 0o600)
        with self.assertRaises(permissions.SecurityError) as caught:
            secrets_store.load_token(self.base, "huxley", "github")
        self.assertNotIn("SECRETVALUE", str(caught.exception))

    def test_symlinked_base_refused_on_save_and_load(self):
        real = os.path.join(self.tmp.name, "cloud")
        os.mkdir(real, 0o755)
        os.symlink(real, self.base)
        with self.assertRaises(permissions.SecurityError):
            secrets_store.save_token(self.base, "huxley", "github", "tok")
        self.assertEqual(os.listdir(real), [])
        self.assertEqual(oct(os.stat(real).st_mode & 0o777), "0o755")

    def test_symlinked_project_dir_refused_on_save_and_load(self):
        os.makedirs(self.base, mode=0o700)
        real = os.path.join(self.tmp.name, "elsewhere")
        os.mkdir(real, 0o700)
        os.symlink(real, os.path.join(self.base, "huxley"))
        with self.assertRaises(permissions.SecurityError):
            secrets_store.save_token(self.base, "huxley", "github", "tok")
        self.assertEqual(os.listdir(real), [])
        with self.assertRaises(permissions.SecurityError):
            secrets_store.load_token(self.base, "huxley", "github")

    def test_load_refuses_symlinked_base(self):
        secrets_store.save_token(self.base, "huxley", "github", "tok")
        moved = self.base + ".real"
        os.rename(self.base, moved)
        os.symlink(moved, self.base)
        with self.assertRaises(permissions.SecurityError):
            secrets_store.load_token(self.base, "huxley", "github")

    def test_save_refuses_symlinked_token_file(self):
        path = secrets_store.save_token(self.base, "huxley", "github", "tok")
        real = path + ".real"
        os.rename(path, real)
        os.symlink(real, path)
        with self.assertRaises(permissions.SecurityError):
            secrets_store.save_token(self.base, "huxley", "gitlab", "tok2")

    def test_default_base_is_in_home(self):
        self.assertTrue(secrets_store.default_base().endswith(".minu_teadmised"))

    def test_token_never_in_exception_for_wrong_section(self):
        secrets_store.save_token(self.base, "huxley", "github", "TOPSECRET")
        with self.assertRaises(KeyError) as caught:
            secrets_store.load_token(self.base, "huxley", "other")
        self.assertNotIn("TOPSECRET", str(caught.exception))


if __name__ == "__main__":
    unittest.main()

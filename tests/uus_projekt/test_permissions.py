import os
import subprocess
import tempfile
import unittest
from unittest import mock

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import permissions


def touch(path):
    with open(path, "w", encoding="utf-8"):
        pass


def read(path):
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def git(folder, *args):
    subprocess.run(["git", "-C", folder, *args], check=True, capture_output=True)


class CheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def make_file(self, mode):
        path = os.path.join(self.root, "f")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("x")
        os.chmod(path, mode)
        return path

    def test_file_ok_with_0600_and_stricter(self):
        for mode in (0o600, 0o400):
            permissions.check_file(self.make_file(mode))
            os.unlink(os.path.join(self.root, "f"))

    def test_file_refuses_group_or_other_bits(self):
        for mode in (0o640, 0o604, 0o644, 0o666, 0o700):
            with self.subTest(mode=oct(mode)):
                path = self.make_file(mode)
                with self.assertRaises(permissions.SecurityError):
                    permissions.check_file(path)
                os.unlink(path)

    def test_missing_file(self):
        with self.assertRaises(permissions.SecurityError):
            permissions.check_file(os.path.join(self.root, "nope"))

    def test_symlink_refused_for_file_and_dir(self):
        target = self.make_file(0o600)
        link = os.path.join(self.root, "link")
        os.symlink(target, link)
        with self.assertRaises(permissions.SecurityError):
            permissions.check_file(link)
        directory = os.path.join(self.root, "d")
        os.mkdir(directory, 0o700)
        dlink = os.path.join(self.root, "dlink")
        os.symlink(directory, dlink)
        with self.assertRaises(permissions.SecurityError):
            permissions.check_dir(dlink)

    def test_file_check_refuses_directory_and_dir_check_refuses_file(self):
        directory = os.path.join(self.root, "d")
        os.mkdir(directory, 0o700)
        with self.assertRaises(permissions.SecurityError):
            permissions.check_file(directory)
        with self.assertRaises(permissions.SecurityError):
            permissions.check_dir(self.make_file(0o600))

    def test_dir_modes(self):
        directory = os.path.join(self.root, "d")
        os.mkdir(directory)
        os.chmod(directory, 0o700)
        permissions.check_dir(directory)
        os.chmod(directory, 0o750)
        with self.assertRaises(permissions.SecurityError):
            permissions.check_dir(directory)

    def test_foreign_owner_refused(self):
        path = self.make_file(0o600)
        with mock.patch("os.getuid", return_value=os.getuid() + 1):
            with self.assertRaises(permissions.SecurityError):
                permissions.check_file(path)


class ReadPrivateTextTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name
        self.path = os.path.join(self.root, "f")
        with open(self.path, "w", encoding="utf-8") as handle:
            handle.write("content")
        os.chmod(self.path, 0o600)

    def test_reads_private_file(self):
        self.assertEqual(permissions.read_private_text(self.path), "content")

    def test_refuses_loose_permissions(self):
        os.chmod(self.path, 0o644)
        with self.assertRaises(permissions.SecurityError):
            permissions.read_private_text(self.path)

    def test_refuses_symlink_without_following(self):
        link = os.path.join(self.root, "link")
        os.symlink(self.path, link)
        with self.assertRaises(permissions.SecurityError) as caught:
            permissions.read_private_text(link)
        self.assertIn("Sümbolviide", str(caught.exception))

    def test_refuses_missing_and_directory(self):
        with self.assertRaises(permissions.SecurityError):
            permissions.read_private_text(os.path.join(self.root, "nope"))
        with self.assertRaises(permissions.SecurityError):
            permissions.read_private_text(self.root)

    def test_refuses_foreign_owner(self):
        with mock.patch("os.getuid", return_value=os.getuid() + 1):
            with self.assertRaises(permissions.SecurityError):
                permissions.read_private_text(self.path)

    def test_other_open_errors_are_generic(self):
        with mock.patch("os.open", side_effect=PermissionError("secret detail")):
            with self.assertRaises(permissions.SecurityError) as caught:
                permissions.read_private_text(self.path)
        self.assertNotIn("secret detail", str(caught.exception))


class PrivateDirSymlinkTest(unittest.TestCase):
    def test_make_private_dir_refuses_symlink_and_does_not_touch_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = os.path.join(tmp, "target")
            os.mkdir(target, 0o755)
            link = os.path.join(tmp, "link")
            os.symlink(target, link)
            with self.assertRaises(permissions.SecurityError):
                permissions.make_private_dir(link)
            self.assertEqual(oct(os.stat(target).st_mode & 0o777), "0o755")


class WriteTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def test_write_private_file_mode_and_content(self):
        path = os.path.join(self.root, "secret")
        permissions.write_private_file(path, "data\n")
        self.assertEqual(read(path), "data\n")
        self.assertEqual(oct(os.stat(path).st_mode & 0o777), "0o600")
        self.assertEqual(os.listdir(self.root), ["secret"])

    def test_write_private_file_replaces_existing_atomically(self):
        path = os.path.join(self.root, "secret")
        permissions.write_private_file(path, "one")
        permissions.write_private_file(path, "two")
        self.assertEqual(read(path), "two")
        self.assertEqual(os.listdir(self.root), ["secret"])

    def test_write_failure_removes_temp_file(self):
        path = os.path.join(self.root, "secret")
        with mock.patch("os.replace", side_effect=OSError("boom")):
            with self.assertRaises(OSError):
                permissions.write_private_file(path, "x")
        self.assertEqual(os.listdir(self.root), [])

    def test_write_failure_when_temp_already_gone_is_tolerated(self):
        path = os.path.join(self.root, "secret")
        real_replace = os.replace

        def vanish(src, dst):
            os.unlink(src)
            raise OSError("boom")

        with mock.patch("os.replace", side_effect=vanish):
            with self.assertRaises(OSError):
                permissions.write_private_file(path, "x")
        self.assertEqual(os.listdir(self.root), [])
        del real_replace

    def test_write_private_file_replace_overwrites_a_regular_file_and_refuses_a_symlink(self):
        path = os.path.join(self.root, "meta")
        permissions.write_private_file_replace(path, "one")
        permissions.write_private_file_replace(path, "two")
        self.assertEqual(read(path), "two")
        link = os.path.join(self.root, "link")
        os.symlink(path, link)
        with self.assertRaises(permissions.SecurityError):
            permissions.write_private_file_replace(link, "x")
        self.assertEqual(read(path), "two")

    def test_make_private_dir_forces_mode_and_creates_parents(self):
        directory = os.path.join(self.root, "a", "b")
        permissions.make_private_dir(directory)
        self.assertEqual(oct(os.stat(directory).st_mode & 0o777), "0o700")
        os.chmod(directory, 0o755)
        permissions.make_private_dir(directory)
        self.assertEqual(oct(os.stat(directory).st_mode & 0o777), "0o700")


class GitTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.repo = self.tmp.name
        git(self.repo, "init", "-q")
        git(self.repo, "config", "user.email", "t@example.com")
        git(self.repo, "config", "user.name", "t")

    def test_untracked_file_is_not_tracked(self):
        touch(os.path.join(self.repo, ".minu_teadmised"))
        self.assertFalse(permissions.is_tracked(self.repo, ".minu_teadmised"))

    def test_tracked_file_is_detected(self):
        touch(os.path.join(self.repo, ".minu_teadmised"))
        git(self.repo, "add", "-f", ".minu_teadmised")
        git(self.repo, "commit", "-q", "-m", "x")
        self.assertTrue(permissions.is_tracked(self.repo, ".minu_teadmised"))

    def test_git_failure_fails_closed(self):
        with tempfile.TemporaryDirectory() as not_a_repo:
            with self.assertRaises(permissions.SecurityError):
                permissions.is_tracked(not_a_repo, "x")
            with self.assertRaises(permissions.SecurityError):
                permissions.is_ignored(not_a_repo, "x")

    def test_ignored_detection(self):
        touch(os.path.join(self.repo, ".minu_teadmised"))
        self.assertFalse(permissions.is_ignored(self.repo, ".minu_teadmised"))
        permissions.ensure_gitignore(self.repo, ".minu_teadmised")
        self.assertTrue(permissions.is_ignored(self.repo, ".minu_teadmised"))

    def test_git_repo_state(self):
        self.assertEqual(permissions.git_repo_state(self.repo), "repo")
        with tempfile.TemporaryDirectory() as plain:
            self.assertEqual(permissions.git_repo_state(plain), "none")

    def test_git_repo_state_inside_dot_git_is_none(self):
        self.assertEqual(permissions.git_repo_state(os.path.join(self.repo, ".git")), "none")

    def test_corrupt_git_fails_closed(self):
        with tempfile.TemporaryDirectory() as broken:
            os.mkdir(os.path.join(broken, ".git"))
            with open(os.path.join(broken, ".git", "HEAD"), "w", encoding="utf-8") as handle:
                handle.write("garbage")
            with self.assertRaises(permissions.SecurityError):
                permissions.git_repo_state(broken)

    def test_other_git_failures_fail_closed(self):
        for code, text in ((128, "fatal: detected dubious ownership in repository"), (1, "boom"), (129, "usage")):
            with self.subTest(code=code):
                result = subprocess.CompletedProcess([], code, stdout="", stderr=text)
                with mock.patch("subprocess.run", return_value=result):
                    with self.assertRaises(permissions.SecurityError):
                        permissions.git_repo_state(self.repo)

    def test_missing_git_binary_is_a_security_error_not_a_crash(self):
        with mock.patch("subprocess.run", side_effect=FileNotFoundError):
            for call in (lambda: permissions.git_repo_state(self.repo),
                         lambda: permissions.is_tracked(self.repo, "x"),
                         lambda: permissions.is_ignored(self.repo, "x")):
                with self.assertRaises(permissions.SecurityError) as caught:
                    call()
                self.assertIn("git pole paigaldatud", str(caught.exception))

    def test_inherited_git_environment_is_dropped(self):
        seen = {}

        def fake(cmd, **kwargs):
            seen.update(kwargs["env"])
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with mock.patch.dict(os.environ, {"GIT_DIR": "/elsewhere", "GIT_WORK_TREE": "/x", "KEEP": "1"}):
            with mock.patch("subprocess.run", side_effect=fake):
                permissions.is_tracked(self.repo, "x")
        self.assertNotIn("GIT_DIR", seen)
        self.assertNotIn("GIT_WORK_TREE", seen)
        self.assertEqual(seen["KEEP"], "1")

    def test_tracked_file_detected_even_when_git_dir_points_elsewhere(self):
        touch(os.path.join(self.repo, "f"))
        git(self.repo, "add", "-f", "f")
        git(self.repo, "commit", "-q", "-m", "x")
        with tempfile.TemporaryDirectory() as other:
            git(other, "init", "-q")
            with mock.patch.dict(os.environ, {"GIT_DIR": os.path.join(other, ".git")}):
                self.assertTrue(permissions.is_tracked(self.repo, "f"))

    def test_git_runs_with_fixed_locale(self):
        seen = {}

        def fake(cmd, **kwargs):
            seen.update(kwargs["env"])
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

        with mock.patch("subprocess.run", side_effect=fake):
            permissions.is_tracked(self.repo, "x")
        self.assertEqual(seen["LC_ALL"], "C")

    def test_is_tracked_works_with_a_localized_environment(self):
        touch(os.path.join(self.repo, "f"))
        with mock.patch.dict(os.environ, {"LANG": "de_DE.UTF-8", "LC_ALL": "de_DE.UTF-8"}):
            self.assertFalse(permissions.is_tracked(self.repo, "f"))

    def test_ensure_gitignore_is_idempotent_and_handles_missing_newline(self):
        path = os.path.join(self.repo, ".gitignore")
        self.assertTrue(permissions.ensure_gitignore(self.repo, "a"))
        self.assertFalse(permissions.ensure_gitignore(self.repo, "a"))
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("x")
        self.assertTrue(permissions.ensure_gitignore(self.repo, "a"))
        self.assertEqual(read(path), "x\na\n")
        self.assertEqual(read(path).count("a\n"), 1)


if __name__ == "__main__":
    unittest.main()

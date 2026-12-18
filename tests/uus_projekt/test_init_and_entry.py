import os
import subprocess
import sys
import unittest

from _setup import SCRIPTS
import uus_projekt_lib


class VersionTest(unittest.TestCase):
    def test_python_ok_boundaries(self):
        self.assertTrue(uus_projekt_lib.python_ok((3, 11)))
        self.assertTrue(uus_projekt_lib.python_ok((3, 12, 1)))
        self.assertTrue(uus_projekt_lib.python_ok((4, 0)))
        self.assertFalse(uus_projekt_lib.python_ok((3, 10)))
        self.assertFalse(uus_projekt_lib.python_ok((3, 9, 6)))
        self.assertFalse(uus_projekt_lib.python_ok((2, 7)))

    def test_python_ok_defaults_to_running_interpreter(self):
        self.assertTrue(uus_projekt_lib.python_ok())

    def test_version_is_semver(self):
        self.assertRegex(uus_projekt_lib.version(), r"^\d+\.\d+\.\d+(-[0-9A-Za-z.]+)?$")


class EntryTest(unittest.TestCase):
    def run_entry(self, *args):
        return subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, "uus_projekt.py"), *args],
            capture_output=True, text=True, check=False,
        )

    def test_entry_prints_version(self):
        result = self.run_entry("--versioon")
        self.assertEqual(result.returncode, 0)
        self.assertIn(uus_projekt_lib.version(), result.stdout)

    def test_entry_without_args_and_without_input_aborts_with_130(self):
        result = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS, "uus_projekt.py"), "--no-effects"],
            capture_output=True, text=True, check=False, stdin=subprocess.DEVNULL, timeout=30,
        )
        self.assertEqual(result.returncode, 130)
        self.assertIn("Katkestatud", result.stdout)

    def test_entry_old_python_message_and_exit_1(self):
        code = (
            "import sys, runpy; sys.argv=['uus_projekt.py']; "
            "import uus_projekt_lib as u; u.python_ok = lambda *a, **k: False; "
            f"sys.path.insert(0, {SCRIPTS!r}); "
            "ns = runpy.run_path(%r, run_name='not_main'); sys.exit(ns['run']())" % os.path.join(SCRIPTS, "uus_projekt.py")
        )
        result = subprocess.run(
            [sys.executable, "-c", code], capture_output=True, text=True, check=False,
            env={**os.environ, "PYTHONPATH": SCRIPTS},
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertIn("Python 3.11", result.stderr)


if __name__ == "__main__":
    unittest.main()

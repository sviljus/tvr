import unittest

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib import logo


class LogoTest(unittest.TestCase):
    def test_logo_is_huxley_with_equal_width_letter_rows(self):
        lines = logo.logo_lines()
        letters = lines[:5]
        self.assertEqual(len({len(row) for row in letters}), 1)
        self.assertEqual(len(lines), 7)
        self.assertIn("U U S", lines[-1])

    def test_each_letter_has_five_rows_of_equal_width(self):
        for letter, rows in logo._LETTERS.items():
            with self.subTest(letter=letter):
                self.assertEqual(len(rows), 5)
                self.assertEqual(len({len(row) for row in rows}), 1)
        self.assertEqual(logo.TEXT, "HUXLEY")

    def test_ascii_fallback_has_no_block_characters(self):
        text = "\n".join(logo.logo_lines(unicode_ok=False))
        self.assertNotIn("█", text)
        self.assertIn("#", text)

    def test_unicode_logo_uses_blocks(self):
        self.assertIn("█", "\n".join(logo.logo_lines(unicode_ok=True)))


if __name__ == "__main__":
    unittest.main()

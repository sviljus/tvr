import unittest

from _setup import SCRIPTS  # noqa: F401
from uus_projekt_lib.secret import Saladus, mask


class SaladusTest(unittest.TestCase):
    def test_never_prints_value(self):
        secret = Saladus("abc123")
        for rendered in (str(secret), repr(secret), f"{secret}", "%s" % secret, format(secret, ">10")):
            self.assertNotIn("abc123", rendered)
        self.assertEqual(secret.reveal(), "abc123")

    def test_rejects_empty_and_non_text(self):
        for bad in ("", None, 5):
            with self.assertRaises(ValueError):
                Saladus(bad)

    def test_rejects_control_characters(self):
        for bad in ("a\nb", "a\rb", "a\x00b", "a\x7fb", "a\tb"):
            with self.assertRaises(ValueError):
                Saladus(bad)

    def test_equality_and_hash(self):
        self.assertEqual(Saladus("x"), Saladus("x"))
        self.assertNotEqual(Saladus("x"), Saladus("y"))
        self.assertNotEqual(Saladus("x"), "x")
        self.assertEqual(hash(Saladus("x")), hash(Saladus("x")))

    def test_mask_replaces_every_occurrence(self):
        text = "Authorization: Bearer tok123 and again tok123 plus other"
        self.assertEqual(mask(text, [Saladus("tok123")]), "Authorization: Bearer *** and again *** plus other")
        self.assertEqual(mask("a tok b", ["tok"]), "a *** b")
        self.assertEqual(mask("nothing", []), "nothing")
        self.assertEqual(mask("keep", [""]), "keep")


if __name__ == "__main__":
    unittest.main()

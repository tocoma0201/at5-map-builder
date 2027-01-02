"""Prevent legacy pip from failing on requirements files in non-UTF-8 locales."""
from pathlib import Path
import unittest


class RequirementsEncodingTests(unittest.TestCase):
    def test_requirements_are_ascii(self):
        root = Path(__file__).resolve().parent
        files = sorted(root.glob("requirements*.txt"))
        self.assertTrue(files)
        for path in files:
            with self.subTest(path=path.name):
                self.assertTrue(path.read_bytes().isascii(), "Use ASCII comments in requirements files")


if __name__ == "__main__":
    unittest.main()

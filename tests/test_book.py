import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path

os.environ["KNIT_HOME"] = tempfile.mkdtemp()
os.environ["KNIT_ZONE"] = os.environ.get("KNIT_ZONE", "Africa/Lagos")
sys.path.insert(0, str(Path(__file__).parent.parent / "face"))
import book  # noqa: E402


class Deadlines(unittest.TestCase):
    def test_two_at_the_same_moment(self):
        due = (book.now() + timedelta(days=2)).isoformat()
        book.set_deadlines([{"name": "B", "due": due}, {"name": "A", "due": due}])
        self.assertEqual(len(book.coming_deadlines()), 2)

    def test_refuses_a_time_without_a_zone(self):
        with self.assertRaises(ValueError):
            book.set_deadlines([{"name": "A", "due": "2026-12-28T09:00"}])


class Thread(unittest.TestCase):
    def test_takes_off_everything_after(self):
        book.pages["worn"] = ["one", "two", "three"]
        self.assertEqual(book.comes_off("two"), ["three", "two"])
        self.assertEqual(book.comes_off("gone"), [])


if __name__ == "__main__":
    unittest.main()

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "face"))
from marking import mark, next_day, next_day_faults, same  # noqa: E402


def example(answer):
    return {"about": "x", "given": {"request": {}, "notes": {}}, "answer": {"n": answer}}


def run(answer, say=None):
    return {"ok": True, "out": {"answer": {"n": answer}, "say": say or f"It is {answer}", "notes": {}}}


class Same(unittest.TestCase):
    def test_forgives_small_things(self):
        self.assertTrue(same("Due Friday.", "due  friday"))
        self.assertTrue(same(10, 10.004))
        self.assertTrue(same(["1", "6"], [1, 6]))

    def test_times(self):
        self.assertTrue(same("2026-12-28T09:00", "2026-12-28 09:00:30"))
        self.assertTrue(same("2026-12-28T09:00:00+01:00", "2026-12-28T08:00:00+00:00"))
        self.assertFalse(same("2026-12-28T09:00", "2026-12-28T10:00"))

    def test_does_not_forgive_wrong_things(self):
        self.assertFalse(same(10, 11))
        self.assertFalse(same(True, 1))
        self.assertFalse(same(None, 0))
        self.assertFalse(same({"a": 1}, {"a": 1, "b": 2}))
        self.assertFalse(same(["a", "b"], ["b", "a"]))


class Mark(unittest.TestCase):
    tests = [example(1), example(2), example(3)]

    def test_all_right(self):
        self.assertTrue(mark(self.tests, [run(1), run(2), run(3)], ["n"])[0])

    def test_one_wrong_answer_is_allowed_two_are_not(self):
        self.assertTrue(mark(self.tests, [run(1), run(2), run(9)], ["n"])[0])
        self.assertFalse(mark(self.tests, [run(1), run(8), run(9)], ["n"])[0])

    def test_one_crash_fails(self):
        passed, _, faults = mark(self.tests, [run(1), run(2), {"ok": False, "why": "boom"}], ["n"])
        self.assertFalse(passed)
        self.assertIn("boom", faults)

    def test_parrot_fails(self):
        self.assertFalse(mark(self.tests, [run(1, "Done!"), run(2, "Done!"), run(3)], ["n"])[0])

    def test_computer_talk_fails(self):
        self.assertFalse(mark(self.tests, [run(1), run(2), run(3, "You last ate None minutes ago")], ["n"])[0])
        self.assertTrue(mark(self.tests, [run(1), run(2), run(3, "None of them are due.")], ["n"])[0])

    def test_asking_must_not_change_notes(self):
        asked = {**example(3), "given": {"request": {"doing": "ask"}, "notes": {"stood": "09:00"}}}
        self.assertFalse(mark([*self.tests[:2], asked], [run(1), run(2), run(3)], ["n"])[0])
        kept = {"ok": True, "out": {**run(3)["out"], "notes": {"stood": "09:00"}}}
        self.assertTrue(mark([*self.tests[:2], asked], [run(1), run(2), kept], ["n"])[0])

    def test_extra_key_fails(self):
        odd = {"ok": True, "out": {"answer": {"n": 3, "z": 1}, "say": "3", "notes": {}}}
        self.assertFalse(mark(self.tests, [run(1), run(2), odd], ["n"])[0])


class NextDay(unittest.TestCase):
    given = {"request": {}, "now": "2026-12-28T09:00:00+01:00", "notes": {}, "deadlines": []}

    def test_hands_back_its_own_notes_later(self):
        ran = {"ok": True, "out": {"answer": {"n": 1}, "say": "1", "notes": {"ate": "2026-12-28T09:00"}}}
        again = next_day([{"given": self.given}], [ran])
        self.assertEqual(again[0]["notes"], {"ate": "2026-12-28T09:00"})
        self.assertEqual(again[0]["now"], "2026-12-28T10:00:00+01:00")
        self.assertIn("boom", next_day_faults(again, [{"ok": False, "why": "boom"}], ["n"]))
        self.assertEqual(next_day_faults(again, [ran], ["n"]), "")

    def test_nothing_to_do_without_notes(self):
        self.assertEqual(next_day([{"given": self.given}], [run(1)]), [])


if __name__ == "__main__":
    unittest.main()

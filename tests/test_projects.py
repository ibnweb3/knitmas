import os
import sys
import tempfile
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

os.environ.setdefault("KNIT_HOME", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).parent.parent / "face"))
import book  # noqa: E402
import projects  # noqa: E402
from services import Trouble  # noqa: E402

NOTES = "Knitmas makes a small tool overnight. A pulled thread took 6 to 8 seconds in our runs. Page: https://a.b/judges. It has 1,200 lines."
FORM = "What does it do? (max 60 characters)\nLink to your video\nWhy this sponsor?"


class Watcher:
    def reach(self, _):
        pass


def question(text, limit=None, unit="characters"):
    return {"question": text, "limit": limit, "unit": unit}


class Projects(unittest.TestCase):
    def setUp(self):
        book.pages["projects"] = []
        self.id = projects.save({"name": "Knitmas", "notes": NOTES})["project"]

    def draft(self, answers, asked=None, shorter=()):
        asked = asked or [question("What does it do?", 60), question("Link to your video"), question("Why this sponsor?")]
        rows = [{"number": n, "answer": text, "missing": missing} for n, (text, missing) in enumerate(answers)]
        with mock.patch.object(projects.brain, "form_questions", return_value=asked), \
             mock.patch.object(projects.brain, "answer_form", return_value=rows), \
             mock.patch.object(projects.brain, "shorten", side_effect=[[{"number": 0, "answer": text}] for text in shorter] or [[], []]):
            result = projects.draft_job(self.id, FORM)[1](Watcher())
        return result, projects.view()[0]["answers"]

    def test_facts_from_an_agent_gather_in_one_project(self):
        first = projects.add_fact("Other app", "Undo took 6.8 seconds")
        self.assertEqual(projects.add_fact("other app", "The page needs no login"), first | {"facts": 2})
        self.assertEqual(projects.add_fact("Other app", "undo took 6.8 seconds")["facts"], 2)  # said twice, kept once
        self.assertEqual(projects.find(first["project"])["notes"], "- Undo took 6.8 seconds\n- The page needs no login")
        for given in (("", "x"), ("Knitmas", ""), ("Knitmas", "x" * 301)):
            self.assertRaises(Trouble, projects.add_fact, *given)

    def test_counts_like_a_form(self):
        self.assertEqual(projects.size("a\nb"), 4)
        self.assertEqual(projects.size("a\r\nb"), 4)
        self.assertEqual(projects.size("🧶"), 2)
        self.assertEqual(projects.size("two words", "words"), 2)

    def test_finds_what_the_notes_never_said(self):
        self.assertEqual(projects.never_said("It took 6 to 8 seconds and has 1200 lines, see https://a.b/judges.", NOTES), [])
        self.assertEqual(projects.never_said("204 people love it: https://made.up/x", NOTES), ["https://made.up/x", "204"])

    def test_only_a_complete_true_short_answer_is_ready(self):
        result, answers = self.draft([("It makes tools.", []), ("", ["the video link"]), ("Used by 500 people.", [])])
        self.assertEqual([a["ready"] for a in answers], [True, False, False])
        self.assertEqual(answers[2]["doubt"], ["500"])
        self.assertIn("1 of 3", result["say"])

    def test_a_number_in_the_form_is_not_a_fact(self):
        _, answers = self.draft([("We have 60 users.", []), ("a", []), ("b", [])])
        self.assertEqual((answers[0]["doubt"], answers[0]["ready"]), (["60"], False))

    def test_silence_becomes_a_question(self):
        _, answers = self.draft([("", []), ("", []), ("Fine.", [])])
        self.assertTrue(answers[0]["missing"] and answers[1]["missing"])

    def test_too_long_is_shortened_and_never_hidden(self):
        _, answers = self.draft([("x" * 90, []), ("a", []), ("b", [])], shorter=["y" * 50])
        self.assertEqual((answers[0]["size"], answers[0]["over"], answers[0]["ready"]), (50, 0, True))
        _, answers = self.draft([("x" * 90, []), ("a", []), ("b", [])], shorter=["y" * 80, "z" * 95])
        self.assertEqual((answers[0]["over"], answers[0]["ready"]), (20, False))

    def test_a_limit_the_form_never_gave_is_dropped(self):
        _, answers = self.draft([("a", []), ("b", []), ("c", [])], [question("What does it do?", 60), question("Link", 999), question("Why?")])
        self.assertEqual([a["limit"] for a in answers], [60, None, None])

    def test_my_own_words_survive_a_new_draft(self):
        self.draft([("It makes tools.", []), ("", ["the video link"]), ("ok", [])])
        projects.rewrite(self.id, 1, "https://video.example/1")
        _, answers = self.draft([("It knits.", []), ("", ["the video link"]), ("ok", [])])
        self.assertEqual((answers[0]["text"], answers[1]["text"], answers[1]["ready"]), ("It knits.", "https://video.example/1", True))

    def test_left_blank_on_purpose_is_ready_and_stays(self):
        self.draft([("It makes tools.", []), ("", ["the video link"]), ("Used by 500 people.", [])])
        self.assertFalse(projects.rewrite(self.id, 1, "")["answer"]["ready"])
        self.assertTrue(projects.rewrite(self.id, 1, "", True)["answer"]["ready"])
        self.assertTrue(projects.rewrite(self.id, 2, "Used by 500 people.", True)["answer"]["ready"])
        _, answers = self.draft([("It knits.", []), ("", ["the video link"]), ("Other.", [])])
        self.assertEqual([a["ready"] for a in answers], [True, True, True])

    def test_thin_notes_are_refused(self):
        projects.save({"id": self.id, "notes": "a tool"})
        with self.assertRaises(Trouble):
            projects.draft_job(self.id, FORM)

    def test_what_is_left(self):
        self.assertIn("Paste the form", projects.view()[0]["left"][0])
        self.draft([("It makes tools.", []), ("", ["the video link"]), ("ok", [])])
        self.assertEqual(projects.view()[0]["left"][0], "Finish 1 of 3 form answers")
        projects.rewrite(self.id, 1, "https://video.example/1")
        for text in projects.FIRST_THINGS:
            projects.tick(self.id, text.upper(), True)
        self.assertEqual(projects.view()[0]["left"], [])
        self.assertIn("nothing left", projects.what_is_left())
        projects.tick(self.id, "Record the video", False)
        self.assertEqual(projects.view()[0]["left"], ["Record the video"])

    def test_two_in_one_week_are_pointed_out(self):
        soon = book.now() + timedelta(days=3)
        projects.save({"id": self.id, "due": soon.isoformat()})
        projects.save({"name": "Later", "due": (soon + timedelta(days=30)).isoformat()})
        self.assertNotIn("drop", projects.what_is_left())
        projects.save({"name": "Other", "due": (soon + timedelta(days=4)).strftime("%Y-%m-%dT%H:%M")})
        self.assertIn("Which one will you drop?", projects.what_is_left())
        self.assertEqual([one["name"] for one in projects.view()], ["Knitmas", "Other", "Later"])

    def test_bad_input_is_refused(self):
        for work in (lambda: projects.save({"name": " "}), lambda: projects.tick("nope", "x", True), lambda: projects.tick(self.id, " ", False),
                     lambda: projects.rewrite(self.id, 7, "x"), lambda: projects.draft_job(self.id, " ")):
            with self.assertRaises(Trouble):
                work()


if __name__ == "__main__":
    unittest.main()

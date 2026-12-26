import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["KNIT_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).parent.parent / "face"))
import book  # noqa: E402
import hunt  # noqa: E402
import phone  # noqa: E402
import research  # noqa: E402

IDEA = "Yusuf lost 9 hackathons because he never asked a stranger. A Sprite restores its checkpoint."
EVENT = {"name": "Hack-mas 2026", "link": "https://x.y", "closes": "2027-01-01", "blockers": [],
         "musts": [{"what": "run on a Sprite", "quote": "runs on a Sprite"}]}
RESULTS = [{"link": "https://a.b", "text": "Twin"}]


def seen(**changes):
    return {"person_words": "Yusuf", "problem_words": "never asked a stranger", "number_words": "lost 9 hackathons",
            "musts_met": [{"must": 0, "idea_words": "A Sprite restores its checkpoint"}], "without_sponsor": "dies",
            "sponsor_words": "Sprite restores its checkpoint", "sponsor_why": "", "similar": [], "complaints": [], "ask": ["a friend"], "fix": ""} | changes


def verdicts(**changes):
    return {r["check"]: r["verdict"] for r in research.decide(IDEA, EVENT, seen(**changes), RESULTS, 5)}


class Decide(unittest.TestCase):
    def setUp(self):
        book.pages["deadlines"] = []

    def test_words_that_are_not_in_the_idea_prove_nothing(self):
        self.assertEqual(verdicts()["Fits the rules"], "pass")
        self.assertEqual(verdicts(musts_met=[{"must": 0, "idea_words": "runs on a Fly Sprite"}])["Fits the rules"], "not yet")
        self.assertEqual(verdicts(person_words="students")["Says it in one line"], "not yet")
        self.assertEqual(verdicts(number_words="never asked")["Says it in one line"], "not yet")
        self.assertEqual(verdicts(sponsor_words="only Fly can")["Dies without the sponsor"], "not yet")

    def test_invented_results_are_ignored(self):
        same = {"how": "same job", "difference": ""}
        self.assertEqual(verdicts(similar=[{"result": 7, **same}])["Nobody has done it"], "pass")
        self.assertEqual(verdicts(similar=[{"result": 0, **same}])["Nobody has done it"], "fail")
        self.assertEqual(verdicts(complaints=[-1, 4])["Real people complain about it"], "not yet")

    def test_failed_searches_are_not_good_news(self):
        rows = research.decide(IDEA, None, seen(), [], 0)
        self.assertEqual({r["check"]: r["verdict"] for r in rows}["Nobody has done it"], "not yet")

    def test_an_event_does_not_clash_with_itself(self):
        soon = "2099-01-02T08:59:00+01:00"
        book.pages["deadlines"] = [{"name": "Hack-mas (Knitmas)", "due": soon}, {"name": "Other thing", "due": soon}]
        self.assertEqual(research.same_week("2099-01-01", "Hack-mas 2026"), ["Other thing"])


class Reading(unittest.TestCase):
    def test_private_addresses_are_refused(self):
        for address in ("127.0.0.1", "10.0.0.1", "169.254.169.254", "::1", "fdaa::3", "::ffff:127.0.0.1"):
            with mock.patch("socket.getaddrinfo", return_value=[(0, 0, 0, "", ("8.8.8.8", 443)), (0, 0, 0, "", (address, 443))]):
                with self.assertRaises(research.Trouble, msg=address):
                    research.fetch("https://looks-fine.example/")

    def test_closing_days(self):
        for text, day in {"Dec 22, 2026 - Jan 25, 2027": "2027-01-25", "Dec 22 - 26, 2026": "2026-12-26", "Dec 26, 2026": "2026-12-26", "soon": None}.items():
            self.assertEqual(hunt.closing_day(text), day)

    def test_a_link_must_be_in_the_post_it_came_from(self):
        pick = {"post": 0, "name": "Jam", "link": "https://evil.example/x", "closes": "", "prize_usd": None, "online": True}
        with mock.patch("brain.hackathons_in_posts", return_value=[pick]):
            self.assertEqual(hunt.from_posts([{"text": "Enter at https://real.example/x"}]), {})

    def test_a_prize_and_a_day_must_be_in_the_post(self):
        pick = {"post": 0, "name": "Jam", "link": "https://real.example/x", "closes": "2027-01-11", "prize_usd": 50000, "online": True}
        for text, prize, closes in (("$50k, ends 11 Jan", 50000, "2027-01-11"), ("$50,000 until Jan 12", 50000, None), ("$150,000, 11 Jan", 0, "2027-01-11")):
            with mock.patch("brain.hackathons_in_posts", return_value=[pick]), mock.patch("research.follow", side_effect=lambda link: link):
                found = hunt.from_posts([{"text": f"{text} https://real.example/x"}])["x:https://real.example/x"]
            self.assertEqual((found["prize"], found["closes"]), (prize, closes))


class Phone(unittest.TestCase):
    def update(self, chat, sender, number=1):
        return {"update_id": number, "message": {"chat": {"id": chat}, "from": {"id": sender}, "text": "hi"}}

    def test_only_the_owner_is_answered_and_only_once(self):
        book.pages["phone"] = {"chat": 5, "secret": "s", "done": []}
        with mock.patch("phone.heard") as heard, mock.patch("phone.call"):
            phone.handle(self.update(6, 6))
            phone.handle(self.update(5, 6))
            phone.handle(self.update(-100, 5))
            self.assertEqual(heard.call_count, 0)
            phone.handle(self.update(5, 5))
            phone.handle(self.update(5, 5))
            self.assertEqual(heard.call_count, 1)


if __name__ == "__main__":
    unittest.main()

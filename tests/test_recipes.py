"""Writing recipes: learned with proof, knitted without AI, tested by really running them."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ["KNIT_HOME"] = tempfile.mkdtemp()
sys.path.insert(0, str(Path(__file__).parent.parent / "face"))
import book  # noqa: E402
import brain  # noqa: E402
import grandma  # noqa: E402
import phone  # noqa: E402
import recipes  # noqa: E402
import services  # noqa: E402

AT = ["2026-12-24T10:00:00+00:00", "2026-12-24T11:00:00+00:00"]


def rule(text, words="too long", instead_of=""):
    return {"rule": text, "words": words, "at": AT[0], "instead_of": instead_of}


class Body:
    """Stands in for the other computer, but really runs the programs."""
    def __init__(self):
        self.on, self.spoil = {}, False

    def run(self, code, given):
        done = subprocess.run([sys.executable, "-I", "-c", code], input=json.dumps(given), capture_output=True, text=True)
        out = json.loads(done.stdout)
        if self.spoil:
            out["answer"]["rules"] = out["answer"]["rules"][1:]
        return {"ok": True, "out": out, "took": 0.1}

    def __call__(self, path, body=None, timeout=0):
        if path == "/try":
            return {"runs": [self.run(body["code"], one) for one in body["examples"]]}
        if path == "/stitch":
            self.on[body["id"]] = body["code"]
            return {"save": f"v{len(self.on)}", "print": body["id"]}
        if path == "/use":
            return self.run(self.on[body["id"]], body["given"])
        return {"wearing": {one: one for one in self.on}, "boot": "b", "up": 1}


class Recipes(unittest.TestCase):
    def setUp(self):
        book.pages.clear()
        book.pages.update(json.loads(json.dumps(book.EMPTY)))
        self.body = Body()
        self.example = mock.Mock(return_value={"about": "a plant app", "before": "It waters <plants>.", "after": "Never lose a fern again!"})
        for target, name, value in ((services, "body", self.body), (services, "remember", mock.Mock()), (brain, "before_and_after", self.example)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def learn(self, *rules, asked=AT):
        return recipes.learn({"job": "Write a post about a project", "name": "Posts", "asked": asked, "rules": list(rules)})

    def night(self):
        this, thread = grandma.night()
        thread.join()
        return this

    def test_needs_two_asks_and_a_rule(self):
        self.learn(rule("Keep it short"), asked=AT[:1])
        self.assertIsNone(recipes.ready())
        self.learn(asked=AT)
        self.assertEqual(recipes.ready()["job"], "Write a post about a project")

    def test_learning_twice_changes_nothing(self):
        self.assertEqual(self.learn(rule("Keep it short")) | {"id": 0}, self.learn(rule("keep it short")) | {"id": 0})

    def test_a_new_rule_can_replace_an_old_one(self):
        self.learn(rule("Keep it short"))
        self.learn(rule("Write it long", instead_of="Keep it short"))
        self.assertEqual([row["rule"] for row in book.pages["habits"][0]["rules"]], ["Write it long"])

    def test_the_night_knits_it_as_a_present(self):
        self.learn(rule('Say "hi" first\\, then ✨ joy'), rule("Keep it short", "too long"))
        this = self.night()
        self.assertIsNone(this.error)
        made = book.pages["patches"][book.pages["present"]]
        self.assertEqual((made["name"], made["tests"][0]["right"]), ("Posts, your way", True))
        self.assertIn("Keep it short (“too long”)", phone.present()[0])
        self.assertIsNone(recipes.ready())
        self.assertEqual(grandma.usable(), [])  # still wrapped
        grandma.unwrap(made["id"])
        self.assertEqual(grandma.recipe(made["id"])["rules"], ['Say "hi" first\\, then ✨ joy', "Keep it short"])

    def test_the_present_shows_what_it_changes(self):
        self.learn(rule("Keep it short"))
        self.night()
        text, buttons = phone.present()
        for part in ("write a post about a project", "It waters &lt;plants&gt;.", "Never lose a fern again!", "To use it, send me", "Pull the thread"):
            self.assertIn(part, text)
        self.assertEqual([label for row in buttons for label, _ in row], ["Keep it", "Pull the thread"])
        self.example.assert_called_once()  # written once, then kept

    def test_without_ai_the_present_still_arrives_and_can_show_later(self):
        self.learn(rule("Keep it short"))
        self.example.side_effect = services.Trouble("no wool")
        self.assertIsNone(self.night().error)
        text, buttons = phone.present()
        self.assertIn("Keep it short", text)
        self.assertEqual(buttons[0][0][0], "Show me an example")
        self.example.side_effect = None
        with mock.patch.object(phone, "tell") as tell:
            phone.pressed(buttons[0][0][1])
            phone.heard("/gift")
        self.assertTrue(all("Never lose a fern again!" in one.args[0] for one in tell.call_args_list))
        self.assertEqual(len(tell.call_args_list), 2)

    def test_a_small_tool_shows_an_answer_from_its_tests(self):
        book.pages["patches"]["t"] = {"id": "t", "name": "Tip counter", "does": "Works out a tip.", "asked": "tip", "tests": [{"right": True, "said": "The tip is 12 dollars."}],
                                      "because": [{"said": "What is 15% of 80?", "at": AT[0]}]}
        book.pages["present"] = "t"
        text, _ = phone.present()
        for part in ("Works out a tip.", "The tip is 12 dollars.", "ask me again: “What is 15% of 80?”"):
            self.assertIn(part, text)

    def test_a_recipe_that_loses_a_rule_is_not_sewn_on(self):
        self.learn(rule("Keep it short"))
        self.body.spoil = True
        self.assertTrue(self.night().error)
        self.assertEqual((book.pages["worn"], self.body.on), ([], {}))
        self.assertIsNotNone(recipes.ready())

    def test_a_pulled_recipe_brings_the_older_one_back(self):
        for text in ("Keep it short", "Be warm"):
            self.learn(rule(text))
            self.assertIsNone(self.night().error)
            grandma.unwrap(book.pages["present"])
        first, second = book.pages["worn"]
        self.assertEqual([one["id"] for one in grandma.usable()], [second])
        self.assertEqual(book.pages["patches"][second]["name"], "Posts, your way 2")
        book.pages["worn"].remove(second)
        self.assertEqual([one["id"] for one in grandma.usable()], [first])
        self.assertIsNone(recipes.ready())  # she doesn't knit the pulled one again
        with self.assertRaises(services.Trouble):
            grandma.recipe(second)

    def test_grandma_writes_by_it(self):
        self.learn(rule("Keep it short"))
        self.night()
        patch = book.pages["present"]
        grandma.unwrap(patch)
        with mock.patch.object(services, "reading_pile", return_value=[]), mock.patch.object(brain, "write_like", return_value="Done!") as write, \
                mock.patch.object(brain, "choose", return_value={"patch": patch, "patch_really_does_this": True}):
            self.assertEqual(grandma.ask("write a post about my app")["say"], "Done!")
        write.assert_called_once_with("write a post about my app", "Posts, your way", ["Keep it short"])


if __name__ == "__main__":
    unittest.main()

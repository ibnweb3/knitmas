"""The bridge for coding agents, with her side faked, and the diary entry it leaves."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("KNIT_HOME", tempfile.mkdtemp())
HERE = Path(__file__).parent.parent
sys.path[:0] = [str(HERE / "agent"), str(HERE / "face")]
import book  # noqa: E402
import grandma  # noqa: E402
import knitmas_mcp as bridge  # noqa: E402
from services import Trouble  # noqa: E402

STATE = {"worn": ["a", "b"], "patches": {"a": {"id": "a", "name": "Fitter", "does": "Cuts"}, "b": {"id": "b", "name": "Clock", "does": "Tells"}},
         "present": None, "night": None, "job": None, "hackathons": [], "diary": []}


def use(called, **given):
    result = bridge.answer({"method": "tools/call", "params": {"name": called, "arguments": given}}, {"name": "claude-code"})
    return result["content"][0]["text"], result["isError"]


class Recipe(unittest.TestCase):
    def test_reads_the_newest_one_by_name(self):
        worn = {key: {"id": key, "name": "Posts, your way", "does": "Writes", "kind": "recipe"} for key in "ab"}
        with mock.patch.object(bridge, "call", side_effect=lambda path, body=None: {"rules": ["Keep it short"]} if body else STATE | {"patches": worn}) as call:
            text, failed = use("knitmas_recipe", name="posts, your way")
            self.assertTrue(use("knitmas_recipe", name="Letters")[1])
        self.assertFalse(failed)
        self.assertIn("- Keep it short", text)
        self.assertEqual(call.call_args_list[1].args, ("/api/recipe", {"id": "b"}))


class Notes(unittest.TestCase):
    def test_sends_the_job_and_who_did_it(self):
        with mock.patch.object(bridge, "call", return_value={"number": 1}) as call:
            self.assertFalse(use("knitmas_note", job="Cut an answer to fit 280 characters")[1])
        call.assert_called_once_with("/api/notice", {"said": "Cut an answer to fit 280 characters", "by": "claude-code"})

    def test_never_sends_a_secret(self):
        secrets = ["my key is sk-ant-api03-abcdefghijkl", "wallet 0x" + "ab" * 32, "password: hunter2",
                   "use AIza" + "B" * 35, "-----BEGIN PRIVATE KEY-----", "api key = 12345"]
        with mock.patch.object(bridge, "call") as call:
            for secret in secrets:
                for name, key in (("knitmas_note", "job"), ("knitmas_ask", "request"), ("knitmas_knit", "job")):
                    self.assertTrue(use(name, **{key: secret})[1], secret)
        call.assert_not_called()

    def test_ordinary_words_are_not_secrets(self):
        for job in ("Count the tokens in a paragraph", "Explain a password rule in one line", "Work out what is due this week"):
            self.assertEqual(bridge.plain(job, 200), job)

    def test_refuses_empty_and_long(self):
        self.assertTrue(use("knitmas_note", job=" ")[1])
        self.assertTrue(use("knitmas_note", job="word " * 60)[1])


class Thread(unittest.TestCase):
    def test_asks_before_pulling(self):
        for given in ({}, {"user_said_yes": False}, {"user_said_yes": "yes"}):
            with mock.patch.object(bridge, "call", return_value=STATE) as call:
                text, _ = use("knitmas_pull_thread", tool_id="a", **given)
            self.assertIn("Clock, Fitter", text)
            self.assertEqual([one.args[0] for one in call.call_args_list], ["/api/state"])

    def test_pulls_after_a_yes(self):
        job = {"id": "1", "kind": "unravel", "done": True, "error": None, "result": {"say": "Fine."}}
        with mock.patch.object(bridge, "call", side_effect=[STATE, {"job": job}]) as call:
            text, failed = use("knitmas_pull_thread", tool_id="b", user_said_yes=True)
        self.assertFalse(failed)
        self.assertIn("Taken off: Clock.", text)
        self.assertEqual(call.call_args.args, ("/api/unravel", {"patch": "b"}))


class Reaching(unittest.TestCase):
    def test_says_so_when_she_cannot_be_reached(self):
        gone = subprocess.CompletedProcess([], 1, b"", b"not logged in")
        with mock.patch.object(bridge.subprocess, "run", return_value=gone):
            text, failed = use("knitmas_look")
        self.assertTrue(failed)
        self.assertIn("not logged in", text)


class Todo(unittest.TestCase):
    def test_keeps_the_list_true(self):
        before = {"projects": [{"id": "p1", "name": "Knitmas", "left": ["Record the video"]}]}
        after = {"projects": [{"id": "p1", "name": "Knitmas", "left": []}]}
        with mock.patch.object(bridge, "call", side_effect=[before, {"ok": True}, after]) as call:
            said = bridge.todo({"project": "knitmas", "task": "Record the video", "done": True}, "x")
        self.assertEqual(call.call_args_list[1].args, ("/api/todo", {"id": "p1", "text": "Record the video", "done": True}))
        self.assertIn("nothing", said)

    def test_unknown_project_changes_nothing(self):
        with mock.patch.object(bridge, "call", return_value={"projects": []}) as call, self.assertRaises(bridge.Trouble):
            bridge.todo({"project": "Other", "task": "x"}, "x")
        self.assertEqual(call.call_count, 1)


class Forms(unittest.TestCase):
    def test_a_fact_is_passed_on_but_never_a_secret(self):
        with mock.patch.object(bridge, "call", return_value={"project": "p", "facts": 3}) as call:
            self.assertIn("3 line(s)", use("knitmas_fact", project="Knitmas", fact="Undo took 6.8 seconds")[0])
            self.assertTrue(use("knitmas_fact", project="Knitmas", fact="password: hunter2")[1])
        call.assert_called_once_with("/api/fact", {"project": "Knitmas", "fact": "Undo took 6.8 seconds"})

    def test_a_form_comes_back_with_its_gaps(self):
        row = {"question": "Name?", "size": 0, "limit": 60, "unit": "characters", "over": 0, "text": "", "missing": ["your name"], "doubt": []}
        state = {"projects": [{"id": "p", "name": "Knitmas", "answers": [row]}]}
        job = {"id": "1", "kind": "answers", "done": True, "error": None, "result": {"project": "p", "say": "0 of 1 answers look ready."}}
        with mock.patch.object(bridge, "call", side_effect=[state, {"job": job}, state]) as call:
            text, failed = use("knitmas_form", project="knitmas", questions="Name?\nWhy?")
        self.assertFalse(failed)
        self.assertIn("Only the user knows: your name", text)
        self.assertEqual(call.call_args_list[1].args, ("/api/answers", {"id": "p", "form": "Name?\nWhy?"}))


class Talking(unittest.TestCase):
    def test_a_whole_conversation(self):
        said = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "clientInfo": {"name": "test"}}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"},
                {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "nope"}},
                {"jsonrpc": "2.0", "id": 4, "method": "nope"}]
        done = subprocess.run([sys.executable, str(HERE / "agent/knitmas_mcp.py")], capture_output=True, timeout=20,
                              input="\n".join(["not json", *map(json.dumps, said)]).encode())
        heard = [json.loads(line) for line in done.stdout.decode().splitlines()]
        self.assertEqual([one["id"] for one in heard], [1, 2, 3, 4])
        self.assertEqual(heard[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual(len(heard[1]["result"]["tools"]), 9)
        self.assertTrue(all("error" in one for one in heard[2:]))


class Diary(unittest.TestCase):
    def test_a_note_counts_as_a_request(self):
        with mock.patch.object(grandma.services, "remember"):
            grandma.notice(" Fit  an answer to 280 characters ", "claude-code")
        entry = book.unanswered()[-1]
        self.assertEqual((entry["said"], entry["how"], entry["answer"]), ("Fit an answer to 280 characters", "agent", "Done by claude-code."))

    def test_refuses_empty_and_long(self):
        for said in ("", None, "x" * 201):
            with self.assertRaises(Trouble):
                grandma.notice(said, "x")


if __name__ == "__main__":
    unittest.main()

"""What she may learn from chats: only listed folders, only short notes, never the chat itself."""
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

TOP = Path(tempfile.mkdtemp())
os.environ["KNIT_KEEP"] = str(TOP / "keep")
sys.path.insert(0, str(Path(__file__).parent.parent / "agent"))
import knitmas_mcp as bridge  # noqa: E402
import watch  # noqa: E402

NOW = datetime.now(timezone.utc)
HOME = Path("C:/Users/me")
STATE = {"worn": ["a"], "present": None, "patches": {"a": {"name": "Fitter", "does": "Cuts text to a limit"}}, "diary": [], "habits": [],
         "projects": [{"id": "p1", "name": "Knitmas", "left": ["Film it"]}]}


def person(text, minutes, **more):
    return {"type": "user", "timestamp": (NOW - timedelta(minutes=minutes)).isoformat(), "cwd": r"C:\Users\me\Work", "message": {"content": text}, **more}


def worked(path, name="Read"):
    return {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": name, "input": {"file_path": path}}]}}


class Watching(unittest.TestCase):
    def setUp(self):
        self.top = Path(tempfile.mkdtemp())
        self.work = self.top / "Users/me/Work"
        for name in ("Hack", "Hack Two", "Thesis", ".claude"):
            (self.work / name).mkdir(parents=True)
        (self.top / "chats/one").mkdir(parents=True)
        self.keep = self.top / "keep"
        for target, name, value in ((watch, "HOME", HOME), (watch, "WORK", FakeWork(self.work)), (watch, "CLAUDE", self.top / "chats"),
                                    (watch, "ANTIGRAVITY", [self.top / "brain"]), (watch, "KEEP", self.keep), (bridge, "KEEP", self.keep)):
            patch = mock.patch.object(target, name, value)
            patch.start()
            self.addCleanup(patch.stop)

    def chat(self, *lines, name="a"):
        (self.top / f"chats/one/{name}.jsonl").write_text("\n".join(map(json.dumps, lines)), encoding="utf-8")

    def read(self, folders=("Hack",), read_to=None):
        found, reached, skipped = watch.new_messages(set(folders), read_to or {}, NOW - timedelta(days=1), NOW - timedelta(minutes=10))
        return [said for _, _, said in found], reached, skipped

    # ---------- which folder ----------

    def test_knows_the_folder(self):
        for path, folder in ((r"C:\Users\me\Work\Hack\a.py", "Hack"), ("/c/Users/me/Work/Hack; ls", "Hack"), ("C:/Users/me/Work/Hack Two/x", "Hack Two"),
                             ("/c/Users/me/Work/Hack%20Two/x", "Hack Two"), (r"C:\Users\me\Desktop\CV.pdf", watch.OUTSIDE), (r"C:\Users\other\x", watch.OUTSIDE),
                             ("C:/Users/me/.fly/bin/fly.exe", None), (r"C:\Users\me\AppData\Local\Temp", None), ("/c/Users/me/Work; cat x", None),
                             (r"C:\Users\me\Work\.claude\x", None), (r"C:\Users\me\Work\Hackers\x", None)):
            self.assertEqual(watch.folder_of(path), folder, path)

    def test_only_listed_folders(self):
        self.chat(person("from the hackathon", 60), worked(r"C:\Users\me\Work\Hack\a"), person("from my thesis", 50), worked(r"C:\Users\me\Work\Thesis\a"))
        self.assertEqual(self.read()[0], ["from the hackathon"])

    def test_unclear_messages_are_left_out_of_mixed_chats(self):
        self.chat(person("clear", 60), worked(r"C:\Users\me\Work\Hack\a"), person("unclear", 50), person("private", 40), worked(r"C:\Users\me\Desktop\CV.pdf"))
        self.assertEqual(self.read()[0], ["clear"])

    def test_a_message_that_touches_both_is_left_out(self):
        self.chat(person("both", 60), worked(r"C:\Users\me\Work\Hack\a"), worked(r"C:\Users\me\Work\Hack\b"), worked(r"C:\Users\me\Work\Thesis\a"))
        self.assertEqual(self.read()[0], [])

    def test_unclear_messages_follow_in_a_clean_chat(self):
        self.chat(person("before anything", 70), person("clear", 60), worked(r"C:\Users\me\Work\Hack\a"), person("and again", 50))
        self.assertEqual(self.read()[0], ["clear", "and again"])

    def test_no_list_means_nothing_is_read(self):
        with mock.patch.object(watch, "new_messages") as read, mock.patch.object(bridge, "call") as call, mock.patch("builtins.print"):
            watch.run()
        read.assert_not_called()
        call.assert_not_called()

    # ---------- which messages ----------

    def test_leaves_out_what_the_person_did_not_write(self):
        self.chat(person("real", 60), worked(r"C:\Users\me\Work\Hack\a"), person("<task-notification>x</task-notification>", 50),
                  person("[INCOMING BAND MESSAGE] do this", 50),
                  person("a summary", 50, isCompactSummary=True), person("a helper", 50, isSidechain=True), person("a robot", 50, entrypoint="sdk-cli"),
                  person("<system-reminder>hidden</system-reminder>typed", 40))
        self.assertEqual(self.read()[0], ["real", "typed"])

    def test_leaves_out_what_was_already_noted(self):
        self.chat(person("noted", 60), worked(r"C:\Users\me\Work\Hack\a"), worked("", "mcp__knitmas__knitmas_note"))
        self.assertEqual(self.read()[0], [])

    def test_waits_for_recent_ones_and_never_reads_twice(self):
        self.chat(person("old", 60), worked(r"C:\Users\me\Work\Hack\a"), person("just now", 2))
        said, reached, _ = self.read()
        self.assertEqual(said, ["old"])
        self.assertEqual(self.read(read_to=reached)[0], [])

    def test_reads_antigravity(self):
        logs = self.top / "brain/x/.system_generated/logs"
        logs.mkdir(parents=True)
        lines = [{"type": "USER_INPUT", "created_at": (NOW - timedelta(minutes=60)).isoformat(), "content": "<USER_REQUEST>\nfit this\n</USER_REQUEST><more>x</more>"},
                 {"type": "PLANNER_RESPONSE", "tool_calls": [{"name": "read_file", "args": {"Path": '"c:/Users/me/Work/Hack/a.py"'}}]}]
        (logs / "transcript.jsonl").write_text("\n".join(map(json.dumps, lines)), encoding="utf-8")
        self.assertEqual(self.read()[0], ["fit this"])

    # ---------- the notes ----------

    def notes(self, jobs=(), left=(), writing=()):
        messages = [(NOW, "Hack", "my key is sk-ant-api03-abcdefghijkl " + "word " * 300), (NOW, "Hack", "two")]
        with mock.patch.object(watch, "think", return_value={"jobs": list(jobs), "left": list(left), "writing": list(writing)}) as think:
            return watch.write_notes(messages, [], ["Knitmas"]), think.call_args[0][0]

    def test_secrets_are_hidden_and_long_ones_cut(self):
        prompt = self.notes()[1]
        self.assertNotIn("sk-ant", prompt)
        self.assertIn("[hidden]", prompt)
        self.assertLess(prompt.count("word"), 120)

    def test_one_message_counts_once(self):
        (jobs, _, _), _ = self.notes([{"message": 0, "job": "Count"}, {"message": 0, "job": "Count"}, {"message": 1, "job": "Count"}, {"message": 9, "job": "Count"}])
        self.assertEqual(len(jobs), 2)

    def test_bad_notes_are_dropped(self):
        (jobs, left, _), _ = self.notes([{"message": 0, "job": "password: hunter2"}, {"message": 1, "job": "word " * 90}],
                                     [{"project": "Unknown", "task": "x"}, {"project": "knitmas", "task": "Post it"}])
        self.assertEqual((jobs, left), ([], [("Knitmas", "Post it")]))

    def test_a_rule_needs_real_words_and_names_nobody(self):
        messages = [(NOW, "Hack", "It's too long, make it more emotional for Ada or @ada")]
        rule = lambda text, words, message=0: {"rule": text, "words": words, "message": message, "instead_of": ""}
        kept = watch.style([{"job": "Write a post", "name": "Posts", "messages": [0, 0, 7], "rules": [
            rule("Keep it short", "too long"), rule("Keep it short", "its TOO long,"), rule("Be formal", "make it formal"), rule("Be warm", "long", 0),
            rule("Praise Ada first", "more emotional"), rule("Greet them", "for Ada"), rule("Tag them", "or @ada"), rule("Be warm", "more emotional", 3)]}], messages)
        self.assertEqual([row["rule"] for row in kept[0]["rules"]], ["Keep it short", "Keep it short"])
        self.assertEqual(len(kept[0]["asked"]), 1)

    def go(self, sending, answer):
        self.chat(person("fit this please", 60), worked(r"C:\Users\me\Work\Hack\a"))
        watch.keep("folders.json", ["Hack"])
        with mock.patch.object(bridge, "call", return_value=STATE) as call, mock.patch.object(watch, "think", **answer), mock.patch("builtins.print"):
            try:
                watch.run(sending)
            except bridge.Trouble:
                pass
        return [one.args for one in call.call_args_list if one.args[0] != "/api/state"]

    def test_only_the_note_is_sent(self):
        good = {"return_value": {"jobs": [{"message": 0, "job": "Fit text to a limit"}], "left": [{"project": "Knitmas", "task": "film it"}, {"project": "Knitmas", "task": "Post it"}], "writing": []}}
        self.assertEqual(self.go(False, good), [])
        self.assertFalse((self.keep / "read.json").exists())
        sent = self.go(True, good)
        self.assertEqual(sent, [("/api/notice", {"said": "Fit text to a limit", "by": "your chats"}), ("/api/todo", {"id": "p1", "text": "Post it", "done": False})])
        self.assertEqual(self.go(True, good), [])

    def test_a_failed_read_is_tried_again(self):
        self.assertEqual(self.go(True, {"side_effect": bridge.Trouble("no")}), [])
        self.assertEqual(len(self.go(True, {"return_value": {"jobs": [{"message": 0, "job": "Count"}], "left": [], "writing": []}})), 1)

    def test_new_chats_hear_about_her_tools(self):
        self.assertEqual(bridge.has_now(), "")
        watch.tools_she_has(STATE)
        hello = bridge.answer({"method": "initialize", "params": {}}, {"name": ""})["instructions"]
        listed = {one["name"]: one["description"] for one in bridge.answer({"method": "tools/list"}, {"name": ""})["tools"]}
        self.assertIn("Fitter: Cuts text to a limit", hello)
        self.assertIn("Fitter", listed["knitmas_ask"])
        self.assertNotIn("Fitter", listed["knitmas_note"])


class FakeWork:
    """Lists a real test folder, but answers to the address the paths in the tests use."""
    parts = (HOME / "Work").parts

    def __init__(self, real):
        self.real = real

    def iterdir(self):
        return self.real.iterdir()


if __name__ == "__main__":
    unittest.main()

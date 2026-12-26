"""Knits for the public page.

The public computer has no services, so it can't think. It may ask for one thing only: a night's
work on one of the made-up diaries in samples.py, by number. No visitor's words ever reach here.
The patch is tried on over there, never on the computer that wears the real patches.
"""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import book
import brain
import grandma
from samples import DIARIES
from services import Trouble

A_DAY = int(os.environ.get("KNIT_NIGHTS_A_DAY", "60"))  # leaves the free AI allowance for real life
LOG = book.FILE.parent / "nightshift.json"
STAGES = [("read", "Reading the diary"), *grandma.KNITTING[:4]]


def log():
    try:
        return json.loads(LOG.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {"days": {}, "kept": {}}


def work_night(this, number):
    """The same steps as a real night: find the repeat, make the patch, test it."""
    diary = DIARIES[number]
    notes, today = log(), book.now().date().isoformat()
    if notes["days"].get(today, 0) >= A_DAY:
        return earlier(notes, number)
    notes["days"][today] = notes["days"].get(today, 0) + 1
    LOG.write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")

    this.reach("read")
    try:
        entries = [{"said": said} for said in diary["said"]]
        found = brain.spot_repeat(entries)
        numbers = sorted({n for n in found["numbers"] if 0 <= n < len(entries)})
        if len(numbers) < 2:
            raise Trouble("I read it twice and didn't spot a repeat, so I rested my hands.")
        entry = grandma.make(this, found["job"], "night")
        tomorrow = brain.fill(diary["tomorrow"], entry, book.stamp())
        if not brain.understood(tomorrow):
            raise Trouble("I knitted one, but it didn't fit the job. Off it went. Try me again.")
        entry["because"] = [{"said": entries[n]["said"], "at": book.stamp()} for n in numbers]
        entry["tomorrow"] = {"said": diary["tomorrow"], "request": tomorrow}
    except Trouble as trouble:
        if trouble.status and str(number) in notes["kept"]:  # a service is down or out of allowance
            return earlier(notes, number)
        raise
    entry["sample"] = number
    notes = log()
    notes["kept"][str(number)] = entry
    LOG.write_text(json.dumps(notes, ensure_ascii=False), encoding="utf-8")
    return {"entry": entry, "earlier": None}


def earlier(notes, number):
    """The last patch she really made for this diary, clearly marked as made earlier."""
    entry = notes["kept"].get(str(number))
    if not entry:
        raise Trouble("I've done enough nights for today. Come back tomorrow.")
    return {"entry": entry, "earlier": entry["knitted"]}


class Door(BaseHTTPRequestHandler):
    def answer(self, status, body):
        raw = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != "/job" or not grandma.job:
            return self.answer(404, {"error": "Nothing here."})
        self.answer(200, grandma.job.view())

    def do_POST(self):
        try:
            number = int(self.path.removeprefix("/night/"))
            if not 0 <= number < len(DIARIES):
                raise ValueError
            job, _ = grandma.begin("night", STAGES, lambda this: work_night(this, number))
            self.answer(200, job.view())
        except Trouble as trouble:
            self.answer(503, {"error": str(trouble)})
        except ValueError:
            self.answer(404, {"error": "Nothing here."})

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    LOG.parent.mkdir(parents=True, exist_ok=True)
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8091"))), Door).serve_forever()

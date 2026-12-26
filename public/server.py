"""The public page. It runs on a computer of its own with no services, no internet and nobody's notes.

This program lives on the same computer that wears the patches. So when a visitor pulls the thread,
the page itself goes back in time too, and the visitor's browser waits for it to return.

Visitors press buttons. They never type, so there is nothing to inject and no AI allowance to burn.
"""
import hashlib
import hmac
import json
import mimetypes
import os
import secrets
import sys
import time
import urllib.error
import urllib.request
from datetime import timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "face"))
import book  # noqa: E402
import grandma  # noqa: E402
import services  # noqa: E402
from samples import DIARIES  # noqa: E402
from services import Trouble  # noqa: E402

NIGHTSHIFT = os.environ.get("KNIT_NIGHTSHIFT", "http://nightshift--purl-face.sprite.internal")
SECRET = os.environ.get("KNIT_SECRET", "").encode() or secrets.token_bytes(32)
TURN = 90        # seconds a visitor keeps the sweater after their last press
SETTLING = 6    # after a restart, only the visitor who caused it may act
BOOT, STARTED = secrets.token_hex(8), time.monotonic()
FULL = 9

PATTERNS = {entry["id"]: entry for entry in json.loads((HERE / "patterns.json").read_text(encoding="utf-8"))}
SAMPLE_DEADLINES = [("Winter Hack", 2, 21, 0), ("Tiny Agents Jam", 5, 8, 59), ("Spring Grant", 40, 23, 59)]


def prepare():
    """Going back also takes back her pattern book, so put the starting patterns in again."""
    with book.lock:
        for patch, entry in PATTERNS.items():
            book.pages["patches"].setdefault(patch, entry)
        book.write()
    today = book.now().replace(second=0, microsecond=0)
    book.set_deadlines([{"name": name, "due": (today + timedelta(days=days)).replace(hour=hour, minute=minute).isoformat()}
                        for name, days, hour, minute in SAMPLE_DEADLINES])


# ---------- Taking turns ----------

holder = {"who": None, "until": 0.0}


def sign(who, until):
    return hmac.new(SECRET, f"{who}.{until}".encode(), hashlib.sha256).hexdigest()


def ticket(who):
    until = int(time.time()) + TURN
    return f"{who}.{until}.{sign(who, until)}"


def reader(text):
    """Who a ticket belongs to and when it runs out. A forged one belongs to nobody."""
    who, _, rest = (text or "").partition(".")
    until, _, mark = rest.partition(".")
    if not until.isdigit() or not hmac.compare_digest(mark, sign(who, until)):
        return None, 0
    return who, int(until)


def take_turn(text):
    """Let one visitor act. Returns a fresh ticket, or raises with how long to wait."""
    who, until = reader(text)
    with book.lock:
        now = time.time()
        if holder["until"] > now and holder["who"] != who:
            raise Trouble(f"Someone else is holding the wool. Your turn in about {int(holder['until'] - now) + 1} seconds.")
        settling = time.monotonic() - STARTED < SETTLING
        if holder["who"] is None and settling and until < now:
            raise Trouble("Someone just pulled the thread. Give me a few seconds.")
        who = who or secrets.token_hex(8)
        holder.update(who=who, until=now + TURN)
        return ticket(who)


def hello(body, text):
    """A visitor arrives. If nobody is using her, make sure she wears what she started with."""
    try:
        mine = take_turn(text)
    except Trouble as trouble:
        return {"ticket": None, "wait": str(trouble)}
    if body.get("again") is not True and reader(text)[1] > time.time():
        return {"ticket": mine}  # the same visitor, back after a reload
    start, worn = list(PATTERNS), book.pages["worn"]
    same = 0
    while same < min(len(start), len(worn)) and start[same] == worn[same]:
        same += 1
    if same < len(worn):
        grandma.unravel(worn[same])
        return {"ticket": mine, "tidying": True, "restarts": True}
    if same < len(start):
        grandma.knit_again(start[same])
        return {"ticket": mine, "tidying": True, "restarts": False}
    with book.lock:
        book.pages["notes"] = {}
        book.write()
    return {"ticket": mine}


# ---------- What visitors can press ----------

def next_sample():
    """The next made-up diary she hasn't already knitted for."""
    done = {book.pages["patches"][patch].get("sample") for patch in book.pages["worn"]}
    left = [n for n in range(len(DIARIES)) if n not in done]
    return left[int(time.time() // 600) % len(left)] if left else None


def shift(path, post=False):
    """Ask the thinking computer. Its refusals are already written for people."""
    request = urllib.request.Request(NIGHTSHIFT + path, b"" if post else None)
    try:
        return json.load(urllib.request.urlopen(request, timeout=20))
    except urllib.error.HTTPError as error:
        try:
            raise Trouble(json.load(error)["error"]) from None
        except (ValueError, KeyError):
            raise Trouble("I can't reach my thinking cap. Try again in a moment.") from None
    except (OSError, ValueError):
        raise Trouble("I can't reach my thinking cap. Try again in a moment.") from None


def night(body):
    number = body.get("sample")
    if number not in range(len(DIARIES)) or isinstance(number, bool):
        raise ValueError
    if book.pages["present"]:
        raise Trouble("Open the present I already made you first.")
    if len(book.pages["worn"]) >= FULL:
        raise Trouble("I've no room left. Pull a thread first.")

    def work(this):
        started = shift(f"/night/{number}", post=True)
        while True:
            time.sleep(0.3)
            seen = shift("/job")
            if seen["id"] != started["id"]:
                raise Trouble("I lost my place in the diary. Try again.")
            this.tries = seen["tries"]
            if seen["at"] and seen["at"] != this.at:
                this.reach(seen["at"])
            if seen["done"]:
                break
        if seen["error"]:
            raise Trouble(seen["error"])
        entry = {**seen["result"]["entry"], "id": secrets.token_hex(5), "earlier": seen["result"]["earlier"]}
        entry.pop("unwrapped", None)
        grandma.sew(this, entry)
        return {"patch": entry["id"], "say": "I made you something last night."}
    stages = [("read", "Reading the diary"), *grandma.KNITTING]
    return {"job": grandma.begin("night", stages, work)[0].view()}


def try_on(body):
    """Use a patch on one of its ready-made questions."""
    patch = book.pages["patches"].get(body.get("patch"))
    if not patch or patch["id"] not in book.pages["worn"] or patch["id"] == book.pages["present"]:
        raise Trouble("I'm not wearing that one.")
    questions = patch.get("questions") or [patch["tomorrow"]]
    question = questions[int(body.get("question", 0))]
    return grandma.run(patch, question["said"], question["request"], book.stamp())


def unwrap(body):
    grandma.unwrap(body.get("patch"))
    return {"ok": True}


ACTIONS = {
    "/api/night": night,
    "/api/try": try_on,
    "/api/unwrap": unwrap,
    "/api/unravel": lambda body: {"job": grandma.unravel(body.get("patch")).view()},
    "/api/again": lambda body: {"job": grandma.knit_again(body.get("patch")).view()},
}


def state():
    pages, number = book.pages, next_sample()
    return {"boot": BOOT, "worn": pages["worn"], "patches": pages["patches"], "present": pages["present"],
            "diary": [], "pulls": [], "night": None, "job": grandma.job and grandma.job.view(),
            "sample": None if number is None else {"number": number, "said": DIARIES[number]["said"]}}


# ---------- The page ----------

SHARED = {f"/{file.name}": file for file in (HERE / "face/static").iterdir() if file.name not in ("index.html", "app.js")}
FILES = SHARED | {f"/{file.name}": file for file in (HERE / "static").iterdir()}
FILES |= {"/": HERE / "static/index.html", "/judges": HERE / "static/judges.html"}
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")
HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; "
                               "base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
}


class Page(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 30

    def reply(self, status, raw, kind="application/json", cache="no-store"):
        self.send_response(status)
        for name, value in HEADERS.items():
            self.send_header(name, value)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    def json(self, status, body):
        self.reply(status, json.dumps(body, ensure_ascii=False).encode())

    def do_GET(self):
        path = self.path.partition("?")[0]
        if path == "/api/state":
            with book.lock:
                return self.json(200, state())
        if path == "/api/job":
            return self.json(200, {"job": grandma.job and grandma.job.view(), "boot": BOOT})
        file = FILES.get(path)
        if not file:
            return self.json(404, {"error": "Nothing here."})
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        if kind.startswith("text/"):
            kind += "; charset=utf-8"
        self.reply(200, file.read_bytes(), kind, "max-age=604800" if file.suffix in (".woff2", ".mp3") else "no-cache")

    do_HEAD = do_GET

    def do_POST(self):
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not 0 <= size <= 2000:
                self.close_connection = True
                return self.json(413, {"error": "That's too long for me."})
            raw = self.rfile.read(size)
            if self.headers.get("X-Knitmas") != "1":
                return self.json(403, {"error": "That didn't come from my own page."})
            body, text = json.loads(raw or b"{}"), self.headers.get("X-Ticket")
            if not isinstance(body, dict):
                raise ValueError
            if self.path == "/api/hello":
                return self.json(200, hello(body, text))
            action = ACTIONS.get(self.path)
            if not action:
                return self.json(404, {"error": "Nothing here."})
            mine = take_turn(text)
            self.json(200, {**action(body), "ticket": mine})
        except Trouble as trouble:
            self.json(503, {"error": str(trouble)})
        except (ValueError, KeyError, TypeError, IndexError):
            self.json(400, {"error": "I didn't understand that."})

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    book.FILE.parent.mkdir(parents=True, exist_ok=True)
    prepare()
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Page).serve_forever()

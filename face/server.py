"""The page and its small API. Standard library only."""
import json
import mimetypes
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import book
import grandma
import hunt
import phone
import projects
import recipes
import services
from services import Trouble

STATIC = Path(__file__).parent / "static"
FILES = {f"/{file.name}": file for file in STATIC.iterdir()} | {"/": STATIC / "index.html"}
mimetypes.add_type("font/woff2", ".woff2")
mimetypes.add_type("text/javascript", ".js")

HEADERS = {
    "Content-Security-Policy": "default-src 'self'; media-src 'self' blob:; style-src 'self' 'unsafe-inline'; "
                               "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "microphone=(self), camera=(), geolocation=()",
}


def state():
    pages = book.pages
    return {"worn": pages["worn"], "patches": pages["patches"], "present": pages["present"],
            "night": pages["night"], "pulls": pages["pulls"][-20:], "diary": pages["diary"][-30:][::-1],
            "deadlines": len(book.coming_deadlines()),
            "hackathons": hunt.open_now(), "hunted": pages["hunted"], "checked": pages["checked"][::-1],
            "projects": projects.view(), "habits": pages["habits"], "job": grandma.job and grandma.job.view()}


def check(_):
    seen = grandma.inspect()
    return {"up": seen["up"], "damaged": [p for p in book.pages["worn"] if book.pages["patches"][p].get("damaged")]}


def cancel(_):
    if grandma.job and grandma.job.kind in ("knit", "night"):
        grandma.job.cancel = True
    return {"ok": True}


def unwrap(body):
    grandma.unwrap(body.get("patch"))
    return {"ok": True}


def night(_):
    try:
        hunt.hunt()
    except Trouble as trouble:  # no list tonight is no reason not to knit
        print(f"hunting failed: {trouble}", flush=True)
    this, thread = grandma.night()
    thread.join()
    if this.error:
        raise Trouble(this.error)
    return this.result


def deadlines(body):
    return {"count": book.set_deadlines(body["deadlines"])}


ACTIONS = {
    "/api/ask": lambda body: grandma.ask(str(body.get("said", "")), body.get("fresh") is True),
    "/api/notice": lambda body: grandma.notice(body.get("said"), body.get("by")),
    "/api/habit": recipes.learn,
    "/api/recipe": lambda body: grandma.recipe(body.get("id")),
    "/api/sample": lambda body: grandma.sample(body.get("id")),
    "/api/again": lambda body: {"job": grandma.knit_again(body.get("patch")).view()},
    "/api/unravel": lambda body: {"job": grandma.unravel(body.get("patch")).view()},
    "/api/unwrap": unwrap,
    "/api/night": night,
    "/api/check": check,
    "/api/cancel": cancel,
    "/api/deadlines": deadlines,
    "/api/vet": lambda body: {"job": grandma.check(body.get("idea"), body.get("link"), body.get("rules")).view()},
    "/api/project": projects.save,
    "/api/fact": lambda body: projects.add_fact(body.get("project"), body.get("fact")),
    "/api/forget": lambda body: projects.forget(body.get("id")),
    "/api/todo": lambda body: projects.tick(body.get("id"), body.get("text"), body.get("done") is True),
    "/api/answers": lambda body: {"job": grandma.draft(body.get("id"), body.get("form")).view()},
    "/api/answer": lambda body: projects.rewrite(body.get("id"), body.get("number"), body.get("text"), body.get("fine") is True),
    "/api/hunt": lambda _: {"new": len(hunt.hunt()[0])},
    "/api/morning": lambda _: phone.send_morning(),
    "/api/phone": lambda body: phone.connect(body["chat"], body.get("door")) if "chat" in body else {"callers": phone.callers()},
}


class Page(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def reply(self, status, raw, kind="application/json", cache="no-store"):
        self.send_response(status)
        for name, value in HEADERS.items():
            self.send_header(name, value)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(raw)

    def json(self, status, body):
        self.reply(status, json.dumps(body, ensure_ascii=False).encode())

    def do_GET(self):
        path = self.path.partition("?")[0]
        if path == "/api/state":
            with book.lock:
                return self.json(200, state())
        if path == "/api/job":
            return self.json(200, {"job": grandma.job and grandma.job.view()})
        file = FILES.get(path)
        if not file:
            return self.json(404, {"error": "Nothing here."})
        kind = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
        if kind.startswith("text/"):
            kind += "; charset=utf-8"
        self.reply(200, file.read_bytes(), kind, "max-age=604800" if file.suffix == ".woff2" else "no-cache")

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > 8_000_000:
            self.close_connection = True
            return self.json(413, {"error": "That's too long for me."})
        raw = self.rfile.read(size)
        # Another website can't add this header without permission, so it can't make her do things.
        if self.headers.get("X-Knitmas") != "1":
            return self.json(403, {"error": "That didn't come from my own page."})
        try:
            if self.path == "/api/listen":
                kind = self.headers.get("Content-Type", "audio/webm")
                return self.json(200, {"said": services.listen(raw, kind)})
            body = json.loads(raw or b"{}")
            if not isinstance(body, dict):
                raise ValueError
            if self.path == "/api/say":
                return self.reply(200, services.speak(str(body.get("text", "")) or "Hello."), "audio/mpeg")
            action = ACTIONS.get(self.path)
            if not action:
                return self.json(404, {"error": "Nothing here."})
            self.json(200, action(body))
        except Trouble as trouble:
            self.json(503, {"error": str(trouble)})
        except (ValueError, KeyError, TypeError):
            self.json(400, {"error": "I didn't understand that."})

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    book.FILE.parent.mkdir(parents=True, exist_ok=True)
    port = int(os.environ.get("PORT", "8080"))
    if services.TELEGRAM:
        threading.Thread(target=ThreadingHTTPServer(("0.0.0.0", port + 1), phone.Door).serve_forever, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", port), Page).serve_forever()

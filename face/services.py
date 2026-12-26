"""Calls to the outside services and to the body.

There are no keys in here. Each service is reached through a Fly.io connector,
which adds the key after the request has left this computer.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request


def connector(service, variable):
    return f"http://sprite.internal/v1/gateway/{service}/{os.environ.get(variable, '')}"


GEMINI = connector("gemini", "KNIT_GEMINI")
DEEPGRAM = connector("deepgram", "KNIT_DEEPGRAM")
PINECONE = connector("pinecone", "KNIT_PINECONE")
BOX = connector("box", "KNIT_BOX")
X_SEARCH = os.environ.get("KNIT_X") and connector("dataxapi", "KNIT_X")
TELEGRAM = os.environ.get("KNIT_TELEGRAM") and connector("custom_api", "KNIT_TELEGRAM")
BOX_FOLDER = os.environ.get("KNIT_BOX_FOLDER", "")
INDEX = os.environ.get("KNIT_INDEX", "knitmas")
CORNER = os.environ.get("KNIT_CORNER", "home")  # keeps test runs apart from real life
BODY = os.environ.get("KNIT_BODY", "http://needles--purl-body.sprite.internal")

BODY_NAME = "The computer that wears my patches"

MAIN, SPARE = "gemini-3.5-flash-lite", "gemini-3.1-flash-lite"
VOICE = "aura-2-thalia-en"


class Trouble(Exception):
    """A service said no. The message is always fit to show on the page."""
    def __init__(self, message, status=0):
        super().__init__(message)
        self.status = status


def send(url, body=None, kind="application/json", timeout=30, headers=None, name="A service"):
    if body is not None and not isinstance(body, bytes):
        body = json.dumps(body).encode()
    request = urllib.request.Request(url, body, {"Content-Type": kind, **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as reply:
            return reply.read()
    except urllib.error.HTTPError as error:
        detail = error.read(3000).decode(errors="replace")
        raise Trouble(explain(name, error.code, detail), error.code) from None
    except (OSError, ValueError) as error:
        raise Trouble(f"{name} didn't answer.") from error


def explain(name, status, detail):
    if name == BODY_NAME:
        try:
            return json.loads(detail)["error"]
        except (ValueError, KeyError, TypeError):
            pass
    if status == 429 and re.search(r"per.?day", detail, re.I):
        return "I've run out of wool for today. Patches you already have still work with their buttons."
    if status == 429:
        return "I'm knitting too fast for my free wool. Give me a minute."
    if status == 403:
        return f"{name} won't let me in. Its access setting needs checking."
    if status in (500, 502, 503, 504):
        return f"{name} is busy. Try again in a moment."
    return f"{name} refused that (error {status})."


# ---------- Gemini ----------

def think(prompt, shape=None, first=MAIN, temperature=0.2):
    """Ask the model. With a shape you get parsed JSON back, otherwise text."""
    settings = {"temperature": temperature, "maxOutputTokens": 8192}
    if shape:
        settings |= {"responseMimeType": "application/json", "responseSchema": shape}
    body = {"contents": [{"role": "user", "parts": [{"text": prompt}]}], "generationConfig": settings}
    models = [first, SPARE if first == MAIN else MAIN]
    if threading.current_thread().name == "job":
        models *= 2  # nobody is waiting on this answer, so she can afford a second go
    problem = None
    for turn, model in enumerate(models):
        if turn == 2:
            time.sleep(25)
        try:
            raw = send(f"{GEMINI}/v1beta/models/{model}:generateContent", body, timeout=20, name="My thinking")
            text = "".join(part.get("text", "") for part in json.loads(raw)["candidates"][0]["content"]["parts"])
            return json.loads(text) if shape else text
        except Trouble as trouble:
            problem = trouble
        except (ValueError, KeyError, IndexError, TypeError):
            problem = Trouble("I lost my train of thought. Say it again?")
    raise problem


# ---------- Pinecone ----------

PINE_HEADERS = {"X-Pinecone-Api-Version": "2025-10"}


def remember(pile, record_id, text, **extra):
    """File one sentence by meaning. Losing this only makes searching worse, so never fail over it."""
    record = {"_id": record_id, "text": text, **extra}
    try:
        send(f"{PINECONE}/indexes/{INDEX}/records/namespaces/{CORNER}-{pile}/upsert",
             (json.dumps(record) + "\n").encode(), "application/x-ndjson", 10, PINE_HEADERS, "Pinecone")
        return True
    except Trouble:
        return False


def similar(pile, text, count=6):
    """Ids of the closest records, best first. None means Pinecone couldn't be asked."""
    try:
        raw = send(f"{PINECONE}/indexes/{INDEX}/records/namespaces/{CORNER}-{pile}/search",
                   {"query": {"inputs": {"text": text}, "top_k": count}, "fields": ["text"]},
                   timeout=10, headers=PINE_HEADERS, name="Pinecone")
        return [hit["_id"] for hit in json.loads(raw)["result"]["hits"]]
    except (Trouble, ValueError, KeyError, TypeError):
        return None


# ---------- Box ----------

READABLE = (".txt", ".md", ".csv", ".json")
shelf = {"at": 0.0, "files": []}


def reading_pile():
    """Names of the text files in her Box folder, checked at most once a minute."""
    if not BOX_FOLDER:
        return []
    if time.time() - shelf["at"] > 60:
        try:
            raw = send(f"{BOX}/2.0/folders/{BOX_FOLDER}/items?fields=id,name,type,size&limit=100", timeout=10, name="Box")
            shelf["files"] = [{"id": item["id"], "name": item["name"]} for item in json.loads(raw)["entries"]
                              if item["type"] == "file" and item["name"].lower().endswith(READABLE)]
        except (Trouble, ValueError, KeyError):
            pass  # keep the last list we had
        shelf["at"] = time.time()
    return shelf["files"]


def read_file(file_id):
    raw = send(f"{BOX}/2.0/files/{urllib.parse.quote(file_id, safe='')}/content", timeout=20, name="Box")
    return raw[:60_000].decode(errors="replace")


# ---------- Deepgram ----------

def speak(text):
    return send(f"{DEEPGRAM}/v1/speak?model={VOICE}", {"text": text[:900]}, name="My voice")


def listen(audio, kind):
    raw = send(f"{DEEPGRAM}/v1/listen?model=nova-3&smart_format=true", audio, kind, name="My hearing")
    try:
        return json.loads(raw)["results"]["channels"][0]["alternatives"][0]["transcript"].strip()
    except (ValueError, KeyError, IndexError):
        raise Trouble("I heard something, but I couldn't make it out.") from None


# ---------- The body ----------

def body(path, given=None, timeout=60):
    try:
        return json.loads(send(BODY + path, given, timeout=timeout, name=BODY_NAME))
    except ValueError:
        raise Trouble(f"{BODY_NAME} is mumbling. Try again.") from None

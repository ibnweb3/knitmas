"""Her memory: one JSON file on the face. Pulling a thread never touches it."""
import json
import os
import threading
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HOME = ZoneInfo(os.environ.get("KNIT_ZONE", "Africa/Lagos"))
FILE = Path(os.environ.get("KNIT_HOME", "/srv/knitmas")) / "book.json"

EMPTY = {
    "patches": {},    # id -> everything about a patch, on or off the sweater: the pattern book
    "worn": [],       # ids on the sweater, oldest first. The order decides what a thread takes off
    "present": None,  # id of a night patch still in its wrapping
    "notes": {},      # id -> what that patch remembers
    "diary": [],
    "deadlines": [],
    "night": None,
    "pulls": [],
    "hackathons": {},  # Devpost number -> what she saw there
    "hunted": None,    # when she last looked
    "checked": [],     # event pages read and ideas judged
    "projects": [],    # what you are entering: notes, form answers, and what is left
    "habits": [],      # kinds of writing you ask for, and how you like them
    "phone": None,     # the one Telegram chat she answers
}
lock = threading.RLock()


def load():
    try:
        return EMPTY | json.loads(FILE.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return json.loads(json.dumps(EMPTY))


pages = load()


def write():
    """Swap the whole file in at once, so a crash can't leave half a memory."""
    draft = FILE.with_suffix(".draft")
    with open(draft, "w", encoding="utf-8") as file:
        json.dump(pages, file, ensure_ascii=False, indent=1)
        file.flush()
        os.fsync(file.fileno())
    draft.replace(FILE)


def now():
    return datetime.now(HOME)


def stamp():
    return now().isoformat(timespec="seconds")


def note_in_diary(said, how, answer, patch=None):
    with lock:
        number = pages["diary"][-1]["number"] + 1 if pages["diary"] else 1
        entry = {"number": number, "at": stamp(), "said": said, "how": how, "answer": answer, "patch": patch}
        pages["diary"] = [*pages["diary"], entry][-400:]
        write()
        return entry


def unanswered(days=7):
    """Things done lately without a patch, by her or by an agent that told her."""
    since = now() - timedelta(days=days)
    return [e for e in pages["diary"]
            if e["how"] in ("head", "agent") and not e.get("knitted") and datetime.fromisoformat(e["at"]) > since][-40:]


def coming_deadlines():
    """Everything not yet due, plus the last day in case something was just missed."""
    since = now() - timedelta(days=1)
    dated = sorted(pages["deadlines"], key=lambda d: datetime.fromisoformat(d["due"]))
    return [d for d in dated if datetime.fromisoformat(d["due"]) > since][:60]


def set_deadlines(rows):
    """Replace the list. Raises ValueError for anything that isn't a name and a real time."""
    clean = []
    for row in rows:
        due = datetime.fromisoformat(row["due"])
        if due.tzinfo is None or not str(row["name"]).strip():
            raise ValueError("Every deadline needs a name and a time with its time zone.")
        clean.append({"name": str(row["name"]).strip()[:120], "due": due.astimezone(HOME).isoformat()})
    with lock:
        pages["deadlines"] = clean
        write()
    return len(clean)


def comes_off(patch):
    """This patch and everything knitted after it, newest first."""
    worn = pages["worn"]
    return worn[worn.index(patch):][::-1] if patch in worn else []

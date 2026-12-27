"""The projects you are entering: answers for their forms, and what is still left to do.

The model drafts. Plain code counts, looks for things your notes never said, and decides what is left.
"""
import re
import secrets
from datetime import datetime, timedelta

import book
import brain
from services import Trouble

DRAFTING = [("read", "Reading the form"), ("draft", "Writing from your notes"), ("count", "Counting every letter"), ("proof", "Looking for things you never told me")]
# What a new project starts with. These are the ones that are easy to forget and cost the most.
FIRST_THINGS = ["Show it to one person who isn't you", "Make it do its real job once", "Open every link while signed out"]
LINK = re.compile(r"https?://[^\s<>\"')\]]+")
NUMBER = re.compile(r"\d+(?:[.,]\d+)*")


# ---------- Checking an answer ----------

def size(text, unit="characters"):
    if unit == "words":
        return len(text.split())
    # Forms count the way browsers do: an emoji is two, and many count a line break as two.
    return len(text.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-16-le")) // 2


def numbers(text):
    return {found.replace(",", "") for found in NUMBER.findall(text)}


def never_said(answer, told):
    """Links and numbers in the answer that are nowhere in what the person gave her."""
    links = [link.rstrip(".,;:") for link in LINK.findall(answer)]
    known = numbers(told)
    rest = LINK.sub(" ", answer)
    return list(dict.fromkeys([link for link in links if link not in told] +
                              [found for found in NUMBER.findall(rest) if found.replace(",", "") not in known]))


def checked(answer):
    """Add the count, and whether the answer can be pasted as it is."""
    long = size(answer["text"], answer["unit"])
    over = max(0, long - answer["limit"]) if answer["limit"] else 0
    return answer | {"size": long, "over": over, "ready": bool(answer["text"] or answer["yours"]) and not (over or answer["missing"] or answer["doubt"])}


# ---------- Keeping projects ----------

def find(project):
    for one in book.pages["projects"]:
        if one["id"] == project:
            return one
    raise Trouble("I don't have that project.")


def line(text, most):
    text = " ".join(str(text or "").split())
    if len(text) > most:
        raise Trouble(f"Keep it under {most} characters, please.")
    return text


def save(given):
    """Start a project, or change one. Anything left out stays as it was."""
    fresh = {}
    if "name" in given:
        fresh["name"] = line(given["name"], 80)
        if not fresh["name"]:
            raise Trouble("Give the project a name.")
    if "due" in given:
        fresh["due"] = None
        if given["due"]:
            due = datetime.fromisoformat(str(given["due"]))
            fresh["due"] = (due if due.tzinfo else due.replace(tzinfo=book.HOME)).astimezone(book.HOME).isoformat()
    if "notes" in given:
        fresh["notes"] = str(given["notes"] or "").strip()
        if len(fresh["notes"]) > 30_000:
            raise Trouble("That's too much to read at once. Keep the notes under 30,000 characters.")
    with book.lock:
        if given.get("id"):
            find(given["id"]).update(fresh)
            made = given["id"]
        else:
            if "name" not in fresh:
                raise Trouble("Give the project a name.")
            if len(book.pages["projects"]) >= 30:
                raise Trouble("That's thirty projects. Let one go first.")
            made = secrets.token_hex(4)
            book.pages["projects"].append({"id": made, "name": "", "due": None, "notes": "", "answers": [],
                                           "todo": [{"text": text, "done": False} for text in FIRST_THINGS]} | fresh)
        book.write()
    return {"project": made}


def add_fact(name, fact):
    """One true thing a coding agent finished or checked, kept as a line in the project's notes. Starts the project if it is new."""
    name, fact = line(name, 80), line(fact, 300)
    if not name or not fact:
        raise Trouble("Tell me the project and one fact.")
    with book.lock:
        one = next((one for one in book.pages["projects"] if one["name"].casefold() == name.casefold()), None) or find(save({"name": name})["project"])
        if fact.casefold() not in one["notes"].casefold():
            save({"id": one["id"], "notes": f"{one['notes']}\n- {fact}"})
    return {"project": one["id"], "facts": len(one["notes"].splitlines())}


def forget(project):
    with book.lock:
        book.pages["projects"].remove(find(project))
        book.write()
    return {"ok": True}


def tick(project, text, done):
    """Add something to do, or mark it done or not done."""
    text = line(text, 160)
    if not text:
        raise Trouble("Say what has to be done.")
    with book.lock:
        todo = find(project)["todo"]
        known = next((item for item in todo if item["text"].casefold() == text.casefold()), None)
        if known:
            known["done"] = done
        elif len(todo) >= 60:
            raise Trouble("That list is long enough. Finish something first.")
        else:
            todo.append({"text": text, "done": done})
        book.write()
    return {"ok": True}


def rewrite(project, number, text, fine=False):
    """The person's own words. She checks the length and doubts nothing else. Empty is fine only if they say so."""
    text = str(text or "").strip()
    if len(text) > 20_000:
        raise Trouble("That's far too long for a form.")
    with book.lock:
        answers = find(project)["answers"]
        if not isinstance(number, int) or not 0 <= number < len(answers):
            raise Trouble("I don't have that question.")
        answers[number].update(text=text, yours=bool(text) or fine, doubt=[], missing=[] if text or fine else ["your answer"])
        book.write()
        return {"answer": checked(answers[number])}


# ---------- What is left ----------

def left(project):
    items = [item["text"] for item in project["todo"] if not item["done"]]
    waiting = [answer for answer in map(checked, project["answers"]) if not answer["ready"]]
    if waiting:
        items.insert(0, f"Finish {len(waiting)} of {len(project['answers'])} form answers")
    elif not project["answers"]:
        items.insert(0, "Paste the form's questions, so the answers are ready early")
    return items


def view():
    """Every project as the page shows it, the one due soonest first."""
    shown = []
    for one in book.pages["projects"]:
        near = [other["name"] for other in book.pages["projects"] if other is not one and same_week(one, other)]
        shown.append(one | {"answers": [checked(answer) for answer in one["answers"]], "left": left(one), "clash": near})
    return sorted(shown, key=lambda one: one["due"] or "9999")


def open_now():
    return [one for one in view() if not one["due"] or datetime.fromisoformat(one["due"]) > book.now()]


def same_week(one, other):
    if not one["due"] or not other["due"]:
        return False
    first, second = datetime.fromisoformat(one["due"]), datetime.fromisoformat(other["due"])
    return abs(first - second) <= timedelta(days=7) and min(first, second) > book.now()


def in_words(one, most=5):
    """One project's list, for reading or for a phone."""
    due = f", due {datetime.fromisoformat(one['due']):%a %d %b at %H:%M}" if one["due"] else ""
    if not one["left"]:
        return f"{one['name']}{due}: nothing left. Send it in."
    more = f"\n• and {len(one['left']) - most} more" if len(one["left"]) > most else ""
    return f"{one['name']}{due}:" + "".join(f"\n• {item}" for item in one["left"][:most]) + more


def what_is_left():
    shown = open_now()
    if not shown:
        return "You haven't given me a project yet. Add one under My projects."
    say = "\n\n".join(map(in_words, shown[:5]))
    crowded = next((one for one in shown if one["clash"]), None)
    if crowded:
        say += f"\n\n{crowded['name']} and {crowded['clash'][0]} are due within a week of each other. Which one will you drop?"
    return say


# ---------- Drafting ----------

def draft_job(project, form):
    one, form = find(project), str(form or "").strip()
    if len(form) < 10:
        raise Trouble("Paste the form's questions first.")
    if len(form) > 20_000:
        raise Trouble("That's more than a form. Paste only the questions.")
    if len(one["notes"]) < 80:
        raise Trouble("Your notes are too thin. Tell me what you built, who it's for and what works, or I'd be making it up.")
    name, notes = one["name"], one["notes"]
    told = f"{name}\n{notes}"  # never the form: words in it are not facts about the project

    def work(this):
        this.reach("read")
        asked = brain.form_questions(form)[:40]
        if not asked:
            raise Trouble("I couldn't find any questions in that. Paste the form's own words.")
        rows = []
        for row in asked:
            limit = row["limit"] if row["limit"] and str(row["limit"]) in numbers(form) else None  # a limit the form never gave is no limit
            rows.append({"question": " ".join(row["question"].split())[:400], "limit": limit, "unit": row["unit"], "text": "", "missing": [], "doubt": [], "yours": False})

        this.reach("draft")
        for given in brain.answer_form(name, notes, rows):
            if 0 <= given["number"] < len(rows):
                rows[given["number"]] |= {"text": given["answer"].strip(), "missing": [ask.strip() for ask in given["missing"] if ask.strip()][:4]}

        this.reach("count")
        for _ in range(2):
            long = [(number, row) for number, row in enumerate(map(checked, rows)) if row["over"]]
            if not long:
                break
            for given in brain.shorten(long):
                number, text = given["number"], given["answer"].strip()
                if text and number in dict(long) and size(text, rows[number]["unit"]) < size(rows[number]["text"], rows[number]["unit"]):
                    rows[number]["text"] = text

        this.reach("proof")
        for row in rows:
            row["doubt"] = never_said(row["text"], told)
            if not row["text"] and not row["missing"]:
                row["missing"] = ["your answer: your notes don't say"]
        with book.lock:
            mine = find(project)
            own = {answer["question"].casefold(): answer for answer in mine["answers"] if answer["yours"]}
            mine["answers"] = [row | {key: own[row["question"].casefold()][key] for key in ("text", "missing", "doubt", "yours")}
                               if row["question"].casefold() in own else row for row in rows]
            book.write()
            ready = sum(checked(answer)["ready"] for answer in mine["answers"])
        rest = len(rows) - ready
        say = f"{ready} of {len(rows)} answers look ready. Read them before you paste them." if not rest else \
              f"{ready} of {len(rows)} answers look ready. The other {rest} need{'s' if rest == 1 else ''} you."
        return {"project": project, "say": say}
    return DRAFTING, work

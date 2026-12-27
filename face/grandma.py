"""What she does all day: answer, knit, unravel, and look back over the diary at night."""
import os
import re
import secrets
import threading
import time

import book
import brain
import hunt
import projects
import recipes
import research
import services
from marking import mark, next_day, next_day_faults, shape_problem
from services import Trouble

ASKS_FOR_KNITTING = re.compile(
    r"^\W*(?:please\s+|(?:can|could|will|would)\s+you\s+(?:please\s+)?)?"
    r"(?:knit\b|(?:make|build)\s+(?:me\s+)?(?:a|an|another)\s+(?:\w+\s+){0,3}(?:tool|patch)\b)", re.I)

TIDY_SAVES = os.environ.get("KNIT_TIDY_SAVES") == "1"
busy = threading.Lock()   # held while the sweater is being changed
job = None                # the current or latest piece of long work


class Cancelled(Exception):
    pass


class Job:
    """Long work the page can watch. A stage is ticked only when its real work is over."""

    def __init__(self, kind, stages):
        self.id, self.kind = secrets.token_hex(4), kind
        self.stages = [{"key": key, "label": label, "seconds": None} for key, label in stages]
        self.at, self.began, self.stage_began = None, time.monotonic(), time.monotonic()
        self.result, self.error, self.cancel, self.tries = None, None, False, 1
        self.took = None

    def reach(self, key):
        """Finish the current stage and begin another. Going back clears the ones after it."""
        if self.cancel and key != "sew":
            raise Cancelled
        self.close_stage()
        keys = [stage["key"] for stage in self.stages]
        for stage in self.stages[keys.index(key):]:
            stage["seconds"] = None
        self.at, self.stage_began = key, time.monotonic()

    def close_stage(self):
        for stage in self.stages:
            if stage["key"] == self.at:
                stage["seconds"] = round(time.monotonic() - self.stage_began, 1)

    def view(self):
        return {"id": self.id, "kind": self.kind, "stages": self.stages, "at": self.at, "tries": self.tries,
                "seconds": self.took if self.took is not None else round(time.monotonic() - self.began, 1),
                "done": self.took is not None, "result": self.result, "error": self.error}


def begin(kind, stages, work):
    """Start long work on its own thread, one piece at a time."""
    global job
    if not busy.acquire(blocking=False):
        raise Trouble("My hands are full. Let me finish this first.")
    job = this = Job(kind, stages)

    def go():
        try:
            this.result = work(this)
            this.close_stage()
        except Cancelled:
            this.error = "Stopped. Nothing was added."
        except Trouble as trouble:
            this.error = str(trouble)
        except Exception as error:  # the page must never be left watching a dead job
            print(f"{kind} failed: {error!r}", flush=True)
            this.error = "Something snagged, and it was my fault. Nothing was added."
        finally:
            this.at = None
            this.took = round(time.monotonic() - this.began, 1)
            busy.release()
    thread = threading.Thread(target=go, name="job", daemon=True)
    thread.start()
    return this, thread


# ---------- Looking at the sweater ----------

def inspect():
    """Compare what the body really wears with what the book says it should."""
    seen = services.body("/wearing")
    with book.lock:
        changed = False
        for patch in book.pages["worn"]:
            entry = book.pages["patches"][patch]
            damaged = seen["wearing"].get(patch) != entry["print"]
            changed |= damaged != entry.get("damaged", False)
            entry["damaged"] = damaged
        if changed:
            book.write()
    return seen


def usable():
    return recipes.newest([book.pages["patches"][patch] for patch in book.pages["worn"]
                           if patch != book.pages["present"] and not book.pages["patches"][patch].get("damaged")])


def shortlist(pile, text, patches, most=6):
    """With many patches, let Pinecone pick the closest few before the model chooses."""
    if len(patches) <= most:
        return patches
    order = services.similar(pile, text, most + 4)
    if order is None:
        return patches
    known = {patch["id"]: patch for patch in patches}
    close = [found for found in order if found in known][:most]
    newest = [patch["id"] for patch in patches[-2:]]  # Pinecone needs a moment before it can find these
    return [known[found] for found in dict.fromkeys(close + newest)]


# ---------- Daytime ----------

def ask(said, fresh=False):
    """Answer one request. Returns either an answer or a job to watch."""
    said = " ".join(said.split())
    if not said:
        raise Trouble("Say something first.")
    if len(said) > 600:
        raise Trouble("That's a scarf, not a sentence. Shorter, please.")
    if ASKS_FOR_KNITTING.match(said):
        return knit_or_offer(said, fresh)
    if job and not job.took and job.kind == "unravel":
        raise Trouble("Wait till I'm back in one piece.")

    now = book.stamp()
    patches, files = shortlist("patterns", said, usable()), services.reading_pile()
    picked = brain.choose(said, patches, files, now)
    patch = next((p for p in patches if p["id"] == picked["patch"]), None)
    if patch and picked["patch_really_does_this"]:
        return use(patch, said, now)
    file = next((f for f in files if f["name"] == picked["file"]), None)
    if file:
        reply = brain.read_aloud(said, file["name"], services.read_file(file["id"]))
        book.note_in_diary(said, "pile", reply)
        return {"how": "pile", "say": reply, "file": file["name"]}
    link = research.LINK.search(said)
    if picked["wants"] == "judge an idea" or link and picked["wants"] == "read an event page":
        idea = said.replace(link[0], " ").strip() if link else said
        return {"job": check(idea if picked["wants"] == "judge an idea" else "", link and link[0]).view()}
    if picked["wants"] == "find hackathons":
        return look_for_hackathons(said, now)

    if picked["wants"] == "what is left on my projects" and book.pages["projects"]:
        reply = projects.what_is_left()
        book.note_in_diary(said, "left", reply)
        return {"how": "left", "say": reply}

    reply = picked["reply"].strip() or "I don't know that one."
    entry = book.note_in_diary(said, "head", reply)
    services.remember("diary", f"d{entry['number']}", said)
    return {"how": "head", "say": reply, "said": said}


def notice(said, by):
    """A job a coding agent did for you. It counts as asked, so the night can turn it into a patch."""
    said, by = " ".join(str(said or "").split()), " ".join(str(by or "").split())[:40] or "an agent"
    if not said:
        raise Trouble("Say something first.")
    if len(said) > 200:
        raise Trouble("That's a scarf, not a sentence. Shorter, please.")
    entry = book.note_in_diary(said, "agent", f"Done by {by}.")
    services.remember("diary", f"d{entry['number']}", said)
    return {"number": entry["number"]}


def look_for_hackathons(said, now):
    """Answered in her head for now. Ask twice and the night turns it into a patch."""
    if hunt.is_stale():
        hunt.hunt()
    rows = hunt.open_now()
    picked = brain.pick_hackathons(said, rows, now)
    found = research.picked(picked["numbers"], rows)[:8]
    entry = book.note_in_diary(said, "head", picked["say"] + "".join(f"\n{row['name']}" for row in found))
    services.remember("diary", f"d{entry['number']}", said)
    return {"how": "hunt", "say": picked["say"], "hackathons": found, "said": said}


def check(idea, link=None, rules=None):
    """Read an event, or judge an idea, with or without one. Pasted rules are used in place of the page."""
    idea, link, rules = " ".join(str(idea or "").split()), str(link or "").strip(), str(rules or "").strip()
    if len(idea) > 2000:
        raise Trouble("Tell me the idea in fewer words. A judge won't read that much either.")
    if link and not research.LINK.fullmatch(link):
        raise Trouble("That doesn't look like a link.")
    if len(idea.split()) >= 5:
        stages, work = research.check_job(idea, link or None, rules)
        return begin("vet", stages, work)[0]
    if not link and not rules:
        raise Trouble("Tell me the idea in a sentence, or give me a link to the event.")
    stages, work = research.read_job(link, rules)
    return begin("read", stages, work)[0]


def draft(project, form):
    stages, work = projects.draft_job(project, form)
    return begin("answers", stages, work)[0]


def recipe(patch):
    """Hand a coding agent the rules, read from the body, so a pulled recipe is really gone."""
    worn = next((one for one in usable() if one["id"] == patch and one.get("kind") == "recipe"), None)
    if not worn:
        raise Trouble("I'm not wearing that recipe.")
    reply = run(worn, f"The recipe for: {worn['asked']}", {}, book.stamp())
    if reply["how"] == "broken":
        raise Trouble(reply["say"])
    return {"name": worn["name"], "rules": reply["answer"]["rules"]}


def sample(patch):
    """What a recipe changes, shown on a made-up example. Written once, then kept with the patch."""
    entry = book.pages["patches"].get(patch)
    if not entry or entry.get("kind") != "recipe":
        raise Trouble("I have no example for that one.")
    if not entry.get("sample"):
        made = brain.before_and_after(entry["asked"], [row["rule"] for row in entry["because"]])
        with book.lock:
            entry["sample"] = {name: made[name].strip()[:600] for name in ("about", "before", "after")}
            book.write()
    return entry["sample"]


def use(patch, said, now):
    if patch.get("kind") == "recipe":
        reply = run(patch, said, {}, now)
        return reply if reply["how"] == "broken" else reply | {"say": brain.write_like(said, patch["name"], reply["answer"]["rules"])}
    return run(patch, said, brain.fill(said, patch, now), now)


def run(patch, said, request, now):
    given = {"request": request, "now": now,
             "notes": book.pages["notes"].get(patch["id"], {}),
             "deadlines": book.coming_deadlines() if patch["plan"]["uses_deadlines"] else [],
             "hackathons": hunt.open_now() if patch["plan"].get("uses_hackathons") else []}
    ran = services.body("/use", {"id": patch["id"], "print": patch["print"], "given": given})
    keys = [key["name"] for key in patch["plan"]["answer_keys"]]
    fault = ran["why"] if not ran["ok"] else shape_problem(ran["out"], keys)
    inspect()  # a patch can damage its neighbours, so look straight away
    if fault:
        say = f"My {patch['name'].lower()} patch came apart on that one. Pull its thread if you like."
        book.note_in_diary(said, "broken", fault, patch["id"])
        return {"how": "broken", "say": say, "patch": patch["id"], "fault": fault}
    out = ran["out"]
    with book.lock:
        if len(brain.show(out["notes"])) < 40_000:
            book.pages["notes"][patch["id"]] = out["notes"]
        book.note_in_diary(said, "patch", out["say"], patch["id"])
    return {"how": "patch", "say": out["say"], "answer": out["answer"], "patch": patch["id"], "seconds": ran["took"]}


# ---------- Knitting ----------

KNITTING = [("plan", "Drawing the pattern"), ("examples", "Deciding how to test it"), ("write", "Knitting"),
            ("try", "Trying it on"), ("save", "Saving the whole computer"), ("sew", "Sewing it on")]
SEWING = KNITTING[-2:]


def in_the_book(asked):
    """A pattern she already has for this exact job, on or off the sweater."""
    known = [p for p in book.pages["patches"].values() if p["id"] != book.pages["present"] and p.get("kind") != "recipe"]
    if not known:
        return None
    near = shortlist("patterns", asked, known)
    near.sort(key=lambda patch: patch["id"] not in book.pages["worn"])  # one she's wearing comes first
    found = brain.same_job(asked, near)
    return next((p for p in near if p["id"] == found), None)


def knit_or_offer(asked, fresh=False):
    old = None if fresh else in_the_book(asked)
    if old:
        on = old["id"] in book.pages["worn"]
        say = (f"I'm already wearing one for that: {old['name']}." if on
               else f"I still have the pattern for that: {old['name']}. Shall I knit it again?")
        return {"how": "book", "say": say, "patch": old["id"], "worn": on, "said": asked}
    return {"job": begin("knit", KNITTING, lambda this: knit(this, asked, "you"))[0].view()}


def knit(this, asked, who):
    """Make a patch, and only then sew it on."""
    entry = make(this, asked, who)
    sew(this, entry)
    services.remember("patterns", entry["id"], f"{entry['name']}. {entry['does']}")
    return {"patch": entry["id"], "say": "There. Try it on."}


def make(this, asked, who):
    """Plan, write and test. Nothing touches the sweater here."""
    this.reach("plan")
    made = brain.plan(asked)
    if not made["possible"]:
        raise Trouble(made["why_not"] or "I can't make that one. I have no internet when I run my patches.")
    this.reach("examples")
    tests = brain.examples(made, book.stamp())
    keys = [key["name"] for key in made["answer_keys"]]
    faults = None
    for attempt in (1, 2, 3):
        this.tries = attempt
        if attempt == 3:  # two failures often mean the examples were wrong, not the program
            this.reach("examples")
            tests, faults = brain.examples(made, book.stamp(), 0.6), None
        this.reach("write")
        code, mistake = brain.write(made, faults, spare=attempt == 2)
        this.reach("try")
        if mistake:
            faults = mistake
            continue
        runs = services.body("/try", {"code": code, "examples": [test["given"] for test in tests]})["runs"]
        passed, rows, faults = mark(tests, runs, keys)
        if passed:
            again = next_day(tests, runs)
            faults = again and next_day_faults(again, services.body("/try", {"code": code, "examples": again})["runs"], keys)
        if passed and not faults:
            break
        print(f"try {attempt} failed for {made['name']!r}:\n{faults}", flush=True)
    else:
        raise Trouble("I dropped a stitch. I tried three times and it never passed my own tests, so I added nothing.")

    return {"id": secrets.token_hex(5), "name": made["name"], "does": made["does"], "picture": made["picture"],
            "asked": asked, "by": who, "knitted": book.stamp(), "tries": attempt,
            "plan": made, "code": code, "tests": rows}


def sew(this, entry):
    this.reach("save")
    order = {"id": entry["id"], "code": entry["code"]}
    if TIDY_SAVES:
        order["keep"] = [book.pages["patches"][patch]["save"] for patch in book.pages["worn"]]
    done = services.body("/stitch", order, timeout=120)
    this.reach("sew")
    entry |= {"save": done["save"], "print": done["print"], "damaged": False, "sewn": book.stamp()}
    with book.lock:
        book.pages["patches"][entry["id"]] = entry
        book.pages["worn"].append(entry["id"])
        if entry["by"] == "night" and "unwrapped" not in entry:
            book.pages["present"] = entry["id"]
        book.write()


def knit_again(patch):
    """Sew a pattern from the book. It already passed, so no AI is needed."""
    entry = book.pages["patches"].get(patch)
    if not entry or patch in book.pages["worn"]:
        raise Trouble("There's nothing to knit again there.")

    def work(this):
        sew(this, dict(entry))
        return {"patch": patch, "say": "Back on. I knew you'd miss it."}
    return begin("again", SEWING, work)[0]


# ---------- Pulling the thread ----------

PULLING = [("pull", "Pulling"), ("back", "Going back to the save"), ("check", "Checking what's really there")]


def unravel(patch):
    """Put the body's whole computer back to the save made before this patch."""
    if patch not in book.pages["worn"]:
        raise Trouble("That one isn't on the sweater.")

    def work(this):
        off = book.comes_off(patch)
        this.reach("pull")
        boot = services.body("/unravel", {"save": book.pages["patches"][patch]["save"]})["boot"]
        this.reach("back")
        seen = wait_for_body(boot)
        this.reach("check")
        left = [p for p in book.pages["worn"] if p not in off]
        prints = {p: book.pages["patches"][p]["print"] for p in left}
        if {p: seen["wearing"].get(p) for p in left} != prints or any(p in seen["wearing"] for p in off):
            raise Trouble("I went back, but what I'm wearing doesn't match my book. Look before you trust me.")
        with book.lock:
            for gone in off:
                book.pages["patches"][gone]["damaged"] = False
            for kept in left:
                book.pages["patches"][kept]["damaged"] = False
            if book.pages["present"] in off:
                book.pages["patches"][book.pages["present"]]["unwrapped"] = book.stamp()
                book.pages["present"] = None
            book.pages["worn"] = left
            seconds = round(time.monotonic() - this.began, 1)
            book.pages["pulls"].append({"at": book.stamp(), "patches": off, "seconds": seconds})
            book.write()
        return {"off": off, "seconds": seconds, "say": "Fine. I never liked that one either."}
    return begin("unravel", PULLING, work)[0]


def wait_for_body(old_boot, patience=120):
    """The connection drops while the computer goes back. A new boot name means it really did."""
    until = time.monotonic() + patience
    while time.monotonic() < until:
        time.sleep(0.4)
        try:
            seen = services.body("/wearing", timeout=5)
        except Trouble:
            continue
        if seen["boot"] != old_boot:
            return seen
        if seen["undo_problem"]:
            raise Trouble("The thread is stuck: the computer refused to go back. Nothing changed.")
    raise Trouble("The computer hasn't come back yet. Give it a minute, then look again.")


# ---------- Night and morning ----------

def unwrap(patch):
    with book.lock:
        if not patch or patch != book.pages["present"]:
            raise Trouble("There's no present to open.")
        book.pages["patches"][patch]["unwrapped"] = book.stamp()
        book.pages["present"] = None
        book.write()


def rest(why):
    with book.lock:
        book.pages["night"] = {"at": book.stamp(), "patch": None, "say": why}
        book.write()
    return {"patch": None, "say": why}


def night():
    """Knit one present for something that was asked for more than once."""
    def work(this):
        if book.pages["present"]:
            return rest("My last present is still wrapped, so I didn't start another.")
        entries = near_each_other(book.unanswered())
        if len(entries) < 2:
            return write_recipe(this)
        this.reach("plan")
        found = brain.spot_repeat(entries)
        numbers = sorted({n for n in found["numbers"] if 0 <= n < len(entries)})
        if len(numbers) < 2 or not found["job"].strip():
            return write_recipe(this)
        asked = [entries[n] for n in numbers]
        old = in_the_book(found["job"])
        if old:
            return rest(f"You wanted {old['name'].lower()} again, and I have that pattern already. It's in my book.")
        try:
            made = knit(this, found["job"], "night")
        except Trouble as trouble:
            rest(f"I tried to make you something, but it didn't work. {trouble}")
            raise
        with book.lock:
            for entry in asked:
                entry["knitted"] = made["patch"]
            book.pages["patches"][made["patch"]]["because"] = [{"said": e["said"], "at": e["at"]} for e in asked]
            book.pages["night"] = {"at": book.stamp(), "patch": made["patch"], "say": "I made you something last night."}
            book.write()
        return {"patch": made["patch"], "say": "I made you something last night."}
    return begin("night", KNITTING, work)


def write_recipe(this):
    """With no small tool to make, knit how you like something written. Only the example needs AI."""
    one = recipes.ready()
    if not one:
        return rest("You didn't repeat yourself, so I rested my hands.")
    this.reach("write")
    entry = recipes.pattern(one)
    this.reach("try")
    given = {"request": {}, "now": book.stamp(), "notes": {"kept": 1}, "deadlines": [], "hackathons": []}
    entry["tests"] = recipes.mark(entry, services.body("/try", {"code": entry["code"], "examples": [given]})["runs"][0])
    if not entry["tests"][0]["right"]:
        rest("I tried to write down how you like things, but it came out wrong, so I added nothing.")
        raise Trouble("The recipe didn't pass its test.")
    sew(this, entry)
    recipes.was_knitted(one, entry)
    services.remember("patterns", entry["id"], f"{entry['name']}. {entry['does']}")
    say = "I wrote down how you like something written."
    with book.lock:
        book.pages["night"] = {"at": book.stamp(), "patch": entry["id"], "say": say}
        book.write()
    try:
        sample(entry["id"])
    except Trouble:
        pass  # the present asks again when it is opened
    return {"patch": entry["id"], "say": say}


def near_each_other(entries):
    """In a long diary, keep only the requests Pinecone finds beside another one."""
    if len(entries) <= 12:
        return entries
    by_id = {f"d{entry['number']}": entry for entry in entries}
    keep = set()
    for entry in entries[-10:]:
        found = services.similar("diary", entry["said"], 4)
        if found is None:
            return entries
        keep |= {f"d{entry['number']}", *found} & by_id.keys()
    return [entry for name, entry in by_id.items() if name in keep]

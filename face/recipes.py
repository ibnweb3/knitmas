"""Writing recipes: how you like something written, learned from what you said when you corrected it.

A recipe is a patch like any other. It is a small real program that lives on the body, gets
tested, and comes off with its thread. No AI writes it: the rules come from watch.py, each one
with your own words beside it, and this only stitches them together.
"""
import json
import secrets

import book
from services import Trouble

MOST_JOBS, MOST_RULES = 20, 10

PROGRAM = '''"""{title}. A writing recipe, knitted from your own corrections."""
import json
import sys

RULES = {rules}

given = json.load(sys.stdin)
print(json.dumps({{
    "answer": {{"rules": RULES}},
    "say": "Here is how you like it: " + " ".join(f"{{n}}. {{rule}}." for n, rule in enumerate(RULES, 1)),
    "notes": given["notes"],
}}))
'''


def short(value, most):
    text = " ".join(str(value or "").split())
    if not text or len(text) > most:
        raise Trouble("I need that shorter, and not empty.")
    return text


def learn(body):
    """Remember that you asked for a kind of writing, and anything you said about how you like it."""
    job, name = short(body.get("job"), 120), short(body.get("name"), 30)
    asked = [book.datetime.fromisoformat(at).astimezone(book.HOME).isoformat(timespec="seconds") for at in body.get("asked", [])[:60]]
    rules = [{"rule": short(row["rule"], 140).rstrip("."), "words": short(row["words"], 90), "instead_of": str(row.get("instead_of") or ""),
              "at": book.datetime.fromisoformat(row["at"]).astimezone(book.HOME).isoformat(timespec="seconds")} for row in body.get("rules", [])[:MOST_RULES]]
    with book.lock:
        habits = book.pages["habits"]
        one = next((one for one in habits if one["job"].casefold() == job.casefold()), None)
        if not one:
            if len(habits) >= MOST_JOBS:
                raise Trouble("I know enough kinds of writing for now.")
            habits.append(one := {"id": secrets.token_hex(4), "job": job, "name": name, "asked": [], "rules": [], "knitted": [], "editions": 0})
        one["asked"] = sorted({*one["asked"], *asked})[-60:]
        for row in rules:
            old = row.pop("instead_of").casefold()
            one["rules"] = [kept for kept in one["rules"] if kept["rule"].casefold() not in (old, row["rule"].casefold())]
            one["rules"] = [*one["rules"], row][-MOST_RULES:]
        book.write()
    return {"id": one["id"], "asked": len(one["asked"]), "rules": len(one["rules"])}


def ready():
    """A kind of writing asked for at least twice, with something in it I haven't knitted yet."""
    for one in book.pages["habits"]:
        if len(one["asked"]) >= 2 and any(row["rule"] not in one["knitted"] for row in one["rules"]):
            return one
    return None


def pattern(one):
    """The patch for one kind of writing, before it is tried on."""
    edition = one["editions"] + 1
    name = f"{one['name']}, your way" + (f" {edition}" if edition > 1 else "")
    rules = [row["rule"] for row in one["rules"]]
    return {"id": secrets.token_hex(5), "kind": "recipe", "habit": one["id"], "name": name, "does": f"{one['job'].rstrip('.')}, the way you like it.",
            "picture": "book", "asked": one["job"], "by": "night", "knitted": book.stamp(), "tries": 1,
            "plan": {"uses_deadlines": False, "uses_hackathons": False, "fields": [], "answer_keys": [{"name": "rules", "kind": "list"}]},
            "because": [{"rule": row["rule"], "said": row["words"], "at": row["at"]} for row in one["rules"]],
            "code": PROGRAM.format(title=json.dumps(name)[1:-1].replace('\\"', "'"), rules=json.dumps(rules, indent=4))}


def mark(entry, ran):
    """It passes only if the program really hands back every rule and leaves her notes alone."""
    rules = [row["rule"] for row in entry["because"]]
    out = ran["out"] if ran["ok"] else {}
    right = isinstance(out, dict) and out.get("answer") == {"rules": rules} and out.get("notes") == {"kept": 1} and all(rule in out.get("say", "") for rule in rules)
    return [{"right": right, "about": "it hands back every rule, word for word", "said": out.get("say", "") if right else ran.get("why", ""),
             "expected": {"rules": rules}, "got": out.get("answer") if isinstance(out, dict) else None}]


def was_knitted(one, entry):
    with book.lock:
        one["knitted"] = [row["rule"] for row in entry["because"]]
        one["editions"] += 1
        book.write()


def newest(patches):
    """A newer recipe for the same job stands in for the older one. Pull it and the older one is back."""
    last = {patch["habit"]: patch["id"] for patch in patches if patch.get("kind") == "recipe"}
    return [patch for patch in patches if patch.get("kind") != "recipe" or last[patch["habit"]] == patch["id"]]

"""Marks a patch's test runs. Plain rules, no AI, so she can't talk herself into a pass."""
import json
import re
from datetime import datetime, timedelta


def as_time(value):
    """A full date and time, or None. "2026-12-28 09:00" and "2026-12-28T09:00:12+01:00" both count.
    A bare day counts as its midnight."""
    if not isinstance(value, str) or len(value.strip()) != 10 and len(value) < 16:
        return None
    try:
        return datetime.fromisoformat(value.strip())
    except ValueError:
        return None


def same_time(one, other):
    if one.tzinfo is None or other.tzinfo is None:
        one, other = one.replace(tzinfo=None), other.replace(tzinfo=None)
    return abs((one - other).total_seconds()) < 60


def plain(value):
    if isinstance(value, str):
        return " ".join(value.split()).strip(" .!?,;:").casefold()
    return value


def number_in(value):
    """3 for "3", because a number written as text is still the right answer."""
    if isinstance(value, str):
        try:
            return float(value)
        except ValueError:
            return value
    return value


def same(expected, got):
    times = as_time(expected), as_time(got)
    if all(times):
        return same_time(*times)
    expected, got = number_in(plain(expected)), number_in(plain(got))
    if isinstance(expected, bool) or isinstance(got, bool):
        return expected is got
    if isinstance(expected, (int, float)) and isinstance(got, (int, float)):
        return abs(expected - got) <= max(0.011, abs(expected) * 1e-4)
    if isinstance(expected, dict) and isinstance(got, dict):
        return expected.keys() == got.keys() and all(same(expected[key], got[key]) for key in expected)
    if isinstance(expected, list) and isinstance(got, list):
        return len(expected) == len(got) and all(map(same, expected, got))
    return expected == got


def shape_problem(out, keys):
    """What is wrong with the form of one output, or None."""
    if not isinstance(out, dict):
        return "the output is not a JSON object"
    if not isinstance(out.get("answer"), dict) or set(out["answer"]) != set(keys):
        return f'"answer" must have exactly these keys: {", ".join(keys)}'
    if not isinstance(out.get("say"), str) or not out["say"].strip():
        return '"say" must be a sentence'
    if not isinstance(out.get("notes"), dict):
        return '"notes" must be an object'
    return None


def speech_problem(say):
    """Catches computer talk while a patch is still being tested."""
    if re.search(r"(?<=[a-z:] )None\b(?! of)|\bnull\b|\bnan\b|\bnever (minutes|hours|days)|\d{4}-\d\d-\d\dT", say):
        return f'"say" reads like a computer wrote it: {say!r}. Say plainly what is unknown, and say times in words'
    return None


def memory_problem(given, out):
    """Asking must never change what is remembered."""
    if given["request"].get("doing") == "ask" and given["notes"] and out["notes"] != given["notes"]:
        return f'"doing" was "ask", yet it changed the notes to {json.dumps(out["notes"], ensure_ascii=False)}'
    return None


def problem(given, run, keys):
    if not run["ok"]:
        return f'it crashed: {run["why"]}'
    out = run["out"]
    return shape_problem(out, keys) or speech_problem(out["say"]) or memory_problem(given, out)


def next_day(examples, runs):
    """Runs that hand a patch the notes it wrote itself, an hour later. Empty if it keeps no notes."""
    again = []
    for example, run in zip(examples, runs):
        wrote, had = run["out"]["notes"], example["given"]["notes"]
        now = as_time(example["given"]["now"])
        if wrote and wrote != had and now:
            later = (now + timedelta(hours=1)).isoformat(timespec="seconds")
            again += [{**other["given"], "now": later, "notes": wrote} for other in examples]
    return again[:5]


def next_day_faults(again, runs, keys):
    """We can't know the right answers here, only that it must still run and make sense."""
    faults = []
    for given, run in zip(again, runs):
        wrong = problem(given, run, keys)
        if wrong:
            faults.append(f"Given {json.dumps(given, ensure_ascii=False)}, where the notes are ones this program wrote itself, {wrong}")
    return "\n".join(faults[:2])


def mark(examples, runs, keys):
    """Return (passed, rows for the patch card, faults to show the model)."""
    rows, faults = [], []
    for example, run in zip(examples, runs):
        out = run.get("out")
        broken = problem(example["given"], run, keys)
        right = broken is None and same(example["answer"], out["answer"])
        rows.append({"about": example["about"], "given": example["given"], "expected": example["answer"],
                     "got": out["answer"] if broken is None else None, "said": out["say"] if broken is None else "",
                     "right": right, "broken": broken})
        if broken or not right:
            what = broken or f'it answered {json.dumps(out["answer"], ensure_ascii=False)}'
            faults.append(f'Given {json.dumps(example["given"], ensure_ascii=False)}\n'
                          f'  expected {json.dumps(example["answer"], ensure_ascii=False)}, but {what}')

    solid = len(rows) == len(examples) and not any(row["broken"] for row in rows)
    parrot = False
    if solid:
        for one in rows:
            for other in rows:
                if plain(one["said"]) == plain(other["said"]) and not same(one["got"], other["got"]):
                    parrot = True
    if parrot:
        faults.append('"say" was the same sentence for different answers. It must state the actual result.')
    return solid and all(row["right"] for row in rows) and not parrot, rows, "\n".join(faults)

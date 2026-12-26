"""Marks a patch's test runs. Plain rules, no AI, so she can't talk herself into a pass."""
import json


def plain(value):
    if isinstance(value, str):
        return " ".join(value.split()).strip(" .!?,;:").casefold()
    return value


def same(expected, got):
    expected, got = plain(expected), plain(got)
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


def mark(examples, runs, keys):
    """Return (passed, rows for the patch card, faults to show the model)."""
    rows, faults = [], []
    for example, run in zip(examples, runs):
        out = run.get("out")
        broken = f'it crashed: {run["why"]}' if not run["ok"] else shape_problem(out, keys)
        right = broken is None and same(example["answer"], out["answer"])
        rows.append({"about": example["about"], "given": example["given"], "expected": example["answer"],
                     "got": out["answer"] if broken is None else None, "said": out["say"] if broken is None else "",
                     "right": right, "broken": broken})
        if broken or not right:
            what = broken or f'it answered {json.dumps(out["answer"], ensure_ascii=False)}'
            faults.append(f'Given {json.dumps(example["given"], ensure_ascii=False)}\n'
                          f'  expected {json.dumps(example["answer"], ensure_ascii=False)}, but {what}')

    solid = len(rows) == len(examples) and not any(row["broken"] for row in rows)
    enough = sum(row["right"] for row in rows) >= 2
    parrot = False
    if solid:
        for one in rows:
            for other in rows:
                if plain(one["said"]) == plain(other["said"]) and not same(one["got"], other["got"]):
                    parrot = True
    if parrot:
        faults.append('"say" was the same sentence for different answers. It must state the actual result.')
    return solid and enough and not parrot, rows, "\n".join(faults)

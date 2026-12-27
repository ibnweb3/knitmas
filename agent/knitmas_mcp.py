"""Lets a coding agent on this computer (Claude Code, Antigravity) talk to Knitmas.

The agent starts this file and speaks MCP over standard input and output. Every call goes
through the Fly login already on this computer, so her private page stays private and no key
is stored here. Standard library only.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

FACE = os.environ.get("FACE", "purl-face")
PORT = os.environ.get("KNIT_PORT", "8080")
KEEP = Path(os.environ.get("KNIT_KEEP", Path.home() / ".knitmas"))  # what watch.py keeps on this computer
PATIENCE = 100  # seconds to wait for knitting before handing back
VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")

ABOUT = """Knitmas is the user's own helper. She keeps a diary of small jobs, and at night she makes a tool for one that was asked for at least twice.
When the user asks what is left to do on a project, knitmas_look shows the list. When you finish something on it, or find something new, keep it true with knitmas_todo.
While you build a project the user is entering in a hackathon, call knitmas_fact each time something is finished and checked: what now works, a number you measured, a link that opens. Then nobody has to write notes for the form later. When the user needs the form filled, call knitmas_form with its questions.
When the user asks you for a small job that a short offline program could do every time (fitting text to a length, converting times, sums, reformatting, working out what is due), do the job yourself as usual, then call knitmas_note once so she can learn it. Don't note coding work, chat, opinions, or anything that needs the internet.
What you send goes to her AI, on Google's free tier. Describe the job in general words. Never send secrets, private details, file contents or code."""

SECRET = re.compile(
    r"-----BEGIN|\b(?:sk|pk|rk|ghp|gho|github_pat|xox[abp]|AKIA|AIza|eyJ)[-_A-Za-z0-9]{12,}"
    r"|\b(?:0x)?[0-9a-fA-F]{40,}\b|[A-Za-z0-9+/_-]{48,}"
    r"|\b(?:password|passcode|secret|api[ _-]?key|seed phrase|private key|token)\s*(?:is|=|:)\s*\S+", re.I)


class Trouble(Exception):
    """Something the agent should read and pass on."""


# ---------- Reaching her ----------

def call(path, body=None):
    fly = os.environ.get("FLY") or shutil.which("fly") or str(Path.home() / ".fly/bin/fly")
    order = [fly, "sprites", "exec", "-s", FACE, "--", "curl", "-sS", "-m", "90"]
    if body is not None:
        order += ["-H", "X-Knitmas: 1", "-H", "Content-Type: application/json", "-d", "@-"]
    try:
        # Input is always given, so the child can never read the agent's messages from our own.
        done = subprocess.run([*order, f"http://127.0.0.1:{PORT}{path}"], capture_output=True, timeout=120,
                              input=b"" if body is None else json.dumps(body).encode(),
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError:
        raise Trouble("The Fly command isn't installed here, so I can't reach Knitmas.")
    except subprocess.TimeoutExpired:
        raise Trouble("Knitmas didn't answer in time. Check before sending it again: it may have worked.")
    try:
        reply = json.loads(done.stdout)
    except ValueError:
        why = done.stderr.decode(errors="replace").strip()[-300:]
        raise Trouble(f"I couldn't reach Knitmas. {why or 'She sent back nothing I can read.'}")
    if reply.get("error") and "job" not in reply:
        raise Trouble(reply["error"])
    return reply


def wait(job):
    until = time.monotonic() + PATIENCE
    while not job["done"]:
        if time.monotonic() > until:
            return f"She is still busy ({job['kind']}). Look again in a minute with knitmas_look."
        time.sleep(2)
        now = call("/api/job")["job"]
        if not now or now["id"] != job["id"]:
            return "She moved on to something else. Use knitmas_look to see how it ended."
        job = now
    if job["error"]:
        raise Trouble(job["error"])
    result = job["result"]
    return result["say"] if job["kind"] in ("knit", "again", "night", "unravel") else json.dumps(result, ensure_ascii=False)


def plain(text, most):
    text = " ".join(str(text or "").split())
    if not text:
        raise Trouble("Say what the job is.")
    if len(text) > most:
        raise Trouble(f"Too long: {len(text)} characters, and she takes {most}. Say it more simply.")
    if SECRET.search(text):
        raise Trouble("That looks like it holds a key, an address or a password, so I didn't send it. Leave it out.")
    return text


# ---------- What an agent can do ----------

def look(_, __):
    state = call("/api/state")
    worn = [state["patches"][patch] for patch in state["worn"]]
    lines = [f"She is wearing {len(worn)} tool(s)."]
    lines += [f"- {patch['name']} (id {patch['id']}): {patch['does']}" for patch in worn]
    if state["present"]:
        lines.append("One is a present from last night. The user has to unwrap it on her page before it can be used.")
    if state["night"]:
        lines.append(f"Last night: {state['night']['say']}")
    job = state["job"]
    if job:
        lines.append(f"Latest work: {job['kind']}, {'finished' if job['done'] else 'still going'}. {job['error'] or ''}".strip())
    lines.append(f"Hackathons she has found that are still open: {len(state['hackathons'])}.")
    for one in state["projects"]:
        due = f", due {one['due'][:16].replace('T', ' ')} Nigeria time" if one["due"] else ""
        lines.append(f"Project {one['name']}{due}. Left: {'; '.join(one['left']) or 'nothing'}.")
    lines += [f"- in her diary: {entry['said']}" for entry in state["diary"][:8]]
    return "\n".join(lines)


def note(given, who):
    call("/api/notice", {"said": plain(given.get("job"), 200), "by": who})
    return "Noted. If it comes up again, she may knit a tool for it tonight."


def todo(given, _):
    name = plain(given.get("project"), 80)
    projects = call("/api/state")["projects"]
    one = next((one for one in projects if one["name"].casefold() == name.casefold()), None)
    if not one:
        raise Trouble(f"She has no project called {name}. She has: {', '.join(one['name'] for one in projects) or 'none yet'}. The user adds projects on her page.")
    done = given.get("done") is True
    call("/api/todo", {"id": one["id"], "text": plain(given.get("task"), 160), "done": done})
    now = next(new for new in call("/api/state")["projects"] if new["id"] == one["id"])
    return f"{'Marked done' if done else 'Added'}. Left on {one['name']}: {'; '.join(now['left']) or 'nothing'}."


def fact(given, _):
    kept = call("/api/fact", {"project": plain(given.get("project"), 80), "fact": plain(given.get("fact"), 300)})
    return f"Kept. She has {kept['facts']} line(s) to write this project's form answers from."


def form(given, _):
    questions = str(given.get("questions") or "").strip()
    if SECRET.search(questions):
        raise Trouble("Those questions look like they hold a key or a password, so I didn't send them. Leave it out.")
    name = plain(given.get("project"), 80)
    one = next((one for one in call("/api/state")["projects"] if one["name"].casefold() == name.casefold()), None)
    if not one:
        raise Trouble(f"She knows nothing about {name} yet. Give her its facts first with knitmas_fact.")
    said = wait(call("/api/answers", {"id": one["id"], "form": questions})["job"])
    if said.startswith("She "):
        return said  # still busy, or on to something else
    lines = [json.loads(said)["say"]]
    for row in next(new for new in call("/api/state")["projects"] if new["id"] == one["id"])["answers"]:
        size = f"{row['size']} of {row['limit']} {row['unit']}" if row["limit"] else f"{row['size']} {row['unit']}"
        lines.append(f"\n{row['question']} ({size}{', TOO LONG' if row['over'] else ''})\n{row['text'] or '(empty)'}")
        lines += [f"  Only the user knows: {ask}" for ask in row["missing"]] + [f"  Not in the notes, so check it: {odd}" for odd in row["doubt"]]
    return "\n".join(lines) + "\n\nShow these to the user to read. She never sends a form."


def ask(given, _):
    reply = call("/api/ask", {"said": plain(given.get("request"), 600)})
    if reply.get("job"):
        return wait(reply["job"])
    source = {"head": "Not checked by any tool: this is her own guess.", "patch": "Worked out by one of her tested tools.",
              "pile": f"Read from {reply.get('file')}."}.get(reply["how"], "")
    found = [f"- {row['name']}, closes {row['closes']}: {row['link']}" for row in reply.get("hackathons", [])]
    return "\n".join([reply["say"], *found, source]).strip()


def recipe(given, _):
    name, state = plain(given.get("name"), 80), call("/api/state")
    known = [state["patches"][patch] for patch in reversed(state["worn"])
             if patch != state["present"] and state["patches"][patch].get("kind") == "recipe"]
    one = next((one for one in known if one["name"].casefold() == name.casefold()), None)
    if not one:
        raise Trouble(f"She has no recipe called {name}. She has: {', '.join(one['name'] for one in known) or 'none yet'}.")
    rules = call("/api/recipe", {"id": one["id"]})["rules"]
    return ("How the user likes this written, from their own corrections:\n" + "\n".join(f"- {rule}" for rule in rules)
            + "\nWhat they say now comes before these. Use only true facts, and ask for or leave a gap where one is missing.")


def knit(given, _):
    return ask({"request": f"Knit me a tool that does this: {plain(given.get('job'), 500)}"}, _)


def pull(given, _):
    state, patch = call("/api/state"), given.get("tool_id")
    if patch not in state["worn"]:
        raise Trouble("She isn't wearing that one. Use knitmas_look for the ids.")
    off = state["worn"][state["worn"].index(patch):][::-1]
    names = ", ".join(state["patches"][gone]["name"] for gone in off)
    if given.get("user_said_yes") is not True:
        return f"Nothing has changed yet. This would take off: {names}. Ask the user, and call again with user_said_yes only if they agree."
    return f"{wait(call('/api/unravel', {'patch': patch})['job'])}\nTaken off: {names}."


def tool(name, about, work, needs=None, **hints):
    needs = needs or {}
    return name, {"work": work, "shown": {
        "name": name, "description": about, "annotations": hints,
        "inputSchema": {"type": "object", "properties": needs, "additionalProperties": False,
                        "required": [key for key in needs if key not in ("user_said_yes", "done")]}}}


def has_now():
    """Her tools as watch.py last saw them, so a new chat knows about them from its first message."""
    try:
        tools = json.loads((KEEP / "tools.json").read_text(encoding="utf-8"))
        lines = [f"- {'RECIPE ' if tool.get('recipe') else ''}{' '.join(tool['name'].split())[:40]}: {' '.join(tool['does'].split())[:160]}" for tool in tools[-20:]]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return ""
    return "\nTools she has now. When a request fits one, use knitmas_ask instead of working it out yourself. For a RECIPE, call knitmas_recipe with its name before you write, then write it yourself:\n" + "\n".join(lines) if lines else ""


def shown():
    """The list of tools, with hers named where the agent will look."""
    return [{**one["shown"], "description": one["shown"]["description"] + (has_now() if name in ("knitmas_ask", "knitmas_recipe") else "")} for name, one in TOOLS.items()]


def words(about):
    return {"type": "string", "description": about}


TOOLS = dict([
    tool("knitmas_note",
         "Tell Knitmas about a small job the user just asked you for, so she can notice when it repeats and make a tool for it. "
         "Call it once each time the user asks, after doing the job. Only for jobs a short offline program could do every time. "
         "Use general words. Never include secrets, private details, file contents or code.",
         note, {"job": words("The job in one short sentence, e.g. 'Cut an answer to fit 280 characters'")}),
    tool("knitmas_ask", "Ask Knitmas something. She uses one of her tested tools if she has one for it, and says so. "
         "Good for the user's deadlines and the hackathons she found.", ask, {"request": words("What to ask, in one or two sentences")}),
    tool("knitmas_knit", "Have Knitmas make a new small tool right now. Only when the user asks for one. Takes up to two minutes. "
         "Her tools have no internet.", knit, {"job": words("What the tool should do")}),
    tool("knitmas_recipe", "Get the user's own rules for a kind of writing (posts, messages, explanations), learned from how they corrected earlier drafts. "
         "Call it before writing one of those, then follow it.", recipe, {"name": words("The recipe's name, as listed")}, readOnlyHint=True),
    tool("knitmas_todo", "Add something left to do on one of the user's projects, or mark it done. "
         "Mark it done only when it is really finished and checked, using the same words as in the list.", todo,
         {"project": words("The project's name, as knitmas_look shows it"), "task": words("What has to be done, in a few words"),
          "done": {"type": "boolean", "description": "True if it is finished. Leave out to add it"}}),
    tool("knitmas_fact", "While building a project the user is entering in a hackathon, give Knitmas one true fact a judge would want: something that now works, a number you measured, "
         "who it is for, a link that opens. Call it when the thing is finished and checked, never for plans. She writes the form answers from these. "
         "Not for private, school or client work. Never include secrets or code.", fact,
         {"project": words("The project's name"), "fact": words("One plain sentence, e.g. 'Undoing a tool took 6.8 seconds on the live page'")}),
    tool("knitmas_form", "Have Knitmas write the answers to a hackathon form from the facts she has. She counts every limit and marks what she can't know. "
         "Takes up to two minutes. Nothing is sent to the form.", form,
         {"project": words("The project's name"), "questions": words("The form's questions, one per line, with their limits, word for word")}),
    tool("knitmas_look", "See what is left to do on each of the user's projects, Knitmas's tools, what she did last night and what is in her diary.", look, readOnlyHint=True),
    tool("knitmas_pull_thread", "Undo a tool by putting Knitmas's whole computer back to before it was made. Every tool made after it comes off too. "
         "Call it first without user_said_yes to see what would come off.", pull,
         {"tool_id": words("The id shown by knitmas_look"),
          "user_said_yes": {"type": "boolean", "description": "True only after the user agreed to that exact list"}}, destructiveHint=True),
])


# ---------- Speaking MCP ----------

def answer(message, who):
    """The result for one request. Raises LookupError for anything unknown."""
    method, given = message["method"], message.get("params") or {}
    if method == "initialize":
        who["name"] = str((given.get("clientInfo") or {}).get("name") or "an agent")[:40]
        asked = given.get("protocolVersion")
        return {"protocolVersion": asked if asked in VERSIONS else VERSIONS[0], "capabilities": {"tools": {}},
                "serverInfo": {"name": "knitmas", "version": "1.0.0"}, "instructions": ABOUT + has_now()}
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": shown()}
    if method == "tools/call":
        one = TOOLS.get(given.get("name"))
        if not one:
            raise LookupError(given.get("name"))
        try:
            text, failed = one["work"](given.get("arguments") or {}, who["name"]), False
        except Trouble as trouble:
            text, failed = str(trouble), True
        return {"content": [{"type": "text", "text": text}], "isError": failed}
    raise LookupError(method)


def main():
    sys.stdin.reconfigure(encoding="utf-8")
    sys.stdout.reconfigure(encoding="utf-8", newline="\n")
    who = {"name": "an agent"}
    for line in sys.stdin:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict) or "id" not in message or "method" not in message:
            continue  # a notification, which wants no answer
        reply = {"jsonrpc": "2.0", "id": message["id"]}
        try:
            reply["result"] = answer(message, who)
        except LookupError as missing:
            reply["error"] = {"code": -32601, "message": f"I don't know {missing}."}
        except Exception as error:  # one bad call must not end the conversation
            print(repr(error), file=sys.stderr, flush=True)
            reply["error"] = {"code": -32603, "message": "Something snagged on my side."}
        print(json.dumps(reply, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

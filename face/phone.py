"""Telegram. She sends the morning news, and answers one person: the owner.

The bot's key is not here. The connector adds it after the request has left this computer.
Messages come in through a door of their own, which knows only this and nothing about the page.
"""
import hmac
import html
import json
import secrets
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler

import book
import grandma
import hunt
import projects
import services
from services import Trouble

MARK = {"pass": "✅", "fail": "❌", "not yet": "➖"}
HELLO = ("I'm Grandma. Ask me for anything small, like you would ask a friend. Ask twice and I'll knit you a tool for it overnight.\n\n"
         "/new shows hackathons I found\n/vet checks an idea: /vet your idea and a link to the event\n/left shows what is left on your projects\n/patches shows what I'm wearing\n/gift shows your present again")


def call(method, **body):
    if not services.TELEGRAM:
        raise Trouble("Telegram isn't connected yet.")
    reply = json.loads(services.send(f"{services.TELEGRAM}/{method}", body, timeout=20, name="Telegram"))
    if not reply.get("ok"):
        raise Trouble("Telegram refused that.")
    return reply["result"]


def safe(text):
    return html.escape(str(text), quote=False)


def tell(text, buttons=()):
    """Send to the owner and nobody else. Telegram allows 4096 characters, so cut at a line."""
    owner = book.pages["phone"]
    if not owner:
        raise Trouble("I don't know your number yet.")
    if len(text) > 3900:
        text = text[:3900].rpartition("\n")[0] + "\n…"
    more = {"reply_markup": {"inline_keyboard": [[{"text": label, "callback_data": data} for label, data in row] for row in buttons]}} if buttons else {}
    return call("sendMessage", chat_id=owner["chat"], text=text, parse_mode="HTML", link_preview_options={"is_disabled": True}, **more)


# ---------- What her messages look like ----------

def day(iso):
    return f"{datetime.fromisoformat(iso):%a} {datetime.fromisoformat(iso).day} {datetime.fromisoformat(iso):%b}" if iso else "date not given"


def link_to(event):
    return f'<a href="{html.escape(event["link"])}">{safe(event["name"])}</a>' if event["link"] else safe(event["name"])


def one_hackathon(event):
    prize = event.get("prize_text") or (f'${event["prize_usd"]:,.0f}' if event.get("prize_usd") else "")
    if prize and event.get("cash") is False and not prize.endswith("$0"):
        prize += " (not cash)"
    facts = [f'closes {day(event["closes"])}', "" if prize in ("", "$0") else prize, "" if event["online"] else "in person",
             f'from @{event["by"]} on X' if event.get("by") else ""]
    return f"• {link_to(event)}\n   {safe(', '.join(filter(None, facts)))}"


def how_to_use(patch):
    if patch.get("kind") == "recipe":
        return f"To use it, send me “{safe(patch['asked'].rstrip('.'))}” with your facts after it. Your coding agent can use it too."
    return f"To use it, just ask me again: “{safe((patch.get('because') or [{'said': patch['asked']}])[0]['said'])}”"


def present():
    """The present, with enough on show to choose: what it does, why, and what comes out of it."""
    patch = book.pages["patches"][book.pages["present"]]
    parts, buttons = [f"🎁 <b>I made you something last night: {safe(patch['name'])}</b>"], []
    if patch.get("kind") == "recipe":
        rules = "".join(f"\n• {safe(row['rule'])} (“{safe(row['said'])}”)" for row in patch["because"])
        parts.append(f"You keep asking for this: {safe(patch['asked'].rstrip('.').lower())}. From now on I do it your way the first time, because you said:{rules}")
        try:
            seen = grandma.sample(patch["id"])
            parts.append(f"👀 <b>See the difference</b>\nMade-up example: {safe(seen['about'].rstrip('.'))}\n\n<b>Before</b>\n<blockquote>{safe(seen['before'])}</blockquote>\n"
                         f"<b>With it</b>\n<blockquote>{safe(seen['after'])}</blockquote>")
        except Trouble:
            buttons.append([("Show me an example", f"show:{patch['id']}")])
    else:
        asked = "".join(f"\n• {safe(row['said'])}" for row in patch.get("because", []))
        parts.append(safe(patch["does"]) + (f"\n\nYou asked for it more than once:{asked}" if asked else ""))
        test = next((row for row in patch["tests"] if row["right"] and row.get("said")), None)
        if test:
            parts.append(f"👀 <b>See what it says</b>\nIn one of its tests it answered:\n<blockquote>{safe(test['said'])}</blockquote>")
    parts.append(how_to_use(patch) + "\n\n<b>Keep it</b> and it's yours. <b>Pull the thread</b> and it comes off, and my computer goes back to before I made it.")
    return "\n\n".join(parts), [*buttons, [("Keep it", f"keep:{patch['id']}"), ("Pull the thread", f"pull:{patch['id']}")]]


def verdict(found):
    event = found["event"]
    if found["kind"] == "event":
        parts = [f"<b>{link_to(event)}</b>\nCloses {day(event['closes'])}"]
        for title, group in (("Your project must", "musts"), ("Hand in", "hand_in"), ("Watch out", "blockers"), ("Prizes", "prizes"), ("Judged on", "judging")):
            if event[group]:
                parts.append(f"<b>{title}</b>" + "".join(f"\n• {safe(row['what'])}" for row in event[group]))
        return "\n\n".join(parts)
    lines = []
    for row in found["rows"]:
        line = f"{MARK[row['verdict']]} <b>{safe(row['check'])}</b>\n{safe(row['why'])}"
        for proof in row["proof"]:
            if proof.get("link"):
                line += f'\n   <a href="{html.escape(proof["link"])}">{safe(proof["text"][:90])}</a>'
        lines.append(line)
    return f"<b>{safe(found['say'])}</b>\n\n" + "\n\n".join(lines) + f"\n\n🧶 <b>Change this first:</b> {safe(found['fix'])}"


def morning():
    """The whole morning message, or None if there is nothing worth a buzz."""
    parts, buttons, told = [], [], []
    if hunt.is_stale():
        try:
            hunt.hunt()
        except Trouble:
            pass
    night = book.pages["night"]
    if book.pages["present"]:
        text, buttons = present()
        parts.append(text)
    elif night and not night["patch"] and datetime.fromisoformat(night["at"]) > book.now() - timedelta(hours=12):
        parts.append(safe(night["say"]))
    news = hunt.untold()
    if news:
        told = news[:6]
        count = f"{len(news)} new hackathon" + ("s" if len(news) > 1 else "")
        more = f"\nand {len(news) - 6} more. Send /new to see them." if len(news) > 6 else ""
        parts.append(f"🔎 <b>{count}</b>\n" + "\n".join(map(one_hackathon, told)) + more)
    soon = [d for d in book.coming_deadlines() if book.now() < datetime.fromisoformat(d["due"]) < book.now() + timedelta(hours=48)]
    if soon:
        parts.append("⏰ <b>Due soon</b>" + "".join(
            f"\n• {safe(d['name'])}, {day(d['due'])} at {datetime.fromisoformat(d['due']):%H:%M}" for d in soon[:8]))
    close = [one for one in projects.open_now() if one["due"] and one["left"] and datetime.fromisoformat(one["due"]) < book.now() + timedelta(days=4)]
    if close:
        parts.append("📝 <b>Still to do</b>\n" + "\n\n".join(safe(projects.in_words(one)) for one in close[:3]))
    return ("\n\n".join(parts), buttons, told) if parts else None


def send_morning():
    news = morning()
    if not news:
        return {"sent": False}
    text, buttons, told = news
    tell(text, buttons)
    hunt.mark_told(told)
    return {"sent": True}


# ---------- What the owner can say ----------

def finish(job):
    """Wait for long work, then say how it went."""
    while job.took is None:
        threading.Event().wait(0.4)
    if job.error:
        return tell(safe(job.error))
    result = job.result
    if job.kind in ("vet", "read"):
        return tell(verdict(result))
    if job.kind == "unravel":
        names = ", ".join(book.pages["patches"][patch]["name"] for patch in result["off"])
        return tell(f"🧶 {safe(result['say'])}\n\nCame off: {safe(names)}\nTime to go back: {result['seconds']} seconds",
                    [[("Knit it again", f"again:{result['off'][-1]}")]])
    patch = book.pages["patches"][result["patch"]]
    return tell(f"<b>{safe(patch['name'])}</b>\n{safe(patch['does'])}\n\n{safe(result['say'])}", [[("Pull the thread", f"pull:{patch['id']}")]])


def heard(text):
    word, _, rest = text.strip().partition(" ")
    word = word.partition("@")[0].lower()
    if word in ("/start", "/help"):
        return tell(HELLO)
    if word == "/new":
        rows = hunt.untold()
        if not rows:
            return tell("Nothing new since I last told you. Ask me for the open ones, like “online ones closing in January”.")
        tell("🔎 <b>New ones</b>\n" + "\n".join(map(one_hackathon, rows[:15])))
        return hunt.mark_told(rows[:15])
    if word == "/patches":
        worn = [book.pages["patches"][patch] for patch in book.pages["worn"] if patch != book.pages["present"]]
        if not worn:
            return tell("I'm a bit bare. Ask me for something.")
        return tell("\n".join(f"• <b>{safe(p['name'])}</b>: {safe(p['does'])}" for p in worn),
                    [[(f"Pull {p['name']}"[:40], f"pull:{p['id']}")] for p in worn[::-1][:8]])
    if word == "/gift":
        return tell(*present()) if book.pages["present"] else tell("Nothing is wrapped right now. /patches shows what I'm wearing.")
    if word == "/left":
        return tell(safe(projects.what_is_left()))
    if word == "/vet":
        link = grandma.research.LINK.search(rest)
        job = grandma.check(rest.replace(link[0], " ") if link else rest, link and link[0])
        tell("Glasses on. This takes up to a minute.")
        return finish(job)
    if word.startswith("/"):
        return tell(HELLO)

    if grandma.research.X_POST.fullmatch(text.strip()):  # a post shared from X, with nothing else said
        return finish(grandma.check("", text.strip()))
    reply = grandma.ask(text)
    if reply.get("job"):
        return finish(grandma.job)
    if reply["how"] == "hunt":
        return tell("\n".join([safe(reply["say"]), "", *map(one_hackathon, reply["hackathons"])]))
    number = book.pages["diary"][-1]["number"] if book.pages["diary"] else 0
    where = {"head": "<i>In my head, so check it.</i>", "patch": f"<i>From the {safe(book.pages['patches'][reply['patch']]['name'])} patch</i>" if reply["how"] == "patch" else ""}
    buttons = {"head": [[("Knit me a patch for this", f"knit:{number}")]], "broken": [[("Pull its thread", f"pull:{reply.get('patch')}")]],
               "book": [] if reply.get("worn") else [[("Knit it again", f"again:{reply.get('patch')}")]]}
    return tell("\n".join(filter(None, [safe(reply["say"]), where.get(reply["how"])])), buttons.get(reply["how"], ()))


def pressed(data):
    action, _, what = data.partition(":")
    if action == "knit":
        entry = next((e for e in book.pages["diary"] if str(e["number"]) == what), None)
        if not entry:
            return tell("I've lost that page of the diary. Ask me again.")
        reply = grandma.ask(f"Knit me a patch for requests like this: {entry['said']}"[:600])
        return finish(grandma.job) if reply.get("job") else tell(safe(reply["say"]))
    patch = book.pages["patches"].get(what)
    if not patch:
        return tell("I don't know that patch.")
    if action == "keep":
        if what == book.pages["present"]:
            grandma.unwrap(what)
        return tell(f"Good. It's yours. {how_to_use(patch)}")
    if action == "show":
        return tell(*present()) if what == book.pages["present"] else tell("That one is already unwrapped. /patches shows what I'm wearing.")
    if action == "again":
        return finish(grandma.knit_again(what))
    if action == "pull":
        off = book.comes_off(what)
        if not off:
            return tell("That one isn't on the sweater.")
        names = "".join(f"\n• {safe(book.pages['patches'][p]['name'])}" for p in off)
        return tell(f"Pull this thread? This comes off:{names}\n\nMy whole computer goes back to before that patch.",
                    [[("Pull it", f"yes:{what}"), ("Leave it", "leave:" + what)]])
    if action == "yes":
        tell("There goes the wool…")
        return finish(grandma.unravel(what))
    return tell("Left alone.")


# ---------- The door messages come in through ----------

def is_owner(update):
    owner = book.pages["phone"]
    message = update.get("message") or (update.get("callback_query") or {}).get("message") or {}
    sender = (update.get("message") or update.get("callback_query") or {}).get("from") or {}
    return bool(owner) and message.get("chat", {}).get("id") == owner["chat"] and sender.get("id") == owner["chat"]


def first_time(update):
    """Telegram repeats a message if we are slow to answer. Do each one once."""
    number = update.get("update_id")
    with book.lock:
        done = book.pages["phone"].setdefault("done", [])
        if number in done:
            return False
        book.pages["phone"]["done"] = [*done, number][-50:]
        book.write()
        return True


def handle(update):
    if not is_owner(update) or not first_time(update):
        return
    try:
        if update.get("callback_query"):
            try:
                call("answerCallbackQuery", callback_query_id=update["callback_query"]["id"])
            except Trouble:
                pass  # only stops the little spinner on the button
            return pressed(str(update["callback_query"].get("data", "")))
        text = update["message"].get("text")
        if not text:
            return tell("I can only read words here. Voices work on my page.")
        call("sendChatAction", chat_id=book.pages["phone"]["chat"], action="typing")
        heard(text)
    except Trouble as trouble:
        tell(safe(trouble))


class Door(BaseHTTPRequestHandler):
    """The only part of her private computer that strangers can knock on."""
    timeout = 15

    def answer(self, status):
        self.send_response(status)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_POST(self):
        owner = book.pages["phone"]
        given = self.headers.get("X-Telegram-Bot-Api-Secret-Token", "")
        size = self.headers.get("Content-Length", "")
        if not owner or not hmac.compare_digest(given.encode(), owner["secret"].encode()) or not size.isdigit() or int(size) > 200_000:
            self.close_connection = True
            return self.answer(404)
        try:
            handle(json.loads(self.rfile.read(int(size))))
        except Exception as error:  # an error answer would make Telegram send it again and again
            print(f"phone: {error!r}", flush=True)
        self.answer(200)

    def do_GET(self):
        self.answer(404)

    def log_message(self, *_):
        pass


# ---------- Setting it up, from my own page only ----------

def callers():
    """People who have pressed Start. Only works before the door is open."""
    people = {}
    for update in call("getUpdates", timeout=0):
        chat = (update.get("message") or {}).get("chat") or {}
        if chat.get("type") == "private":
            people[chat["id"]] = " ".join(filter(None, [chat.get("first_name"), chat.get("last_name")])) + (f" (@{chat['username']})" if chat.get("username") else "")
    return [{"chat": chat, "name": name} for chat, name in people.items()]


def connect(chat, door):
    secret = secrets.token_urlsafe(32)
    with book.lock:
        book.pages["phone"] = {"chat": int(chat), "secret": secret, "done": []}
        book.write()
    if door:
        call("setWebhook", url=door, secret_token=secret, allowed_updates=["message", "callback_query"], max_connections=1, drop_pending_updates=True)
    call("setMyCommands", commands=[{"command": "new", "description": "Hackathons I found"}, {"command": "vet", "description": "Check an idea"}, {"command": "left", "description": "What is left to do"},
                                    {"command": "patches", "description": "What I'm wearing"}, {"command": "gift", "description": "Show my present again"}])
    tell(HELLO)
    return {"ok": True}

"""Reads an event's page and checks an idea against it.

The model may only point: at words on the page, at words in the idea, at search results by number.
Code confirms that each one is really there, and code decides what passes. No proof means "not yet".
"""
import html
import http.client
import ipaddress
import json
import re
import socket
import ssl
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import book
import brain
import services
from services import Trouble

CHECKING = [("page", "Reading the event page"), ("musts", "Finding the rules"), ("search", "Looking for the same idea"),
            ("judge", "Being harsh"), ("proof", "Checking every quote and link")]
READING = CHECKING[:2] + CHECKING[-1:]
LINK = re.compile(r"https?://[^\s<>\"']+", re.I)
MOST = 1_500_000


# ---------- Reading a page safely ----------

def public_addresses(host):
    """This computer can reach private services by name, so a pasted link must never lead to one."""
    try:
        found = {row[4][0] for row in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)}
    except (OSError, UnicodeError):
        raise Trouble("I can't find that page.") from None
    if not found or not all(ipaddress.ip_address(address).is_global for address in found):
        raise Trouble("That link isn't a public page.")
    return sorted(found, key=lambda address: ":" in address)  # not every network speaks IPv6


class Pinned(http.client.HTTPSConnection):
    """Connects to an address we checked, so the name can't change its mind in between."""
    def __init__(self, host, addresses):
        super().__init__(host, 443, timeout=20, context=ssl.create_default_context())
        self.addresses = addresses

    def connect(self):
        for address in self.addresses[:4]:
            try:
                line = socket.create_connection((address, 443), 8)
                break
            except OSError:
                continue
        else:
            raise OSError("no address answered")
        line.settimeout(20)
        self.sock = self._context.wrap_socket(line, server_hostname=self.host)


def follow(link):
    """Where a short link really leads, or None."""
    try:
        return fetch(link, only_where=True)
    except Trouble:
        return None


def post_on_x(link):
    """The words of one public post, from X's own free embed service."""
    raw = services.send("https://publish.twitter.com/oembed?omit_script=1&dnt=1&url=" + urllib.parse.quote(link, safe=""), timeout=15, name="X")
    page = re.sub(r'<a href="(https://t\.co/\w+)"[^>]*>.*?</a>', r" \1 ", json.loads(raw)["html"])
    return words(page)


def fetch(link, only_where=False):
    for _ in range(6):
        parts = urllib.parse.urlsplit(link)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.port not in (None, 80, 443) or parts.username:
            raise Trouble("I can only read ordinary web pages.")
        line = Pinned(parts.hostname, public_addresses(parts.hostname))
        try:
            path = urllib.parse.quote(parts.path or "/", safe="/%:@!$&'()*+,;=~-._") + (f"?{parts.query}" if parts.query else "")
            line.request("GET", path, headers={"User-Agent": "knitmas" if parts.hostname == "t.co" else "Mozilla/5.0", "Accept": "text/html"})
            reply = line.getresponse()
            if reply.status in (301, 302, 303, 307, 308):
                link = urllib.parse.urljoin(link, reply.headers.get("Location", ""))
                continue
            if only_where:
                return link
            if reply.status != 200:
                raise Trouble(f"That page keeps robots out (error {reply.status}). Paste its rules on my page and I'll judge from those.")
            if not reply.headers.get("Content-Type", "").startswith(("text/", "application/xhtml")):
                raise Trouble("That isn't a page I can read.")
            return reply.read(MOST).decode("utf-8", "replace")
        except (OSError, http.client.HTTPException, ValueError):
            raise Trouble("That page didn't answer.") from None
        finally:
            line.close()
    raise Trouble("That link keeps sending me somewhere else.")


def words(page):
    page = re.sub(r"<(script|style|noscript|svg|nav|template)\b.*?</\1>", " ", page, flags=re.S | re.I)
    page = re.sub(r"</?(p|div|li|h\d|br|tr|section)\b[^>]*>", "\n", page, flags=re.I)
    text = html.unescape(re.sub(r"<[^>]+>", " ", page))
    return re.sub(r"\s*\n\s*", "\n", re.sub(r"[^\S\n]+", " ", text)).strip()


X_POST = re.compile(r"https?://(?:www\.|mobile\.)?(?:x|twitter)\.com/\w+/status/\d+", re.I)


def event_link(link):
    """A post on X is only a signpost. Find the page it points to."""
    if not X_POST.match(link):
        return link
    for inner in LINK.findall(post_on_x(link)):
        page = follow(inner)
        if page and not re.match(r"https?://(?:\w+\.)?(?:x|twitter)\.com/", page):
            return page
    raise Trouble("That post doesn't link to an event page. Send me the page itself.")


def read_event(link):
    text = words(fetch(link))
    parts = urllib.parse.urlsplit(link)
    if (parts.hostname or "").endswith(".devpost.com"):  # the real rules live on a page of their own
        try:
            text += "\n" + words(fetch(f"https://{parts.hostname}/rules"))[:22_000]
        except Trouble:
            pass
    if len(text) < 300:
        raise Trouble("There's hardly any text on that page, so I can't judge by it.")
    return text[:40_000]


# ---------- Proof ----------

def flat(text):
    return " ".join(re.findall(r"\w+", (text or "").lower()))


def really_in(quote, text):
    return len(flat(quote)) >= 3 and f" {flat(quote)} " in f" {flat(text)} "


def picked(numbers, rows):
    return [rows[n] for n in dict.fromkeys(numbers) if 0 <= n < len(rows)]


# ---------- Looking for the same thing ----------

def github(query):
    raw = services.send("https://api.github.com/search/repositories?per_page=5&q=" + urllib.parse.quote(query),
                        timeout=15, headers={"User-Agent": "knitmas"}, name="GitHub")
    return [{"link": r["html_url"], "text": f'{r["name"]}: {(r["description"] or "no description")[:180]} ({r["stargazers_count"]} stars)'}
            for r in json.loads(raw)["items"]]


def hacker_news(query):
    raw = services.send("https://hn.algolia.com/api/v1/search?hitsPerPage=5&tags=story&query=" + urllib.parse.quote(query),
                        timeout=15, name="Hacker News")
    return [{"link": f'https://news.ycombinator.com/item?id={h["objectID"]}', "text": f'{h["title"]} ({h["points"]} points, {h["num_comments"]} comments)'}
            for h in json.loads(raw)["hits"] if h.get("title")]


def search(queries):
    """Returns (results, how many searches worked). A search that fails must not look like "nothing exists"."""
    work = [(github, q) for q in queries["products"][:3]] + [(hacker_news, q) for q in [*queries["products"][:2], *queries["complaints"][:3]]]

    def one(task):
        try:
            return task[0](task[1])
        except (Trouble, ValueError, KeyError, TypeError):
            return None
    with ThreadPoolExecutor(4) as pool:
        batches = list(pool.map(one, work))
    rows = {row["link"]: row for batch in batches for row in batch or []}
    return list(rows.values()), sum(batch is not None for batch in batches), len(work)


# ---------- The checks. Code only, from here down ----------

def row(check, verdict, why, proof=()):
    return {"check": check, "verdict": verdict, "why": why, "proof": list(proof)}


COMMON = set("hack hackathon hackathons the a an of for and in ai challenge contest jam build builder global online edition season".split())


def same_week(closes, event_name):
    """Other deadlines within a week of this one, leaving out this event itself."""
    day, name, clash = datetime.fromisoformat(closes).date(), set(flat(event_name).split()), []
    for deadline in book.coming_deadlines():
        apart = abs((datetime.fromisoformat(deadline["due"]).date() - day).days)
        shared = {word for word in name & set(flat(deadline["name"]).split()) if word not in COMMON and not word.isdigit()}
        if apart <= 7 and not (apart <= 1 and shared):
            clash.append(deadline["name"])
    return clash


def decide(idea, event, seen, results, searched):
    rows = []
    parts = {"a real person": seen["person_words"], "what goes wrong": seen["problem_words"], "a number": seen["number_words"]}
    missing = [name for name, quote in parts.items() if not really_in(quote, idea)]
    if re.search(r"\b(I|my|me)\b", idea) and "a real person" in missing:
        missing.remove("a real person")  # "I" is as real as it gets
    if "a number" not in missing and not re.search(r"\d|\b(one|two|three|four|five|six|seven|eight|nine|ten|dozen|hundred|thousand|million|half)\b", seen["number_words"], re.I):
        missing.append("a number")
    rows.append(row("Says it in one line", "not yet" if missing else "pass",
                    f"I couldn't point at {' or '.join(missing)} in your words." if missing else "It names who, what goes wrong, and a number."))

    if event:
        lacking = [must["what"] for n, must in enumerate(event["musts"])
                   if not any(m["must"] == n and really_in(m["idea_words"], idea) for m in seen["musts_met"])]
        if not event["musts"]:
            rows.append(row("Fits the rules", "not yet", "I couldn't find clear rules on that page. Read them yourself."))
        else:
            rows.append(row("Fits the rules", "not yet" if lacking else "pass",
                            "The idea doesn't say how it meets: " + "; ".join(lacking) + "." if lacking else "It answers every rule I found.",
                            [{"text": must["quote"]} for must in event["musts"]]))
        proof = really_in(seen["sponsor_words"], idea)
        verdict = "fail" if seen["without_sponsor"] == "works the same" else "pass" if seen["without_sponsor"] == "dies" and proof else "not yet"
        rows.append(row("Dies without the sponsor", verdict, seen["sponsor_why"] if verdict != "not yet" else
                        "The idea doesn't say which part only the sponsor can do.", [{"text": seen["sponsor_words"]}] if proof else []))
        rows.append(row("Nothing blocks you", "not yet" if event["blockers"] else "pass",
                        "Sort these out on day one: " + "; ".join(b["what"] for b in event["blockers"]) + "." if event["blockers"]
                        else "The page mentions no cost, approval or country limit that I could see.",
                        [{"text": b["quote"]} for b in event["blockers"]]))
        if event["closes"]:
            clash = same_week(event["closes"], event["name"])
            rows.append(row("You have time for it", "fail" if len(clash) > 1 else "not yet" if clash else "pass",
                            f"{len(clash)} other deadlines fall within a week of it. Drop some first." if len(clash) > 1
                            else f"{clash[0]} is due within a week of it." if clash else "Nothing else on your list is due within a week of it.",
                            [{"text": name} for name in clash[:5]]))
        else:
            rows.append(row("You have time for it", "not yet", "I couldn't find the closing date."))

    twins = [{**found, "note": s["difference"]} for s in seen["similar"] if s["how"] == "same job" for found in picked([s["result"]], results)]
    close = [{**found, "note": s["difference"]} for s in seen["similar"] if s["how"] == "close" for found in picked([s["result"]], results)]
    if twins:
        rows.append(row("Nobody has done it", "fail", "This looks like the same job.", twins[:4]))
    elif close:
        rows.append(row("Nobody has done it", "not yet", "These come close. Say why yours is different.", close[:4]))
    elif not searched:
        rows.append(row("Nobody has done it", "not yet", "My searches failed, so I don't know."))
    else:
        rows.append(row("Nobody has done it", "pass", "I found nothing the same on GitHub or Hacker News. I can't see X, Reddit or past Devpost projects."))

    complaints = picked(seen["complaints"], results)
    rows.append(row("Real people complain about it", "pass" if complaints else "not yet",
                    "People talk about this problem here." if complaints else "I found nobody complaining about it.", complaints[:4]))
    rows.append(row("Someone outside likes it", "not yet", "Only a real person can pass this one. Ask: " + "; ".join(seen["ask"][:3]) + "."))
    return rows


def sum_up(rows):
    fails = {r["check"] for r in rows if r["verdict"] == "fail"}
    if fails & {"Dies without the sponsor", "Nobody has done it"}:
        return "Reshape it or drop it."
    if fails:
        return "Fix the fails before you write any code."
    if sum(r["verdict"] == "pass" for r in rows) >= len(rows) - 2:
        return "Good yarn. Go and ask a real person."
    return "Not ready. Fill the gaps first."


# ---------- The work itself ----------

def study(this, link, rules=""):
    this.reach("page")
    if rules:  # pasted by the owner, for sites that don't let robots in
        text = rules[:40_000]
    else:
        link = event_link(link)
        text = read_event(link)
    this.reach("musts")
    seen = brain.read_rules(text, book.stamp())
    event = {"name": seen["name"].strip()[:120] or "That event", "link": link or "", "text": text, "dropped": 0}
    for group in ("musts", "hand_in", "blockers", "prizes", "judging"):
        kept = [item for item in seen[group] if really_in(item["quote"], text)]
        event["dropped"] += len(seen[group]) - len(kept)
        event[group] = kept[:10]
    event["closes"], event["closes_quote"] = None, ""
    try:
        if really_in(seen["closes_quote"], text):
            event["closes"] = datetime.fromisoformat(seen["closes"]).date().isoformat()
            event["closes_quote"] = seen["closes_quote"]
    except (ValueError, TypeError):
        pass
    if not any((event["musts"], event["hand_in"], event["prizes"], event["closes"])):
        raise Trouble("That page doesn't read like a hackathon. Send me the page with the rules on it.")
    return event


def without_text(event):
    return event and {key: value for key, value in event.items() if key != "text"}


def keep(result):
    with book.lock:
        book.pages["checked"] = [*book.pages["checked"], {**result, "at": book.stamp()}][-20:]
        book.write()
    return result


def read_job(link, rules=""):
    def work(this):
        event = study(this, link, rules)
        this.reach("proof")
        return keep({"kind": "event", "event": without_text(event), "say": f"I read all of it. {event['name']} is laid out below, with the exact words behind each line."})
    return READING, work


def check_job(idea, link=None, rules=""):
    def work(this):
        event = study(this, link, rules) if link or rules else None
        this.reach("search")
        results, searched, _ = search(brain.what_to_search(idea))
        this.reach("judge")
        seen = brain.look_hard(idea, event, results)
        this.reach("proof")
        rows = decide(idea, event, seen, results, searched)
        return keep({"kind": "idea", "idea": idea, "event": without_text(event), "rows": rows, "fix": seen["fix"], "say": sum_up(rows)})
    return CHECKING if link or rules else CHECKING[2:], work

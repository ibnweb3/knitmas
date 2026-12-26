"""Watches for hackathons that have just opened: Devpost, Devfolio, and X if it is connected."""
import html
import json
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

import book
import brain
import research
import services
from services import Trouble

DEVPOST = "https://devpost.com/api/hackathons?status[]=open&order_by=recently-added&page="
DEVFOLIO = "https://api.devfolio.co/api/search/hackathons"
X_WORDS = "hackathon (submissions OR prizes OR register OR deadline) filter:links -filter:replies lang:en min_faves:5"
LINK = re.compile(r"https?://[^\s<>\"']+[^\s<>\"'.,;:!?)]")
MOST_PAGES = 12
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()


def closing_day(period):
    """The last day in "Dec 22, 2026 - Jan 25, 2027", "Dec 22 - 26, 2026" or "Dec 26, 2026"."""
    found = re.fullmatch(r"(?:([A-Z][a-z]{2})[a-z]* \d{1,2}(?:, \d{4})? - )?(?:([A-Z][a-z]{2})[a-z]* )?(\d{1,2}), (\d{4})", period.strip())
    if not found:
        return None
    month = (found[2] or found[1] or "").lower()
    try:
        return datetime(int(found[4]), MONTHS.index(month) + 1, int(found[3])).date().isoformat()
    except ValueError:
        return None


def entry(name, link, closes, online, prize=0.0, prize_text="", cash=None, topics=(), source="", by=""):
    return {"name": html.unescape(name).strip()[:120], "link": link, "closes": closes, "online": online, "prize": prize,
            "prize_text": prize_text, "cash": cash, "topics": list(topics), "source": source, "by": by}


def web(link, body=None):
    return json.loads(services.send(link, body, timeout=20, headers={"User-Agent": "Mozilla/5.0"}, name="The hackathon list"))


# ---------- Three places to look. Each returns {id: hackathon} ----------

def devpost():
    seen = {}
    for page in range(1, MOST_PAGES + 1):
        rows = web(DEVPOST + str(page))["hackathons"]
        if not rows:
            break
        for row in rows:
            if row.get("invite_only"):
                continue
            prize = html.unescape(re.sub(r"<[^>]+>", "", row["prize_amount"] or "")).strip()
            seen[f'devpost:{row["id"]}'] = entry(
                row["title"], row["url"], closing_day(row["submission_period_dates"] or ""),
                (row.get("displayed_location") or {}).get("icon") == "globe", float(re.sub(r"[^\d.]", "", prize) or 0), prize,
                (row.get("prizes_counts") or {}).get("cash", 0) > 0, [theme["name"] for theme in row.get("themes") or []], "Devpost")
    return seen


def devfolio():
    """Only the online ones: nearly all the rest are at colleges in India."""
    rows = web(DEVFOLIO, {"type": "application_open", "from": 0, "size": 60})["hits"]["hits"]
    seen = {}
    for row in (hit["_source"] for hit in rows):
        if row["is_online"] and not row.get("private") and re.fullmatch(r"[\w-]+", row["slug"]):
            seen[f'devfolio:{row["uuid"]}'] = entry(row["name"], f'https://{row["slug"]}.devfolio.co/', row["ends_at"][:10], True, source="Devfolio")
    return seen


def x_posts():
    """New posts that announce a hackathon. One paid search a night ($0.002), so only when a connector is set up."""
    if not services.X_SEARCH:
        return {}
    ask = urllib.parse.urlencode({"query": X_WORDS, "sort": "latest", "limit": 20})
    raw = services.send(f"{services.X_SEARCH}/v1/x/posts/search?{ask}", timeout=40, name="X",
                        headers={"X-Max-Price": "0.004", "Idempotency-Key": f"hunt-{services.CORNER}-{book.now():%Y-%m-%d}"})
    posts = [post for post in json.loads(raw)["data"]["items"] if post.get("text") and LINK.search(post["text"])]
    return from_posts(posts)


def says_amount(text, amount):
    """Is this prize really written in the post, as 50,000 or 50000 or 50K?"""
    ways = {f"{amount:,.0f}", f"{amount:.0f}", f"{amount / 1e3:g}k", f"{amount / 1e6:g}m"}
    return any(re.search(rf"(?<![\d.,]){re.escape(way)}(?![\d]|[.,]\d)", text, re.I) for way in ways)


def from_posts(posts):
    """Pull hackathons out of posts. A link, a prize or a day only counts if it is really in that post."""
    found = {}
    for pick in brain.hackathons_in_posts([post["text"] for post in posts], book.stamp()) if posts else []:
        if not 0 <= pick["post"] < len(posts):
            continue
        post = posts[pick["post"]]
        if pick["link"] not in LINK.findall(post["text"]):
            continue
        try:
            closes = datetime.fromisoformat(pick["closes"]).date().isoformat()
            if not re.search(rf"(?<!\d)0?{int(closes[8:])}(?!\d)", post["text"]):
                closes = None
        except (ValueError, TypeError):
            closes = None
        prize = pick["prize_usd"] or 0.0
        prize = prize if says_amount(post["text"], prize) else 0.0
        link = research.follow(pick["link"])
        if not link or urllib.parse.urlsplit(link).hostname in ("x.com", "twitter.com", "pic.x.com"):
            continue
        author = (post.get("author") or {}).get("username") or ""
        found[f"x:{link.partition('?')[0].rstrip('/')}"] = entry(pick["name"], link, closes, pick["online"], prize,
                                                                f"${prize:,.0f}" if prize else "", None, source="X", by=author)
    return found


SOURCES = {"devpost": devpost, "devfolio": devfolio, "x": x_posts}


def hunt():
    """Look everywhere. Returns (new ones, names of places that didn't answer)."""
    silent, fresh = [], []
    with ThreadPoolExecutor(3) as pool:
        looking = {name: pool.submit(look) for name, look in SOURCES.items()}
    for name, answer in looking.items():
        try:
            seen = answer.result()
        except (Trouble, ValueError, KeyError, TypeError, AttributeError) as error:
            print(f"hunting on {name} failed: {error!r}", flush=True)
            silent.append(name)
            continue
        with book.lock:
            known = book.pages["hackathons"]
            mine = {key: event for key, event in known.items() if key.startswith(name + ":")}
            links = {event["link"].rstrip("/") for event in known.values()}
            if name == "x":  # a list we already read knows more than a post does
                elsewhere = {event["link"].rstrip("/") for key, event in known.items() if not key.startswith("x:")}
                seen = {key: event for key, event in seen.items() if event["link"].partition("?")[0].rstrip("/") not in elsewhere}
            for key, event in seen.items():
                old = mine.get(key)
                event["found"] = old["found"] if old else book.stamp()
                # A list we read for the first time is a starting point, not news. Posts on X are always news.
                event["told"] = old["told"] if old else (not mine and name != "x") or event["link"].rstrip("/") in links
                if not old and not event["told"]:
                    fresh.append(event)
            if name == "x":  # posts scroll away, so keep what we found until it closes or a month has passed
                today, month = book.now().date().isoformat(), (book.now() - timedelta(days=30)).isoformat()
                seen = {k: e for k, e in mine.items() if (e["closes"] or today) >= today and e["found"] > month} | seen
            if seen or name == "x":
                book.pages["hackathons"] = {key: event for key, event in known.items() if key not in mine} | seen
    with book.lock:
        if len(silent) < len(SOURCES):
            book.pages["hunted"] = book.stamp()
        book.write()
    return fresh, silent


def is_stale(hours=10):
    last = book.pages["hunted"]
    return not last or datetime.fromisoformat(last) < book.now() - timedelta(hours=hours)


def open_now():
    """What patches get to read: everything still open, soonest to close first."""
    today = book.now().date().isoformat()
    rows = [event for event in book.pages["hackathons"].values() if not event["closes"] or event["closes"] >= today]
    rows.sort(key=lambda event: event["closes"] or "9999")
    return [{"name": e["name"], "closes": e["closes"], "online": e["online"], "prize_usd": e["prize"] if e["prize"] and "$" in e["prize_text"] else None,
             "cash": bool(e["cash"]), "topics": e["topics"], "found": e["found"], "link": e["link"], "by": e["by"]} for e in rows]


def untold():
    """New online ones she hasn't mentioned yet, cash first. The page lists the in-person ones too."""
    rows = [event for event in book.pages["hackathons"].values() if not event["told"] and event["online"]]
    return sorted(rows, key=lambda e: (not e["cash"], -e["prize"]))


def mark_told(events):
    with book.lock:
        links = {event["link"] for event in events}
        for event in book.pages["hackathons"].values():
            event["told"] = event["told"] or event["link"] in links
        book.write()

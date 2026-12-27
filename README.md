# Knitmas

**I'm ibnweb3. I build alone at home in Nigeria, and I keep telling AI the same things: "it too long", "more catchy and emotional".**
**Knitmas is my AI grandma. She notices what I repeat, and overnight she makes me a small tool for it.**
**If I don't like the tool, I pull a thread on her sweater, and her whole computer goes back to before she made it.**

### [▶ Pull a thread yourself](https://knitmas-bwo3s.sprites.app) (no login) · [Judges start here](https://knitmas-bwo3s.sprites.app/judges)

## The problem
On 25 December I went back to AI **8 times in one afternoon** for one kind of message. It was too long, then not emotional enough. The next new chat knew none of it.

I would never stop to build a tool for that. So she does it while I sleep.

## How it works, in three pictures

### 1. In the morning there is a present
She shows what she made, my own words that made her do it, and a before and after. This is the first one she ever made me, on 27 December.

![Knitmas shows a gift: posts written my way, because I said "more catchy and emotional", with the same made-up post before and after](docs/images/gift.png)

### 2. If I keep it, it becomes a patch on her sweater
Each patch is a small program that does one job. This one turns any time into Nigeria time. The hackathon closes at 11:59 PM Pacific, and she says that is 8:59 on Saturday morning for me.

![A patch on the sweater answers a question about time zones](docs/images/use.png)

### 3. If I hate it, I pull the thread
The sweater comes undone and her computer really goes back in time. The clock on screen is the real time it took.

| Pulling | Gone, 6.8 seconds later |
|---|---|
| ![The sweater unravels while a clock runs](docs/images/pull.png) | ![The patch is gone from the sweater, and the page says it took 6.8 seconds](docs/images/pulled.png) |

She gets uglier as she gets more useful.

## Why not just delete a bad tool?
A program can leave things behind that you don't know about. Before every new patch, Knitmas saves her whole computer. Pulling the thread brings that save back, so everything the tool left there goes too.

That is a [Fly.io Sprite](https://sprites.dev) checkpoint. Without it, there is no thread to pull.

## Can I trust a tool an AI wrote?
Press any patch to see the tests it passed and its real code. Plain rules mark the tests, not the AI. The tools run on a separate computer with no internet and no keys.

![A patch opened up: what it does, three tests it passed, and its real code](docs/images/patch.png)

## What else she does for me
- **Messages me on Telegram** every morning: the present, new hackathons, and what is due.
- **Finds hackathons** each night and checks my ideas against their rules.
- **Drafts my form answers** from my notes, and leaves a gap where she doesn't know.
- **Works with Claude Code and Antigravity**, so they can use her tools too.

## What powers her
| Service, through a Fly connector | What it is for |
|---|---|
| Gemini | Thinking, and writing the tools |
| Pinecone | Finding old tools and notes by meaning |
| Deepgram | Hearing me and talking back |
| Box | A folder of files she can read |
| Telegram | Her morning message |
| DataXAPI | Finding hackathons on X |

The keys stay with Fly. None are on her computers.

## What she can't do
- I am her only user so far.
- Her tools have no internet, so no weather or live prices.
- She makes at most one tool a night.
- The AI also writes the tests, so a wrong idea can pass. That is why the thread exists.
- She uses Gemini's free tier, so don't tell her secrets.

The public page uses made-up diaries. My own copy is private, so the first picture shows my real gift on a sample sweater.

## Read more
[How it works in detail](docs/HOW-IT-WORKS.md) · [Run your own](docs/SETUP.md) · [Design](DESIGN.md)

Made with plain Python, HTML, CSS and JavaScript, with no packages to install. The code was written with Claude Code, with a design clean-up in Antigravity. Fonts: Atkinson Hyperlegible and Mountains of Christmas, both under open licences.

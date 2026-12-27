# Knitmas

**Knitmas is an AI grandma who lives on [Fly.io Sprites](https://sprites.dev). While I build with Claude Code, she learns from our chats, knits me a new tool overnight with Gemini, and drafts my hackathon form answers.**

**How she does it:** Gemini thinks and writes the tools, Pinecone finds her old notes, Deepgram lets her hear and speak, Box holds files she can read, and Telegram brings me her morning message. If I hate a tool, I pull a thread on her sweater, and a Sprite checkpoint puts her whole computer back to before she made it.

**Who it's for:** me, ibnweb3. I build hackathon projects alone at home in Nigeria. Made for [Fly.io Hack-mas](https://fly.io/hackmas).

### [▶ Pull a thread yourself](https://knitmas-bwo3s.sprites.app) (no login) · [Judges start here](https://knitmas-bwo3s.sprites.app/judges)

## The problem
When I build alone, I am the whole team. I repeat myself to AI, and every new chat forgets me. Then the deadline comes and I have to remember everything I built, to fill in a form.

A helper that needs me to stop and explain things is one more job. So Knitmas doesn't wait to be told.

## A day with her

### 1. While I build, she learns
I just work with Claude. She picks up what I repeat, how I like things, and the small jobs Claude does for me. This is what she had noticed by 27 December (I left out two lines meant for one person):

![A list called "What I noticed while you built". I asked for one kind of message 8 times, and she wrote down rules from my own words](docs/images/noticed.png)

She sees only my own messages, only from folders I listed, and she gets short notes, not the chats.

### 2. While I sleep, she makes a tool
In the morning there is a wrapped present. It shows what it does, why she made it, and a before and after. I keep it or I don't.

![Knitmas shows a gift: posts written my way, with the same made-up post before and after](docs/images/gift.png)

### 3. When the form is due, she already knows the answers
Each time Claude finishes something, it can hand her one true fact. When I need the form, she writes it from those facts, counts every limit, and leaves a gap where only I know the answer.

I tried it on this hackathon's own form. Claude gave her 16 facts, and she had 6 of 7 answers ready in about 12 seconds. The one she left empty was the link to a post I hadn't made yet.

![Form answers for this hackathon: the demo link filled in, the post link left empty and marked, and a written answer for the judges](docs/images/form.png)

I still read them, change what I want, and send the form myself.

### 4. If I hate a tool, I pull the thread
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
- **Answers from her tools.** Each patch on her sweater is a small tested program, like this one that turns any time into Nigeria time.
- **Messages me on Telegram** every morning: the present, new hackathons, and what is due.
- **Finds hackathons** each night, and checks my ideas against their rules.
- **Keeps the list** of what is left to do. Claude ticks things off as they get done.

![A patch on the sweater answers a question about time zones](docs/images/use.png)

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
- Claude decides when to hand her a fact, so it can miss some. I can add them on her page.
- The AI also writes the tests, so a wrong idea can pass. That is why the thread exists.
- She uses Gemini's free tier, so don't tell her secrets.

The public page uses made-up diaries. My own copy is private, so three pictures here show my real notes, gift and answers in a local copy of the page.

## Read more
[How it works in detail](docs/HOW-IT-WORKS.md) · [Run your own](docs/SETUP.md) · [Design](DESIGN.md)

Made with plain Python, HTML, CSS and JavaScript, with no packages to install. The code was written with Claude Code, with a design clean-up in Antigravity. Fonts: Atkinson Hyperlegible and Mountains of Christmas, both under open licences.

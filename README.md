# Knitmas

> I build alone at home. Every night, my AI grandma knits me a new tool. If I hate it, I pull the thread.

Knitmas is a personal agent that looks like an ugly Christmas sweater with a grandma in it. Ask her the same kind of thing twice and she notices. Overnight she writes a small program that does it, tests it, and sews it on as a patch. In the morning there's a present on the sweater.

Don't like it? Grab the loose thread and pull. Her **whole computer** goes back to how it was before that patch.

She gets uglier as she gets more useful.

**[Pull a thread yourself](https://knitmas-bwo3s.sprites.app)**, no login. Judging? [Start here](https://knitmas-bwo3s.sprites.app/judges).

## What you can do
| | |
|---|---|
| **Ask** | If a patch covers it, she runs the patch. If not, she answers in her head and says so: "In my head, so check it" |
| **"Knit me a tool that…"** | Plans, tests, writes and sews on a new patch, usually in under half a minute |
| **Look at a patch** | What it does, the examples it passed, and the real code |
| **Pull the thread** | Drag it or press it. That patch and everything knitted after it come off, like real knitting |
| **Pattern book** | Every patch she ever made. Knit one again without any AI |
| **Talk** | She listens, and she can speak |

**She hunts hackathons.** Every night she reads the open lists on Devpost and Devfolio, and X too if you connect a search service, and keeps the ones that weren't there before. A patch can read that list, so "show me new online ones with cash" is something she can knit.

**She checks ideas, harshly.** Give her an idea and a link to the event, or paste the rules. She reads the page, searches GitHub and Hacker News, and marks eight things pass, fail or not yet. The model may only point at words. Plain code checks that those words are really on the page or in your idea, and gives the mark. No proof means "not yet". One mark she can never give alone: whether a real person likes it.

**She writes your form answers.** Paste a submission form's questions, and she answers them from your project notes. Plain code counts the letters against each limit and flags every number and link that isn't in your notes. What she doesn't know, she leaves empty and asks you for. She can still put your facts badly, so read the answers. She never sends a form.

**She knows what's left.** Ask "what is remaining?" and she lists it for each project: unfinished answers, your own list, and three things people forget. If two projects are due within a week, she asks which one you'll drop.

**She learns how you like your writing.** Correct a draft in Claude Code or Antigravity ("it's too long", "praise first") and she can knit a recipe from it overnight. Each rule shows the words you said. Open the present, and the next draft can follow it from the start. Pull the thread and it is gone.

**She can write to you on Telegram.** One message in the morning: what she knitted, new hackathons, what is due within two days, and what is left on projects due within four. She answers one person only, and you can ask her things there too.

**Your coding agent can tell her things.** Connect Claude Code or Antigravity, and when you ask it for a small job, it leaves her a one-line note. Ask twice, and she may knit a tool for it that night. The agent can also use her tools, see what is left on your projects and tick things off, and it must ask you before it pulls a thread. See [Connect your agent](#connect-your-agent).

## Why it runs on two Sprites
An agent that writes its own tools will sooner or later write a bad one. So the part that thinks and the part that runs the tools are different computers.

| | The face | The body |
|---|---|---|
| Does | The page, thinking, your notes, her diary | Runs the patches |
| Services | Gemini, Deepgram, Box, Pinecone, X search, Telegram | None. No connector lets it in |
| Internet | Yes | None |
| Runs code an AI wrote | Never | Yes, locked in |
| Pulling the thread | Untouched, so your notes survive | Goes back to a checkpoint |

Before each patch is sewn on, the body takes a Sprite checkpoint of itself. Pulling a thread restores it. The page waits until the body has restarted and reports exactly the right patches, and the timer you see is that real time. In our runs it took about 6 to 8 seconds.

**Why not just delete the file?** A program can leave things behind that you don't know about. Going back undoes all of it.

### The public copy
Strangers get a third Sprite with no services, no internet and nobody's notes. The page and the patches share it on purpose: pull the thread and the server behind the page goes back in time too, while your browser waits for it.

It can't think, so it may ask the face for one thing: a night's work on one of four made-up diaries, by number. Visitors press buttons and never type, so there is nothing to inject. One visitor holds the wool at a time, for 90 seconds after their last press. The code is in [public/](public/).

## The connectors
No service key is ever on a Sprite. Fly adds it on the way out.

| Connector | What it does here |
|---|---|
| **Gemini** | Understands requests, plans patches, writes the examples and the code |
| **Pinecone** | Finds patterns and diary entries by meaning, once there are more than a handful |
| **Box** | Her reading pile. Drop a text file in the folder and ask about it |
| **Deepgram** | Her ears and her voice |
| **DataXAPI** (optional) | Searches X for new hackathons |
| **Telegram**, as a custom API (optional) | Her morning message, and answers to one person |

## How she knows a patch works
1. The model writes three examples with expected answers **before** any code exists.
2. It then writes the code, without being shown those examples.
3. The body runs the code on them. **Plain rules mark the result, not the AI** ([marking.py](face/marking.py)): every run must have the right shape, all three answers must match, and she can't say the same sentence for different answers.
4. If a patch remembers things, it also has to read back the notes it wrote itself, an hour later, and asking a question must never change them.
5. On a fail she tries again with the errors in front of her, then once more with fresh examples. After three fails she says so and adds nothing.

## What she can't do
- Read event pages on Devpost. They refuse her, so you paste the rules in. The public list of open hackathons does work.
- Prove an idea is new. She only sees GitHub and Hacker News.
- The AI writes the examples too, so a wrong idea can pass its own test. That's why every patch shows its examples and its code, and why the thread exists.
- Patches have no internet, so no weather and no live prices.
- She reads the diary at 02:00 and makes at most one patch a night.
- She uses Gemini's free tier. Google may use what is sent there, so don't tell her secrets.

## What the lock has been tested against
[tests/nasty.py](tests/nasty.py) sews on a patch that means harm. It could not delete the saves, become admin, read the worker's code, reach the internet or the services, or touch other patches. Endless loops, memory hogs, fork bombs and floods of output are stopped. It *can* leave files on the body's disk. Pulling its thread removes them.

The public page knits at most 60 nights a day, to leave some of the free AI allowance for real life. After that she brings a patch she made earlier and says so.

## Run your own
You need the [Fly CLI](https://fly.io/docs/flyctl/install/), two Sprites, and connectors for the four services.

1. Create two Sprites and deny all outgoing internet on the second.
2. Create the connectors. In each one, allow **only** the first Sprite's name. Blocking the internet does not block connectors, so this step is the real lock.
3. In Pinecone, create an index named `knitmas` with the hosted `multilingual-e5-large` model and the field `text`. In Box, create a folder.
4. Put the connector ids in `.env`. These are ids, not keys:
   ```
   KNIT_GEMINI=...
   KNIT_DEEPGRAM=...
   KNIT_PINECONE=...
   KNIT_BOX=...
   KNIT_BOX_FOLDER=...
   ```
5. Deploy: `FACE=<first> BODY=<second> ./deploy.sh`
6. Give her a bedtime:
   ```
   fly sprites automations create -s <first> night-knitting --cron "0 2 * * *" --timezone Africa/Lagos \
     --exec -- curl -fsS -m 280 -H "X-Knitmas: 1" -d "{}" http://127.0.0.1:8080/api/night
   ```

The first Sprite's address asks for your Fly login. Keep it that way: there is no other lock on the page.

### Telegram (optional)
1. Make a bot with @BotFather. Add a custom API connector: address `https://api.telegram.org`, authentication "URL path", template `/bot{token}`, only the first Sprite allowed. Paste the bot's token there and nowhere else.
2. Put the connector's id in `.env` as `KNIT_TELEGRAM` and deploy again.
3. Press Start on your bot. On the first Sprite, post `{}` to `/api/phone` to see who pressed it, then post `{"chat": <your number>}`. All posts need the `X-Knitmas: 1` header.
4. Give her a morning: the same command as her bedtime, with `/api/morning` and the time you wake up.

That sends messages only. To let her hear you, open one small door:
```
fly sprites services register <first> doorbell --port 8081
fly sprites config update <first> --public-service doorbell
```
Then post `{"chat": <your number>, "door": "<the doorbell's address>"}` to `/api/phone`. The door is the only public thing on that Sprite. It refuses anyone without a secret that Telegram was given, then ignores everyone but you.

### Connect your agent
[agent/knitmas_mcp.py](agent/knitmas_mcp.py) runs on your own computer and uses your Fly login, so her page stays private and there is no key to copy.

- **Claude Code:** `claude mcp add --scope user knitmas -- python /full/path/to/agent/knitmas_mcp.py`
- **Antigravity:** in `~/.gemini/config/mcp_config.json`, add `{"mcpServers": {"knitmas": {"command": "python", "args": ["/full/path/to/agent/knitmas_mcp.py"]}}}`

This does not let her read your chats. She gets only the short line the agent writes, and the agent decides when to write one, so it can miss some. Anything that looks like a key or a password is refused before it leaves your computer, but no filter catches everything.

### Let her learn from your chats (optional)
[agent/watch.py](agent/watch.py) reads your own new messages from the files Claude Code and Antigravity keep on your computer. It is off until you list a folder:

1. `python agent/watch.py add <project folder>` for each project she may learn from. Set `KNIT_WORK` to the folder that holds them.
2. `python agent/watch.py try 7` shows what she would be told about the last 7 days. It sends nothing.
3. Run `python agent/watch.py run` every hour with your computer's scheduler.

What goes where:
- Your messages from the listed folders go to Claude, through your own Claude Code login, to be turned into notes. That includes the ones you typed in Antigravity. Things that look like keys are hidden first.
- Only the notes go to her: small jobs in general words, and rules about writing with up to 12 of your own words each. A program checks that those words are really yours, and drops a rule that seems to name someone.
- A message is skipped when its folder isn't clear, or when the chat also touched something you didn't list. No filter catches everything, so `~/.knitmas/sent.json` keeps a copy of every note.

Tests: the `tests/test_*.py` files run anywhere. `tests/live.py` and `tests/nasty.py` run on the first Sprite, against a real body.

For the public copy: create a third Sprite, deny all its outgoing internet, run `OPEN=<third> ./deploy.sh public`, then make its address public.

## Made with
Python's standard library, one HTML page, plain CSS and JavaScript. No packages to install. The code was written with Claude Code, with a design clean-up in Antigravity. The design is in [DESIGN.md](DESIGN.md).

Fonts: Atkinson Hyperlegible and Mountains of Christmas, both under open licences.

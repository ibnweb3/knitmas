# How Knitmas works

The short version is in the [README](../README.md). To run your own, see [SETUP.md](SETUP.md).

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

**She writes your form answers.** While you build, your coding agent hands her one true fact each time something is finished. Give her a form's questions, on her page or through your agent, and she answers from those facts. Plain code counts the letters against each limit and flags every number and link that isn't in your notes. What she doesn't know, she leaves empty and asks you for. She can still put your facts badly, so read the answers. She never sends a form.

**She knows what's left.** Ask "what is remaining?" and she lists it for each project: unfinished answers, your own list, and three things people forget. If two projects are due within a week, she asks which one you'll drop.

**She learns how you like your writing.** Correct a draft in Claude Code or Antigravity ("it's too long", "praise first") and she can knit a recipe from it overnight. Each rule shows the words you said. Open the present, and the next draft can follow it from the start. Pull the thread and it is gone.

**She can write to you on Telegram.** One message in the morning: what she knitted, new hackathons, what is due within two days, and what is left on projects due within four. She answers one person only, and you can ask her things there too.

**Your coding agent can tell her things.** Connect Claude Code or Antigravity, and when you ask it for a small job, it leaves her a one-line note. Ask twice, and she may knit a tool for it that night. The agent can also use her tools, see what is left on your projects and tick things off, and it must ask you before it pulls a thread. See [Connect your agent](SETUP.md#connect-your-agent).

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

It can't think, so it may ask the face for one thing: a night's work on one of four made-up diaries, by number. Visitors press buttons and never type, so there is nothing to inject. One visitor holds the wool at a time, for 90 seconds after their last press. The code is in [public/](../public/).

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
3. The body runs the code on them. **Plain rules mark the result, not the AI** ([marking.py](../face/marking.py)): every run must have the right shape, all three answers must match, and she can't say the same sentence for different answers.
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
[tests/nasty.py](../tests/nasty.py) sews on a patch that means harm. It could not delete the saves, become admin, read the worker's code, reach the internet or the services, or touch other patches. Endless loops, memory hogs, fork bombs and floods of output are stopped. It *can* leave files on the body's disk. Pulling its thread removes them.

The public page knits at most 60 nights a day, to leave some of the free AI allowance for real life. After that she brings a patch she made earlier and says so.

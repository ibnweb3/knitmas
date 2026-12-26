# Knitmas: design

> I build alone at home. Every night, my AI grandma knits me a new tool. If I hate it, I pull the thread.

Every choice below has to serve that line. If a feature doesn't, it is cut.

## 1. Who it is for
Someone who builds for hackathons alone, at home, most days. Their deadlines come in four time zones, they do the same small sums again and again, and nobody tells them to stand up.

**What a stranger should say after 10 seconds:** "It's a grandma who knits you tools, and you can unravel them."

## 2. Who she is
An AI grandma who looks like an ugly Christmas sweater. She makes you things you didn't ask for, and she's proud of them.

- Warm, brief, a bit pushy. One or two short sentences at a time. No pet names.
- Teases the situation, never the person.
- Admits failure plainly.
- Never says a patch works before it has been tested.

| Moment | What she says |
|---|---|
| Nothing knitted yet | "I'm a bit bare. Ask me for something." |
| No patch for it | "I did that one in my head, so check it." |
| Knitting | "Needles out. Give me a moment." |
| Finished | "There. Try it on." |
| Morning present | "I made you something last night." |
| Quiet night | "You didn't repeat yourself, so I rested my hands." |
| Thread pulled | "Fine. I never liked that one either." |

## 3. A day with her
**Daytime.** You type or talk.
- She has a patch for it: she runs the patch and answers.
- She has none: the model answers directly, and the answer is marked **"in my head"**. The request goes in her diary.
- You say "knit me…": she makes the patch right away.

**Night, 02:00.** She reads the diary and looks for something you asked at least twice without a patch. She knits **one** patch for it. If nothing repeated, she knits nothing and says so.

**Morning.** A wrapped present sits on her chest. You unwrap it, see what it does and an example it passed, then keep it or pull the thread. It is never used before you unwrap it.

**Any time.** Pull the thread on any patch. Everything knitted after it comes off too, and she lists those patches before you confirm.

## 4. The page
One page. The sweater is the interface. The thread hanging from the hem is the biggest thing you can grab.

- **Patch card:** what it does, when it was knitted, who asked for it, the examples it passed, **the real code**, and "Pull this thread".
- **On a phone:** sweater on top, answer under it, ask box fixed at the bottom.

### The look: tacky on purpose, readable by force
| Use | Colour |
|---|---|
| Sweater red | `#C4122F` |
| Sweater green | `#0B6B3A` |
| Mustard, for trim and lights | `#F2B705` |
| Shocking pink, for patches | `#FF4FA3` |
| Paper, behind all text | `#FFF6E0` |
| Ink, for all text | `#1B2A22` |

- Flat colours and visible stitches. No gradients, glass or glow.
- Title: Mountains of Christmas. Everything you need to read: Atkinson Hyperlegible.
- The sweater is drawn in code (SVG), so patches really go on and come off.

**She gets uglier as she gets more useful.** Bare at 0 patches, lights at 1, tinsel cuffs at 2, a googly reindeer at 3, pom-poms at 4, one sleeve too long at 5.

### Movement
- **Knitting:** each stage lights up only when the real work behind it finishes.
- **Unravelling:** the yarn runs until the computer reports it is back. **The timer on screen is the real time.**
- Everything else is 200 ms or less. **Calm down** stops all movement, and is already on for devices that ask for less motion.

### Must-haves
- Everything works by keyboard. Dragging the thread always has a button that does the same.
- Everything she says is written down. Sound starts off. Colour is never the only signal.

## 5. How it works
```
        you
         |
  +------v---------------------+          +-------------------------+
  | the face (Sprite 1)        |  asks    | the body (Sprite 2)     |
  | the page, voice, thinking  |--------->| runs the patches        |
  | your notes and her diary   |<---------| saves and undoes itself |
  | CAN use the four services  |  answer  | no services, no internet|
  | NEVER runs a patch         |          | holds no notes          |
  +------+---------------------+          +-------------------------+
         |
  Gemini, Deepgram, Box, Pinecone  (Fly holds the keys, not the Sprites)
```

| Service | Its real job |
|---|---|
| Gemini | Understands the request, writes the patch |
| Deepgram | Hears you and speaks |
| Box | Her reading pile: text files you drop in one folder |
| Pinecone | Finds a patch by meaning, and spots two differently worded requests that want the same thing |

Python standard library only, plus one HTML page with plain CSS and JavaScript.

### The rule every patch follows
One small Python program. One JSON object in, one out:
```
in:   {"request": {...}, "now": "2026-12-28T09:00:00+01:00", "notes": {...}, "deadlines": [...]}
out:  {"answer": {...}, "say": "...", "notes": {...}}
```

### Knitting
1. Plan the patch: its inputs, its answer, what it must remember.
2. Write three examples with expected answers, **without seeing the code**.
3. Write the code.
4. The body runs the examples. Plain code marks them, not the AI.
5. A patch that remembers things must also read back its own notes, an hour later.
6. A fail: try again with a second model and the errors. Then once more with fresh examples. Then stop and say so.
7. A pass: the body **saves itself**, then the patch is stitched on.

**Passing means:** every example runs and gives the right shape, all three answers match, and she doesn't say the same sentence for different answers.

**Known weakness:** the AI also writes the examples, so they can be wrong too. That's why you see one before you keep a present.

### Pulling the thread
1. The face lists every patch that will come off.
2. The body goes back to the save made **before** the chosen patch.
3. The connection drops while it does. The face waits, reconnects, and checks which patches are really there and that the rest are unchanged.
4. Only then does the page show the result.

Notes and diary live on the face, so they survive. The pattern does too, so a patch can be knitted again.

**Why not just delete the file?** A program an AI wrote can do more than sit there. A stitched patch can leave files behind and fill the disk, and no lock is perfect. Going back to a save undoes all of it without having to know what it did.

## 6. Safety
- The body has no services and no internet. Blocking the internet alone does **not** block Fly's connectors; the connector's own access rule does. Check both.
- Patches run as a throwaway user with limits on time, memory and processes, and no way to reach the saves.
- The private page is behind a Fly.io login.
- Google may use what is sent on its free tier to improve its products, so the page says: don't tell her secrets.

## The public copy
| Choice | Why |
|---|---|
| A third Sprite with no services and no internet | A stranger can never reach real notes or connectors |
| Page and patches on the same Sprite | The visitor sees the page itself go back in time |
| Buttons only, no typing | Nothing to inject, and nobody can use up the AI allowance with long requests |
| The face lends its thinking by diary number, through one small service | The public Sprite can ask for nothing else |
| New patterns are tried on at the public Sprite | They never run beside the real patches |
| One visitor at a time, 90 seconds after the last press, with a signed ticket | A visitor keeps their turn even though the server forgets them when it goes back |
| The next visitor gets her starting three patches back | Everyone sees the same beginning |
| Every update takes all patches off first | Old saves hold old code |

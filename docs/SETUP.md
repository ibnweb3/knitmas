# Run your own Knitmas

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

## Telegram (optional)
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

## Connect your agent
[agent/knitmas_mcp.py](../agent/knitmas_mcp.py) runs on your own computer and uses your Fly login, so her page stays private and there is no key to copy.

- **Claude Code:** `claude mcp add --scope user knitmas -- python /full/path/to/agent/knitmas_mcp.py`
- **Antigravity:** in `~/.gemini/config/mcp_config.json`, add `{"mcpServers": {"knitmas": {"command": "python", "args": ["/full/path/to/agent/knitmas_mcp.py"]}}}`

This does not let her read your chats. She gets only the short line the agent writes, and the agent decides when to write one, so it can miss some. Anything that looks like a key or a password is refused before it leaves your computer, but no filter catches everything.

## Let her learn from your chats (optional)
[agent/watch.py](../agent/watch.py) reads your own new messages from the files Claude Code and Antigravity keep on your computer. It is off until you list a folder:

1. `python agent/watch.py add <project folder>` for each project she may learn from. Set `KNIT_WORK` to the folder that holds them.
2. `python agent/watch.py try 7` shows what she would be told about the last 7 days. It sends nothing.
3. Run `python agent/watch.py run` every hour with your computer's scheduler.

What goes where:
- Your messages from the listed folders go to Claude, through your own Claude Code login, to be turned into notes. That includes the ones you typed in Antigravity. Things that look like keys are hidden first.
- Only the notes go to her: small jobs in general words, and rules about writing with up to 12 of your own words each. A program checks that those words are really yours, and drops a rule that seems to name someone.
- A message is skipped when its folder isn't clear, or when the chat also touched something you didn't list. No filter catches everything, so `~/.knitmas/sent.json` keeps a copy of every note.

Tests: the `tests/test_*.py` files run anywhere. `tests/live.py` and `tests/nasty.py` run on the first Sprite, against a real body.

For the public copy: create a third Sprite, deny all its outgoing internet, run `OPEN=<third> ./deploy.sh public`, then make its address public.

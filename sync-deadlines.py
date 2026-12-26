"""Copy my hackathon deadlines from my own tracker into her memory. Only reads the tracker.

    python sync-deadlines.py [page port, 8080 by default]
"""
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
TRACKER = Path(os.environ.get("TRACKER", HERE.parent.parent / "HackathonTracker"))
FACE, PORT = os.environ.get("FACE", "purl-face"), sys.argv[1] if len(sys.argv) > 1 else "8080"
WAT = timezone(timedelta(hours=1))

text = (TRACKER / "data.js").read_text(encoding="utf-8")
rows = [(h["id"], h["name"], h["deadline"]) for h in json.loads(text[text.index("["):text.rindex("]") + 1])]
with sqlite3.connect(f"file:{(TRACKER / 'hackathons.db').as_posix()}?mode=ro", uri=True) as tracker:
    rows += tracker.execute("SELECT id, name, deadline FROM custom_hackathons").fetchall()
    finished = {row[0] for row in tracker.execute("SELECT id FROM hackathons WHERE status IN ('skipped', 'submitted')")}

# The tracker keeps days, not times, so assume the end of that day here. Exact times go in the extra file.
found, undated = {}, 0
for hackathon, name, day in rows:
    try:
        due = datetime.fromisoformat(day[:10]).replace(hour=23, minute=59, tzinfo=WAT)
    except ValueError:
        undated += 1
        continue
    if hackathon not in finished and due > datetime.now(WAT):
        found[name] = due.isoformat()
extra = HERE / "extra-deadlines.json"
if extra.exists():
    found |= {row["name"]: row["due"] for row in json.loads(extra.read_text(encoding="utf-8"))}

body = json.dumps({"deadlines": [{"name": name, "due": due} for name, due in found.items()]})
fly = os.environ.get("FLY") or shutil.which("fly") or str(Path.home() / ".fly/bin/fly")
done = subprocess.run([fly, "sprites", "exec", "-s", FACE, "--", "curl", "-fsS", "-H", "X-Knitmas: 1",
                       "-d", "@-", f"http://127.0.0.1:{PORT}/api/deadlines"], input=body.encode(), capture_output=True)
print((done.stdout or done.stderr).decode().strip(), f"sent. {undated} left out because the tracker has no date for them.")
sys.exit(done.returncode)

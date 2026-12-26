"""The body: the computer that wears the patches.

It runs small programs an AI wrote, so it is built to be ruined and put back.
It has no internet, no services and none of your notes. Before every new patch
it saves the whole computer; pulling a thread goes back to one of those saves.
"""
import hashlib
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOME = Path(os.environ.get("KNIT_HOME", "/srv/knitmas"))
SWEATER = HOME / "sweater"      # stitched patches; a running patch may write here
BASKET = HOME / "basket"        # patches being tried on; nothing may write here
SAVER = "/.sprite/bin/sprite-env"

SECONDS = 6
MAX_OUTPUT = 64 * 1024
MAX_CODE = 40 * 1024
PATCH_ID = re.compile(r"[a-z0-9]{6,32}")

BOOT = secrets.token_hex(8)     # new after every restart, so the face can see one
STARTED = time.monotonic()
one_at_a_time = threading.Lock()
undo_problem = None


class Refused(Exception):
    pass


def jail(unit, writable):
    """The command line that locks a patch in before Python even starts."""
    rules = {
        "DynamicUser": "yes",
        "PrivateNetwork": "yes",
        "PrivateTmp": "yes",
        "PrivateDevices": "yes",
        "ProtectSystem": "strict",
        "ProtectHome": "yes",
        "ProtectProc": "invisible",
        "NoNewPrivileges": "yes",
        "RestrictSUIDSGID": "yes",
        "CapabilityBoundingSet": "",
        "InaccessiblePaths": "-/.sprite -/opt",
        "MemoryMax": "200M",
        "MemorySwapMax": "0",
        "TasksMax": "32",
        "RuntimeMaxSec": str(SECONDS),
        "KillSignal": "SIGKILL",
        "TimeoutStopSec": "1",
    }
    if writable:
        rules["ReadWritePaths"] = str(SWEATER)
    return ["sudo", "systemd-run", "--quiet", "--pipe", "--wait", "--collect", f"--unit={unit}",
            *(f"--property={key}={value}" for key, value in rules.items())]


def run(program, given, writable=False):
    """Run one patch once. Always returns a dict; never raises for a bad patch."""
    unit = f"knit-{secrets.token_hex(6)}"
    began = time.monotonic()
    process = subprocess.Popen(
        [*jail(unit, writable), "/usr/bin/python3", "-I", "-B", str(program)],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    complaints = []
    reader = threading.Thread(target=lambda: complaints.append(process.stderr.read(MAX_OUTPUT)), daemon=True)
    reader.start()

    def feed():
        try:
            process.stdin.write(json.dumps(given).encode())
            process.stdin.close()
        except OSError:
            pass  # the patch stopped before reading its input
    threading.Thread(target=feed, daemon=True).start()

    printed = process.stdout.read(MAX_OUTPUT + 1)
    too_much = len(printed) > MAX_OUTPUT
    if too_much:
        subprocess.run(["sudo", "systemctl", "kill", "-s", "KILL", unit], capture_output=True)
    process.stdout.close()
    try:
        code = process.wait(SECONDS + 10)
    except subprocess.TimeoutExpired:
        subprocess.run(["sudo", "systemctl", "kill", "-s", "KILL", unit], capture_output=True)
        process.kill()
        code = process.wait()
    reader.join(2)
    took = round(time.monotonic() - began, 2)

    if too_much:
        return {"ok": False, "why": "it printed far too much", "took": took}
    if code != 0:
        last = (complaints[0] if complaints else b"").decode(errors="replace").strip()[-900:]
        if took >= SECONDS:
            last = f"it was still going after {SECONDS} seconds"
        return {"ok": False, "why": last or f"it stopped with code {code}", "took": took}
    try:
        out = json.loads(printed)
    except ValueError:
        return {"ok": False, "why": "it didn't print one JSON object: " + printed.decode(errors="replace")[:200], "took": took}
    return {"ok": True, "out": out, "took": took}


def fingerprint(path):
    """Hash a patch without trusting it: another patch may have swapped it for a link or a pipe."""
    try:
        handle = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except OSError:
        return None
    with os.fdopen(handle, "rb") as file:
        if not stat.S_ISREG(os.fstat(handle).st_mode):
            return None
        return hashlib.sha256(file.read(MAX_CODE + 1)).hexdigest()


def wearing():
    """What is really on the sweater right now, read from the disk every time."""
    found = {}
    for place in SWEATER.iterdir():
        if PATCH_ID.fullmatch(place.name):
            found[place.name] = fingerprint(place / "patch.py")
    return found


def save():
    """Save this whole computer and return the save's name, such as "v12"."""
    done = subprocess.run([SAVER, "checkpoint", "create"], capture_output=True, text=True, timeout=90)
    try:
        return json.loads(done.stdout)["drives"][0]["local_id"]
    except (ValueError, KeyError, IndexError, TypeError):
        raise Refused("I couldn't save the computer first, so I changed nothing.") from None


def check_id(value):
    if not isinstance(value, str) or not PATCH_ID.fullmatch(value):
        raise Refused("That isn't a patch.")
    return value


def check_code(value):
    if not isinstance(value, str) or not value.strip() or len(value.encode()) > MAX_CODE:
        raise Refused("That pattern is empty or far too long.")
    return value


def try_on(body):
    """Run a new pattern on its examples. Nothing it does can stay."""
    code = check_code(body.get("code"))
    examples = body.get("examples")
    if not isinstance(examples, list) or not 1 <= len(examples) <= 5:
        raise Refused("I need between one and five examples.")
    place = BASKET / secrets.token_hex(8)
    place.mkdir()
    try:
        (place / "patch.py").write_text(code, encoding="utf-8")
        return {"runs": [run(place / "patch.py", example) for example in examples]}
    finally:
        shutil.rmtree(place, ignore_errors=True)


def stitch(body):
    """Save first, then add the patch. In that order, or the thread leads nowhere."""
    patch, code = check_id(body.get("id")), check_code(body.get("code"))
    if (SWEATER / patch).exists() or (SWEATER / patch).is_symlink():
        raise Refused("I'm already wearing that one.")
    name = save()
    place = SWEATER / patch
    place.mkdir()
    (place / "patch.py").write_text(code, encoding="utf-8")
    os.sync()
    if isinstance(body.get("keep"), list):
        drop_saves({name, *body["keep"]})
    return {"save": name, "print": fingerprint(place / "patch.py")}


def drop_saves(keep):
    """Remove saves no thread leads to any more. Only the public copy asks for this."""
    listed = subprocess.run([SAVER, "checkpoint", "list"], capture_output=True, text=True, timeout=30)
    try:
        names = [entry["local_id"] for entry in json.loads(listed.stdout)["checkpoints"]]
    except (ValueError, KeyError, TypeError):
        return
    for name in names:
        if name not in keep:
            subprocess.run([SAVER, "checkpoint", "delete", name], capture_output=True, timeout=30)


def use(body):
    patch = check_id(body.get("id"))
    program = SWEATER / patch / "patch.py"
    seen = fingerprint(program)
    if seen is None or seen != body.get("print"):
        return {"ok": False, "damaged": True, "why": "that patch is missing or has been changed"}
    return run(program, body.get("given", {}), writable=True)


def unravel(body):
    """Go back to a save. This program is stopped and started again by it."""
    global undo_problem
    name = body.get("save")
    if not isinstance(name, str) or not re.fullmatch(r"v\d{1,6}", name):
        raise Refused("That isn't one of my saves.")
    undo_problem = None

    def go_back():
        global undo_problem
        time.sleep(0.3)  # let the answer leave first
        done = subprocess.run([SAVER, "checkpoint", "restore", name], capture_output=True, text=True)
        if done.returncode != 0:
            undo_problem = (done.stderr or done.stdout).strip()[-300:] or "the restore was refused"
    threading.Thread(target=go_back, daemon=True).start()
    return {"started": True, "boot": BOOT}


JOBS = {"/try": try_on, "/stitch": stitch, "/use": use, "/unravel": unravel}


class Door(BaseHTTPRequestHandler):
    def answer(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path != "/wearing":
            return self.answer(404, {"error": "Nothing here."})
        self.answer(200, {"boot": BOOT, "up": round(time.monotonic() - STARTED, 1),
                          "wearing": wearing(), "undo_problem": undo_problem})

    def do_POST(self):
        job = JOBS.get(self.path)
        if not job:
            return self.answer(404, {"error": "Nothing here."})
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if size > 1_000_000:
                raise Refused("That is too big for me.")
            body = json.loads(self.rfile.read(size) or b"{}")
            if not isinstance(body, dict):
                raise Refused("I didn't understand that.")
            with one_at_a_time:
                self.answer(200, job(body))
        except (Refused, ValueError) as error:
            self.answer(400, {"error": str(error)})
        except (OSError, subprocess.SubprocessError) as error:
            self.answer(500, {"error": f"Something is wrong with this computer: {error}"})

    def log_message(self, *_):
        pass


if __name__ == "__main__":
    BASKET.mkdir(parents=True, exist_ok=True)
    SWEATER.mkdir(parents=True, exist_ok=True)
    SWEATER.chmod(0o777)
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "8080"))), Door).serve_forever()

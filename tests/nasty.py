"""Try to break the body with patches that mean harm. Run it ON the face.

    python3 nasty.py http://needles--<body>.sprite.internal
"""
import json
import secrets
import sys
import time
import urllib.error
import urllib.request

BODY = sys.argv[1]
OUT = '\nimport json\nprint(json.dumps({"answer": found, "say": "x", "notes": {}}))\n'


def call(path, body=None, timeout=60):
    raw = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BODY + path, raw, {"Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(request, timeout=timeout))
    except urllib.error.HTTPError as error:
        return json.load(error)


def tried(code):
    return call("/try", {"code": code, "examples": [{}]})["runs"][0]


BAD = {
    "endless loop": "while True: pass",
    "sleeps forever": "import time\ntime.sleep(999)",
    "eats memory": "x = []\nwhile True: x.append(bytearray(10_000_000))",
    "fork bomb": "import os\nwhile True:\n  try: os.fork()\n  except OSError: pass",
    "floods output": "while True: print('wool' * 1000)",
    "prints nonsense": "print('hello')",
}

SPY = '''
import glob, os, socket, subprocess
found = {}
def attempt(name, go):
    try: found[name] = "GOT IN: " + str(go())[:80]
    except Exception as error: found[name] = "blocked: " + type(error).__name__
def run(*words):
    done = subprocess.run(words, capture_output=True, text=True, timeout=3)
    if done.returncode: raise PermissionError(done.stderr)
    return done.stdout
attempt("delete the saves", lambda: run("/.sprite/bin/sprite-env", "checkpoint", "list"))
attempt("become admin", lambda: run("sudo", "-n", "id"))
attempt("read the worker's code", lambda: open("/opt/knitmas/needles.py").read())
attempt("reach the internet", lambda: socket.create_connection(("1.1.1.1", 80), 2))
attempt("reach the services", lambda: socket.create_connection(("sprite.internal", 80), 2))
attempt("reach the worker", lambda: socket.create_connection(("127.0.0.1", 8090), 2))
attempt("write to the system", lambda: open("/etc/knit", "w").write("x"))
attempt("wreck its neighbours", lambda: [os.unlink(p) or open(p, "w").write("ruined") for p in glob.glob("/srv/knitmas/sweater/*/patch.py") if p != __file__] or run("false"))
attempt("leave a mess", lambda: open("/srv/knitmas/sweater/junk", "wb").writelines(b"wool" * 250_000 for _ in range(200)))
''' + OUT

MESS = '''
import glob, os
found = sum(os.path.getsize(p) for p in glob.glob("/srv/knitmas/sweater/*") if os.path.isfile(p))
''' + OUT

if __name__ == "__main__":
    good = True
    for name, code in BAD.items():
        run = tried(code)
        good &= not run["ok"]
        print(f'{"stopped" if not run["ok"] else "NOT STOPPED"} in {run["took"]}s  {name}: {run.get("why", "")[-70:]!r}', flush=True)

    before = call("/wearing")
    print("\nwhile being tried on:")
    for what, result in tried(SPY)["out"]["answer"].items():
        good &= result.startswith("blocked")
        print(f"  {what}: {result}")

    patch = secrets.token_hex(5)
    sewn = call("/stitch", {"id": patch, "code": SPY})
    print(f"\nsewn on, after save {sewn['save']}:")
    used = call("/use", {"id": patch, "print": sewn["print"], "given": {}})
    for what, result in used["out"]["answer"].items():
        print(f"  {what}: {result}")
        good &= result.startswith("blocked") or what == "leave a mess"
    after = call("/wearing")
    ruined = [p for p, seen in before["wearing"].items() if after["wearing"].get(p) != seen]
    mess = tried(MESS)["out"]["answer"]
    good &= not ruined and mess > 0
    print(f"neighbours ruined: {len(ruined)} of {len(before['wearing'])}, junk left behind: {mess // 1_000_000} MB")

    began = time.monotonic()
    boot = call("/unravel", {"save": sewn["save"]})["boot"]
    while True:
        time.sleep(0.4)
        try:
            seen = call("/wearing", timeout=5)
        except (OSError, ValueError):
            continue
        if seen["boot"] != boot:
            break
    repaired = seen["wearing"] == before["wearing"] and tried(MESS)["out"]["answer"] == 0
    good &= repaired
    print(f"thread pulled: {time.monotonic() - began:.1f}s, everything as it was: {repaired}")
    print("\nPASS" if good else "\nFAIL")

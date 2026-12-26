"""Try the running copy for real. Run it ON the face, against a copy with its own memory:

    python3 live.py http://localhost:8090 "knit me ..." "a question" "!unravel" "!night"
"""
import json
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1]


def call(path, body=None):
    raw = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BASE + path, raw, {"X-Knitmas": "1", "Content-Type": "application/json"})
    try:
        return json.load(urllib.request.urlopen(request, timeout=300))
    except urllib.error.HTTPError as error:
        return json.load(error)


def watch(reply):
    while isinstance(reply.get("job"), dict) and not reply["job"]["done"]:
        time.sleep(0.5)
        reply = call("/api/job")
    return reply


def brief(reply):
    job = reply.get("job")
    if not job:
        return json.dumps(reply, ensure_ascii=False)
    stages = " ".join(f'{s["key"]}={s["seconds"]}' for s in job["stages"])
    return f'{job["kind"]} {job["seconds"]}s tries={job["tries"]} [{stages}] {job["error"] or json.dumps(job["result"], ensure_ascii=False)}'


if __name__ == "__main__":
    for step in sys.argv[2:]:
        worn = call("/api/state")["worn"]
        if step == "!unravel":        # pull the newest thread
            reply = watch(call("/api/unravel", {"patch": worn[-1]}))
        elif step == "!all":          # pull the oldest one, so everything comes off
            reply = watch(call("/api/unravel", {"patch": worn[0]}))
        elif step == "!night":
            reply = call("/api/night", {})
        elif step == "!keep":
            reply = call("/api/unwrap", {"patch": call("/api/state")["present"]})
        elif step == "!worn":
            state = call("/api/state")
            reply = {"worn": [state["patches"][p]["name"] for p in state["worn"]], "check": call("/api/check", {})}
        elif step.startswith("!code"):
            state = call("/api/state")
            print(state["patches"][worn[-1]]["code"])
            continue
        else:
            reply = watch(call("/api/ask", {"said": step, "fresh": True}))
        print(f"> {step}\n  {brief(reply)}", flush=True)

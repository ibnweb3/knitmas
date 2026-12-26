"""Run on the public computer before an update: pull the oldest thread, so no old save can bring old code back."""
import json
import sys
import time
import urllib.error
import urllib.request

PAGE = "http://localhost:8080"


def call(path, body=None, ticket=""):
    raw = None if body is None else json.dumps(body).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(PAGE + path, raw, {"X-Knitmas": "1", "X-Ticket": ticket}), timeout=10))


try:
    worn = call("/api/state")["worn"]
except OSError:
    sys.exit("The page isn't running, so there is nothing to take off.")
if worn:
    for _ in range(50):  # wait for a visitor to finish their turn
        try:
            call("/api/unravel", {"patch": worn[0]})
            break
        except urllib.error.HTTPError as error:
            print(json.load(error)["error"], flush=True)
            time.sleep(4)
    time.sleep(60)  # this computer goes back in time here, and this program with it

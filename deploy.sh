#!/usr/bin/env bash
# Usage: ./deploy.sh [face|body|public]   (face and body when left out). Needs .env, see docs/SETUP.md.
set -euo pipefail
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1 FLY_NO_PROMPT=1
FLY="${FLY:-fly}"
FACE="${FACE:-purl-face}" BODY="${BODY:-purl-body}" OPEN="${OPEN:-knitmas}"
SERVICE="${SERVICE:-http}" PORT="${PORT:-8080}"   # "http" is the one the page's address shows
FOLDER="${FOLDER:-/srv/knitmas}"

send() {  # send <sprite> <code folder> <memory folder>
  tar cf - --exclude=__pycache__ -C "$2" . | "$FLY" sprites exec -s "$1" -- bash -c \
    "sudo rm -rf /opt/knitmas.new && sudo mkdir -p /opt/knitmas.new $3 && sudo tar xf - --no-same-owner -C /opt/knitmas.new \
     && sudo rm -rf /opt/knitmas && sudo mv /opt/knitmas.new /opt/knitmas && sudo chown sprite: $3"
}

register() {  # register <sprite> <service>, with the service as JSON on standard input
  "$FLY" sprites services register -s "$1" "$2" -f -
  "$FLY" sprites services restart -s "$1" "$2"
}

if [[ "${1:-body}" == body ]]; then
  send "$BODY" body /srv/knitmas
  register "$BODY" needles <<JSON
{"process": {"shell": "/usr/bin/python3 /opt/knitmas/needles.py", "env": {"PORT": "8090"}},
 "endpoint": {"port": 8090, "protocol": "http"}, "restart": "always"}
JSON
  # The grant is the only way in: just the face may talk to the body.
  "$FLY" sprites grants get face-to-needles --service needles >/dev/null 2>&1 ||
    "$FLY" sprites grants create face-to-needles --source "$FACE" --target "$BODY/needles"
fi

if [[ "${1:-face}" == face ]]; then
  send "$FACE" face "$FOLDER"
  settings=$(sed -nE 's/^(KNIT_[A-Z_]+)=(.*)$/"\1": "\2",/p' .env)
  register "$FACE" "$SERVICE" <<JSON
{"process": {"shell": "/usr/bin/python3 /opt/knitmas/server.py",
             "env": {$settings "KNIT_BODY": "http://needles--$BODY.sprite.internal", "KNIT_CORNER": "${CORNER:-home}",
                     "KNIT_HOME": "$FOLDER", "PORT": "$PORT"}},
 "endpoint": {"port": $PORT, "protocol": "http"}, "restart": "always"}
JSON
fi

if [[ "${1:-}" == public ]]; then
  # The public copy is a body and a page on one computer, with no services at all.
  box=$(mktemp -d)
  mkdir "$box/face"
  cp body/needles.py public/server.py public/patterns.json "$box/"
  cp -r public/static "$box/static"
  cp -r face/static face/book.py face/brain.py face/grandma.py face/hunt.py face/marking.py face/projects.py face/recipes.py face/research.py face/samples.py face/services.py "$box/face/"
  # Old saves hold old code, and a pulled thread would bring it back. So take every patch off first.
  "$FLY" sprites exec -s "$OPEN" -- python3 - < public/undress.py || sleep 10
  send "$OPEN" "$box" /srv/knitmas
  rm -r "$box"
  register "$OPEN" needles <<JSON
{"process": {"shell": "/usr/bin/python3 /opt/knitmas/needles.py", "env": {"PORT": "8090"}},
 "endpoint": {"port": 8090, "protocol": "http"}, "restart": "always"}
JSON
  register "$OPEN" http <<JSON
{"process": {"shell": "/usr/bin/python3 /opt/knitmas/server.py",
             "env": {"PORT": "8080", "KNIT_HOME": "/srv/knitmas", "KNIT_BODY": "http://127.0.0.1:8090", "KNIT_TIDY_SAVES": "1",
                     "KNIT_NIGHTSHIFT": "http://nightshift--$FACE.sprite.internal", "KNIT_SECRET": "$(openssl rand -hex 32)"}},
 "endpoint": {"port": 8080, "protocol": "http"}, "restart": "always"}
JSON

  # Her thinking, lent out one sample diary at a time. It keeps its own memory, away from the real one.
  settings=$(sed -nE 's/^(KNIT_[A-Z_]+)=(.*)$/"\1": "\2",/p' .env)
  "$FLY" sprites exec -s "$FACE" -- bash -c "sudo mkdir -p /srv/nightshift && sudo chown sprite: /srv/nightshift"
  register "$FACE" nightshift <<JSON
{"process": {"shell": "/usr/bin/python3 /opt/knitmas/nightshift.py",
             "env": {$settings "KNIT_BODY": "http://needles--$OPEN.sprite.internal", "KNIT_CORNER": "public",
                     "KNIT_HOME": "/srv/nightshift", "PORT": "8091"}},
 "endpoint": {"port": 8091, "protocol": "http"}, "restart": "always"}
JSON
  "$FLY" sprites grants get public-to-nightshift --service nightshift >/dev/null 2>&1 ||
    "$FLY" sprites grants create public-to-nightshift --source "$OPEN" --target "$FACE/nightshift"
  "$FLY" sprites grants get nightshift-to-needles --service needles >/dev/null 2>&1 ||
    "$FLY" sprites grants create nightshift-to-needles --source "$FACE" --target "$OPEN/needles"
fi

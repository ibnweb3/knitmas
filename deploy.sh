#!/usr/bin/env bash
# Usage: ./deploy.sh [face|body]   (both when left out). Needs .env, see README.
set -euo pipefail
cd "$(dirname "$0")"
export MSYS_NO_PATHCONV=1 FLY_NO_PROMPT=1
FLY="${FLY:-fly}"
FACE="${FACE:-purl-face}" BODY="${BODY:-purl-body}"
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

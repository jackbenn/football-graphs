#!/bin/sh
# Remake docs/example.png, the README's copy of the about page's annotated
# example game, by screenshotting web/about.html?image in headless Chrome.
# Needs the 2018 season's game files in games/:
#   .venv/bin/python -m football_graphs.build 2018
set -eu
cd "$(dirname "$0")/.."
CHROME=${CHROME:-"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"}
PORT=${PORT:-8765}

.venv/bin/python scripts/serve.py --port "$PORT" > /dev/null 2>&1 &
server=$!
profile=$(mktemp -d)
trap 'kill $server; wait $server 2> /dev/null || :; rm -rf "$profile"' EXIT
sleep 1

# twice the graph's own size (1250 by 728), to stay sharp on high-density screens
"$CHROME" --headless=new --disable-gpu --hide-scrollbars --user-data-dir="$profile" \
  --window-size=1250,728 --force-device-scale-factor=2 --virtual-time-budget=8000 \
  --screenshot=docs/example.png "http://127.0.0.1:$PORT/football/about.html?image" 2> /dev/null

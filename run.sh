#!/usr/bin/env bash
# One-command launcher: install deps if needed, start the server, open the browser.
set -euo pipefail

cd "$(dirname "$0")"

PORT="${FLASK_RUN_PORT:-5001}"
URL="http://localhost:${PORT}/"

# 1. Python check
if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 not found. Install Python 3 from https://www.python.org/" >&2
  exit 1
fi

# 2. Install Flask if missing
if ! python3 -c "import flask" >/dev/null 2>&1; then
  echo "→ installing flask..."
  python3 -m pip install --quiet --user flask
fi

# 3. Free the port if something else is running on it
if command -v lsof >/dev/null 2>&1 && lsof -ti:"$PORT" >/dev/null 2>&1; then
  echo "→ port $PORT busy, stopping existing process..."
  lsof -ti:"$PORT" | xargs kill -9 2>/dev/null || true
  sleep 0.5
fi

# 4. Pick a browser opener (macOS / Linux / WSL)
open_browser() {
  if command -v open >/dev/null 2>&1; then
    open "$URL"
  elif command -v xdg-open >/dev/null 2>&1; then
    xdg-open "$URL" >/dev/null 2>&1 &
  elif command -v wslview >/dev/null 2>&1; then
    wslview "$URL"
  else
    echo "→ open $URL in your browser"
  fi
}

# 5. Wait for the server, then open the browser (runs in the background)
(
  for _ in $(seq 1 30); do
    if curl -fs -o /dev/null "$URL"; then
      sleep 0.2
      open_browser
      exit 0
    fi
    sleep 0.3
  done
  echo "→ server didn't come up in 10s — open $URL manually" >&2
) &

# 6. Start the server (foreground, so Ctrl+C kills it cleanly)
echo "→ starting on $URL  (Ctrl+C to stop)"
exec python3 app.py

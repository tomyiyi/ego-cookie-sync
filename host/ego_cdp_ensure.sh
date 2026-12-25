#!/usr/bin/env bash
set -euo pipefail

BROWSER_BIN="${BROWSER_BIN:-/Applications/ego lite.app/Contents/MacOS/ego lite}"
CDP_PORT="${CDP_PORT:-9444}"
TARGET_PROFILE="${TARGET_PROFILE:-Default}"

check_cdp() {
  python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${CDP_PORT}/json/version', timeout=2).read()" >/dev/null 2>&1
}

if check_cdp; then
  exit 0
fi

nohup "$BROWSER_BIN" --remote-debugging-port="$CDP_PORT" --profile-directory="$TARGET_PROFILE" >/tmp/browser-cdp.log 2>&1 </dev/null &

for _ in $(seq 1 30); do
  if check_cdp; then
    exit 0
  fi
  sleep 0.5
done

echo "ERROR: CDP :${CDP_PORT} failed to start within 15s" >&2
exit 1

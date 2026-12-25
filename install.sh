#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
LOCAL_BIN="$HOME/.local/bin"
CONFIG_DIR="$HOME/.config/ego-cookie-sync"
NM_DIR="${NM_DIR:-$HOME/Library/Application Support/Citro Labs/ego lite/NativeMessagingHosts}"

mkdir -p "$LOCAL_BIN" "$CONFIG_DIR" "$NM_DIR"
cp "$ROOT_DIR/host/ego_sync_cookies.py" "$LOCAL_BIN/ego_sync_cookies.py"
cp "$ROOT_DIR/host/ego_sync_native_host.py" "$LOCAL_BIN/ego_sync_native_host.py"
chmod 700 "$LOCAL_BIN/ego_sync_cookies.py" "$LOCAL_BIN/ego_sync_native_host.py"

if [ ! -f "$CONFIG_DIR/config.json" ]; then
  cat > "$CONFIG_DIR/config.json" <<'JSON'
{
  "remote_host": "user@your-remote-mac",
  "source_profile": "Default",
  "target_profile": "Default",
  "browser_bin": "/Applications/ego lite.app/Contents/MacOS/ego lite",
  "cdp_port": 9444,
  "remote_receive_cmd": "~/.local/bin/ego_cookie_receive.py",
  "remote_ensure_cmd": "~/.local/bin/ego_cdp_ensure.sh"
}
JSON
  echo "Created default config at $CONFIG_DIR/config.json (please edit remote_host & profiles)."
fi

EXT_ID=$(python3 - <<PY
import base64, hashlib, json, os, subprocess, tempfile
ext_dir = "$ROOT_DIR/extension"
mpath = os.path.join(ext_dir, "manifest.json")
m = json.load(open(mpath))
if "key" not in m:
    with tempfile.TemporaryDirectory() as td:
        priv = os.path.join(td, "priv.pem")
        pub = os.path.join(td, "pub.der")
        subprocess.run(["openssl", "genrsa", "-out", priv, "2048"], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["openssl", "rsa", "-in", priv, "-pubout", "-outform", "DER", "-out", pub], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        der = open(pub, "rb").read()
    m["key"] = base64.b64encode(der).decode("ascii")
    json.dump(m, open(mpath, "w"), ensure_ascii=False, indent=2)
else:
    der = base64.b64decode(m["key"])
digest = hashlib.sha256(der).hexdigest()[:32]
print("".join(chr(ord("a") + int(ch, 16)) for ch in digest))
PY
)

cat > "$NM_DIR/com.ego_cookie_sync.json" <<JSON
{
  "name": "com.ego_cookie_sync",
  "description": "Zero-port Native Messaging host for one-way browser cookie sync",
  "path": "$LOCAL_BIN/ego_sync_native_host.py",
  "type": "stdio",
  "allowed_origins": ["chrome-extension://$EXT_ID/"]
}
JSON

echo "Installed! Extension ID: $EXT_ID"
echo "Load unpacked extension from: $ROOT_DIR/extension"

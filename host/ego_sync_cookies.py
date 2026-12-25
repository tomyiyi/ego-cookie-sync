#!/usr/bin/env python3
import argparse
import base64
from collections import defaultdict
import datetime
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request

CONFIG_PATH = os.path.expanduser("~/.config/ego-cookie-sync/config.json")
LEDGER_PATH = os.path.expanduser("~/.local/share/ego-cookie-sync/sync_ledger.json")
AUTH_NAME_RE = re.compile(r"(session|token|auth|sid|uid|login|passport|csrf|jwt|key|id)", re.I)
MULTI_PART_TLDS = {
    "com.cn", "net.cn", "org.cn", "gov.cn", "edu.cn",
    "co.uk", "org.uk", "ac.uk", "co.jp", "ne.jp", "com.hk", "com.tw"
}


def load_config():
    defaults = {
        "remote_host": "user@remote-host",
        "source_profile": "Default",
        "target_profile": "Default",
        "browser_bin": "/Applications/ego lite.app/Contents/MacOS/ego lite",
        "cdp_port": 9444,
        "remote_receive_cmd": "~/.local/bin/ego_cookie_receive.py",
        "remote_ensure_cmd": "~/.local/bin/ego_cdp_ensure.sh",
    }
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            defaults.update(json.load(f))
    return defaults


def root_domain(dom):
    d = (dom or "").lower().lstrip(".")
    parts = [p for p in d.split(".") if p]
    if len(parts) <= 2:
        return d
    last2 = ".".join(parts[-2:])
    if last2 in MULTI_PART_TLDS and len(parts) >= 3:
        return ".".join(parts[-3:])
    return last2


class SimpleWS:
    def __init__(self, ws_url, timeout=15):
        p = urllib.parse.urlparse(ws_url)
        host, port = p.hostname or "127.0.0.1", p.port or 80
        path = p.path + ("?" + p.query if p.query else "")
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        self.sock.sendall((
            f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        ).encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.sock.recv(4096)

    def _recv_exact(self, n):
        data = bytearray()
        while len(data) < n:
            chunk = self.sock.recv(n - len(data))
            if not chunk:
                raise RuntimeError("WebSocket closed")
            data.extend(chunk)
        return bytes(data)

    def send_text(self, text):
        payload = text.encode("utf-8")
        header = bytearray([0x81])
        length = len(payload)
        if length < 126:
            header.append(0x80 | length)
        elif length < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack("!H", length))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack("!Q", length))
        mask = os.urandom(4)
        header.extend(mask)
        self.sock.sendall(bytes(header) + bytes(b ^ mask[i % 4] for i, b in enumerate(payload)))

    def recv_text(self):
        chunks = []
        while True:
            b1, b2 = self._recv_exact(2)
            fin, opcode, masked, length = (b1 & 0x80) != 0, b1 & 0x0F, (b2 & 0x80) != 0, b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else b""
            payload = self._recv_exact(length) if length else b""
            if masked:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode in (0x9, 0xA):
                continue
            chunks.append(payload)
            if fin:
                return b"".join(chunks).decode("utf-8")

    def cdp_call(self, msg_id, method, params=None):
        self.send_text(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        while True:
            resp = json.loads(self.recv_text())
            if resp.get("id") == msg_id:
                return resp.get("result", {})

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def main():
    cfg = load_config()
    parser = argparse.ArgumentParser()
    parser.add_argument("--domains", default="")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()

    cdp_base = f"http://127.0.0.1:{cfg['cdp_port']}"
    token = f"cookie-sync-src-{os.getpid()}"
    subprocess.Popen([cfg["browser_bin"], f"--profile-directory={cfg['source_profile']}", f"data:text/html,<title>{token}</title>"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    tab_id, ws_url = None, None
    deadline = time.time() + 12
    while time.time() < deadline:
        tabs = json.loads(urllib.request.urlopen(f"{cdp_base}/json/list", timeout=2).read())
        for t in tabs:
            if t.get("type") == "page" and (token in (t.get("title") or "") or token in (t.get("url") or "")) and t.get("webSocketDebuggerUrl"):
                tab_id, ws_url = t["id"], t["webSocketDebuggerUrl"]
                break
        if ws_url:
            break
        time.sleep(0.3)

    ws = SimpleWS(ws_url, timeout=20)
    try:
        cookies = ws.cdp_call(1, "Network.getAllCookies").get("cookies", [])
    finally:
        ws.close()
        try:
            urllib.request.urlopen(f"{cdp_base}/json/close/{tab_id}", timeout=2).read()
        except Exception:
            pass

    now = time.time()
    filters = [d.strip().lower().lstrip(".") for d in args.domains.split(",") if d.strip()]
    mode = "current" if filters else "all"
    filtered = [
        c for c in cookies
        if not (isinstance(c.get("expires"), (int, float)) and c["expires"] > 0 and c["expires"] < now)
        and (not filters or any((c.get("domain") or "").lower().lstrip(".") == f or (c.get("domain") or "").lower().lstrip(".").endswith("." + f) for f in filters))
    ]

    t0 = time.time()
    subprocess.run(["ssh", "-o", "ConnectTimeout=5", cfg["remote_host"], cfg["remote_ensure_cmd"]], check=True, capture_output=True, text=True)
    recv = subprocess.run(
        ["ssh", "-o", "ConnectTimeout=8", cfg["remote_host"], f"python3 {cfg['remote_receive_cmd']} --profile '{cfg['target_profile']}' --cdp-port {cfg['cdp_port']}"],
        input=json.dumps(filtered), check=True, capture_output=True, text=True
    )
    elapsed_ms = int((time.time() - t0) * 1000)
    stats = json.loads(recv.stdout.strip().splitlines()[-1])
    synced_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    grouped = defaultdict(list)
    for c in filtered:
        rd = root_domain(c.get("domain", ""))
        if rd:
            grouped[rd].append(c)
    site_details = []
    for rd, items in grouped.items():
        auth_exps = [float(c["expires"]) for c in items if isinstance(c.get("expires"), (int, float)) and c["expires"] > now and AUTH_NAME_RE.search(c.get("name", ""))]
        all_exps = [float(c["expires"]) for c in items if isinstance(c.get("expires"), (int, float)) and c["expires"] > now]
        exp_ts = max(auth_exps) if auth_exps else (max(all_exps) if all_exps else 0.0)
        pd = stats.get("per_domain", {}).get(rd, {})
        site_details.append({
            "domain": rd,
            "injected": int(pd.get("injected", len(items))),
            "failed": int(pd.get("failed", 0)),
            "expires_str": "仅本次会话" if exp_ts == 0 else datetime.datetime.fromtimestamp(exp_ts).strftime("%Y-%m-%d %H:%M"),
            "days_left": None if exp_ts == 0 else max(0, int((exp_ts - now) // 86400)),
            "session_only": exp_ts == 0,
            "synced_at": synced_at,
        })

    os.makedirs(os.path.dirname(LEDGER_PATH), mode=0o700, exist_ok=True)
    ledger = json.load(open(LEDGER_PATH)) if os.path.exists(LEDGER_PATH) else {"updated_at": synced_at, "total_runs": 0, "sites": {}, "history": []}
    ledger["updated_at"] = synced_at
    ledger["total_runs"] = int(ledger.get("total_runs", 0)) + 1
    for s in site_details:
        prev = ledger["sites"].get(s["domain"], {})
        ledger["sites"][s["domain"]] = {**s, "sync_count": int(prev.get("sync_count", 0)) + 1}
    ledger["history"].insert(0, {"ts": synced_at, "mode": mode, "elapsed_ms": elapsed_ms, "injected": stats["injected"], "failed": stats["failed"], "site_count": len(site_details)})
    ledger["history"] = ledger["history"][:100]
    with open(LEDGER_PATH, "w", encoding="utf-8") as f:
        json.dump(ledger, f, ensure_ascii=False, indent=2)

    out = {"ok": True, "mode": mode, "injected": stats["injected"], "failed": stats["failed"], "domains": len(site_details), "elapsed_ms": elapsed_ms, "site_details": site_details}
    print(json.dumps(out, ensure_ascii=False) if args.json else f"SYNC_OK: injected={stats['injected']} domains={len(site_details)}")


if __name__ == "__main__":
    main()

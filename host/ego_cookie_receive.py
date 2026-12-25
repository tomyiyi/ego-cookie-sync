#!/usr/bin/env python3
import argparse
import base64
import json
import os
import socket
import struct
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ALLOWED_FIELDS = {
    "name", "value", "domain", "path", "secure", "httpOnly",
    "sameSite", "expires", "priority", "sameParty", "sourceScheme", "sourcePort"
}
MULTI_PART_TLDS = {
    "com.cn", "net.cn", "org.cn", "gov.cn", "edu.cn",
    "co.uk", "org.uk", "ac.uk", "co.jp", "ne.jp", "com.hk", "com.tw"
}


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
        host = p.hostname or "127.0.0.1"
        port = p.port or 80
        path = p.path + ("?" + p.query if p.query else "")
        self.sock = socket.create_connection((host, port), timeout=timeout)
        self.sock.settimeout(timeout)
        key = base64.b64encode(os.urandom(16)).decode("ascii")
        req = (
            f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\n"
            f"Connection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n"
        )
        self.sock.sendall(req.encode("ascii"))
        buf = b""
        while b"\r\n\r\n" not in buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise RuntimeError("WebSocket handshake closed")
            buf += chunk

    def _recv_exact(self, n):
        data = bytearray()
        while len(data) < n:
            chunk = self.sock.recv(n - len(data))
            if not chunk:
                raise RuntimeError("WebSocket connection closed")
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
            fin = (b1 & 0x80) != 0
            opcode = b1 & 0x0F
            masked = (b2 & 0x80) != 0
            length = b2 & 0x7F
            if length == 126:
                length = struct.unpack("!H", self._recv_exact(2))[0]
            elif length == 127:
                length = struct.unpack("!Q", self._recv_exact(8))[0]
            mask = self._recv_exact(4) if masked else b""
            payload = self._recv_exact(length) if length else b""
            if masked:
                payload = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
            if opcode == 0x8:
                raise RuntimeError("WebSocket closed")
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
                if "error" in resp:
                    raise RuntimeError(resp["error"].get("message", str(resp["error"])))
                return resp.get("result", {})

    def close(self):
        try:
            self.sock.close()
        except Exception:
            pass


def clean_cookie(c):
    raw_dom = c.get("domain", "")
    out = {k: c[k] for k in ALLOWED_FIELDS if k in c and c[k] is not None}
    if "expires" in out:
        try:
            if float(out["expires"]) <= 0:
                del out["expires"]
        except Exception:
            del out["expires"]
    if out.get("sameSite") not in ("Strict", "Lax", "None"):
        out.pop("sameSite", None)
    if out.get("name", "").startswith("__Host-"):
        out.pop("domain", None)
        out["path"] = "/"
        out["secure"] = True
    return out, root_domain(raw_dom)


def reload_matching_tabs(cdp_base, target_domains, skip_tab_id=None):
    reloaded = []
    if not target_domains:
        return reloaded
    norm = {d.lower().lstrip(".") for d in target_domains if d}
    try:
        tabs = json.loads(urllib.request.urlopen(f"{cdp_base}/json/list", timeout=4).read().decode("utf-8"))
    except Exception:
        return reloaded
    for t in tabs:
        if t.get("type") != "page":
            continue
        if skip_tab_id and t.get("id") == skip_tab_id:
            continue
        ws_url = t.get("webSocketDebuggerUrl")
        u = t.get("url") or ""
        if not ws_url or not (u.startswith("http://") or u.startswith("https://")):
            continue
        host = urllib.parse.urlparse(u).hostname or ""
        rd = root_domain(host)
        if rd not in norm:
            continue
        try:
            rws = SimpleWS(ws_url, timeout=6)
            try:
                rws.cdp_call(1, "Page.reload", {"ignoreCache": False})
                reloaded.append(u[:120])
            finally:
                rws.close()
        except Exception:
            pass
    return reloaded

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default="Default")
    parser.add_argument("--browser-bin", default="/Applications/ego lite.app/Contents/MacOS/ego lite")
    parser.add_argument("--cdp-port", type=int, default=9444)
    args = parser.parse_args()

    cdp_base = f"http://127.0.0.1:{args.cdp_port}"
    raw = sys.stdin.read().strip()
    cookies = json.loads(raw) if raw else []
    cleaned = [clean_cookie(c) for c in cookies if c.get("name") and c.get("domain")]
    domains = len({rd for _, rd in cleaned if rd})
    if not cleaned:
        print(json.dumps({"received": 0, "injected": 0, "failed": 0, "domains": 0, "per_domain": {}}))
        return

    token = f"cookie-sync-recv-{os.getpid()}"
    subprocess.Popen([args.browser_bin, f"--profile-directory={args.profile}", f"data:text/html,<title>{token}</title>"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
    if not ws_url:
        raise RuntimeError("Probe tab did not appear")

    ws = SimpleWS(ws_url, timeout=20)
    injected, failed, per_domain = 0, 0, {}
    try:
        msg_id = 1
        for i in range(0, len(cleaned), 50):
            batch = cleaned[i:i + 50]
            try:
                ws.cdp_call(msg_id, "Network.setCookies", {"cookies": [x for x, _ in batch]})
                msg_id += 1
                injected += len(batch)
                for _, rd in batch:
                    per_domain.setdefault(rd, {"injected": 0, "failed": 0})["injected"] += 1
            except Exception:
                msg_id += 1
                for item, rd in batch:
                    try:
                        res = ws.cdp_call(msg_id, "Network.setCookie", item)
                        msg_id += 1
                        ok = bool(res.get("success", True))
                        injected += int(ok)
                        failed += int(not ok)
                        per_domain.setdefault(rd, {"injected": 0, "failed": 0})["injected" if ok else "failed"] += 1
                    except Exception:
                        msg_id += 1
                        failed += 1
                        per_domain.setdefault(rd, {"injected": 0, "failed": 0})["failed"] += 1
    finally:
        ws.close()
        try:
            urllib.request.urlopen(f"{cdp_base}/json/close/{tab_id}", timeout=2).read()
        except Exception:
            pass

    synced_domains = {rd for rd, st in per_domain.items() if st.get("injected", 0) > 0}
    reloaded_urls = reload_matching_tabs(cdp_base, synced_domains, skip_tab_id=tab_id)
    print(json.dumps({"received": len(cleaned), "injected": injected, "failed": failed, "domains": domains, "per_domain": per_domain, "reloaded": len(reloaded_urls), "reloaded_urls": reloaded_urls[:10]}))


if __name__ == "__main__":
    main()

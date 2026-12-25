#!/usr/bin/env python3
import argparse
import base64
from collections import defaultdict
import datetime
import json
import os
import re
import shlex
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


GOOGLE_AUTH_COOKIE_NAMES = {"SID", "__Secure-1PSID", "__Secure-3PSID", "SAPISID"}


def load_config():
    defaults = {
        "remote_host": "user@remote-host",
        "source_profile": "Default",
        "source_profile_name": "",
        "target_profile": "Default",
        "target_profile_name": "",
        "browser_bin": "/Applications/ego lite.app/Contents/MacOS/ego lite",
        "local_state_path": "~/Library/Application Support/Citro Labs/ego lite/Local State",
        "remote_local_state_path": "~/Library/Application Support/Citro Labs/ego lite/Local State",
        "cdp_port": 9444,
        "exclude_domains": [],
        "remote_receive_cmd": "~/.local/bin/ego_cookie_receive.py",
        "remote_ensure_cmd": "~/.local/bin/ego_cdp_ensure.sh",
    }
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            defaults.update(json.load(f))
    return defaults


def read_profile_info(local_state_path, profile_dir):
    path = os.path.expanduser(local_state_path)
    if not os.path.exists(path):
        return {"exists": False, "dir": profile_dir, "name": ""}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    info = data.get("profile", {}).get("info_cache", {}).get(profile_dir)
    if not info:
        return {"exists": False, "dir": profile_dir, "name": ""}
    return {"exists": True, "dir": profile_dir, "name": info.get("name") or ""}


def has_google_auth(cookies):
    for c in cookies:
        dom = (c.get("domain") or "").lower().lstrip(".")
        if (dom == "google.com" or dom.endswith(".google.com")) and c.get("name") in GOOGLE_AUTH_COOKIE_NAMES:
            return True
    return False


def get_cdp_version(cdp_base):
    try:
        v = json.loads(urllib.request.urlopen(f"{cdp_base}/json/version", timeout=2).read())
        return {"ok": True, "browser": v.get("Browser", "")}
    except Exception as e:
        return {"ok": False, "browser": "", "error": str(e)}


def remote_align_probe(cfg):
    remote_py = r'''
import base64, json, os, pathlib, socket, struct, subprocess, sys, time, urllib.parse, urllib.request
profile, ls_path, browser_bin, cdp_port = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
ls = pathlib.Path(os.path.expanduser(ls_path))
pinfo = {"exists": False, "dir": profile, "name": ""}
if ls.exists():
    d = json.loads(ls.read_text(encoding="utf-8"))
    info = d.get("profile", {}).get("info_cache", {}).get(profile)
    if info:
        pinfo = {"exists": True, "dir": profile, "name": info.get("name") or ""}
cdp_base = f"http://127.0.0.1:{cdp_port}"
try:
    v = json.loads(urllib.request.urlopen(f"{cdp_base}/json/version", timeout=2).read())
    browser = v.get("Browser", "")
except Exception as e:
    print(json.dumps({"ok": False, "profile": pinfo, "cdp_ok": False, "browser": "", "error": str(e)}, ensure_ascii=False))
    sys.exit(0)
token = f"cookie-align-{os.getpid()}"
subprocess.Popen([browser_bin, f"--profile-directory={profile}", f"data:text/html,<title>{token}</title>"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
tab_id, ws_url = None, None
deadline = time.time() + 10
while time.time() < deadline:
    tabs = json.loads(urllib.request.urlopen(f"{cdp_base}/json/list", timeout=2).read())
    for t in tabs:
        if t.get("type") == "page" and (token in (t.get("title") or "") or token in (t.get("url") or "")) and t.get("webSocketDebuggerUrl"):
            tab_id, ws_url = t["id"], t["webSocketDebuggerUrl"]
            break
    if ws_url:
        break
    time.sleep(0.25)
if not ws_url:
    print(json.dumps({"ok": False, "profile": pinfo, "cdp_ok": True, "browser": browser, "error": "probe tab timeout"}, ensure_ascii=False))
    sys.exit(0)
def recv_exact(sock, n):
    buf = b""
    while len(buf) < n:
        ch = sock.recv(n - len(buf))
        if not ch:
            raise RuntimeError("ws closed")
        buf += ch
    return buf
p = urllib.parse.urlparse(ws_url)
sock = socket.create_connection((p.hostname or "127.0.0.1", p.port or 80), timeout=15)
sock.settimeout(15)
key = base64.b64encode(os.urandom(16)).decode("ascii")
sock.sendall(f"GET {p.path} HTTP/1.1\r\nHost: {p.hostname}:{p.port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\nSec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n".encode("ascii"))
hdr = b""
while b"\r\n\r\n" not in hdr:
    hdr += sock.recv(4096)
msg = json.dumps({"id": 1, "method": "Network.getAllCookies", "params": {}}).encode("utf-8")
mask = os.urandom(4)
frame = bytearray([0x81])
ln = len(msg)
if ln < 126:
    frame.append(0x80 | ln)
elif ln < 65536:
    frame.append(0x80 | 126); frame.extend(struct.pack("!H", ln))
else:
    frame.append(0x80 | 127); frame.extend(struct.pack("!Q", ln))
frame.extend(mask); frame.extend(bytes(b ^ mask[i % 4] for i, b in enumerate(msg)))
sock.sendall(frame)
cookies = []
try:
    while True:
        b1, b2 = recv_exact(sock, 2)
        ln = b2 & 0x7F
        if ln == 126: ln = struct.unpack("!H", recv_exact(sock, 2))[0]
        elif ln == 127: ln = struct.unpack("!Q", recv_exact(sock, 8))[0]
        payload = recv_exact(sock, ln)
        if (b1 & 0x0F) == 1:
            resp = json.loads(payload.decode("utf-8"))
            if resp.get("id") == 1:
                cookies = resp.get("result", {}).get("cookies", [])
                break
finally:
    sock.close()
    try: urllib.request.urlopen(f"{cdp_base}/json/close/{tab_id}", timeout=2).read()
    except Exception: pass
now = time.time()
mp = {"com.cn", "net.cn", "org.cn", "gov.cn", "edu.cn", "co.uk", "org.uk", "ac.uk", "co.jp", "ne.jp", "com.hk", "com.tw"}
def rd(dom):
    d = (dom or "").lower().lstrip(".")
    parts = [x for x in d.split(".") if x]
    if len(parts) <= 2: return d
    l2 = ".".join(parts[-2:])
    return ".".join(parts[-3:]) if (l2 in mp and len(parts) >= 3) else l2
gnames = {"SID", "__Secure-1PSID", "__Secure-3PSID", "SAPISID"}
domains, g_auth = set(), False
for c in cookies:
    exp = c.get("expires")
    if isinstance(exp, (int, float)) and exp > 0 and exp < now: continue
    dom = (c.get("domain") or "").lower().lstrip(".")
    if dom: domains.add(rd(dom))
    if (dom == "google.com" or dom.endswith(".google.com")) and c.get("name") in gnames: g_auth = True
print(json.dumps({"ok": True, "profile": pinfo, "cdp_ok": True, "browser": browser, "domains": sorted(domains), "google_auth": g_auth}, ensure_ascii=False))
'''
    args_str = " ".join(shlex.quote(str(x)) for x in (cfg["target_profile"], cfg["remote_local_state_path"], cfg["browser_bin"], cfg["cdp_port"]))
    proc = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=6", cfg["remote_host"], f"python3 - {args_str}"], input=remote_py, capture_output=True, text=True, timeout=30)
    if proc.returncode != 0:
        return {"ok": False, "error": (proc.stderr or proc.stdout or "remote align failed").strip()}
    lines = [ln.strip() for ln in (proc.stdout or "").splitlines() if ln.strip()]
    return json.loads(lines[-1]) if lines else {"ok": False, "error": "empty remote align output"}


def run_alignment_check(cfg, cdp_base, source_cookies):
    src_info = read_profile_info(cfg["local_state_path"], cfg["source_profile"])
    src_cdp = get_cdp_version(cdp_base)
    src_domains = {root_domain(c.get("domain") or "") for c in source_cookies if c.get("domain")}
    src_gauth = has_google_auth(source_cookies)
    ensure_proc = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", cfg["remote_host"], cfg["remote_ensure_cmd"]], capture_output=True, text=True, timeout=20)
    remote = remote_align_probe(cfg)
    tgt_info = remote.get("profile", {})
    tgt_domains = set(remote.get("domains", []))
    tgt_gauth = bool(remote.get("google_auth"))

    src_exp = cfg.get("source_profile_name", "")
    tgt_exp = cfg.get("target_profile_name", "")
    src_name_ok = bool(src_info.get("exists")) and (not src_exp or src_info.get("name") == src_exp)
    tgt_name_ok = bool(tgt_info.get("exists")) and (not tgt_exp or tgt_info.get("name") == tgt_exp)
    src_ver, tgt_ver = src_cdp.get("browser", ""), remote.get("browser", "")
    major_match = bool(src_ver and tgt_ver and src_ver.split(".")[0] == tgt_ver.split(".")[0])

    issues = []
    if not src_cdp.get("ok"):
        issues.append("Local CDP unreachable")
    if not src_name_ok:
        issues.append(f"Source {cfg['source_profile']} name mismatch (expected {src_exp}, got {src_info.get('name') or 'none'})")
    if ensure_proc.returncode != 0 or not remote.get("ok") or not remote.get("cdp_ok"):
        issues.append(f"Remote CDP unreachable: {remote.get('error') or ensure_proc.stderr.strip()}")
    if not tgt_name_ok:
        issues.append(f"Target {cfg['target_profile']} name mismatch (expected {tgt_exp}, got {tgt_info.get('name') or 'none'})")

    only_src = sorted(src_domains - tgt_domains)
    both = sorted(src_domains & tgt_domains)
    only_tgt = sorted(tgt_domains - src_domains)
    return {
        "ok": True,
        "aligned": len(issues) == 0,
        "source": {"profile": cfg["source_profile"], "name": src_info.get("name", ""), "expected_name": src_exp, "name_ok": src_name_ok, "browser": src_ver, "google_auth": src_gauth, "domains": len(src_domains)},
        "target": {"profile": cfg["target_profile"], "name": tgt_info.get("name", ""), "expected_name": tgt_exp, "name_ok": tgt_name_ok, "browser": tgt_ver, "google_auth": tgt_gauth, "domains": len(tgt_domains)},
        "version_major_match": major_match,
        "google_auth_aligned": (src_gauth == tgt_gauth) and src_gauth,
        "diff": {"only_source": only_src, "only_source_count": len(only_src), "both_count": len(both), "only_target": only_tgt, "only_target_count": len(only_tgt)},
        "issues": issues,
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
    parser.add_argument("--exclude", default="")
    parser.add_argument("--align-check", action="store_true")
    parser.add_argument("--strict-align", action="store_true")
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
    excludes = [d.strip().lower().lstrip(".") for d in (list(cfg.get("exclude_domains", [])) + args.exclude.split(",")) if d and d.strip()]
    mode = "current" if filters else "all"
    filtered = [
        c for c in cookies
        if not (isinstance(c.get("expires"), (int, float)) and c["expires"] > 0 and c["expires"] < now)
        and not any((c.get("domain") or "").lower().lstrip(".") == e or (c.get("domain") or "").lower().lstrip(".").endswith("." + e) for e in excludes)
        and (not filters or any((c.get("domain") or "").lower().lstrip(".") == f or (c.get("domain") or "").lower().lstrip(".").endswith("." + f) for f in filters))
    ]

    if args.align_check:
        report = run_alignment_check(cfg, cdp_base, filtered)
        print(json.dumps(report, ensure_ascii=False) if args.json else f"{'ALIGN_OK' if report['aligned'] else 'ALIGN_FAIL'}: {report['source']['profile']}({report['source']['name']}) <-> {report['target']['profile']}({report['target']['name']})")
        sys.exit(0 if report["aligned"] else 2)

    if args.strict_align:
        src_info = read_profile_info(cfg["local_state_path"], cfg["source_profile"])
        src_exp = cfg.get("source_profile_name", "")
        if not (src_info.get("exists") and (not src_exp or src_info.get("name") == src_exp)):
            msg = f"ALIGN_ABORT: source profile mismatch ({src_info.get('name') or 'none'})"
            print(json.dumps({"ok": False, "error": msg}, ensure_ascii=False) if args.json else msg)
            sys.exit(2)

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

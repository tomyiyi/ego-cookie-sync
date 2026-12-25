#!/usr/bin/env python3
import json
import os
import re
import struct
import subprocess
import sys

LEDGER_PATH = os.path.expanduser("~/.local/share/ego-cookie-sync/sync_ledger.json")
SYNC_BIN = os.path.expanduser("~/.local/bin/ego_sync_cookies.py")
DOMAIN_RE = re.compile(r"^[a-zA-Z0-9.-]+$")


def read_message():
    raw_len = sys.stdin.buffer.read(4)
    if not raw_len or len(raw_len) < 4:
        return None
    msg_len = struct.unpack("<I", raw_len)[0]
    return json.loads(sys.stdin.buffer.read(msg_len).decode("utf-8"))


def send_message(obj):
    encoded = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    sys.stdout.buffer.write(struct.pack("<I", len(encoded)))
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()


def main():
    req = read_message()
    if req is None:
        return
    action = req.get("action", "")
    if action == "ledger":
        if not os.path.exists(LEDGER_PATH):
            send_message({"ok": True, "total_sites": 0, "expiring_soon": 0, "total_runs": 0, "sites": [], "history": []})
            return
        d = json.load(open(LEDGER_PATH, "r", encoding="utf-8"))
        sites = list(d.get("sites", {}).values())
        send_message({
            "ok": True,
            "updated_at": d.get("updated_at", ""),
            "total_sites": len(sites),
            "expiring_soon": sum(1 for s in sites if s.get("days_left") is not None and s["days_left"] <= 7),
            "total_runs": d.get("total_runs", 0),
            "sites": sites,
            "history": d.get("history", [])[:40],
        })
        return
    if action == "align":
        proc = subprocess.run(["python3", SYNC_BIN, "--align-check", "--json"], capture_output=True, text=True, timeout=45)
        line = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
        send_message(json.loads(line) if line else {"ok": False, "error": proc.stderr.strip()})
        return
    if action == "sync":
        cmd = ["python3", SYNC_BIN, "--json", "--strict-align"]
        if req.get("mode") == "current":
            dom = (req.get("domain") or "").strip().lower()
            if not dom or not DOMAIN_RE.match(dom):
                send_message({"ok": False, "error": "Invalid domain"})
                return
            cmd.extend(["--domains", dom])
        exclude = (req.get("exclude") or "").strip().lower()
        if exclude:
            parts = [p.strip() for p in exclude.split(",") if p.strip() and DOMAIN_RE.match(p.strip())]
            if parts:
                cmd.extend(["--exclude", ",".join(parts)])
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        line = (proc.stdout or "").strip().splitlines()[-1] if proc.stdout else ""
        send_message(json.loads(line) if line else {"ok": False, "error": proc.stderr.strip()})
        return
    send_message({"ok": False, "error": f"Unknown action: {action}"})


if __name__ == "__main__":
    main()

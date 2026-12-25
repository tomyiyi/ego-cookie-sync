#!/usr/bin/env python3
import json
import os
import re
import struct
import subprocess
import sys

CONFIG_PATH = os.path.expanduser("~/.config/ego-cookie-sync/config.json")
LEDGER_PATH = os.path.expanduser("~/.local/share/ego-cookie-sync/sync_ledger.json")
WORKFLOWS_PATH = os.path.expanduser("~/.local/share/ego-cookie-sync/workflows.json")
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
    if action == "sync_cli":
        cfg = json.load(open(CONFIG_PATH)) if os.path.exists(CONFIG_PATH) else {}
        host = cfg.get("remote_host", "")
        if not host:
            send_message({"ok": False, "error": "remote_host not configured"})
            return
        cred_files = cfg.get("cli_credential_files", ["~/.kaggle/kaggle.json", "~/.modelscope/credentials/session"])
        synced, skipped = [], []
        for fp in cred_files:
            lp = os.path.expanduser(fp)
            if not os.path.exists(lp):
                skipped.append(fp)
                continue
            remote_cmd = (
                "python3 -c 'import os, pathlib, sys; "
                "p = pathlib.Path(os.path.expanduser(sys.argv[1])); "
                "p.parent.mkdir(parents=True, exist_ok=True); "
                "tmp = p.with_name(p.name + \".tmp\"); "
                "tmp.write_bytes(sys.stdin.buffer.read()); "
                "os.chmod(tmp, 0o600); os.replace(tmp, p)' "
                + fp
            )
            proc = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", host, remote_cmd], input=open(lp, "rb").read(), capture_output=True, timeout=20)
            (synced if proc.returncode == 0 else skipped).append(fp)
        mirrored = []
        shared_dir = cfg.get("remote_shared_meta_dir", "")
        if shared_dir:
            for local_meta, name in [(WORKFLOWS_PATH, "workflows.json"), (LEDGER_PATH, "sync_ledger.json")]:
                if not os.path.exists(local_meta):
                    continue
                remote_meta = shared_dir.rstrip("/") + "/" + name
                rcmd = (
                    "python3 -c 'import pathlib, sys; "
                    "p = pathlib.Path(sys.argv[1]); "
                    "p.parent.mkdir(parents=True, exist_ok=True); "
                    "p.write_bytes(sys.stdin.buffer.read())' "
                    + remote_meta
                )
                proc = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5", host, rcmd], input=open(local_meta, "rb").read(), capture_output=True, timeout=20)
                if proc.returncode == 0:
                    mirrored.append(name)
        send_message({"ok": True, "synced": synced, "skipped": skipped, "mirrored_shared": mirrored})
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
            parts = [p.strip() for p in dom.split(",") if p.strip() and DOMAIN_RE.match(p.strip())]
            if not parts:
                send_message({"ok": False, "error": "Invalid domain"})
                return
            cmd.extend(["--domains", ",".join(parts)])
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

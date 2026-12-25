# ego-cookie-sync

Zero-port **Chrome/Ego Native Messaging (MV3)** extension for one-way, profile-isolated Cookie synchronization over **SSH + CDP**, with **pre-sync workspace alignment check**, **domain exclusion filter**, **site groups launcher**, and **expiry ledger**.

## Why ego-cookie-sync? (vs Popular GitHub Tools)

| Feature | CookieCloud | sync-your-cookie | sync-my-cookie | **ego-cookie-sync** |
| :--- | :---: | :---: | :---: | :---: |
| Self-hosted server / cloud required | Docker / VPS | Cloudflare KV / Gist | GitHub Gist | **None (SSH direct)** |
| Local HTTP/WS port opened | No | No | No | **No (Native Messaging)** |
| Plaintext cookies on disk | Encrypted JSON | Encoded | Encrypted | **Zero (stdin pipe)** |
| Multi-profile isolation via CDP | No | No | No | **Yes (probe tab lock)** |
| Pre-sync dual-end alignment check | No | No | No | **Yes (name / version / diff)** |
| Site Groups Launcher (Tab Groups) | No | No | No | **Yes (unsynced / <=7d)** |
| Domain exclusion filter | Keyword | Per-site | No | **Yes (`--exclude` / UI)** |
| Built-in expiry ledger | No | No | No | **Yes (popup + `ledger.html`)** |

## Architecture

```mermaid
flowchart LR
  Ext["MV3 Extension v2.2.0<br/>(Popup + Ledger + Groups)"] -->|"stdio 4-byte framing<br/>(Zero Port)"| NM["Native Host<br/>ego_sync_native_host.py"]
  NM -->|"align / sync"| CLI["ego_sync_cookies.py"]
  CLI -->|"CDP probe tab<br/>Network.getAllCookies"| Src["Local Browser Profile"]
  CLI -->|"SSH stdin pipe<br/>(zero plaintext on disk)"| Recv["Remote Receiver<br/>ego_cookie_receive.py"]
  Recv -->|"CDP probe tab<br/>Network.setCookies"| Tgt["Remote Browser Profile"]
```

## Key Features
- **Zero local HTTP port**: Uses browser-native `NativeMessagingHosts` (`stdio` 4-byte framing), eliminating `127.0.0.1` localhost attack surface.
- **Pre-sync Workspace Alignment Check (`--align-check` / button)**: Verifies both ends' `Local State` profile display names (`source_profile_name` / `target_profile_name`), Chromium major version parity, Google auth cookie presence (boolean only, zero values exposed), and root-domain diff (`to_add / both / only_target`). With `--strict-align`, mismatches abort before any write.
- **Domain Exclusion Filter (`--exclude` / UI input)**: Skip noisy or sensitive domains (e.g. `localhost,bank.example.com`).
- **Profile-isolated one-way sync**: Uses a temporary probe tab over CDP (`Network.getAllCookies` -> SSH stdin pipe -> `Network.setCookies`) so other browser profiles are never touched and no plaintext cookies touch disk.
- **Site Groups Launcher**: Organize login URLs into color-coded tab groups; 1-click open a category, open all, or open only **unsynced / expiring (<=7d)** sites.
- **Built-in Expiry Ledger**: Tracks per-domain injected count, estimated expiration date, days remaining, and sync history inside the extension popup and fullscreen `ledger.html`.

## Quick Start
1. Copy `host/ego_cookie_receive.py` and `host/ego_cdp_ensure.sh` to `~/.local/bin/` on your remote Mac.
2. Run `./install.sh` on your local Mac and copy `config.example.json` to `~/.config/ego-cookie-sync/config.json` (edit `remote_host`, `source_profile`, `source_profile_name`, `target_profile`, `target_profile_name`, `exclude_domains`).
3. Open `chrome://extensions/`, enable Developer Mode, and load `extension/`.

## CLI Usage
```bash
# Check workspace alignment only (no writes)
python3 host/ego_sync_cookies.py --align-check

# Sync with strict alignment abort + domain exclusions
python3 host/ego_sync_cookies.py --strict-align --exclude "localhost,127.0.0.1"
```

## License
MIT

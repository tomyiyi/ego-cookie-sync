# ego-cookie-sync

Zero-port **Chrome/Ego Native Messaging** extension for one-way, profile-isolated Cookie synchronization over **SSH + CDP**, built-in **site groups launcher**, and **expiry ledger**.

## Features
- **Zero local HTTP port**: Uses browser-native `NativeMessagingHosts` (`stdio` 4-byte framing), no background server or port exposure.
- **Profile-isolated one-way sync**: Uses a temporary probe tab over CDP (`Network.getAllCookies` -> SSH stdin pipe -> `Network.setCookies`) so other browser profiles are never touched and no plaintext cookies touch disk.
- **Site Groups Launcher**: Organize login URLs into color-coded tab groups; 1-click open a category, open all, or open only **unsynced / expiring (<=7d)** sites.
- **Built-in Expiry Ledger**: Tracks per-domain injected count, estimated expiration date, days remaining, and sync history inside the extension popup and fullscreen `ledger.html`.

## Quick Start
1. Copy `host/ego_cookie_receive.py` and `host/ego_cdp_ensure.sh` to `~/.local/bin/` on your remote Mac.
2. Run `./install.sh` on your local Mac and edit `~/.config/ego-cookie-sync/config.json` (`remote_host`, `source_profile`, `target_profile`).
3. Open `chrome://extensions/`, enable Developer Mode, and load `extension/`.

## License
MIT

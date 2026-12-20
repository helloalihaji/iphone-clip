# iphone-clip

Lightweight **iPhone ↔ Mac** instant clipboard & file bridge using native Swift (`NSPasteboard`), a zero-dependency Python HTTP server, iOS Shortcuts, and an optional Cloudflare Quick Tunnel (`cloudflared`) so it works across different networks (Wi-Fi, 4G/5G, or VPN).

## Features
- **Instant Native Pasteboard (`iphone-clip.swift`):** Copies incoming PNG/JPEG/HEIC/WebP screenshots, RTF rich text, plain text, or files directly onto `NSPasteboard.general` so `Cmd + V` works immediately in any macOS app — with a macOS notification and sound cue.
- **Cross-Network via Cloudflare Tunnel (`tunnel_runner.py`):** Automatically opens a temporary HTTPS tunnel, generates a tokenized QR code (`make_qr.swift`), and builds ready-to-install iOS Shortcuts (`build_shortcuts.py`).
- **Token-Authenticated Web UI (`server.py`):** Mobile-friendly dark web UI to push screenshots/files/text from iPhone to Mac or pull the Mac clipboard back to iPhone.
- **macOS Auto-Start (`install-autostart.sh`):** Installs `LaunchAgents` for both the local HTTP bridge and tunnel runner.

## Quick Start
```bash
# 1. Compile native Swift helpers
swiftc -O iphone-clip.swift -o iphone-clip
swiftc -O make_qr.swift -o make_qr

# 2. Run local server (generates secret.token automatically)
python3 server.py

# 3. Optional: expose over HTTPS tunnel for 4G/5G & generate iOS Shortcut + QR
python3 tunnel_runner.py
```

# iphone-clip

**Send screenshots, photos, files and text from your iPhone straight into your Mac's clipboard, then just press `Cmd + V`.**

![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)
![Platform: macOS + iOS](https://img.shields.io/badge/platform-macOS%20%2B%20iOS-lightgrey?logo=apple)
![Language: Python](https://img.shields.io/badge/language-Python-3776AB?logo=python&logoColor=white)
![Language: Swift](https://img.shields.io/badge/language-Swift-F05138?logo=swift&logoColor=white)

iphone-clip is a lightweight iPhone-to-Mac clipboard and file bridge. It has four parts:

- a small native Swift helper that writes to the macOS pasteboard (`NSPasteboard`),
- a Python HTTP server that uses only the standard library,
- an iOS Shortcut that sends anything from the Share Sheet (or your iPhone clipboard) to the Mac,
- an optional **Cloudflare Quick Tunnel** (`cloudflared`), so it also works when the iPhone and Mac are on different networks (Wi-Fi, 4G/5G or VPN).

---

## Table of contents

- [Features](#features)
- [How it works](#how-it-works)
- [Requirements](#requirements)
- [Installation](#installation)
- [Usage](#usage)
- [Configuration](#configuration)
- [Auto-start on login](#auto-start-on-login)
- [HTTP API](#http-api)
- [Project structure](#project-structure)
- [Security and privacy](#security-and-privacy)
- [Troubleshooting](#troubleshooting)
- [License](#license)

---

## Features

- **Native pasteboard handling (`iphone-clip.swift`)**. Incoming data is detected and put on `NSPasteboard.general`, so `Cmd + V` works in any macOS app:
  - **Images** (PNG, JPEG, HEIC/HEIF, WebP, GIF, TIFF, BMP, AVIF) are copied as PNG + TIFF. The latest one is also saved as `latest-screenshot.png`.
  - **Rich text (RTF)**, for example from Safari, Notes or Telegram, is copied as RTF plus a plain-text fallback.
  - **Plain text and URLs** are copied as text, even when iOS sends them as `application/octet-stream`.
  - **Any other file** (PDF, ZIP, video, ...) is saved to a temporary folder and its file URL is put on the pasteboard, so pasting in Finder pastes the file.
  - A macOS notification and a "Pop" sound confirm every clip.
- **Two-way web UI (`server.py`)**. A mobile-friendly dark web page (in Persian, right-to-left) lets you:
  - upload a photo, screenshot or file,
  - type or paste text into the Mac clipboard,
  - pull the Mac's current text clipboard back to the iPhone,
  - install the iOS Shortcut and see a QR code for the current URL.
- **Token authentication**. Every request from the network needs a random secret token. It is created on first run and stored in `secret.token` with `0600` permissions.
- **Works across networks (`tunnel_runner.py`)**. It starts a Cloudflare Quick Tunnel and, once the public HTTPS URL is known, automatically:
  - generates a QR code with the tokenized URL (`make_qr.swift`),
  - builds the iOS Shortcut (`build_shortcuts.py`),
  - signs it with the macOS `shortcuts` tool.
- **Auto-start (`install-autostart.sh`)**. Writes LaunchAgents for the server and the tunnel runner.

---

## How it works

```text
 iPhone                                   Mac
┌───────────────────────┐                ┌──────────────────────────────────────────┐
│ Share Sheet / Back Tap │                │ server.py  (http://0.0.0.0:8989)         │
│  "Mac-Clipboard"       │── POST /clip ─▶│   checks token, reads body (≤ 50 MB)     │
│  Shortcut              │   ?token=...   │   └─▶ ./iphone-clip <filename> <mime>    │
│                        │                │         (stdin = data)                   │
│ Safari web UI          │◀─ GET /mac-clip│               │                          │
└───────────────────────┘   (pbpaste)    │               ▼                          │
          │                               │        NSPasteboard.general  → Cmd + V   │
          │ different network?            └──────────────────────────────────────────┘
          ▼                                              ▲
  https://<random>.trycloudflare.com ── cloudflared ─────┘  (tunnel_runner.py, optional)
```

1. `server.py` listens on port **8989** on all interfaces.
2. A `POST /clip` with a valid token pipes the request body into the compiled `iphone-clip` binary, with the file name and `Content-Type` as arguments.
3. `iphone-clip` decides whether the data is an image, rich text, plain text or a file, and writes it to the pasteboard.
4. `GET /mac-clip` returns the Mac's current text clipboard (`pbpaste`).
5. When the tunnel is used, `tunnel_runner.py` runs `cloudflared tunnel --url http://127.0.0.1:8989`, reads the `*.trycloudflare.com` URL from its output, and:
   - writes it to `tunnel_url.txt`,
   - regenerates `qr.png`,
   - rebuilds `Mac-Clipboard.shortcut` so they point to the new URL.

### The iOS Shortcut

`build_shortcuts.py` generates the Shortcut as a binary plist. It runs from the Share Sheet or as a widget and does three things:

1. Puts the shared item (or, with no input, your current iPhone clipboard) on the iPhone clipboard.
2. Reads the clipboard.
3. POSTs it as a file to `<base-url>/clip?token=<token>`.

The base URL is the tunnel URL if `tunnel_url.txt` exists, otherwise `http://<Mac hostname>:8989`.

The script also generates an **SSH variant** (`unsigned-ssh.shortcut`). It runs the `iphone-clip` binary on the Mac over SSH instead of HTTP.

---

## Requirements

- **macOS** with:
  - the Swift compiler (`swiftc`, from Xcode or the Command Line Tools),
  - Python 3 (`/usr/bin/python3` is what the LaunchAgents use),
  - the `shortcuts` command-line tool (macOS 12 Monterey or later) to sign the Shortcut.
- **iPhone** with the Shortcuts app.
- **Optional, for cross-network use**: `cloudflared`. The tunnel runner expects it at `/opt/homebrew/bin/cloudflared` (Homebrew on Apple Silicon):

  ```bash
  brew install cloudflared
  ```

No third-party Python packages are needed.

---

## Installation

```bash
git clone https://github.com/helloalihaji/iphone-clip.git
cd iphone-clip

# 1. Compile the native Swift helpers
swiftc -O iphone-clip.swift -o iphone-clip
swiftc -O make_qr.swift -o make_qr
```

The server looks for the `iphone-clip` binary, `qr.png` and the `.shortcut` files **in the same folder as `server.py`**, so keep everything together.

> If you want to use the auto-start script or the SSH Shortcut, put the project in `~/.iphone-clip/`. Both use that path. See [Auto-start on login](#auto-start-on-login).

---

## Usage

### Option A: Same Wi-Fi network (no tunnel)

```bash
# Start the server (creates secret.token on first run)
python3 server.py
```

Build and sign the Shortcut for your local network:

```bash
python3 build_shortcuts.py          # writes unsigned-http.shortcut / unsigned-ssh.shortcut
shortcuts sign --mode anyone \
  --input unsigned-http.shortcut \
  --output Mac-Clipboard.shortcut
```

Create a QR code that opens the web UI, so the server can show it on its page:

```bash
./make_qr "http://$(hostname):8989/?token=$(cat secret.token)" qr.png
```

On the Mac, open <http://127.0.0.1:8989/>. Direct requests from the Mac itself don't need a token. Then scan the QR code with the iPhone camera, or open `http://<your-mac-hostname>:8989/?token=<token>` on the iPhone.

### Option B: Different networks (Cloudflare Quick Tunnel)

Run the server and the tunnel runner side by side:

```bash
python3 server.py
python3 tunnel_runner.py
```

When the tunnel is up, the runner prints `[tunnel_runner] Ready: https://<random>.trycloudflare.com`. At that point `qr.png` and `Mac-Clipboard.shortcut` already point to the tunnel URL.

### On the iPhone

1. Open the web UI and tap the first button to install the **Mac-Clipboard** Shortcut. When you are asked, replace the old version.
2. Share anything (a screenshot, photo, file, text or link) to **Mac-Clipboard** from the Share Sheet. You can also run it with no input to send the iPhone clipboard. Tip: assign it to **Back Tap** in Accessibility settings.
3. On the Mac, press `Cmd + V`.

You can also use the web UI directly to upload a file, send text, or fetch the Mac's clipboard text.

---

## Configuration

There are no config files. Behavior is set by constants and a few environment variables:

| Setting | Where | Default | Description |
| --- | --- | --- | --- |
| Port | `PORT` in `server.py`, `LOCAL_URL` in `tunnel_runner.py`, base URL in `build_shortcuts.py` | `8989` | Change it in all three places. |
| Max upload size | `ClipHandler.MAX_BYTES` in `server.py` | 50 MB | Larger requests get `413`. |
| cloudflared path | `CLOUDFLARED` in `tunnel_runner.py` | `/opt/homebrew/bin/cloudflared` | Change it on Intel Macs (`/usr/local/bin/cloudflared`). |
| `CLIP_LOCAL_HOST` | env var for `build_shortcuts.py` | Mac hostname | Host used in the Shortcut when there is no tunnel. |
| `CLIP_SSH_HOST` | env var for `build_shortcuts.py` | `CLIP_LOCAL_HOST` | SSH host for the SSH Shortcut. |
| `CLIP_SSH_PORT` | env var for `build_shortcuts.py` | `22` | SSH port for the SSH Shortcut. |
| `CLIP_SSH_USER` | env var for `build_shortcuts.py` | current user | SSH user for the SSH Shortcut. |

Generated runtime files (all git-ignored):

| File | Purpose |
| --- | --- |
| `secret.token` | Access token (`0600`). Delete it and restart to rotate the token. |
| `tunnel_url.txt` | Current Cloudflare tunnel URL. |
| `qr.png` | QR code shown in the web UI. |
| `*.shortcut` | Unsigned and signed Shortcut files. |

Non-image files and the latest screenshot are written to `$TMPDIR/iphone-clips/`.

---

## Auto-start on login

`install-autostart.sh` writes two LaunchAgents with `RunAtLoad` and `KeepAlive`:

| Label | Runs | Logs |
| --- | --- | --- |
| `com.local.iphone-clip` | `/usr/bin/python3 ~/.iphone-clip/server.py` | `/tmp/iphone-clip-server.log` / `.err` |
| `com.local.iphone-clip-tunnel` | `/usr/bin/python3 ~/.iphone-clip/tunnel_runner.py` | `/tmp/iphone-clip-tunnel.log` / `.err` |

The paths are fixed, so the project must be in `~/.iphone-clip/`:

```bash
git clone https://github.com/helloalihaji/iphone-clip.git ~/.iphone-clip
cd ~/.iphone-clip
swiftc -O iphone-clip.swift -o iphone-clip
swiftc -O make_qr.swift -o make_qr
zsh install-autostart.sh
```

The script only **writes** the plist files. Load them yourself:

```bash
launchctl load ~/Library/LaunchAgents/com.local.iphone-clip.plist
launchctl load ~/Library/LaunchAgents/com.local.iphone-clip-tunnel.plist
```

To stop and remove them:

```bash
launchctl unload ~/Library/LaunchAgents/com.local.iphone-clip.plist
launchctl unload ~/Library/LaunchAgents/com.local.iphone-clip-tunnel.plist
rm ~/Library/LaunchAgents/com.local.iphone-clip*.plist
```

---

## HTTP API

The token can be sent as an `X-Clip-Token` header or a `?token=` query parameter. The cookie is accepted only where noted.

| Method | Path | Auth | Description |
| --- | --- | --- | --- |
| `GET` | `/` or `/index.html` | token, `clip_token` cookie, or direct Mac loopback | Web UI. Sets the `clip_token` cookie. |
| `GET` | `/qr.png` | token, cookie, or loopback | QR code image (`404` if not generated yet). |
| `GET` | `/Mac-Clipboard.shortcut`, `/Mac-Clipboard-SSH.shortcut` | token, cookie, or loopback | Download the signed Shortcut. Returns `404` if it has not been generated yet. |
| `GET` | `/mac-clip` | token only | Returns the Mac's text clipboard. |
| `POST` | `/clip` | token only | Body = data to copy. Optional `?filename=` or `Content-Disposition` filename, and `Content-Type`. Supports chunked uploads. Returns `{"ok": bool, "summary": "..."}`. |

Example from another machine:

```bash
curl -X POST "http://<mac-host>:8989/clip?filename=note.txt" \
  -H "X-Clip-Token: <your-token>" \
  -H "Content-Type: text/plain; charset=utf-8" \
  --data-binary "Hello from the terminal"
```

---

## Project structure

```text
iphone-clip/
├── iphone-clip.swift     # Native helper: stdin → NSPasteboard (image / RTF / text / file) + notification
├── make_qr.swift         # Native helper: URL → QR code PNG (CoreImage)
├── server.py             # Stdlib HTTP server: web UI, /clip, /mac-clip, token auth
├── tunnel_runner.py      # Starts cloudflared, then regenerates QR + Shortcut for the tunnel URL
├── build_shortcuts.py    # Generates the HTTP and SSH iOS Shortcuts (binary plist)
├── install-autostart.sh  # Writes LaunchAgents for server + tunnel
└── LICENSE
```

---

## Security and privacy

This tool can **write to and read from your Mac's clipboard over the network**, so know how it is protected:

- **What the token protects**: any request from the network needs the secret token. It is 24 random bytes from `secrets.token_urlsafe` and is compared in constant time with `hmac.compare_digest`. Anyone who has the token can push data to your clipboard **and read your Mac's text clipboard** via `/mac-clip`.
- **Where the token appears**:
  - in the QR code,
  - in the URL query string,
  - inside the generated Shortcut (`/clip?token=...`),
  - in the web page itself,
  - in a `clip_token` cookie (valid for one year, `HttpOnly`, `SameSite=Lax`).

  Treat the QR code, the Shortcut file and the URL like a password, and don't share screenshots of them.
- **Rotating the token**: delete `secret.token` and restart the server and tunnel runner. Then reinstall the Shortcut on the iPhone.
- **Loopback exception**: requests that come directly from the Mac itself (`127.0.0.1` / `::1`, `Host` = `127.0.0.1:8989` or `localhost:8989`, and no proxy headers such as `Cf-Connecting-Ip` or `X-Forwarded-For`) can open the web UI, QR code and Shortcut without a token. Requests through the tunnel always carry Cloudflare headers, so they always need the token. `/clip` and `/mac-clip` always need the token.
- **Origin check**: requests with an `Origin` header from a different site are rejected (`403`).
- **Network exposure**:
  - The server binds to `0.0.0.0`, so it is reachable from your local network.
  - With the tunnel, it is reachable from **the whole internet** at a random `trycloudflare.com` URL. That URL changes on every restart, but the token protects it, not the URL.
  - The local server speaks plain HTTP. Only the tunnel URL uses HTTPS.
- **Limits**:
  - Uploads are limited to 50 MB.
  - There is no rate limiting.
  - Request logging is turned off.
- **Files on disk**: received non-image files and the latest screenshot stay in `$TMPDIR/iphone-clips/` until macOS cleans the temp folder.
- **Third parties**: Cloudflare Quick Tunnels are a free, unauthenticated Cloudflare service, and your data passes through Cloudflare when you use one. If you only need it at home, don't run `tunnel_runner.py`.

---

## Troubleshooting

- **`403 Forbidden: Invalid or missing token`**: the token in the URL or Shortcut is old. This happens after `secret.token` was deleted. Open the page again with the current token and reinstall the Shortcut.
- **The Shortcut stopped working after a restart**: Quick Tunnel URLs change on every start. `tunnel_runner.py` rebuilds the Shortcut automatically, so reinstall it from the web UI (choose *Replace*).
- **The web page loads but the QR image or Shortcut download fails**: `qr.png` or `Mac-Clipboard.shortcut` was not generated yet. Run `tunnel_runner.py`, or follow the manual steps in [Option A](#option-a-same-wi-fi-network-no-tunnel).
- **The tunnel does not start**: check that `cloudflared` exists at `/opt/homebrew/bin/cloudflared`, or change `CLOUDFLARED` in `tunnel_runner.py`.
- **`{"ok": false}` from `/clip`**: the `iphone-clip` binary is missing or not compiled next to `server.py`. Run `swiftc -O iphone-clip.swift -o iphone-clip`.
- **No notification**: allow notifications for Script Editor / `osascript` in System Settings > Notifications.
- **Auto-start does nothing**: the LaunchAgents point to `~/.iphone-clip/`, and they must be loaded with `launchctl load`. Check `/tmp/iphone-clip-*.err`.
- **SSH Shortcut**: only the unsigned file (`unsigned-ssh.shortcut`) is generated. To serve it at `/Mac-Clipboard-SSH.shortcut`, sign it yourself:

  ```bash
  shortcuts sign --mode anyone \
    --input unsigned-ssh.shortcut \
    --output Mac-Clipboard-SSH.shortcut
  ```

  It also needs Remote Login (SSH) turned on in macOS.

---

## License

MIT — see [LICENSE](LICENSE).

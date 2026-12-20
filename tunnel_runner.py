#!/usr/bin/env python3
import os
import re
import secrets
import signal
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CLOUDFLARED = "/opt/homebrew/bin/cloudflared"
LOCAL_URL = "http://127.0.0.1:8989"
URL_REGEX = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")

def ensure_token() -> str:
    tf = BASE_DIR / "secret.token"
    if tf.exists():
        t = tf.read_text().strip()
        if len(t) >= 24:
            return t
    t = secrets.token_urlsafe(24)
    tf.write_text(t)
    tf.chmod(0o600)
    return t

def on_tunnel_ready(tunnel_url: str, token: str):
    (BASE_DIR / "tunnel_url.txt").write_text(tunnel_url + "\n")
    full_qr_url = f"{tunnel_url}/?token={token}"

    qr_bin = BASE_DIR / "make_qr"
    if qr_bin.exists():
        subprocess.run([str(qr_bin), full_qr_url, str(BASE_DIR / "qr.png")], check=False)
    else:
        subprocess.run(["/usr/bin/swift", str(BASE_DIR / "make_qr.swift"), full_qr_url, str(BASE_DIR / "qr.png")], check=False)

    subprocess.run([sys.executable, str(BASE_DIR / "build_shortcuts.py")], check=False)
    subprocess.run([
        "/usr/bin/shortcuts", "sign",
        "--mode", "anyone",
        "--input", str(BASE_DIR / "unsigned-http.shortcut"),
        "--output", str(BASE_DIR / "Mac-Clipboard.shortcut"),
    ], check=False)
    print(f"[tunnel_runner] Ready: {tunnel_url}", flush=True)

def main():
    token = ensure_token()
    proc = subprocess.Popen(
        [CLOUDFLARED, "tunnel", "--no-autoupdate", "--url", LOCAL_URL],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    def handle_sig(signum, frame):
        proc.terminate()
        sys.exit(0)

    signal.signal(signal.SIGTERM, handle_sig)
    signal.signal(signal.SIGINT, handle_sig)

    found = False
    assert proc.stdout is not None
    for line in proc.stdout:
        sys.stdout.write(line)
        sys.stdout.flush()
        if not found:
            m = URL_REGEX.search(line)
            if m:
                found = True
                on_tunnel_ready(m.group(0), token)

    sys.exit(proc.wait())

if __name__ == "__main__":
    main()

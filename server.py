#!/usr/bin/env python3
import hmac
import http.cookies
import http.server
import json
import os
import secrets
import subprocess
import urllib.parse
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CLIP_BIN = str(BASE_DIR / "iphone-clip")
PORT = 8989

def get_secret_token() -> str:
    tf = BASE_DIR / "secret.token"
    if tf.exists():
        t = tf.read_text().strip()
        if len(t) >= 24:
            return t
    t = secrets.token_urlsafe(24)
    tf.write_text(t)
    tf.chmod(0o600)
    return t

def get_tunnel_url() -> str:
    uf = BASE_DIR / "tunnel_url.txt"
    if uf.exists():
        return uf.read_text().strip().rstrip("/")
    return ""

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="fa" dir="rtl">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1" />
<title>iPhone → Mac Clipboard</title>
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", sans-serif; }
  body { margin: 0; background: #0a0a0c; color: #f4f4f6; padding: 24px 16px; display: flex; justify-content: center; }
  .card { max-width: 480px; width: 100%; background: #141418; border: 1px solid #27272f; border-radius: 20px; padding: 22px; box-shadow: 0 20px 40px rgba(0,0,0,0.45); }
  h1 { font-size: 20px; margin: 0 0 6px; display: flex; align-items: center; gap: 8px; }
  p.sub { color: #9ca3af; font-size: 13.5px; line-height: 1.6; margin: 0 0 14px; }
  .badge { display: inline-flex; align-items: center; gap: 6px; background: rgba(16,185,129,0.14); border: 1px solid rgba(16,185,129,0.35); color: #34d399; border-radius: 999px; padding: 5px 12px; font-size: 12px; font-weight: 600; margin-bottom: 14px; }
  .qr-box { text-align: center; background: #1c1c22; border: 1px solid #2e2e38; border-radius: 16px; padding: 16px; margin-bottom: 18px; }
  .qr-box img { width: 180px; height: 180px; border-radius: 10px; background: #fff; padding: 8px; }
  .qr-caption { font-size: 12.5px; color: #a1a1aa; margin-top: 8px; line-height: 1.6; }
  .btn { display: flex; align-items: center; justify-content: center; gap: 8px; width: 100%; padding: 14px 16px; border-radius: 12px; font-weight: 600; font-size: 15px; text-decoration: none; border: none; cursor: pointer; transition: transform 0.12s, opacity 0.12s; margin-bottom: 10px; }
  .btn:active { transform: scale(0.98); }
  .btn-primary { background: #3b82f6; color: #fff; }
  .btn-secondary { background: #27272f; color: #e4e4e7; border: 1px solid #3f3f46; font-size: 13.5px; }
  .btn-green { background: #10b981; color: #052e16; }
  .divider { height: 1px; background: #27272f; margin: 18px 0; }
  .status { font-size: 13px; padding: 10px 12px; border-radius: 10px; background: #1c1c24; color: #34d399; margin-top: 10px; display: none; text-align: center; }
  textarea { width: 100%; background: #0f0f13; border: 1px solid #2e2e38; color: #fff; border-radius: 10px; padding: 10px; font-size: 14px; resize: vertical; min-height: 64px; margin-bottom: 10px; }
  .steps { font-size: 13px; color: #d4d4d8; line-height: 1.7; background: #18181f; border-radius: 12px; padding: 12px 16px; margin-top: 12px; }
  code { direction: ltr; display: inline-block; background: #27272f; padding: 2px 6px; border-radius: 5px; font-family: ui-monospace, SFMono-Regular, monospace; font-size: 11.5px; color: #93c5fd; word-break: break-all; }
</style>
</head>
<body>
<div class="card">
  <h1>⚡️ iPhone → Mac Clipboard</h1>
  <div class="badge">🌍 فعال روی هر دو اینترنت مختلف (Wi‑Fi / 4G / 5G / VPN)</div>
  <p class="sub">ارسال آنی اسکرین‌شات، عکس، فایل و متن از هر شبکه‌ای مستقیم به داخل Clipboard مک (فقط روی مک <code>Cmd + V</code> بزن!)</p>

  <div class="qr-box">
    <img src="/qr.png?token=__TOKEN__" alt="QR Code" />
    <div class="qr-caption">با دوربین آیفون اسکن کن (حتی با اینترنت سیم‌کارت 4G/5G)<br/><code>__DISPLAY_URL__</code></div>
  </div>

  <a class="btn btn-primary" href="/Mac-Clipboard.shortcut?token=__TOKEN__">
    📲 ۱. نصب شورتکات جهانی آیفون (کارکرد روی همه نت‌ها)
  </a>

  <div class="divider"></div>

  <input type="file" id="fileInput" style="display:none" onchange="sendFile(this.files[0])" />
  <button class="btn btn-green" onclick="document.getElementById('fileInput').click()">
    🖼 ارسال سریع عکس / اسکرین‌شات / فایل از همین صفحه
  </button>

  <textarea id="textInput" placeholder="یا متنی که می‌خوای بره تو کلیپ‌بورد مک رو اینجا بنویس/پیست کن..."></textarea>
  <button class="btn btn-secondary" onclick="sendText()">📋 کپی متن در کلیپ‌بورد مک</button>
  <button class="btn btn-secondary" onclick="getMacClip()">📥 گرفتن آخرین متنِ کلیپ‌بورد مک روی آیفون</button>

  <div id="statusBox" class="status"></div>

  <div class="steps">
    <strong>چطور روی ۲ اینترنت مختلف استفاده کنی؟</strong><br/>
    ۱. QR بالا رو اسکن کن و شورتکات جدید <b>Mac-Clipboard</b> رو نصب (Replace) کن.<br/>
    ۲. حالا حتی اگر گوشیت رو اینترنت سیم‌کارت (4G/5G) یا VPN باشه و مک رو وای‌فای خونه، از Share Sheet یا Back Tap بفرستی درجا میاد تو کلیپ‌بورد مک!
  </div>
</div>

<script>
const CLIP_TOKEN = "__TOKEN__";
const statusBox = document.getElementById('statusBox');
function showStatus(msg, isErr) {
  statusBox.style.display = 'block';
  statusBox.style.color = isErr ? '#f87171' : '#34d399';
  statusBox.textContent = msg;
}
async function sendFile(file) {
  if (!file) return;
  showStatus('در حال ارسال به کلیپ‌بورد مک...', false);
  try {
    const res = await fetch('/clip?filename=' + encodeURIComponent(file.name), {
      method: 'POST',
      headers: {
        'Content-Type': file.type || 'application/octet-stream',
        'X-Clip-Token': CLIP_TOKEN
      },
      body: file
    });
    const data = await res.json();
    showStatus('✅ رفت توی کلیپ‌بورد مک! الان روی مک Cmd+V بزن (' + data.summary + ')', false);
  } catch (e) {
    showStatus('❌ خطا در ارسال: ' + e.message, true);
  }
}
async function sendText() {
  const val = document.getElementById('textInput').value;
  if (!val.trim()) return;
  showStatus('در حال کپی در مک...', false);
  try {
    const res = await fetch('/clip', {
      method: 'POST',
      headers: {
        'Content-Type': 'text/plain; charset=utf-8',
        'X-Clip-Token': CLIP_TOKEN
      },
      body: val
    });
    const data = await res.json();
    showStatus('✅ متن کپی شد! روی مک Cmd+V بزن.', false);
  } catch (e) {
    showStatus('❌ خطا: ' + e.message, true);
  }
}
async function getMacClip() {
  showStatus('در حال دریافت کلیپ‌بورد مک...', false);
  try {
    const res = await fetch('/mac-clip', {
      headers: { 'X-Clip-Token': CLIP_TOKEN }
    });
    const text = await res.text();
    document.getElementById('textInput').value = text;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(text);
      showStatus('✅ کلیپ‌بورد مک توی آیفونت کپی شد!', false);
    } else {
      showStatus('✅ متن مک دریافت شد (توی کادر بالا اومد).', false);
    }
  } catch (e) {
    showStatus('❌ خطا: ' + e.message, true);
  }
}
</script>
</body>
</html>
"""

class ClipHandler(http.server.BaseHTTPRequestHandler):
    MAX_BYTES = 50 * 1024 * 1024  # 50 MB limit
    PROXY_HEADERS = ("Cf-Connecting-Ip", "Cf-Ray", "X-Forwarded-For", "X-Forwarded-Host", "Forwarded")

    def log_message(self, format, *args):
        pass

    def _is_direct_mac_loopback(self) -> bool:
        client_ip = self.client_address[0] if self.client_address else ""
        if client_ip.startswith("::ffff:"):
            client_ip = client_ip[7:]
        if client_ip not in ("127.0.0.1", "::1"):
            return False
        if any(self.headers.get(h) for h in self.PROXY_HEADERS):
            return False
        host = self.headers.get("Host", "")
        return host in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def _extract_token(self, parsed_url, allow_cookie: bool) -> str:
        hdr = self.headers.get("X-Clip-Token", "").strip()
        if hdr:
            return hdr
        qs = urllib.parse.parse_qs(parsed_url.query)
        q_tok = qs.get("token", [""])[0].strip()
        if q_tok:
            return q_tok
        if allow_cookie:
            raw_cookie = self.headers.get("Cookie", "")
            if raw_cookie:
                c = http.cookies.SimpleCookie()
                try:
                    c.load(raw_cookie)
                    if "clip_token" in c:
                        return c["clip_token"].value.strip()
                except Exception:
                    pass
        return ""

    def _authorize(self, parsed_url, allow_cookie: bool = False, allow_mac_loopback: bool = False) -> bool:
        origin = self.headers.get("Origin", "")
        host = self.headers.get("Host", "")
        if origin and origin not in (f"http://{host}", f"https://{host}", f"http://127.0.0.1:{PORT}", f"http://localhost:{PORT}"):
            self.send_response(403)
            self.end_headers()
            return False

        if allow_mac_loopback and self._is_direct_mac_loopback():
            return True

        secret = get_secret_token()
        provided = self._extract_token(parsed_url, allow_cookie=allow_cookie)
        if provided and hmac.compare_digest(provided, secret):
            return True

        self.send_response(403)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"403 Forbidden: Invalid or missing token")
        return False

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path in ("/", "/index.html"):
            if not self._authorize(parsed, allow_cookie=True, allow_mac_loopback=True):
                return
            secret = get_secret_token()
            tunnel_url = get_tunnel_url()
            display_url = tunnel_url if tunnel_url else f"http://127.0.0.1:{PORT}"
            html = HTML_TEMPLATE.replace("__TOKEN__", secret).replace("__DISPLAY_URL__", display_url)
            body = html.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            is_https = self.headers.get("X-Forwarded-Proto", "") == "https"
            sec_flag = "; Secure" if is_https else ""
            self.send_header("Set-Cookie", f"clip_token={secret}; Path=/; Max-Age=31536000; HttpOnly; SameSite=Lax{sec_flag}")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif path == "/qr.png":
            if not self._authorize(parsed, allow_cookie=True, allow_mac_loopback=True):
                return
            qr_file = BASE_DIR / "qr.png"
            if not qr_file.is_file():
                self.send_response(404)
                self.end_headers()
                return
            data = qr_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif path in ("/Mac-Clipboard.shortcut", "/Mac-Clipboard-SSH.shortcut"):
            if not self._authorize(parsed, allow_cookie=True, allow_mac_loopback=True):
                return
            fname = path.lstrip("/")
            shortcut_file = BASE_DIR / fname
            if not shortcut_file.is_file():
                self.send_response(404)
                self.end_headers()
                return
            data = shortcut_file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "application/x-shortcut")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        elif path == "/mac-clip":
            if not self._authorize(parsed, allow_cookie=False, allow_mac_loopback=False):
                return
            proc = subprocess.run(["/usr/bin/pbpaste"], capture_output=True)
            data = proc.stdout
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            self.send_response(404)
            self.end_headers()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/clip":
            self.send_response(404)
            self.end_headers()
            return
        if not self._authorize(parsed, allow_cookie=False, allow_mac_loopback=False):
            return

        te = self.headers.get("Transfer-Encoding", "").lower()
        if "chunked" in te:
            chunks = []
            total = 0
            while True:
                line = self.rfile.readline(65537).strip()
                if not line:
                    break
                chunk_len = int(line.split(b";")[0], 16)
                if chunk_len == 0:
                    self.rfile.readline(65537)
                    break
                total += chunk_len
                if total > self.MAX_BYTES:
                    self.send_response(413)
                    self.end_headers()
                    return
                chunks.append(self.rfile.read(chunk_len))
                self.rfile.read(2)  # CRLF
            data = b"".join(chunks)
        else:
            length = int(self.headers.get("Content-Length", "0"))
            if length > self.MAX_BYTES:
                self.send_response(413)
                self.end_headers()
                return
            data = self.rfile.read(length) if length > 0 else b""
        content_type = self.headers.get("Content-Type", "application/octet-stream")
        qs = urllib.parse.parse_qs(parsed.query)
        filename = qs.get("filename", [""])[0]

        if not filename:
            cd = self.headers.get("Content-Disposition", "")
            if "filename=" in cd:
                filename = cd.split("filename=")[-1].strip('"; ')

        proc = subprocess.run(
            [CLIP_BIN, filename, content_type],
            input=data,
            capture_output=True,
        )
        out = proc.stdout.decode("utf-8", errors="replace").strip()
        resp = json.dumps({"ok": proc.returncode == 0, "summary": out}).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(resp)))
        self.end_headers()
        self.wfile.write(resp)

if __name__ == "__main__":
    server = http.server.ThreadingHTTPServer(("0.0.0.0", PORT), ClipHandler)
    print(f"iPhone-to-Mac Clipboard server listening on http://0.0.0.0:{PORT}")
    server.serve_forever()

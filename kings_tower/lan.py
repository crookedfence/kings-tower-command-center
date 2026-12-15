"""Optional view-only page for phones on the same Wi-Fi.

Off until someone turns it on. The first time it is turned on, a PIN is
written into config.json and that file is kept private. The page can
read the same tower screen. It cannot change anything, and it never
sees the trading keys.

Bind address and port are settings, so a tunnel can point at them later.
This file does not open a tunnel and does not send phone alerts.
"""

from __future__ import annotations

import ipaddress
import os
import secrets
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from kings_tower.paths import package_root, read_config, write_config

DEFAULT_BIND = "0.0.0.0"
DEFAULT_PORT = 8765
# New PINs only. A token already saved in config.json is left alone, including a short one.
PIN_BYTES = 16
FAIL_LIMIT = 8
FAIL_WINDOW = 60.0
_LOCK = threading.Lock()
_FAIL_GUARD = threading.Lock()
_FAILS: dict[str, list[float]] = {}
_STATE: dict = {"httpd": None, "thread": None, "signature": None, "error": ""}


def reset_failures() -> None:
    with _FAIL_GUARD:
        _FAILS.clear()


def _note_failure(ip: str) -> None:
    now = time.time()
    with _FAIL_GUARD:
        recent = [stamp for stamp in _FAILS.get(ip, []) if now - stamp < FAIL_WINDOW]
        recent.append(now)
        _FAILS[ip] = recent


def _clear_failures(ip: str) -> None:
    with _FAIL_GUARD:
        _FAILS.pop(ip, None)


def _limited(ip: str) -> bool:
    now = time.time()
    with _FAIL_GUARD:
        recent = [stamp for stamp in _FAILS.get(ip, []) if now - stamp < FAIL_WINDOW]
        _FAILS[ip] = recent
        return len(recent) >= FAIL_LIMIT


def _lan(data: dict | None = None) -> dict:
    raw = data if data is not None else read_config()
    block = raw.get("lan") if isinstance(raw.get("lan"), dict) else {}
    port = block.get("port", DEFAULT_PORT)
    try:
        port = int(port)
    except (TypeError, ValueError):
        port = DEFAULT_PORT
    return {
        "enabled": bool(block.get("enabled")),
        "bind": str(block.get("bind") or DEFAULT_BIND),
        "port": port,
        "token": str(block.get("token") or ""),
    }


def clean_bind(value: str) -> str:
    text = (value or DEFAULT_BIND).strip() or DEFAULT_BIND
    if text == "0.0.0.0":
        return text
    try:
        ip = ipaddress.ip_address(text)
    except ValueError as exc:
        raise ValueError("Listen address must be an address on this computer.") from exc
    if not (ip.is_private or ip.is_loopback):
        raise ValueError("Listen address must be an address on this computer.")
    return str(ip)


def clean_port(value) -> int:
    try:
        port = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("Port must be a number from 1024 to 65535.") from exc
    if port < 1024 or port > 65535:
        raise ValueError("Port must be a number from 1024 to 65535.")
    return port


def update(enabled: bool, bind: str, port, home: Path, demo: bool, source_kind: str) -> dict:
    data = read_config()
    block = data.get("lan") if isinstance(data.get("lan"), dict) else {}
    block = dict(block)
    block["enabled"] = bool(enabled)
    if bind:
        block["bind"] = clean_bind(bind)
    else:
        block["bind"] = clean_bind(str(block.get("bind") or DEFAULT_BIND))
    if port not in (None, ""):
        block["port"] = clean_port(port)
    else:
        block["port"] = clean_port(block.get("port", DEFAULT_PORT))
    if block["enabled"] and not block.get("token"):
        block["token"] = secrets.token_hex(PIN_BYTES)
    data["lan"] = block
    write_config(data)
    sync(home, demo=demo, source_kind=source_kind)
    return status(include_secret=True)


def sync(home: Path, demo: bool = False, source_kind: str = "config") -> None:
    """Start or stop the page so it matches config. Safe to call often."""
    cfg = _lan()
    if not cfg["enabled"] or not cfg["token"]:
        stop()
        return
    signature = (cfg["bind"], cfg["port"], cfg["token"], str(home), bool(demo))
    with _LOCK:
        alive = _STATE["thread"] is not None and _STATE["thread"].is_alive()
        if alive and _STATE["signature"] == signature:
            return
    stop()
    try:
        bind = clean_bind(cfg["bind"])
        port = clean_port(cfg["port"])
    except ValueError:
        return
    handler = _handler_class()
    try:
        httpd = ThreadingHTTPServer((bind, port), handler)
    except OSError as exc:
        _STATE["error"] = "already listening" if getattr(exc, "errno", None) in (98, 48) else exc.__class__.__name__
        return
    httpd.token = cfg["token"]
    httpd.home = Path(home)
    httpd.demo = bool(demo)
    httpd.source_kind = source_kind
    thread = threading.Thread(target=httpd.serve_forever, name="kings-tower-lan", daemon=True)
    thread.start()
    with _LOCK:
        _STATE["httpd"] = httpd
        _STATE["thread"] = thread
        _STATE["signature"] = signature
        _STATE["error"] = ""


def stop() -> None:
    with _LOCK:
        httpd = _STATE.get("httpd")
        _STATE["httpd"] = None
        _STATE["thread"] = None
        _STATE["signature"] = None
    if httpd is None:
        return
    threading.Thread(target=httpd.shutdown, daemon=True).start()
    try:
        httpd.server_close()
    except OSError:
        pass


def listening() -> bool:
    thread = _STATE.get("thread")
    if thread is not None and thread.is_alive():
        return True
    cfg = _lan()
    if not cfg["enabled"]:
        return False
    host = "127.0.0.1" if cfg["bind"] in ("0.0.0.0", "") else cfg["bind"]
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(0.2)
    try:
        sock.connect((host, cfg["port"]))
        return True
    except OSError:
        return False
    finally:
        sock.close()


def lan_host(bind: str) -> str:
    if bind and bind != "0.0.0.0":
        return bind
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("192.0.2.1", 9))
        return sock.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        sock.close()


def page_url(cfg: dict | None = None) -> str:
    cfg = cfg or _lan()
    if not cfg["token"]:
        return ""
    host = lan_host(cfg["bind"])
    return f"http://{host}:{cfg['port']}/?k={cfg['token']}"


def _qr_svg(text: str) -> str:
    if not text:
        return ""
    import io
    import segno
    buf = io.BytesIO()
    segno.make(text, error="m").save(buf, kind="svg", xmldecl=False, svgns=True, scale=4, border=2)
    return buf.getvalue().decode("utf-8")


def status(include_secret: bool = False) -> dict:
    cfg = _lan()
    info = {
        "enabled": cfg["enabled"],
        "bind": cfg["bind"],
        "port": cfg["port"],
        "listening": listening() if cfg["enabled"] else False,
        "url": "",
        "pin": "",
        "qr_svg": "",
    }
    if include_secret and cfg["enabled"] and cfg["token"]:
        info["url"] = page_url(cfg)
        info["pin"] = cfg["token"]
        try:
            info["qr_svg"] = _qr_svg(info["url"])
        except Exception:
            info["qr_svg"] = ""
    return info


def _strip(value):
    if isinstance(value, dict):
        out = {}
        for key, item in value.items():
            if key in {"home", "origin", "home_kind", "foreign", "cmd"}:
                continue
            out[key] = _strip(item)
        return out
    if isinstance(value, list):
        return [_strip(item) for item in value]
    if isinstance(value, str) and ".env" in value:
        return ""
    return value


def _handler_class():
    web = package_root() / "web"

    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, fmt: str, *args) -> None:
            return

        def do_POST(self):
            self._send(405, b"method not allowed", "text/plain; charset=utf-8")

        do_PUT = do_POST
        do_DELETE = do_POST
        do_PATCH = do_POST

        def do_GET(self):
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            if not self._allowed(parsed):
                ip = self.client_address[0] if self.client_address else ""
                _note_failure(ip)
                if _limited(ip):
                    self._send(429, b'{"ok":false}', "application/json", ["Retry-After: 60"])
                    return
                if path == "/":
                    self._send(401, _pin_page().encode("utf-8"), "text/html; charset=utf-8")
                    return
                self._send(401, b'{"ok":false}', "application/json")
                return
            _clear_failures(self.client_address[0] if self.client_address else "")
            if path in ("/api/state", "/api/quotes", "/api/market", "/api/activity", "/api/lan"):
                self._api(path)
                return
            if path == "/":
                self._file(web / "index.html", set_cookie=True)
                return
            rel = path.lstrip("/")
            target = (web / rel).resolve()
            if web.resolve() not in target.parents and target != (web / "index.html").resolve():
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            self._file(target, set_cookie=False)

        def _allowed(self, parsed) -> bool:
            expected = getattr(self.server, "token", "")
            query = parse_qs(parsed.query)
            found = ""
            if query.get("k"):
                found = query["k"][0]
            header = self.headers.get("X-KT-Token") or ""
            cookie = ""
            raw = self.headers.get("Cookie") or ""
            for part in raw.split(";"):
                part = part.strip()
                if part.startswith("kt="):
                    cookie = part[3:]
            for candidate in (header, cookie, found):
                if candidate and expected and len(candidate) == len(expected) and secrets.compare_digest(candidate, expected):
                    return True
            return False

        def _api(self, path: str) -> None:
            import json
            home = self.server.home
            demo = self.server.demo
            kind = getattr(self.server, "source_kind", "config")
            if path == "/api/state":
                from kings_tower.desk import build_state
                payload = _strip(build_state(home, kind, demo))
            elif path == "/api/quotes":
                from kings_tower.desk import build_state
                from kings_tower.quotes import get_quotes
                levels = {}
                try:
                    for bot in build_state(home, kind, demo).get("bots") or []:
                        if bot.get("id") == "the_call":
                            levels = bot.get("levels") or {}
                except Exception:
                    levels = {}
                payload = _strip(get_quotes(home, levels=levels))
            elif path == "/api/market":
                from kings_tower.market import market_phase
                payload = market_phase()
            elif path == "/api/activity":
                from kings_tower.scheduler import activity
                payload = _strip(activity(home))
            else:
                payload = status(include_secret=True)
            body = json.dumps(payload).encode("utf-8")
            self._send(200, body, "application/json")

        def _file(self, path: Path, set_cookie: bool) -> None:
            if not path.is_file():
                self._send(404, b"not found", "text/plain; charset=utf-8")
                return
            data = path.read_bytes()
            extra = []
            if set_cookie:
                token = self.server.token
                extra.append(f"Set-Cookie: kt={token}; HttpOnly; SameSite=Lax; Path=/")
            self._send(200, data, _mime(path), extra)

        def _send(self, code: int, body: bytes, content_type: str, extra: list | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for item in extra or []:
                name, value = item.split(": ", 1)
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(body)

    return Handler


def _mime(path: Path) -> str:
    return {
        ".html": "text/html; charset=utf-8",
        ".js": "text/javascript; charset=utf-8",
        ".css": "text/css; charset=utf-8",
        ".json": "application/json",
        ".webmanifest": "application/manifest+json",
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".svg": "image/svg+xml",
        ".woff2": "font/woff2",
        ".webm": "video/webm",
        ".mp4": "video/mp4",
    }.get(path.suffix.lower(), "application/octet-stream")


def _pin_page() -> str:
    return """<!DOCTYPE html>
<html lang="en"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Kings Tower</title>
<style>
  body { margin: 0; min-height: 100vh; display: grid; place-items: center; background: #0a0a0a; color: #f3f1ec; font-family: sans-serif; }
  form { width: min(360px, 92vw); }
  h1 { font-size: 18px; letter-spacing: 0.16em; color: #d4a24c; font-weight: 600; }
  input { width: 100%; box-sizing: border-box; margin: 12px 0; padding: 14px; font-size: 18px; background: #101114; color: #f3f1ec; border: 1px solid rgba(212,162,76,0.4); border-radius: 10px; }
  button { width: 100%; min-height: 48px; background: transparent; color: #d4a24c; border: 1px solid rgba(212,162,76,0.7); border-radius: 10px; letter-spacing: 0.14em; font-size: 14px; }
</style>
</head><body>
<form method="get" action="/">
  <h1>KINGS TOWER</h1>
  <p>Enter the PIN from the computer.</p>
  <input name="k" autocomplete="off" inputmode="text" autocapitalize="off">
  <button type="submit">Open</button>
</form>
</body></html>
"""

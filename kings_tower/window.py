"""Native window. The page is local. It is not a browser tab."""

from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

from kings_tower.desk import build_state
from kings_tower.paths import config_path, package_root, valid_home
from kings_tower.quotes import get_quotes
from kings_tower.scheduler import activity, SERVICE_NAME


class DeskApi:
    def __init__(self, home: Path, source_kind: str, demo: bool):
        self.home = Path(home)
        self.kind = source_kind
        self.demo = demo
        self._window = None

    def get_state(self) -> dict:
        return build_state(self.home, self.kind, self.demo)

    def get_market(self) -> dict:
        from kings_tower.market import market_phase
        return market_phase()

    def get_quotes(self) -> dict:
        levels = {}
        try:
            for bot in build_state(self.home, self.kind, self.demo).get("bots") or []:
                if bot.get("id") != "the_call":
                    continue
                levels = bot.get("levels") or {}
        except Exception:
            levels = {}
        return get_quotes(self.home, levels=levels)

    def get_activity(self) -> dict:
        """Service status and recent job notes. Does not run the jobs."""
        return activity(self.home)

    def restart_service(self) -> dict:
        import subprocess
        try:
            subprocess.run(
                ["systemctl", "--user", "restart", SERVICE_NAME],
                check=False, timeout=20,
            )
        except (OSError, subprocess.TimeoutExpired):
            pass
        return activity(self.home)

    def set_alerts_muted(self, muted: bool) -> dict:
        from kings_tower.notify import set_muted
        set_muted(bool(muted))
        return {"ok": True, "muted": bool(muted)}

    def set_demo(self, value: bool) -> dict:
        self.demo = bool(value)
        return self.get_state()

    def set_home(self, path: str) -> dict:
        folder = Path(path).expanduser()
        if not valid_home(folder):
            return {"ok": False, "message": "That folder needs kings_call/engine.py."}
        from kings_tower.paths import read_config, write_config
        data = read_config()
        data["kings_call_home"] = str(folder.resolve())
        write_config(data)
        self.home = folder.resolve()
        self.kind = "config"
        return {"ok": True, "message": "Saved.", "state": self.get_state()}

    def get_lan(self) -> dict:
        from kings_tower.lan import status
        return status(include_secret=True)

    def set_lan(self, payload) -> dict:
        from kings_tower.lan import update
        if not isinstance(payload, dict):
            payload = {}
        try:
            info = update(
                enabled=bool(payload.get("enabled")),
                bind=str(payload.get("bind") or ""),
                port=payload.get("port"),
                home=self.home,
                demo=self.demo,
                source_kind=self.kind,
            )
        except ValueError as exc:
            return {"ok": False, "message": str(exc)}
        info["ok"] = True
        info["message"] = "Phone link saved." if info.get("enabled") else "Phone link off."
        return info

    def close_window(self) -> None:
        if self._window is not None:
            self._window.destroy()


def _grab(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if "DISPLAY" not in env:
        env["DISPLAY"] = ":99"
    subprocess.run(
        ["import", "-window", "root", str(path)],
        check=False,
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def _tour(window, folder: str) -> None:
    out = Path(folder)
    for _ in range(80):
        try:
            ready = window.evaluate_js("window.KT && window.KT.booted")
        except Exception:
            ready = False
        if ready in (True, "true", "True"):
            break
        time.sleep(0.25)
    time.sleep(1.0)
    window.evaluate_js("KT.show('dashboard'); KT.resetView(); KT.paintTimeline({plan:'done', update:'done', grade:'pending'});")
    for _ in range(40):
        ready = window.evaluate_js("(window.KT && KT.quotes && KT.quotes.candles && KT.quotes.candles.length) || 0")
        try:
            if int(ready) > 0:
                break
        except (TypeError, ValueError):
            pass
        time.sleep(0.25)
    window.evaluate_js("KT.paintRight()")
    time.sleep(0.4)
    _audit(window, out / "prices.json")
    _grab(out / "01-city.png")
    window.evaluate_js("KTScene._setHover('the_call', {clientX: 782, clientY: 400});")
    time.sleep(0.35)
    _grab(out / "07-hover.png")
    if os.environ.get("KT_HOVER_ALL") == "1":
        for key in ("hq", "far_left", "mid_left", "the_call", "far_right", "front_right"):
            window.evaluate_js("KTScene._setHover('%s', {clientX: 400, clientY: 400});" % key)
            time.sleep(0.25)
            _grab(out / ("hover-" + key + ".png"))
    window.evaluate_js("KTScene._setHover(null, null);")
    window.evaluate_js("KT.select('the_call');")
    time.sleep(0.04)
    _grab(out / "fade-0.png")
    time.sleep(0.09)
    _grab(out / "fade-1.png")
    time.sleep(0.14)
    _grab(out / "fade-2.png")
    time.sleep(0.4)
    _grab(out / "02-transition.png")
    time.sleep(0.7)
    window.evaluate_js("KTRoom.preview('waiting');")
    time.sleep(1.4)
    _grab(out / "03-waiting.png")
    window.evaluate_js("KTRoom.preview('trade');")
    time.sleep(1.4)
    _grab(out / "04-in-trade.png")
    window.evaluate_js("KTRoom.preview('target');")
    time.sleep(1.4)
    _grab(out / "05-target.png")
    window.evaluate_js("KTRoom.preview('idle');")
    time.sleep(1.4)
    _audit(window, out / "prices-room.json")
    _grab(out / "08-idle.png")
    window.evaluate_js("KT.select('hq');")
    time.sleep(1.6)
    _grab(out / "09-hq.png")
    window.evaluate_js("KT.resetView();")
    time.sleep(1.0)
    _grab(out / "06-back.png")
    window.evaluate_js("KT.show('performance');")
    time.sleep(0.4)
    _grab(out / "10-performance.png")
    window.evaluate_js("KT.show('journal');")
    time.sleep(0.5)
    _grab(out / "06-journal.png")
    if os.environ.get("KT_SKIP_MOTION") != "1":
        _robot_motion(window, out)
    window.destroy()


def _robot_motion(window, out: Path) -> None:
    """Prove the robot clock moves in both rooms, and the fade survives abuse."""
    import json

    def sample() -> dict:
        raw = window.evaluate_js("JSON.stringify(KTRoom.motionSample())")
        if not isinstance(raw, str):
            return {}
        return json.loads(raw)

    report: dict = {}
    for key, select in (("call", "the_call"), ("hq", "hq")):
        window.evaluate_js("KT.select('%s'); KTRoom.preview('waiting');" % select)
        time.sleep(1.2)
        first = sample()
        time.sleep(0.7)
        _grab(out / ("robot-%s-a.png" % key))
        time.sleep(0.55)
        second = sample()
        _grab(out / ("robot-%s-b.png" % key))
        video_delta = float(second.get("currentTime") or 0) - float(first.get("currentTime") or 0)
        frame_delta = float(second.get("frameTime") or 0) - float(first.get("frameTime") or 0)
        report[key] = {
            "first": first,
            "second": second,
            "currentTimeDelta": round(video_delta, 3),
            "frameTimeDelta": round(frame_delta, 3),
            "advanced": video_delta > 0.05 or frame_delta > 0.05,
        }
    window.evaluate_js("KT.resetView();")
    time.sleep(0.05)
    window.evaluate_js("KT.select('the_call');")
    time.sleep(0.04)
    window.evaluate_js("KT.select('hq');")
    time.sleep(0.05)
    window.evaluate_js("KT.resetView();")
    time.sleep(0.05)
    window.evaluate_js("KT.select('the_call');")
    try:
        window.resize(1100, 700)
    except Exception as exc:
        report["resizeError"] = str(exc)
    time.sleep(0.3)
    try:
        window.resize(1366, 768)
    except Exception:
        pass
    time.sleep(0.45)
    raw = window.evaluate_js(
        "JSON.stringify({open: !!KTRoom.open, shown: document.getElementById('room').classList.contains('in')})"
    )
    report["stress"] = json.loads(raw) if isinstance(raw, str) else {}
    report["ok"] = bool(report["call"]["advanced"] and report["hq"]["advanced"] and report["stress"].get("open"))
    (out / "robot-motion.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    if not report["ok"]:
        raise RuntimeError("robot motion did not advance: " + json.dumps(report))


def _audit(window, path: Path) -> None:
    raw = window.evaluate_js("JSON.stringify(KT.auditPrices())")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(raw if isinstance(raw, str) else "{}", encoding="utf-8")
    import json
    data = json.loads(path.read_text(encoding="utf-8"))
    offenders = data.get("offenders") or []
    if offenders:
        raise RuntimeError("prices more than 1.5% from the header: " + ", ".join(offenders))


def _prefer_webkit_gpu() -> None:
    """Make the GTK web view follow the window, and keep its spare area dark.

    A maximized Cinnamon window was leaving WebKit at the size it opened, so
    the rest of the 3440 screen stayed the toolkit's white. The view is told
    to fill, its background is the same night as the page, and every size
    change pokes the page to lay out again.
    """
    try:
        import gi
        gi.require_version("Gtk", "3.0")
        gi.require_version("Gdk", "3.0")
        gi.require_version("WebKit2", "4.1")
        from gi.repository import Gdk, GLib, Gtk, WebKit2
        from webview.platforms import gtk as gtk_backend
    except Exception:
        return
    original = gtk_backend.BrowserView.__init__
    if getattr(original, "_kt_fill", False):
        return
    policy = getattr(WebKit2, "HardwareAccelerationPolicy", None)
    always = getattr(policy, "ALWAYS", None) if policy else None
    dark = Gdk.RGBA()
    dark.parse("#0a0a0a")

    def prepare(self) -> None:
        web = getattr(self, "webview", None)
        window = getattr(self, "window", None)
        if web is None or window is None:
            return
        if always is not None:
            try:
                web.get_settings().set_hardware_acceleration_policy(always)
                web.set_zoom_level(1.0)
            except Exception:
                pass
        try:
            web.set_background_color(dark)
        except Exception:
            pass
        provider = Gtk.CssProvider()
        provider.load_from_data(b"window, scrolledwindow { background-color: #0a0a0a; }")
        window.get_style_context().add_provider(provider, Gtk.STYLE_PROVIDER_PRIORITY_USER)
        scrolled = window.get_child()
        for widget in (scrolled, web):
            if widget is None:
                continue
            widget.set_hexpand(True)
            widget.set_vexpand(True)
            widget.set_halign(Gtk.Align.FILL)
            widget.set_valign(Gtk.Align.FILL)
        state = {"w": 0, "h": 0, "busy": False}

        def ping() -> bool:
            try:
                web.run_javascript("window.dispatchEvent(new Event('resize'));")
            except Exception:
                pass
            return False

        def sync(*_args) -> bool:
            if state["busy"]:
                return False
            alloc = window.get_allocation()
            width, height = int(alloc.width), int(alloc.height)
            if width < 2 or height < 2 or (width == state["w"] and height == state["h"]):
                return False
            state["w"] = width
            state["h"] = height
            state["busy"] = True
            # A size request makes WebKit adopt the new window. Releasing it
            # on the next turn lets a later shrink follow the window again.
            web.set_size_request(width, height)

            def release() -> bool:
                web.set_size_request(-1, -1)
                web.queue_resize()
                state["busy"] = False
                ping()
                return False

            GLib.timeout_add(40, release)
            return False

        window.connect("size-allocate", sync)
        window.connect("window-state-event", lambda *_args: GLib.idle_add(sync))

    def wrapped(self, *args, **kwargs):
        original(self, *args, **kwargs)
        prepare(self)

    wrapped._kt_fill = True
    wrapped._kt_gpu = True
    gtk_backend.BrowserView.__init__ = wrapped


def run(home: Path, source_kind: str, demo: bool, size: tuple[int, int], shots: str | None) -> None:
    import webview

    _prefer_webkit_gpu()
    api = DeskApi(home, source_kind, demo)
    index = package_root() / "web" / "index.html"
    width, height = size
    window = webview.create_window(
        "Kings Tower",
        url=index.as_uri(),
        js_api=api,
        width=width,
        height=height,
        x=0,
        y=0,
        background_color="#07080C",
        text_select=False,
    )
    api._window = window
    if shots:
        webview.start(lambda: _tour(window, shots), gui="gtk")
    else:
        webview.start(gui="gtk")

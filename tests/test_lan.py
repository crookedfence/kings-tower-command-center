import json
import os
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from kings_tower.lan import (
    FAIL_LIMIT,
    PIN_BYTES,
    _handler_class,
    _mime,
    clean_bind,
    clean_port,
    reset_failures,
    status,
    update,
)
from kings_tower.paths import read_config


class LanConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(self.id().replace(".", "_") + "-config.json")
        if self.tmp.exists():
            self.tmp.unlink()
        os.environ["KINGS_TOWER_CONFIG"] = str(self.tmp.resolve())

    def tearDown(self):
        _stop()
        os.environ.pop("KINGS_TOWER_CONFIG", None)
        if self.tmp.exists():
            self.tmp.unlink()

    def test_phone_link_is_off_until_enabled(self):
        info = status(include_secret=True)
        self.assertFalse(info["enabled"])
        self.assertEqual(info["url"], "")
        self.assertEqual(info["pin"], "")

    def test_first_enable_writes_a_private_pin(self):
        home = Path(__file__).resolve().parent.parent / "vendor" / "kings-call-python"
        info = update(True, "127.0.0.1", 8765, home, True, "vendored")
        self.addCleanup(_stop)
        self.assertTrue(info["enabled"])
        self.assertEqual(len(info["pin"]), PIN_BYTES * 2)
        self.assertGreater(len(info["pin"]), 8)
        self.assertIn(info["pin"], info["url"])
        self.assertIn("<svg", info["qr_svg"])
        mode = self.tmp.stat().st_mode & 0o777
        self.assertEqual(mode, 0o600)
        again = update(True, "127.0.0.1", 8765, home, True, "vendored")
        self.assertEqual(again["pin"], info["pin"])
        saved = read_config()
        self.assertEqual(saved["lan"]["token"], info["pin"])
        self.assertEqual(saved["lan"]["bind"], "127.0.0.1")

    def test_bind_rejects_a_public_address(self):
        with self.assertRaises(ValueError):
            clean_bind("8.8.8.8")
        self.assertEqual(clean_bind("0.0.0.0"), "0.0.0.0")
        self.assertEqual(clean_port(8765), 8765)
        with self.assertRaises(ValueError):
            clean_port(80)

    def test_a_saved_short_pin_is_kept(self):
        from kings_tower.paths import write_config
        write_config({
            "lan": {"enabled": False, "token": "ab12cd34", "bind": "127.0.0.1", "port": 8765},
        })
        home = Path(__file__).resolve().parent.parent / "vendor" / "kings-call-python"
        info = update(True, "127.0.0.1", 8765, home, True, "vendored")
        self.addCleanup(_stop)
        self.assertEqual(info["pin"], "ab12cd34")

    def test_webm_is_served_as_video(self):
        self.assertEqual(_mime(Path("art/robot/call-loop.webm")), "video/webm")


def _stop():
    from kings_tower.lan import stop
    stop()


class LanServerTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(__file__).resolve().parent.parent / "vendor" / "kings-call-python"
        handler = _handler_class()
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.httpd.token = "ab12cd34"
        self.httpd.home = self.home
        self.httpd.demo = True
        self.httpd.source_kind = "vendored"
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.thread.start()
        self.port = self.httpd.server_address[1]
        reset_failures()

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def _get(self, path, token=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}")
        if token:
            req.add_header("X-KT-Token", token)
        try:
            with urllib.request.urlopen(req, timeout=5) as res:
                return res.status, res.read()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read()

    def test_page_requires_the_pin_and_stays_read_only(self):
        code, body = self._get("/api/state")
        self.assertEqual(code, 401)
        code, body = self._get("/api/state", "ab12cd34")
        self.assertEqual(code, 200)
        data = json.loads(body)
        self.assertNotIn("home", data)
        self.assertNotIn(".env", body.decode("utf-8"))
        self.assertTrue(data.get("ok"))
        code, body = self._get("/")
        self.assertEqual(code, 401)
        self.assertIn(b"PIN", body)
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/state", data=b"{}", method="POST")
        req.add_header("X-KT-Token", "ab12cd34")
        try:
            urllib.request.urlopen(req, timeout=5)
            self.fail("write should be refused")
        except urllib.error.HTTPError as exc:
            self.assertEqual(exc.code, 405)

    def test_wrong_pins_slow_down_and_the_real_pin_still_opens(self):
        for _ in range(FAIL_LIMIT - 1):
            code, _body = self._get("/api/state", "wrong-pin")
            self.assertEqual(code, 401)
        code, _body = self._get("/api/state", "wrong-pin")
        self.assertEqual(code, 429)
        code, body = self._get("/api/state", "ab12cd34")
        self.assertEqual(code, 200)
        self.assertTrue(json.loads(body).get("ok"))


if __name__ == "__main__":
    unittest.main()

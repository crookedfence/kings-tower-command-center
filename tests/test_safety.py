import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCAN = [
    ROOT / "kings_tower",
    ROOT / "web" / "js",
    ROOT / "scripts",
    ROOT / "install.sh",
    ROOT / "uninstall.sh",
]
NEEDLES = (
    "place_order",
    "submit_order",
    "cancel_order",
    "replace_order",
    "/orders",
    "order-entry",
    "kings_call.jobs",
    "store.put",
)


def _sources():
    for item in SCAN:
        if item.is_file():
            yield item
            continue
        if not item.exists():
            continue
        for path in item.rglob("*"):
            if path.suffix in {".py", ".sh", ".js"} and "__pycache__" not in path.parts:
                yield path


class SafetyTests(unittest.TestCase):
    def test_tower_code_has_no_order_path(self):
        for path in _sources():
            text = path.read_text(encoding="utf-8")
            for needle in NEEDLES:
                self.assertNotIn(needle, text, f"{needle} found in {path}")

    def test_window_does_not_run_the_jobs(self):
        for name in ("window.py", "desk.py", "cli.py", "bots.py"):
            text = (ROOT / "kings_tower" / name).read_text(encoding="utf-8")
            self.assertNotIn("jobs.morning", text, name)
            self.assertNotIn("jobs.grade", text, name)

    def test_price_path_is_read_only(self):
        text = (ROOT / "kings_tower" / "quotes.py").read_text(encoding="utf-8")
        self.assertIn("market-data/by-type", text)
        self.assertIn("bars_1m", text)
        for needle in ("place_order", "submit_order", "cancel_order", "replace_order", "/orders", "order-entry", "/accounts"):
            self.assertNotIn(needle, text)

    def test_vendored_strategy_is_the_original_package(self):
        engine = ROOT / "vendor" / "kings-call-python" / "kings_call" / "engine.py"
        text = engine.read_text(encoding="utf-8")
        self.assertIn("def make_plan", text)
        self.assertIn("never places orders", text)

    def test_unused_tradovate_file_is_gone(self):
        self.assertFalse((ROOT / "vendor" / "kings-call-python" / "kings_call" / "tradovate.py").is_file())
        for path in (ROOT / "vendor" / "kings-call-python" / "kings_call").glob("*.py"):
            self.assertNotIn("tradovate", path.read_text(encoding="utf-8").lower(), path.name)


if __name__ == "__main__":
    unittest.main()

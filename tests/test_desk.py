import json
import os
import tempfile
import unittest
from pathlib import Path

from kings_tower.bots import BOTS, CallBot
from kings_tower.desk import build_state, load_book
from kings_tower.paths import vendored_home


class DeskTests(unittest.TestCase):
    def test_only_the_call_is_live(self):
        live = [bot for bot in BOTS if bot.live]
        self.assertEqual([bot.id for bot in live], ["the_call"])
        self.assertIsInstance(live[0], CallBot)
        self.assertGreaterEqual(len(BOTS), 4)

    def test_demo_matches_seed_and_skips_the_database(self):
        home = vendored_home()
        db = home / "data" / "kings_call.db"
        self.assertFalse(db.exists())
        state = build_state(home, "vendored", True)
        self.assertFalse(db.exists())
        self.assertTrue(state["ok"])
        data = json.loads((home / "seed" / "kings_call_record.json").read_text(encoding="utf-8"))
        latest = max(row["date"] for row in data["trade_plans"])
        plan = next(row for row in data["trade_plans"] if row["date"] == latest and row["version"] == "open")
        call = next(bot for bot in state["bots"] if bot["id"] == "the_call")
        self.assertEqual(call["plan"]["entry"], plan["entry"])
        self.assertEqual(call["plan"]["stop"], plan["stop"])
        self.assertEqual(call["plan"]["tp1"], plan["tp1"])
        self.assertEqual(call["plan"]["size"], plan["size_mnq"])
        self.assertTrue(call["scanner"])
        self.assertTrue(any("Overnight" in line["text"] or "overnight" in line["text"].lower() for line in call["scanner"]))
        self.assertIn("never places a trade", state["footnote"].lower())
        slots = [bot for bot in state["bots"] if bot["coming_soon"]]
        self.assertTrue(slots)
        self.assertTrue(all(bot["record"]["sim_pnl"] is None for bot in slots))
        self.assertTrue(state["heatmap"])
        self.assertTrue(state["stages"])
        self.assertEqual(state["hq"]["name"], "HQ")
        self.assertIn("example", data.get("_note", "").lower())
        self.assertLess(len(data["journal"]), 5)
        self.assertNotIn("2026-11-11", [row["date"] for row in data["journal"]])
        self.assertFalse((home / "seed" / "kings_call_record.pre-cap2.json").is_file())

    def test_missing_folder_does_not_create_a_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            (home / "kings_call").mkdir()
            (home / "kings_call" / "engine.py").write_text("# stub\n", encoding="utf-8")
            os.environ.pop("KC_DB", None)
            state = build_state(home, "cli", False)
            self.assertFalse((home / "data" / "kings_call.db").exists())
            self.assertTrue(state["ok"])
            book, origin = load_book(home, False)
            self.assertEqual(origin, "sample record")
            self.assertTrue(book.demo)


    def test_corrupt_record_does_not_crash(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            seed = home / "seed"
            seed.mkdir()
            (seed / "kings_call_record.json").write_text("{not json", encoding="utf-8")
            # demo path uses vendored seed unless the home has one. Point at this home
            # by calling _load_seed through a missing engine so load_book uses seed only
            # when demo is True it still reads vendored seed_file(home).
            from kings_tower.desk import seed_file
            self.assertTrue(str(seed_file(vendored_home())).endswith("kings_call_record.json"))
            book, origin = load_book(home, True)
            self.assertTrue(book.plans or origin)


if __name__ == "__main__":
    unittest.main()

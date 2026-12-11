"""The plate check must reject a second robot painted outside the matte."""

import importlib.util
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent


def _checker():
    spec = importlib.util.spec_from_file_location(
        "check_robot_plate", ROOT / "scripts" / "check_robot_plate.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RobotPlateCheckTests(unittest.TestCase):
    def test_loops_replace_the_sprite_canvas(self):
        css = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
        self.assertIn(".room-loop", css)
        js = (ROOT / "web" / "js" / "room.js").read_text(encoding="utf-8")
        self.assertIn("layerAudit", js)
        self.assertIn("LOOPS", js)
        self.assertEqual(js.count('class="room-loop"'), 2)
        self.assertEqual(js.count('class="room-robot"'), 0)

    def test_a_blob_outside_the_matte_fails_the_block_limit(self):
        checker = _checker()
        plate = np.zeros((120, 200, 3), np.int16)
        shot = plate.copy()
        shot[80:110, 150:190] = 220
        keep = np.ones((120, 200), dtype=bool)
        mean, worst = checker._score(shot, plate, keep)
        self.assertGreater(worst, checker.BLOCK_LIMIT)
        self.assertGreater(mean, 0)

    def test_the_plate_itself_passes(self):
        checker = _checker()
        plate = np.full((120, 200, 3), 12, np.int16)
        keep = np.ones((120, 200), dtype=bool)
        mean, worst = checker._score(plate, plate, keep)
        self.assertEqual(mean, 0)
        self.assertEqual(worst, 0)


if __name__ == "__main__":
    unittest.main()

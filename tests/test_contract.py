"""The quote, its previous settle, and the candles name one contract."""

import unittest

import pandas as pd

from kings_tower.contract import pack_market, resolve, settlement_from_bars, settlement_moment, within_band


class ContractTests(unittest.TestCase):
    def test_december_stays_front_until_expiry(self):
        # TradingView NQ1! was still NQZ6 on the evening of 2026-12-10.
        # Expiry is the third Friday, 2026-12-18. The CME Thursday roll is not used.
        held = resolve("2026-12-10")
        self.assertEqual(held["code"], "NQZ6")
        self.assertEqual(held["label"], "NQ Z6")
        self.assertEqual(held["tasty"], "/NQZ6")
        self.assertEqual(held["yahoo"], "NQZ26.CME")
        self.assertEqual(held["mode"], "auto")
        self.assertEqual(resolve("2026-12-11")["code"], "NQZ6")
        self.assertEqual(resolve("2026-12-17")["code"], "NQZ6")
        rolled = resolve("2026-12-18")
        self.assertEqual(rolled["code"], "NQH7")
        self.assertEqual(rolled["label"], "NQ H7")

    def test_config_override_beats_the_roll(self):
        pinned = resolve("2026-12-10", "NQZ6")
        self.assertEqual(pinned["code"], "NQZ6")
        self.assertEqual(pinned["label"], "NQ Z6")
        self.assertEqual(pinned["mode"], "config")

    def test_quote_prev_and_candles_share_one_contract(self):
        spec = resolve("2026-12-10")
        packed = pack_market(spec, last=25897.50, prev=25880.0, candles=[{"c": 25897.50}])
        self.assertEqual(packed["contract"], "NQZ6")
        self.assertEqual(packed["nq"]["contract"], packed["contract"])
        self.assertEqual(packed["nq"]["settle_symbol"], packed["contract"])
        self.assertEqual(packed["candle_contract"], packed["contract"])
        self.assertEqual(packed["nq"]["yahoo"], spec["yahoo"])
        self.assertAlmostEqual(packed["nq"]["change"], 25897.50 - 25880.0, places=2)

    def test_settlement_is_the_17et_bar_of_this_contract(self):
        from datetime import datetime
        from zoneinfo import ZoneInfo
        ny = ZoneInfo("America/New_York")
        now = datetime(2026, 12, 10, 20, 31, tzinfo=ny)
        when = settlement_moment(now)
        self.assertEqual(when.strftime("%Y-%m-%d %H:%M"), "2026-12-10 17:00")
        index = pd.date_range("2026-12-10 16:50", periods=12, freq="min", tz=ny)
        frame = pd.DataFrame({"c": [100 + i for i in range(12)]}, index=index)
        price, label = settlement_from_bars(frame, when)
        self.assertEqual(label, "2026-12-10 17:00 ET")
        self.assertEqual(price, 110.0)
        early = pd.date_range("2026-12-10 10:00", periods=2, freq="min", tz=ny)
        self.assertIsNone(settlement_from_bars(pd.DataFrame({"c": [1.0, 2.0]}, index=early), when))

    def test_far_prices_are_not_the_live_contract(self):
        self.assertTrue(within_band(25890, 25864))
        self.assertFalse(within_band(26599, 25864))


if __name__ == "__main__":
    unittest.main()

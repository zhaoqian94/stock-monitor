import unittest

from data_source import DemoDataSource
from rules import scan_stock


class RuleEngineTests(unittest.TestCase):
    def setUp(self):
        self.us = DemoDataSource().fetch(["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"], "US")

    def test_demo_triggered_breakout(self):
        result = scan_stock(self.us["AAA"], "VCP")
        self.assertEqual(result.status, "Triggered")

    def test_weak_volume_fakeout_is_not_triggered(self):
        result = scan_stock(self.us["BBB"], "VCP")
        self.assertIn(result.status, ("Watch", "Near trigger"))
        self.assertNotEqual(result.status, "Triggered")

    def test_over_two_percent_chase_is_not_triggered(self):
        result = scan_stock(self.us["CCC"], "VCP")
        self.assertNotEqual(result.status, "Triggered")

    def test_profit_target_is_above_entry_stop(self):
        result = scan_stock(self.us["AAA"], "VCP")
        self.assertGreater(result.target, result.last_price if result.last_price > 0 else result.trigger_price)
        self.assertLess(result.stop, result.support)
        self.assertLess(result.support, result.trigger_price)

    def test_missing_history_is_insufficient(self):
        barset = self.us["EEE"]
        barset.daily = barset.daily.iloc[:10]
        barset.intraday = barset.intraday.iloc[:0]
        result = scan_stock(barset, "VCP")
        self.assertEqual(result.status, "Insufficient data")


if __name__ == "__main__":
    unittest.main()

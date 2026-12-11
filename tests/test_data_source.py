import unittest

import pandas as pd

from data_source import (
    _completed_daily_bars,
    _completed_intraday_bars,
    parse_watchlist,
)


class WatchlistTests(unittest.TestCase):
    def test_parses_multiple_delimiters_and_deduplicates_case_insensitively(self):
        self.assertEqual(
            parse_watchlist("aapl, MSFT\n1155.kl; aapl"),
            ["AAPL", "MSFT", "1155.KL"],
        )

    def test_rejects_invalid_ticker(self):
        with self.assertRaisesRegex(ValueError, "Invalid ticker symbol"):
            parse_watchlist("AAPL,INVALID!")

    def test_rejects_empty_watchlist(self):
        with self.assertRaisesRegex(ValueError, "at least one"):
            parse_watchlist(" , ; \n")

    def test_intraday_filter_excludes_the_current_unfinished_bar(self):
        frame = pd.DataFrame(
            {"close": [10, 11, 12]},
            index=pd.date_range("2026-12-11 09:30", periods=3, freq="15min", tz="America/New_York"),
        )
        completed = _completed_intraday_bars(
            frame,
            "America/New_York",
            pd.Timestamp("2026-12-11 10:12", tz="America/New_York"),
        )
        self.assertEqual(list(completed["close"]), [10, 11])

    def test_daily_filter_excludes_today_before_market_close(self):
        frame = pd.DataFrame(
            {"close": [10, 11]},
            index=pd.date_range("2026-12-10", periods=2, freq="D", tz="America/New_York"),
        )
        completed = _completed_daily_bars(
            frame,
            "America/New_York",
            (16, 0),
            pd.Timestamp("2026-12-11 12:00", tz="America/New_York"),
        )
        self.assertEqual(list(completed["close"]), [10])


if __name__ == "__main__":
    unittest.main()

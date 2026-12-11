import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pandas as pd

from data_source import (
    _completed_daily_bars,
    _completed_intraday_bars,
    YahooDataSource,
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

    def test_metadata_failure_keeps_successful_price_history(self):
        timezone = "America/New_York"
        end = pd.Timestamp.now(tz=timezone).normalize() - pd.Timedelta(days=2)
        daily_index = pd.bdate_range(end=end.tz_localize(None), periods=80).tz_localize(timezone)
        daily = pd.DataFrame(
            {
                "Open": [10.0] * len(daily_index),
                "High": [11.0] * len(daily_index),
                "Low": [9.0] * len(daily_index),
                "Close": [10.0] * len(daily_index),
                "Volume": [100_000] * len(daily_index),
            },
            index=daily_index,
        )
        intraday_index = pd.date_range(end=end + pd.Timedelta(hours=10), periods=4, freq="15min")
        intraday = pd.DataFrame(
            {
                "Open": [10.0] * len(intraday_index),
                "High": [11.0] * len(intraday_index),
                "Low": [9.0] * len(intraday_index),
                "Close": [10.0] * len(intraday_index),
                "Volume": [10_000] * len(intraday_index),
            },
            index=intraday_index,
        )

        class FakeTicker:
            def history(self, period, interval, auto_adjust):
                return daily.copy() if interval == "1d" else intraday.copy()

            @property
            def info(self):
                raise RuntimeError("HTTP 401 Invalid Crumb")

        fake_yfinance = SimpleNamespace(Ticker=lambda symbol: FakeTicker())
        with patch.dict(sys.modules, {"yfinance": fake_yfinance}):
            barset = YahooDataSource().fetch(["TEST"], "US")["TEST"]

        self.assertEqual(barset.quality, "live (metadata unavailable)")
        self.assertEqual(barset.name, "TEST")
        self.assertEqual(barset.currency, "USD")
        self.assertIn("HTTP 401 Invalid Crumb", barset.metadata_error)
        self.assertFalse(barset.daily.empty)
        self.assertFalse(barset.intraday.empty)

    def test_price_history_failure_remains_explicit(self):
        class FakeTicker:
            def history(self, period, interval, auto_adjust):
                raise RuntimeError("price history endpoint unauthorized")

        fake_yfinance = SimpleNamespace(Ticker=lambda symbol: FakeTicker())
        with patch.dict(sys.modules, {"yfinance": fake_yfinance}):
            barset = YahooDataSource().fetch(["TEST"], "US")["TEST"]

        self.assertTrue(barset.quality.startswith("unavailable:"))
        self.assertIn("price history endpoint unauthorized", barset.quality)
        self.assertTrue(barset.daily.empty)


if __name__ == "__main__":
    unittest.main()

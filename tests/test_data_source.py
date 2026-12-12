import json
import sys
import unittest
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import pandas as pd

from data_source import (
    _completed_daily_bars,
    _completed_intraday_bars,
    DemoDataSource,
    NasdaqUniverseSource,
    YahooDataSource,
    fetch_daily_batches,
    parse_watchlist,
    preserve_universe_metrics,
    rank_relative_strength,
    sort_listings_by_market_cap,
)
from rules import scan_stock


class WatchlistTests(unittest.TestCase):
    def test_parses_multiple_delimiters_and_deduplicates_case_insensitively(self):
        self.assertEqual(
            parse_watchlist("aapl, MSFT\nbrk.b; aapl"),
            ["AAPL", "MSFT", "BRK.B"],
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

    def test_detail_fetch_normalizes_class_share_symbols(self):
        requested = []

        def fake_ticker(symbol):
            requested.append(symbol)

            class FailedTicker:
                def history(self, period, interval, auto_adjust):
                    raise RuntimeError("history unavailable")

            return FailedTicker()

        fake_yfinance = SimpleNamespace(Ticker=fake_ticker)
        with patch.dict(sys.modules, {"yfinance": fake_yfinance}):
            YahooDataSource().fetch(["BRK/B"], "US")

        self.assertEqual(requested, ["BRK-B"])


class BroadUniverseTests(unittest.TestCase):
    def test_daily_batch_failure_marks_only_failed_batch_unavailable_and_continues(self):
        listings = [
            {"symbol": "A", "name": "Alpha", "market_cap": 10},
            {"symbol": "B", "name": "Beta", "market_cap": 20},
            {"symbol": "CCC", "name": "Gamma", "market_cap": 30},
        ]
        progress = []

        def fetch_batch(batch):
            if batch[0]["symbol"] == "A":
                raise TimeoutError("source timed out")
            return DemoDataSource().fetch(["CCC"], "US")

        barsets, errors = fetch_daily_batches(
            listings, fetch_batch, 2, lambda *args: progress.append(args)
        )

        self.assertEqual(set(barsets), {"A", "B", "CCC"})
        self.assertTrue(barsets["A"].quality.startswith("unavailable:"))
        self.assertTrue(barsets["B"].quality.startswith("unavailable:"))
        self.assertFalse(barsets["CCC"].daily.empty)
        self.assertEqual(errors, ["Batch 1/2 failed: TimeoutError: source timed out"])
        self.assertEqual(progress, [(1, 2, 2, 2), (2, 2, 3, 2)])

    def test_daily_batch_missing_symbol_is_marked_unavailable(self):
        listings = [
            {"symbol": "A", "name": "Alpha", "market_cap": None},
            {"symbol": "B", "name": "Beta", "market_cap": None},
        ]
        barsets, errors = fetch_daily_batches(
            listings,
            lambda batch: {"A": DemoDataSource().fetch(["AAA"], "US")["AAA"]},
            2,
        )

        self.assertFalse(barsets["A"].daily.empty)
        self.assertEqual(barsets["B"].quality, "unavailable: batch returned no data")
        self.assertIsNone(barsets["B"].market_cap)
        self.assertEqual(errors, [])

    def test_batch_with_no_usable_history_is_reported(self):
        listings = [
            {"symbol": "AAPL", "name": "Apple", "market_cap": None},
            {"symbol": "MSFT", "name": "Microsoft", "market_cap": None},
        ]

        def failed_download(**kwargs):
            raise TimeoutError("source timed out")

        with patch.dict(
            sys.modules,
            {"yfinance": SimpleNamespace(download=failed_download)},
        ):
            barsets, errors = fetch_daily_batches(
                listings,
                YahooDataSource().fetch_daily_batch,
                2,
            )

        self.assertTrue(all(barset.quality.startswith("unavailable:") for barset in barsets.values()))
        self.assertEqual(len(errors), 1)
        self.assertIn("returned no usable daily history", errors[0])
        self.assertIn("TimeoutError: source timed out", errors[0])

    def test_empty_batch_is_unavailable_and_still_advances_progress(self):
        listings = [
            {"symbol": "AAPL", "name": "Apple", "market_cap": None},
            {"symbol": "MSFT", "name": "Microsoft", "market_cap": None},
        ]
        progress = []

        barsets, errors = fetch_daily_batches(
            listings,
            lambda batch: {},
            2,
            lambda *args: progress.append(args),
        )

        self.assertEqual(len(barsets), 2)
        self.assertTrue(all(barset.quality.startswith("unavailable:") for barset in barsets.values()))
        self.assertEqual(len(errors), 1)
        self.assertEqual(progress, [(1, 1, 2, 2)])

    def test_nasdaq_universe_paginates_and_parses_caps(self):
        pages = [
            {
                "data": {
                    "totalrecords": 4,
                    "table": {
                        "rows": [
                            {"symbol": "AAPL", "name": "Apple Inc.", "marketCap": "1,234"},
                            {"symbol": "MSFT", "name": "Microsoft Corp.", "marketCap": "$5,678"},
                        ]
                    },
                }
            },
            {
                "data": {
                    "totalrecords": 4,
                    "table": {
                        "rows": [
                            {"symbol": "NVDA", "name": "NVIDIA Corp.", "marketCap": "N/A"},
                            {"symbol": "BRK/B", "name": "Berkshire Hathaway", "marketCap": "2,000"},
                        ]
                    },
                }
            },
        ]
        requests = []

        class FakeResponse:
            def __init__(self, payload):
                self.payload = payload

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def read(self):
                return json.dumps(self.payload).encode()

        def fake_urlopen(request, timeout):
            requests.append(request)
            return FakeResponse(pages[len(requests) - 1])

        source = NasdaqUniverseSource()
        source.PAGE_SIZE = 2
        with patch("data_source.urlopen", side_effect=fake_urlopen):
            listings = source.fetch()

        self.assertEqual(
            [row["symbol"] for row in listings], ["AAPL", "MSFT", "NVDA", "BRK/B"]
        )
        self.assertEqual(listings[0]["market_cap"], 1234.0)
        self.assertEqual(listings[1]["market_cap"], 5678.0)
        self.assertIsNone(listings[2]["market_cap"])
        self.assertEqual(
            [parse_qs(urlparse(request.full_url).query)["offset"][0] for request in requests],
            ["0", "2"],
        )

    def test_yahoo_daily_batch_uses_bounded_multi_symbol_download(self):
        dates = pd.bdate_range(end="2026-11-30", periods=70)
        columns = {}
        for symbol, closes in {
            "AAPL": [100.0 + index for index in range(len(dates))],
            "BRK-B": [100.0 - index / 2 for index in range(len(dates))],
        }.items():
            columns[(symbol, "Open")] = closes
            columns[(symbol, "High")] = [value + 1 for value in closes]
            columns[(symbol, "Low")] = [value - 1 for value in closes]
            columns[(symbol, "Close")] = closes
            columns[(symbol, "Adj Close")] = closes
            columns[(symbol, "Volume")] = [100_000] * len(dates)
        history = pd.DataFrame(columns, index=dates)
        history.columns = pd.MultiIndex.from_tuples(history.columns)

        def fake_download(**kwargs):
            self.assertEqual(kwargs["threads"], 4)
            self.assertEqual(kwargs["tickers"], ["AAPL", "BRK-B"])
            self.assertEqual(kwargs["interval"], "1d")
            return history

        fake_yfinance = SimpleNamespace(download=fake_download)
        listings = [
            {"symbol": "AAPL", "name": "Apple", "market_cap": 1_000_000_000},
            {"symbol": "BRK/B", "name": "Berkshire", "market_cap": 2_000_000_000},
        ]
        with patch.dict(sys.modules, {"yfinance": fake_yfinance}):
            barsets = YahooDataSource().fetch_daily_batch(listings)

        self.assertEqual(set(barsets), {"AAPL", "BRK/B"})
        self.assertEqual(barsets["BRK/B"].market_cap, 2_000_000_000)
        self.assertTrue(barsets["AAPL"].intraday.empty)
        self.assertIn("daily-only", barsets["AAPL"].quality)
        rank_relative_strength(barsets)
        self.assertGreater(barsets["AAPL"].rs_rank, barsets["BRK/B"].rs_rank)

    def test_listing_limit_order_is_market_cap_descending_with_unknowns_last(self):
        listings = [
            {"symbol": "SMALL", "market_cap": 10.0},
            {"symbol": "UNKNOWN", "market_cap": None},
            {"symbol": "LARGE", "market_cap": 100.0},
        ]

        ordered = sort_listings_by_market_cap(listings)

        self.assertEqual([row["symbol"] for row in ordered], ["LARGE", "SMALL", "UNKNOWN"])
        self.assertEqual([row["symbol"] for row in listings], ["SMALL", "UNKNOWN", "LARGE"])

    def test_detail_metrics_preserve_universe_derived_vcp_qualification(self):
        universe_barset = DemoDataSource().fetch(["AAA"], "US")["AAA"]
        detail_barset = replace(
            universe_barset,
            rs_rank=100.0,
            market_cap=100_000_000,
        )
        before = scan_stock(universe_barset, "VCP")

        preserve_universe_metrics(detail_barset, universe_barset)
        after = scan_stock(detail_barset, "VCP")
        rs_rule = next(rule for rule in after.rules if rule.name == "Universe RS rank")
        cap_rule = next(rule for rule in after.rules if rule.name == "Market cap floor")

        self.assertEqual(after.status, before.status)
        self.assertEqual(detail_barset.rs_rank, universe_barset.rs_rank)
        self.assertEqual(detail_barset.market_cap, universe_barset.market_cap)
        self.assertEqual(rs_rule.result, "pass")
        self.assertEqual(cap_rule.result, "pass")


if __name__ == "__main__":
    unittest.main()

import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from data_source import NasdaqUniverseSource, YahooDataSource


class ExistingSessionCompatibilityTests(unittest.TestCase):
    def test_default_app_presents_us_universe_without_fetching_until_requested(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))

        app.run(timeout=15)

        self.assertFalse(app.exception, app.exception)
        self.assertTrue(any(button.label == "Run US scan" for button in app.button))
        self.assertFalse(any("Malaysia" in option for select in app.selectbox for option in select.options))

    def test_full_scan_survives_batch_failure_and_reports_partial_data(self):
        listings = [
            {"symbol": "AAPL", "name": "Apple", "market_cap": 3_000_000_000},
            {"symbol": "MSFT", "name": "Microsoft", "market_cap": 2_000_000_000},
        ]
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
        app.session_state["refresh_token"] = 81234

        with patch.object(NasdaqUniverseSource, "fetch", return_value=listings):
            with patch.object(
                YahooDataSource,
                "fetch_daily_batch",
                side_effect=RuntimeError("simulated batch timeout"),
            ):
                app.run(timeout=15)
                app.button[0].click()
                app.run(timeout=15)

        self.assertFalse(app.exception, app.exception)
        warnings = [warning.value for warning in app.warning]
        self.assertTrue(any("2 of 2" in warning for warning in warnings), warnings)
        self.assertTrue(
            any("1 price-history batch(es) failed" in warning for warning in warnings),
            warnings,
        )

    def test_rerun_handles_cached_barsets_without_metadata_field(self):
        symbols = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "TSLA"]
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))
        app.session_state["results"] = {
            "bars": {symbol: SimpleNamespace(quality="live") for symbol in symbols},
            "rows": [],
            "source": "Yahoo-compatible live",
            "market": "US",
            "strategy": "VCP",
            "watchlist": symbols,
            "last_data": None,
            "last_scan": datetime.now(),
        }

        app.run(timeout=15)

        self.assertFalse(app.exception, app.exception)


if __name__ == "__main__":
    unittest.main()

import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest


class ExistingSessionCompatibilityTests(unittest.TestCase):
    def test_default_app_presents_us_universe_without_fetching_until_requested(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"))

        app.run(timeout=15)

        self.assertFalse(app.exception, app.exception)
        self.assertTrue(any(button.label == "Run US scan" for button in app.button))
        self.assertFalse(any("Malaysia" in option for select in app.selectbox for option in select.options))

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

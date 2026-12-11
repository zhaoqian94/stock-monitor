import unittest
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

from streamlit.testing.v1 import AppTest


class ExistingSessionCompatibilityTests(unittest.TestCase):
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

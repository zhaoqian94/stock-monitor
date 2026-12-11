import unittest
from types import SimpleNamespace

from presentation import DISPLAY_LIMIT, make_selection_key, prepare_display_rows


class DisplayOrderingTests(unittest.TestCase):
    def test_orders_by_status_then_market_cap_and_places_unknown_caps_last(self):
        rows = [
            SimpleNamespace(symbol="WATCH", status="Watch"),
            SimpleNamespace(symbol="TRIGGER_SMALL", status="Triggered"),
            SimpleNamespace(symbol="TRIGGER_LARGE", status="Triggered"),
            SimpleNamespace(symbol="WATCH_UNKNOWN", status="Watch"),
            SimpleNamespace(symbol="NOT_QUALIFIED", status="Not qualified"),
            SimpleNamespace(symbol="NO_DATA", status="Insufficient data"),
        ]
        barsets = {
            "WATCH": SimpleNamespace(market_cap=100),
            "TRIGGER_SMALL": SimpleNamespace(market_cap=10),
            "TRIGGER_LARGE": SimpleNamespace(market_cap=20),
            "WATCH_UNKNOWN": SimpleNamespace(market_cap=None),
            "NOT_QUALIFIED": SimpleNamespace(market_cap=1_000),
            "NO_DATA": SimpleNamespace(market_cap=2_000),
        }

        displayed, match_count = prepare_display_rows(rows, barsets)

        self.assertEqual(match_count, len(rows))
        self.assertEqual(
            [row.symbol for row in displayed],
            [
                "TRIGGER_LARGE",
                "TRIGGER_SMALL",
                "WATCH",
                "WATCH_UNKNOWN",
                "NOT_QUALIFIED",
                "NO_DATA",
            ],
        )

    def test_symbol_search_includes_matches_beyond_the_display_limit(self):
        rows = [
            SimpleNamespace(symbol=f"SYM{index:04}", status="Watch")
            for index in range(DISPLAY_LIMIT + 1)
        ]
        rows[-1] = SimpleNamespace(symbol="AAPL", status="Watch")
        barsets = {
            row.symbol: SimpleNamespace(market_cap=DISPLAY_LIMIT - index)
            for index, row in enumerate(rows)
        }

        displayed, match_count = prepare_display_rows(rows, barsets, " aApL ")

        self.assertEqual(match_count, 1)
        self.assertEqual([row.symbol for row in displayed], ["AAPL"])

    def test_symbol_search_normalizes_class_share_separators(self):
        rows = [SimpleNamespace(symbol="BRK/B", status="Watch")]
        barsets = {"BRK/B": SimpleNamespace(market_cap=100)}

        for query in ("BRK.B", "BRK/B", "BRK-B"):
            with self.subTest(query=query):
                displayed, match_count = prepare_display_rows(rows, barsets, query)

                self.assertEqual(match_count, 1)
                self.assertEqual([row.symbol for row in displayed], ["BRK/B"])

    def test_selection_key_changes_when_filters_or_search_change(self):
        rows = [SimpleNamespace(symbol="BRK/B", status="Watch")]
        base_key = make_selection_key("All", "All", 0.0, 0, "", rows)

        self.assertNotEqual(
            base_key,
            make_selection_key("Watch", "All", 0.0, 0, "", rows),
        )
        self.assertNotEqual(
            base_key,
            make_selection_key("All", "All", 0.0, 0, "BRK.B", rows),
        )

    def test_display_is_capped_after_sorting_and_search(self):
        rows = [
            SimpleNamespace(symbol=f"SYM{index:04}", status="Watch")
            for index in range(DISPLAY_LIMIT + 10)
        ]
        barsets = {
            row.symbol: SimpleNamespace(market_cap=DISPLAY_LIMIT + 10 - index)
            for index, row in enumerate(rows)
        }

        displayed, match_count = prepare_display_rows(rows, barsets)

        self.assertEqual(match_count, DISPLAY_LIMIT + 10)
        self.assertEqual(len(displayed), DISPLAY_LIMIT)
        self.assertEqual(displayed[0].symbol, "SYM0000")


if __name__ == "__main__":
    unittest.main()

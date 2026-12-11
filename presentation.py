import hashlib
import math


DISPLAY_LIMIT = 500
STATUS_PRIORITY = {
    "Triggered": 0,
    "Near trigger": 1,
    "Watch": 2,
    "Not qualified": 3,
    "Insufficient data": 4,
}


def _normalize_symbol_for_search(symbol):
    return symbol.casefold().replace("/", "").replace(".", "").replace("-", "")


def make_selection_key(status_filter, entry_mode_filter, min_market_cap_b,
                       min_avg_volume, symbol_query, displayed_rows):
    state = (
        status_filter,
        entry_mode_filter,
        min_market_cap_b,
        min_avg_volume,
        symbol_query.strip().casefold(),
        tuple(row.symbol for row in displayed_rows),
    )
    return hashlib.sha256(repr(state).encode("utf-8")).hexdigest()[:16]


def prepare_display_rows(rows, barsets, symbol_query="", limit=DISPLAY_LIMIT):
    query = _normalize_symbol_for_search(symbol_query.strip())
    matching_rows = [
        row for row in rows
        if not query or query in _normalize_symbol_for_search(row.symbol)
    ]

    def sort_key(row):
        barset = barsets.get(row.symbol)
        market_cap = getattr(barset, "market_cap", None) if barset else None
        try:
            market_cap = float(market_cap)
        except (TypeError, ValueError):
            market_cap = None
        if market_cap is not None and not math.isfinite(market_cap):
            market_cap = None
        return (
            STATUS_PRIORITY.get(row.status, len(STATUS_PRIORITY)),
            market_cap is None,
            -(market_cap or 0.0),
            row.symbol.casefold(),
        )

    ordered_rows = sorted(matching_rows, key=sort_key)
    return ordered_rows[:limit], len(ordered_rows)

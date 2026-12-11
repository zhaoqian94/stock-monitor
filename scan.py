import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path

from data_source import (
    DemoDataSource,
    NasdaqUniverseSource,
    YahooDataSource,
    parse_watchlist,
    rank_relative_strength,
)
from rules import scan_stock


DEMO_SYMBOLS = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
UNIVERSE_BATCH_SIZE = 100


def write_snapshot(watchlist: list[str] | None, output: Path, live: bool) -> None:
    if live and watchlist is None:
        listings = NasdaqUniverseSource().fetch()
        source = YahooDataSource()
        barsets = {}
        batch_count = (len(listings) + UNIVERSE_BATCH_SIZE - 1) // UNIVERSE_BATCH_SIZE
        for batch_index, start in enumerate(
            range(0, len(listings), UNIVERSE_BATCH_SIZE), start=1
        ):
            batch = listings[start:start + UNIVERSE_BATCH_SIZE]
            barsets.update(source.fetch_daily_batch(batch))
            print(
                f"Fetched daily history batch {batch_index}/{batch_count}",
                flush=True,
            )
        rank_relative_strength(barsets)
        watchlist = [row["symbol"] for row in listings]
        source_name = "Yahoo-compatible daily batch / Nasdaq screener"
    else:
        watchlist = watchlist or DEMO_SYMBOLS
        source = YahooDataSource() if live else DemoDataSource()
        barsets = source.fetch(watchlist, "US")
        source_name = "Yahoo-compatible live" if live else "DEMO DATA"

    if not any(not barset.daily.empty for barset in barsets.values()):
        raise RuntimeError("No daily market data was returned for the selected US symbols.")

    results = [
        {
            "strategy": strategy,
            **asdict(scan_stock(barsets[symbol], strategy)),
        }
        for symbol in watchlist
        for strategy in ("VCP", "Swing Pullback")
    ]
    snapshot = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "market": "US",
        "source": source_name,
        "symbols": watchlist,
        "latest_bar_timestamps": {
            symbol: barset.timestamp.isoformat() if barset.timestamp else None
            for symbol, barset in barsets.items()
        },
        "results": results,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(snapshot, indent=2, default=str) + "\n", encoding="utf-8")
    print(f"Wrote {len(results)} scan results to {output}")


def main():
    parser = argparse.ArgumentParser(description="Run stock scans and optionally save a JSON snapshot.")
    parser.add_argument("--market", choices=["US"], help="US market only.")
    parser.add_argument("--symbols", help="Comma-, semicolon-, or newline-separated ticker symbols.")
    parser.add_argument("--output", type=Path, help="Write scan results to this JSON file.")
    parser.add_argument("--live", action="store_true", help="Use Yahoo-compatible data instead of demo data.")
    args = parser.parse_args()

    if args.market or args.symbols or args.output or args.live:
        watchlist = parse_watchlist(args.symbols) if args.symbols else None
        output = args.output or Path("snapshots") / "us-scan.json"
        write_snapshot(watchlist, output, args.live)
        return

    source = DemoDataSource()
    bars = source.fetch(DEMO_SYMBOLS, "US")
    print("US")
    for symbol in DEMO_SYMBOLS:
        for strategy in ("VCP", "Swing Pullback"):
            result = scan_stock(bars[symbol], strategy)
            print(f"{symbol:10} {strategy:14} {result.status:15} {result.last_price:.2f}")


if __name__ == "__main__":
    main()

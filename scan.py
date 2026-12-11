import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
from pathlib import Path

from data_source import DemoDataSource
from data_source import YahooDataSource, parse_watchlist
from rules import scan_stock


WATCHLISTS = {
    "US": ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"],
    "Malaysia": ["BERI.KL", "MAYA.KL", "NADI.KL", "PULAI.KL", "SAGA.KL", "UTAMA.KL"],
}
LIVE_WATCHLISTS = {
    "US": ["AAPL", "MSFT", "NVDA", "AMZN", "META", "TSLA"],
    "Malaysia": ["1155.KL", "1295.KL", "5225.KL", "5347.KL", "5398.KL", "6815.KL"],
}


def write_snapshot(market: str, watchlist: list[str], output: Path, live: bool) -> None:
    source = YahooDataSource() if live else DemoDataSource()
    barsets = source.fetch(watchlist, market)
    if not any(not barset.daily.empty for barset in barsets.values()):
        raise RuntimeError(f"No daily market data was returned for {market}.")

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
        "market": market,
        "source": "Yahoo-compatible live" if live else "DEMO DATA",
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
    parser.add_argument("--market", choices=WATCHLISTS, help="Market to scan (US or Malaysia).")
    parser.add_argument("--symbols", help="Comma-, semicolon-, or newline-separated ticker symbols.")
    parser.add_argument("--output", type=Path, help="Write scan results to this JSON file.")
    parser.add_argument("--live", action="store_true", help="Use Yahoo-compatible data instead of demo data.")
    args = parser.parse_args()

    if args.market or args.symbols or args.output or args.live:
        market = args.market or "US"
        default_symbols = LIVE_WATCHLISTS[market] if args.live else WATCHLISTS[market]
        watchlist = parse_watchlist(args.symbols) if args.symbols else default_symbols
        output = args.output or Path("snapshots") / f"{market.lower()}-scan.json"
        write_snapshot(market, watchlist, output, args.live)
        return

    source = DemoDataSource()
    for market, watchlist in WATCHLISTS.items():
        bars = source.fetch(watchlist, market)
        print(market)
        for symbol in watchlist:
            for strategy in ("VCP", "Swing Pullback"):
                result = scan_stock(bars[symbol], strategy)
                print(f"{symbol:10} {strategy:14} {result.status:15} {result.last_price:.2f}")


if __name__ == "__main__":
    main()

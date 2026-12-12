from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
import json
import re
import time
from typing import Callable, Dict, Mapping
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd


@dataclass
class MarketBarSet:
    symbol: str
    name: str
    market: str
    currency: str
    daily: pd.DataFrame
    intraday: pd.DataFrame
    timestamp: datetime | None
    source: str
    quality: str
    metadata_error: str | None = None
    rs_rank: float | None = None
    market_cap: float | None = None


class DataSource(ABC):
    @abstractmethod
    def fetch(self, watchlist: list[str], market: str) -> Dict[str, MarketBarSet]:
        pass


class NasdaqUniverseSource:
    """Fetch the paginated, public Nasdaq screener listing for US-traded securities."""

    URL = "https://api.nasdaq.com/api/screener/stocks"
    PAGE_SIZE = 5000

    def fetch(self) -> list[dict]:
        headers = {
            "User-Agent": "Mozilla/5.0 (compatible; StockMonitor/1.0)",
            "Accept": "application/json, text/plain, */*",
            "Origin": "https://www.nasdaq.com",
            "Referer": "https://www.nasdaq.com/",
        }
        rows = []
        total_records = None
        offset = 0
        while total_records is None or offset < total_records:
            url = (
                f"{self.URL}?tableonly=true&limit={self.PAGE_SIZE}"
                f"&offset={offset}"
            )
            request = Request(url, headers=headers)
            try:
                with urlopen(request, timeout=20) as response:
                    payload = json.load(response)
            except Exception as exc:
                raise RuntimeError(f"Could not load the US listing from Nasdaq: {exc}") from exc

            data = payload.get("data") or {}
            table = data.get("table") or {}
            page = table.get("rows") or []
            try:
                total_records = int(data.get("totalrecords", 0))
            except (TypeError, ValueError) as exc:
                raise RuntimeError("Nasdaq returned an invalid total listing count.") from exc
            if not page and offset < total_records:
                raise RuntimeError(
                    f"Nasdaq returned an empty page at offset {offset} of {total_records}."
                )

            for row in page:
                symbol = str(row.get("symbol") or "").strip().upper()
                if not symbol or not re.fullmatch(r"[A-Z0-9^][A-Z0-9.^=/\-]{0,19}", symbol):
                    continue
                raw_cap = str(row.get("marketCap") or "")
                digits = re.sub(r"[^0-9.]", "", raw_cap)
                try:
                    market_cap = float(digits) if digits else None
                except ValueError:
                    market_cap = None
                rows.append({
                    "symbol": symbol,
                    "name": str(row.get("name") or symbol),
                    "market_cap": market_cap,
                })
            offset += len(page)

        # The screener can contain repeated symbols; keep the first listing record.
        unique = {}
        for row in rows:
            unique.setdefault(row["symbol"], row)
        if not unique:
            raise RuntimeError("Nasdaq returned no valid US listing symbols.")
        return list(unique.values())


def rank_relative_strength(barsets: Dict[str, MarketBarSet]) -> None:
    """Set each barset's 63-session return percentile across the supplied universe."""
    returns = {}
    for symbol, barset in barsets.items():
        if len(barset.daily) >= 63:
            closes = barset.daily["close"].astype(float)
            if closes.iloc[-63] > 0:
                returns[symbol] = (closes.iloc[-1] / closes.iloc[-63] - 1) * 100
    if returns:
        ranks = pd.Series(returns).rank(pct=True) * 100
        for symbol, rank in ranks.items():
            barsets[symbol].rs_rank = float(rank)


def preserve_universe_metrics(
    detail_barset: MarketBarSet,
    universe_barset: MarketBarSet,
) -> MarketBarSet:
    detail_barset.rs_rank = universe_barset.rs_rank
    detail_barset.market_cap = universe_barset.market_cap
    return detail_barset


def sort_listings_by_market_cap(listings: list[dict]) -> list[dict]:
    return sorted(
        listings,
        key=lambda row: (
            row.get("market_cap") is None,
            -(row.get("market_cap") or 0),
        ),
    )


def parse_watchlist(raw_symbols: str) -> list[str]:
    """Parse comma- or newline-separated symbols, preserving order and removing duplicates."""
    symbols = []
    seen = set()
    for candidate in re.split(r"[\s,;]+", raw_symbols.strip()):
        symbol = candidate.strip().upper()
        if not symbol:
            continue
        if not re.fullmatch(r"[A-Z0-9^][A-Z0-9.^=-]{0,19}", symbol):
            raise ValueError(f"Invalid ticker symbol: {candidate}")
        if symbol not in seen:
            symbols.append(symbol)
            seen.add(symbol)
    if not symbols:
        raise ValueError("Enter at least one ticker symbol.")
    return symbols


def _latest_bar_timestamp(*frames: pd.DataFrame, timezone: str) -> datetime | None:
    timestamps = []
    for frame in frames:
        if frame.empty:
            continue
        timestamp = pd.Timestamp(frame.index[-1])
        timestamp = timestamp.tz_localize(timezone) if timestamp.tzinfo is None else timestamp.tz_convert(timezone)
        timestamps.append(timestamp)
    return max(timestamps).to_pydatetime() if timestamps else None


def _exchange_time_frame(frame: pd.DataFrame, timezone: str) -> pd.DataFrame:
    localized = frame.copy()
    index = pd.DatetimeIndex(localized.index)
    localized.index = index.tz_localize(timezone) if index.tz is None else index.tz_convert(timezone)
    return localized


def _completed_intraday_bars(
    frame: pd.DataFrame,
    timezone: str,
    now: pd.Timestamp | None = None,
) -> pd.DataFrame:
    if frame.empty:
        return frame
    localized = _exchange_time_frame(frame, timezone)
    current_time = pd.Timestamp.now(tz=timezone) if now is None else pd.Timestamp(now)
    current_time = (
        current_time.tz_localize(timezone)
        if current_time.tzinfo is None
        else current_time.tz_convert(timezone)
    )
    return localized.loc[localized.index + pd.Timedelta(minutes=15) <= current_time]


def _completed_daily_bars(
    frame: pd.DataFrame,
    timezone: str,
    market_close: tuple[int, int],
    now: pd.Timestamp | None = None,
) -> pd.DataFrame:
    if frame.empty:
        return frame
    localized = _exchange_time_frame(frame, timezone)
    current_time = pd.Timestamp.now(tz=timezone) if now is None else pd.Timestamp(now)
    current_time = (
        current_time.tz_localize(timezone)
        if current_time.tzinfo is None
        else current_time.tz_convert(timezone)
    )
    latest_date = localized.index[-1].date()
    if latest_date == current_time.date() and (current_time.hour, current_time.minute) < market_close:
        return localized.iloc[:-1]
    return localized


def _bars(start: float, count: int, drifts: list[float]) -> pd.DataFrame:
    rng = np.random.default_rng(42)
    closes = [start]
    for i in range(1, count):
        drift = drifts[i % len(drifts)]
        closes.append(closes[-1] * (1 + drift + rng.normal(0, 0.004)))
    opens = [closes[i] * (1 + rng.normal(0, 0.003)) for i in range(count)]
    highs = [max(o, c) * (1 + abs(rng.normal(0, 0.006))) for o, c in zip(opens, closes)]
    lows = [min(o, c) * (1 - abs(rng.normal(0, 0.006))) for o, c in zip(opens, closes)]
    volume = rng.integers(800_000, 1_500_000, size=count)
    now = pd.Timestamp.now().normalize()
    index = pd.bdate_range(end=now, periods=count)
    return pd.DataFrame({"open": opens, "high": highs, "low": lows, "close": closes, "volume": volume}, index=index)


def _intraday(base: float, closes: list[float], volume_factor: float = 1.0) -> pd.DataFrame:
    rng = np.random.default_rng(73)
    now = pd.Timestamp.now(tz="UTC").tz_convert("US/Eastern").floor("15min")
    index = pd.date_range(end=now, periods=len(closes), freq="15min")
    opens = [base]
    opens.extend([c * (1 + rng.normal(0, 0.001)) for c in closes[:-1]])
    volume = rng.integers(20_000, 50_000, size=len(closes)).astype(float) * volume_factor
    highs = [max(o, c) * 1.002 for o, c in zip(opens, closes)]
    lows = [min(o, c) * 0.998 for o, c in zip(opens, closes)]
    return pd.DataFrame({"open": opens, "high": highs, "low": lows, "close": closes, "volume": volume}, index=index)


def _apply_vcp_shape(daily: pd.DataFrame) -> pd.DataFrame:
    base = float(daily["close"].iloc[-61])
    tail = daily.iloc[-60:].copy()
    first = np.linspace(base * 1.03, base * 0.87, 20)
    middle = np.linspace(base * 0.96, base * 0.92, 20)
    final = np.linspace(base * 0.947, base * 0.94, 20)
    closes = np.concatenate([first, middle, final])
    tail["close"] = closes
    tail["open"] = closes * (1 + np.linspace(-0.002, 0.002, 60))
    tail["high"] = np.maximum(tail["open"], tail["close"]) * 1.006
    tail["low"] = np.minimum(tail["open"], tail["close"]) * 0.994
    tail["volume"] = np.concatenate([
        np.full(20, 700_000),
        np.full(20, 500_000),
        np.full(20, 300_000),
    ])
    daily.loc[daily.index[-60:], ["open", "high", "low", "close", "volume"]] = tail[
        ["open", "high", "low", "close", "volume"]
    ]
    return daily


class DemoDataSource(DataSource):
    def fetch(self, watchlist: list[str], market: str) -> Dict[str, MarketBarSet]:
        if market != "US":
            raise ValueError("Demo data is available for the US market only.")
        currency = "USD"
        drift = [0.008, 0.006, 0.004, 0.003, -0.002, 0.005]
        result = {}
        for symbol in watchlist:
            if symbol == watchlist[0]:
                daily = _bars(48.0, 180, drift)
                daily = _apply_vcp_shape(daily)
                pivot = daily["close"].tail(30).max()
                trigger_close = pivot * 1.008
                closes = [pivot * 0.995 + i * pivot * 0.0004 for i in range(15)]
                closes[-1] = trigger_close
                intraday = _intraday(pivot * 0.99, closes, 1.8)
                rs, cap = 88.0, 5e9
            elif symbol == watchlist[1]:
                daily = _bars(62.0, 180, drift)
                daily = _apply_vcp_shape(daily)
                pivot = daily["close"].tail(25).max()
                closes = [pivot * (0.995 - i * 0.0002) for i in range(15)]
                closes[-1] = pivot * 1.005
                intraday = _intraday(pivot * 0.99, closes, 0.5)
                rs, cap = 84.0, 4e9
            elif symbol == watchlist[2]:
                daily = _bars(75.0, 180, drift)
                daily = _apply_vcp_shape(daily)
                pivot = daily["close"].tail(20).max()
                closes = [pivot * (0.995 + i * 0.0018) for i in range(15)]
                closes[-1] = pivot * 1.025
                intraday = _intraday(pivot, closes, 1.7)
                rs, cap = 82.0, 3.5e9
            elif symbol == watchlist[3]:
                daily = _bars(35.0, 180, drift)
                daily = _apply_vcp_shape(daily)
                pivot = daily["close"].tail(25).max()
                closes = [pivot * 1.1 - i * pivot * 0.003 for i in range(15)]
                intraday = _intraday(pivot, closes, 1.2)
                rs, cap = 86.0, 6e9
            elif symbol == watchlist[4]:
                daily = _bars(44.0, 180, [0.002, -0.001, 0.001, -0.002])
                daily = _apply_vcp_shape(daily)
                closes = list(daily["close"].tail(15).values)
                intraday = _intraday(float(daily["close"].iloc[-1]), closes, 0.8)
                rs, cap = 72.0, 900_000_000
            else:
                daily = _bars(22.0, 180, drift)
                daily = _apply_vcp_shape(daily)
                closes = list(daily["close"].tail(15).values)
                intraday = _intraday(float(daily["close"].iloc[-1]), closes, 0.7)
                rs, cap = 79.0, 1.2e9
            result[symbol] = MarketBarSet(
                symbol=symbol,
                name={
                    "AAA": "Fictional Alpha",
                    "BBB": "Fictional Beta",
                    "CCC": "Fictional Cargo",
                    "DDD": "Fictional Delta",
                    "EEE": "Fictional Echo",
                    "FFF": "Fictional Foxtrot",
                }.get(symbol, f"Fictional {symbol}"),
                market="US",
                currency=currency,
                daily=daily,
                intraday=intraday,
                timestamp=datetime.now().astimezone(),
                source="DEMO DATA",
                quality="demo",
                rs_rank=rs,
                market_cap=cap,
            )
        return result


class YahooDataSource(DataSource):
    @staticmethod
    def _empty_daily() -> pd.DataFrame:
        return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])

    def fetch_daily_batch(self, listings: list[dict]) -> Dict[str, MarketBarSet]:
        """Fetch daily history for one bounded batch; intraday detail is intentionally deferred."""
        import yfinance as yf

        if not listings:
            return {}

        symbols = [str(row["symbol"]) for row in listings]
        yahoo_symbols = {
            symbol: symbol.replace(".", "-").replace("/", "-") for symbol in symbols
        }
        try:
            downloaded = yf.download(
                tickers=list(yahoo_symbols.values()),
                period="1y",
                interval="1d",
                auto_adjust=False,
                progress=False,
                threads=4,
                group_by="ticker",
                timeout=20,
            )
        except Exception as exc:
            downloaded = None
            batch_error = f"{type(exc).__name__}: {exc}"
        else:
            batch_error = "no daily bars returned"

        result = {}
        for row in listings:
            symbol = str(row["symbol"])
            yahoo_symbol = yahoo_symbols[symbol]
            daily = self._empty_daily()
            row_error = batch_error
            if isinstance(downloaded, pd.DataFrame) and not downloaded.empty:
                try:
                    if isinstance(downloaded.columns, pd.MultiIndex):
                        if yahoo_symbol in downloaded.columns.get_level_values(0):
                            daily = downloaded[yahoo_symbol].copy()
                        elif yahoo_symbol in downloaded.columns.get_level_values(1):
                            daily = downloaded.xs(yahoo_symbol, axis=1, level=1).copy()
                    elif len(listings) == 1:
                        daily = downloaded.copy()
                    daily = daily.rename(
                        columns=lambda column: str(column).lower().replace(" ", "_")
                    )
                    daily = daily.loc[:, ~daily.columns.duplicated()]
                    if "close" in daily.columns:
                        daily = daily.dropna(subset=["close"])
                    else:
                        daily = self._empty_daily()
                    missing_fields = (
                        {"open", "high", "low", "close", "volume"} - set(daily.columns)
                    )
                    if missing_fields:
                        row_error = "daily history missing fields: " + ", ".join(sorted(missing_fields))
                        daily = self._empty_daily()
                except (KeyError, TypeError, ValueError) as exc:
                    daily = self._empty_daily()
                    row_error = f"could not parse daily batch: {exc}"

            if daily.empty:
                quality = f"unavailable: {row_error}"
                timestamp = None
            else:
                daily = _completed_daily_bars(daily, "America/New_York", (16, 0))
                if daily.empty:
                    quality = "unavailable: no completed daily bars returned"
                    timestamp = None
                else:
                    quality = "live daily-only; intraday loaded on demand"
                    timestamp = _latest_bar_timestamp(daily, timezone="America/New_York")

            result[symbol] = MarketBarSet(
                symbol=symbol,
                name=str(row.get("name") or symbol),
                market="US",
                currency="USD",
                daily=daily,
                intraday=self._empty_daily(),
                timestamp=timestamp,
                source="Yahoo-compatible daily batch",
                quality=quality,
                market_cap=row.get("market_cap"),
            )
        time.sleep(0.2)
        return result

    def fetch(self, watchlist: list[str], market: str) -> Dict[str, MarketBarSet]:
        import yfinance as yf

        if market != "US":
            raise ValueError("Yahoo-compatible data is configured for the US market only.")
        result = {}
        currency = "USD"
        timezone = "America/New_York"
        for symbol in watchlist:
            try:
                yahoo_symbol = symbol.replace(".", "-").replace("/", "-")
                ticker = yf.Ticker(yahoo_symbol)
                daily = ticker.history(period="1y", interval="1d", auto_adjust=False)
                intraday = ticker.history(period="5d", interval="15m", auto_adjust=False)
                if daily.empty:
                    raise ValueError("No daily bars returned")
                daily = daily.rename(columns=str.lower)
                intraday = intraday.rename(columns=str.lower) if not intraday.empty else intraday
                daily = _completed_daily_bars(
                    daily,
                    timezone,
                    (16, 0),
                )
                intraday = _completed_intraday_bars(intraday, timezone)
                if daily.empty:
                    raise ValueError("No completed daily bars returned")
                metadata_error = None
                try:
                    info = ticker.info or {}
                except Exception as exc:
                    info = {}
                    metadata_error = f"{type(exc).__name__}: {exc}"
                result[symbol] = MarketBarSet(
                    symbol=symbol,
                    name=info.get("shortName") or info.get("longName") or symbol,
                    market=market,
                    currency=(info.get("currency") or currency).upper(),
                    daily=daily,
                    intraday=intraday,
                    timestamp=_latest_bar_timestamp(daily, intraday, timezone=timezone),
                    source="Yahoo-compatible live refresh",
                    quality="live" if metadata_error is None else "live (metadata unavailable)",
                    metadata_error=metadata_error,
                    rs_rank=None,
                    market_cap=info.get("marketCap"),
                )
            except Exception as exc:
                empty = pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
                result[symbol] = MarketBarSet(
                    symbol=symbol,
                    name=symbol,
                    market=market,
                    currency=currency,
                    daily=empty,
                    intraday=empty,
                    timestamp=None,
                    source="Yahoo-compatible live refresh",
                    quality=f"unavailable: {exc}",
                )
        rank_relative_strength(result)
        return result


def _unavailable_daily_barset(row: dict, reason: str) -> MarketBarSet:
    symbol = str(row["symbol"])
    empty = YahooDataSource._empty_daily()
    return MarketBarSet(
        symbol=symbol,
        name=str(row.get("name") or symbol),
        market="US",
        currency="USD",
        daily=empty,
        intraday=empty.copy(),
        timestamp=None,
        source="Yahoo-compatible daily batch",
        quality=f"unavailable: {reason}",
        market_cap=row.get("market_cap"),
    )


def fetch_daily_batches(
    listings: list[dict],
    fetch_batch: Callable[[list[dict]], Mapping[str, MarketBarSet]],
    batch_size: int,
    progress_callback: Callable[[int, int, int, int], None] | None = None,
) -> tuple[Dict[str, MarketBarSet], list[str]]:
    """Fetch listing history in bounded batches, retaining unavailable symbols on failure."""
    if batch_size < 1:
        raise ValueError("Batch size must be at least one.")

    barsets: Dict[str, MarketBarSet] = {}
    errors = []
    batch_count = (len(listings) + batch_size - 1) // batch_size
    for batch_index, start in enumerate(range(0, len(listings), batch_size), start=1):
        batch = listings[start:start + batch_size]
        try:
            batch_barsets = fetch_batch(batch)
            if not isinstance(batch_barsets, Mapping):
                raise TypeError("batch fetch did not return a symbol mapping")
            for row in batch:
                symbol = str(row["symbol"])
                barset = batch_barsets.get(symbol)
                barsets[symbol] = (
                    barset
                    if barset is not None
                    else _unavailable_daily_barset(row, "batch returned no data")
                )
            batch_values = [barsets[str(row["symbol"])] for row in batch]
            if all(
                str(barset.quality).startswith("unavailable:")
                for barset in batch_values
            ):
                reason = str(batch_values[0].quality)
                errors.append(
                    f"Batch {batch_index}/{batch_count} returned no usable daily history: "
                    f"{reason[:240]}"
                )
        except Exception as exc:
            message = " ".join(str(exc).split())[:240]
            detail = f"{type(exc).__name__}: {message}" if message else type(exc).__name__
            errors.append(f"Batch {batch_index}/{batch_count} failed: {detail}")
            for row in batch:
                symbol = str(row["symbol"])
                barsets[symbol] = _unavailable_daily_barset(
                    row, f"batch fetch failed: {detail}"
                )
        finally:
            if progress_callback is not None:
                unavailable_count = sum(
                    str(barset.quality).startswith("unavailable:")
                    for barset in barsets.values()
                )
                progress_callback(
                    batch_index, batch_count, len(barsets), unavailable_count
                )

    return barsets, errors

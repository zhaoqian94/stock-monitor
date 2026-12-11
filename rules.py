from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import pandas as pd

Status = Literal["Triggered", "Near trigger", "Watch", "Not qualified", "Insufficient data"]


@dataclass
class RuleResult:
    name: str
    actual: str
    threshold: str
    result: Literal["pass", "fail", "insufficient"]


@dataclass
class ScanResult:
    symbol: str
    name: str
    market: str
    currency: str
    last_price: float
    daily_change: float
    status: Status
    entry_mode: str
    edge_score: int
    distance_to_trigger: float
    stop_loss_pct: float
    trigger_price: float
    support: float
    stop: float
    target: float
    rules: list[RuleResult] = field(default_factory=list)
    source: str = "DEMO DATA"
    timestamp: object = None


def sma(series: pd.Series, window: int) -> pd.Series:
    return series.rolling(window, min_periods=window).mean()


def rsi(series: pd.Series, window: int = 14) -> pd.Series:
    delta = series.diff()
    gain = delta.clip(lower=0).rolling(window, min_periods=window).mean()
    loss = (-delta.clip(upper=0)).rolling(window, min_periods=window).mean()
    return 100 - (100 / (1 + gain / loss.replace(0, np.nan)))


def scan_stock(barset, strategy: str, near_pct: float = 2.0) -> ScanResult:
    daily = barset.daily
    intra = barset.intraday
    if daily is None or len(daily) < 50:
        return ScanResult(barset.symbol, barset.name, barset.market, barset.currency, 0.0, 0.0,
                          "Insufficient data", "None", 0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0,
                          [RuleResult("Required bar history", "Missing", "Daily >=50", "insufficient")],
                          barset.source, barset.timestamp)

    close = daily["close"].astype(float)
    volume = daily["volume"].astype(float)
    last = float(close.iloc[-1])
    prior = float(close.iloc[-2]) if len(close) > 1 else last
    change = (last / prior - 1) * 100 if prior else 0.0
    has_intraday = intra is not None and not intra.empty
    intra_close = (
        float(intra["close"].astype(float).iloc[-1]) if has_intraday else last
    )

    if strategy == "Swing Pullback":
        return scan_swing(barset, close, volume, intra_close, change, near_pct, has_intraday)
    return scan_vcp(barset, close, volume, intra_close, change, near_pct, has_intraday)


def scan_swing(barset, close: pd.Series, volume: pd.Series, intra_close: float,
               change: float, near_pct: float, has_intraday: bool) -> ScanResult:
    s20 = sma(close, 20)
    s50 = sma(close, 50)
    rsis = rsi(close, 14)
    recent_high = float(close.tail(30).max())
    pullback_pct = (recent_high - float(close.iloc[-1])) / recent_high * 100
    alignment = float(s20.iloc[-1]) > float(s50.iloc[-1])
    pulling_back = 5 <= pullback_pct <= 12
    momentum = float(rsis.iloc[-1]) <= 55
    rising = float(rsis.iloc[-1]) > float(rsis.iloc[-2])
    prior_day_high = float(close.iloc[-2])
    normal_volume = float(volume.tail(20).mean())
    latest_volume = (
        float(barset.intraday["volume"].astype(float).iloc[-1]) if has_intraday else 0.0
    )
    strong_volume = has_intraday and latest_volume >= 1.5 * normal_volume / 26

    rules = [
        RuleResult("20-day SMA above 50-day SMA", f"{s20.iloc[-1]:.2f} > {s50.iloc[-1]:.2f}", "20 SMA > 50 SMA",
                   "pass" if alignment else "fail"),
        RuleResult("Pullback from 30-day high", f"{pullback_pct:.2f}%", "5%–12%",
                   "pass" if pulling_back else "fail"),
        RuleResult("14-day RSI", f"{rsis.iloc[-1]:.1f}", "<=55 and rising",
                   "pass" if momentum and rising else "fail"),
        RuleResult("Completed 15-minute breakout",
                   f"{intra_close:.2f}" if has_intraday else "Not loaded (daily-only scan)",
                   f"Above {prior_day_high:.2f}",
                   ("pass" if intra_close > prior_day_high else "fail") if has_intraday else "insufficient"),
        RuleResult("Breakout volume",
                   f"{latest_volume:.0f}" if has_intraday else "Not loaded (daily-only scan)",
                   f">=1.5x {normal_volume / 26:.0f}",
                   ("pass" if strong_volume else "fail") if has_intraday else "insufficient"),
    ]
    setup_pass = alignment and pulling_back and momentum and rising
    trigger_pass = setup_pass and intra_close > prior_day_high and strong_volume
    distance = (prior_day_high - intra_close) / prior_day_high * 100
    near = setup_pass and 0 < distance <= near_pct and strong_volume
    if trigger_pass:
        status = "Triggered"
    elif near:
        status = "Near trigger"
    elif setup_pass:
        status = "Watch"
    else:
        status = "Not qualified"

    stop = prior_day_high * 0.97
    stop_pct = (intra_close - stop) / intra_close * 100
    target = intra_close + 3 * (intra_close - stop)
    return ScanResult(barset.symbol, barset.name, barset.market, barset.currency, intra_close, change,
                      status, "Breakout", 3 if setup_pass else 1,
                      distance if distance > 0 else 0.0, max(0.0, stop_pct),
                      prior_day_high, prior_day_high, stop, target, rules, barset.source, barset.timestamp)


def scan_vcp(barset, close: pd.Series, volume: pd.Series, intra_close: float,
             change: float, near_pct: float, has_intraday: bool) -> ScanResult:
    s50 = sma(close, 50)
    s150 = sma(close, 150) if len(close) >= 150 else pd.Series(index=close.index, dtype=float)
    s200 = sma(close, 200) if len(close) >= 200 else pd.Series(index=close.index, dtype=float)
    last = float(close.iloc[-1])
    full_trend = (len(close) >= 200 and last > s50.iloc[-1] and last > s150.iloc[-1] and
                  last > s200.iloc[-1] and s50.iloc[-1] > s150.iloc[-1] and s150.iloc[-1] > s200.iloc[-1])
    weak_trend = (len(close) >= 50 and last > s50.iloc[-1])
    trend = full_trend or weak_trend

    tail = close.tail(60)
    third = tail.iloc[-20:]
    first = tail.iloc[:20]
    middle = tail.iloc[20:40]
    def depth(segment):
        return (float(segment.max()) - float(segment.min())) / float(segment.max()) * 100
    depths = [depth(first), depth(middle), depth(third)]
    progressive = depths[0] >= depths[1] >= depths[2]
    final_tight = depths[2] <= 10.0

    right_volume = float(volume.tail(20).mean())
    normal_volume = float(volume.tail(50).mean())
    dry_up = right_volume <= 0.8 * normal_volume

    rs_rank = barset.rs_rank
    rs_pass = rs_rank is not None and rs_rank >= 80
    avg_volume = float(volume.tail(50).mean())
    liquidity = avg_volume > 25_000
    peak = float(close.tail(252).max()) if len(close) >= 252 else float(close.max())
    proximity_pass = last >= peak * 0.85
    price_pass = last >= 1.0
    market_cap_floor = 2_000_000_000
    market_pass = barset.market_cap is not None and barset.market_cap >= market_cap_floor

    pivot = float(third.max())
    chase_pct = (intra_close / pivot - 1) * 100
    completed_volume = (
        float(barset.intraday["volume"].astype(float).iloc[-1]) if has_intraday else 0.0
    )
    breakout_volume_pass = has_intraday and completed_volume >= 1.5 * (normal_volume / 26)
    breakout = has_intraday and intra_close > pivot and chase_pct <= 2.0
    retest_zone = pivot * 0.985
    retest = (
        has_intraday
        and abs(intra_close - pivot) / pivot <= 0.015
        and completed_volume < normal_volume / 26
    )
    shakeout = (
        has_intraday
        and len(barset.intraday) >= 2
        and float(barset.intraday["low"].iloc[-2]) < pivot * 0.985
        and intra_close > pivot * 0.985
    )

    edge_score = sum([
        trend,
        progressive and final_tight,
        dry_up,
        breakout_volume_pass or retest,
        shakeout,
    ])
    universe_pass = rs_pass and liquidity and proximity_pass and price_pass and market_pass
    setup_pass = universe_pass and trend and progressive and final_tight and dry_up
    entry_mode = "Breakout" if breakout else ("Low-Volume Retest" if retest else ("Shakeout" if shakeout else "None"))
    trigger_pass = setup_pass and edge_score >= 3 and (
        (breakout and breakout_volume_pass) or retest or shakeout
    )

    distance = (pivot - intra_close) / pivot * 100
    near = (
        has_intraday
        and setup_pass
        and edge_score >= 3
        and 0 < distance <= near_pct
        and (completed_volume >= normal_volume / 26 if breakout else True)
    )
    if trigger_pass:
        status = "Triggered"
    elif near:
        status = "Near trigger"
    elif setup_pass:
        status = "Watch"
    else:
        status = "Not qualified"

    support = pivot * 0.985
    stop = support * 0.97
    stop_pct = max(0.0, (intra_close - stop) / intra_close * 100)
    target = max(pivot * 1.10, intra_close + 3 * (intra_close - stop))

    rules = [
        RuleResult("Universe RS rank", "Unavailable" if rs_rank is None else f"{rs_rank:.0f}", ">=80",
                   "pass" if rs_pass else ("insufficient" if rs_rank is None else "fail")),
        RuleResult("50-day average daily volume", f"{avg_volume:.0f}", ">25,000",
                   "pass" if liquidity else "fail"),
        RuleResult("Price floor", f"{last:.2f}", ">=1.00",
                   "pass" if price_pass else "fail"),
        RuleResult("Proximity to 252-session high", f"{(1-last/peak)*100:.2f}% below", "<=15%",
                   "pass" if proximity_pass else "fail"),
        RuleResult("Market cap floor", "Unavailable" if barset.market_cap is None else f"{barset.market_cap:.0f}",
                   "US: >=2B USD",
                   "pass" if market_pass else ("insufficient" if barset.market_cap is None else "fail")),
        RuleResult("Stage 2 / trend alignment", "Aligned" if trend else "Not aligned",
                   "Above 50/150/200; 50>150>200; 200 rising",
                   "pass" if trend else "fail"),
        RuleResult("Progressive contractions", f"{depths[0]:.1f}% -> {depths[1]:.1f}% -> {depths[2]:.1f}%",
                   "Each depth <= prior; final <=10%",
                   "pass" if progressive and final_tight else "fail"),
        RuleResult("Consolidation volume dry-up", f"{right_volume:.0f} vs {normal_volume:.0f}",
                   "Right 20-day avg <=80% of 50-day avg",
                   "pass" if dry_up else "fail"),
        RuleResult("15-minute trigger",
                   f"{intra_close:.2f}" if has_intraday else "Not loaded (daily-only scan)",
                   f"Pivot {pivot:.2f}; chase <=2%",
                   ("pass" if breakout or retest or shakeout else "fail") if has_intraday else "insufficient"),
        RuleResult("Trigger volume",
                   f"{completed_volume:.0f}" if has_intraday else "Not loaded (daily-only scan)",
                   f">=1.5x baseline {normal_volume/26:.0f}",
                   ("pass" if breakout_volume_pass or retest else "fail") if has_intraday else "insufficient"),
        RuleResult("META edge score", f"{edge_score}/5", ">=3",
                   "pass" if edge_score >= 3 else "fail"),
    ]
    return ScanResult(barset.symbol, barset.name, barset.market, barset.currency, intra_close, change,
                      status, entry_mode, edge_score, distance if distance > 0 else 0.0, stop_pct,
                      pivot, support, stop, target, rules, barset.source, barset.timestamp)

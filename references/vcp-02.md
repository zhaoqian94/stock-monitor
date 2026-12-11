Source ID: VCP-02
URL: http://www.youtube.com/watch?v=PbcJ7M9LX3k
Title and creator: 找出強勢爆升港股的實用方法｜VCP選股方法港股應用篇｜Volatility Contraction Pattern — J Law (@jlawstock)
Date accessed: 2026-12-11
Timeframe described: Daily bars (with 50-day volume averages and 52-week highs)

Purpose in Screener Architecture:
Top-of-funnel universe filter and watchlist management rules. Runs BEFORE VCP pattern/contraction detection to remove illiquid penny stocks, micro-caps, and weak-trend stocks.

Notes with timestamps:
- 00:01:44 Daily 52-week high scan: Review stocks hitting new 52-week highs every trading day.
- 00:02:08 Stage 2 logic: VCP candidates must be in a Stage 2 long-term uptrend (historically making new highs).
- 00:05:16 Turnover ranking: Sort 52-week high candidates by daily traded value (turnover), not share volume or % gain, to detect institutional participation.
- 00:05:49 Penny & illiquid exclusion: Reject stocks under $1.00 and reject spikes with tiny daily turnover (example cited: +88% on 1.65M turnover).
- 00:06:05 Daily momentum quality benchmark: Prefer higher-priced leaders ($7-$8+) with daily turnover in the tens of millions.
- 00:06:28 Sector leadership signal: Flag sectors where 3-4+ stocks hit 52-week highs simultaneously.
- 00:07:13 Watchlist workflow (Add): Do not buy extended 52-week high breakouts immediately; place them on a Watchlist to wait for a VCP contraction base.
- 00:08:25 Watchlist workflow (Prune): Periodically remove failed breakouts / one-day spikes that revert to downtrends.
- 00:09:09 Relative Strength (RS) filter: Require RS rating >= 80 (or >= 90 for strict screening).
- 00:12:08 Moving average caveat: The HK screener lacked 50/150/200-day SMA filters, so trend-template moving averages must still be checked separately.
- 00:12:56 Market cap floor: Exclude micro-caps (< 2 billion HKD) to filter out low-quality or operator-manipulated stocks.
- 00:13:19 Volume liquidity floor: Require 50-day average daily volume > 25,000 shares.
- 00:13:30 Proximity to peak: Stock must be within 15% of its high (drawdown from high <= 15%).
- 00:14:22 Price floor: Require share price >= $1.00 to exclude penny stocks.
- 00:14:50 Alternative thresholds: Broaden max drawdown from high to <= 20% for more candidates, or tighten RS rating to >= 90 for fewer candidates.
- 00:15:17 Cadence: Run the quantitative universe filter at least weekly; monitor the resulting watchlist daily for VCP setups.

Unknowns / Items Requiring Explicit Threshold Decisions Before Coding:
1. Currency & market calibration: HKD thresholds (2B market cap, $1.00 price floor, tens of millions daily turnover) must be explicitly mapped to USD (US watchlist) and MYR (Bursa Malaysia watchlist).
2. RS Rating formula: Video uses proprietary MarketSmith RS (1-99 percentile rank). For a local Python screener without MarketSmith data, we must decide whether to compute a universe percentile rank (e.g., weighted 3/6/9/12-month return rank) or omit RS in Phase 1 demo mode.
3. Peak reference window: Video specifies "within 15% of highest price" without stating whether the peak is a 52-week (252-trading-day) high or all-time high (PROPOSED: 252-trading-day rolling high).
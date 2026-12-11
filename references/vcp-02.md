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

Implementation decisions for the US-only screener:
1. Currency & market calibration: The app supports US listings only. It applies a USD 2 billion market-cap floor and a USD 1.00 price floor; it does not scan Bursa Malaysia.
2. RS Rating: MarketSmith's proprietary rating is not available. The app ranks each symbol's 63-session price return by percentile among symbols with usable daily history in the current scan. Partial price-history failures can affect the percentile.
3. Peak reference window: Use the highest close from the latest 252 sessions when available, otherwise the available daily history; require the latest close to be within 15% of that peak.
Source ID: META-01
URL: http://www.youtube.com/watch?v=vpKJoVtic_Y
Title and creator: 獲利最快的買賣時機：強勁趨勢發動時｜多重優勢進場點 Multiple Edge Trading Area｜EP1 — J Law (@jlawstock)
Date accessed: 2026-12-11
Timeframe described: Multi-timeframe — Weekly (major S&R zones), Daily (trend, setups, swing entries), Intraday/15m (execution & shakeout confirmation)

Purpose in Screener Architecture:
Buy/sell timing, multi-edge confluence scoring, stop-loss placement, and profit-taking rules. Evaluates WHEN to enter a setup (Breakout, Low-Volume Retest, or Shakeout Reversal) and WHEN to exit (Stop-Loss or Resistance/R:R Profit Target).

Notes with timestamps:
- [00:01:19] Single-edge failure: Retail traders lose long-term because they enter on a single indicator (one big candle, one MA bounce, or news).
- [00:02:16] Expectancy math: Professional win rate is 40%-55%, but average winners are 3x+ larger than losers (Reward-to-Risk >= 3:1).
- [00:10:45] Multiple Edge Trading Area (META): Only enter when 3 to 5 independent technical edges converge at the same price zone so institutional and technical buyers defend the level together.
- [00:15:52] Strong Trend vs. General Trend: Strong trends feature large impulse candles, gap-ups, minimal candle overlap (follow-through), heavy volume on up moves, and light volume on pullbacks.
- [00:25:39] Constructive Setup: After a strong impulse surge, price consolidates tightly with overlapping small bars and pullback volume below the 50-day average volume.
- [00:28:35] Moving Average Momentum Rule: Strongest leaders hold above the 10-day SMA; valid strong trends hold above the 20-day SMA and rarely touch the 50-day SMA.
- [00:32:48] Mandatory Trade Plan: Every signal must define Entry price, Stop-Loss price, Profit-Taking zone, and Re-Entry condition before execution.
- [00:34:41] Climax & Resistance Exit: Trim or exit when a fast multi-day surge reaches a major resistance zone and Reward-to-Risk exceeds 3:1 to 4:1+.
- [00:35:29] Swing Efficiency Target: Focus on capturing 15%-25% swing moves over short holding periods (days to a few weeks) rather than tying up capital in slow trends.
- [00:46:42] S&R Rule 1 (Memory): Historical support and resistance levels retain memory from several months to over 1 year.
- [00:47:45] S&R Rule 2 (Zones): Support and resistance are price zones/bands, not exact single prices; place stop-losses outside the zone.
- [00:53:52] S&R Rule 3 (Polarity Flip & Exhaustion): Broken resistance flips into support; broken support flips into resistance. Each retest weakens the zone; after 3-4 tests, a high-volume breakout clears it.
- [00:55:36] Tight Stop-Loss Rule: Keep stop-losses tight (ideally 2%-5%, hard maximum 7%-8%) just outside the support zone or signal candle low.
- [01:12:33] S&R Rule 4 (Backtest / Retest Entry): Low-volume pullbacks that retest a newly flipped support zone (often aligned with 10/20-day SMA) provide high-R:R entry points.
- [01:23:34] S&R Rule 5 (Traps / Shakeouts): Brief pierces below support (overshoot) followed by a sharp reversal back above the zone (e.g., bullish engulfing) trap weak sellers and fuel strong upside moves.
- [01:31:36] S&R Rule 6 (Multi-Timeframe Hierarchy): Higher timeframes (Weekly) define major S&R zones that override and govern Lower Timeframes (Daily/Intraday).
- [01:35:58] Weekly Resistance Profit Target: Map Weekly swing highs as major resistance zones on the Daily chart to trigger profit-taking alerts.
- [01:38:18] S&R Rules 7 & 8 (Bases & Breakouts): Consolidation between support and resistance builds a Base (VCP, Cup & Handle, Double Bottom, Flat Base); high-volume breakout above base resistance starts the trend.
- [01:40:13] Anti-Chase Rule: Do not chase breakout entries more than 1%-2% beyond the ideal pivot/zone; wait for an intraday or daily pullback to the zone instead.

Unknowns / Items Requiring Explicit Threshold Decisions Before Coding:
1. S&R Zone Width: Video defines S&R as a "zone" visually from swing highs/lows without a fixed percentage (PROPOSED: +/- 1.5% around pivot/swing points, or High-to-Close wick band).
2. Minimum Confluence Score: Video recommends stacking "3 to 5 edges" (PROPOSED: require at least 3 of 5 edges: Strong Trend MA alignment, Base/VCP structure, S&R Flip/Zone proximity, Volume contraction/expansion, and Reversal/Breakout candle confirmation).
3. Automated Profit-Taking Trigger: Video combines Weekly resistance zones with 3:1-5:1 R:R and 15%-25% swing targets (PROPOSED: alert "Take Profit / Trim" when price enters a Weekly resistance zone OR reaches +3R / +20% from entry).
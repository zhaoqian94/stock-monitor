# US Stock Monitor

A Streamlit research screener for US-listed securities. The live scan discovers symbols from Nasdaq's public stock screener, evaluates daily price history in bounded batches, and offers status, entry-mode, market-cap, and average-volume filters. Results are ordered by status (Triggered, Near trigger, Watch, Not qualified, then Insufficient data) and market cap descending within each status. The table shows up to 500 matches; symbol search checks the scanned results before that display limit. Selecting a result loads its intraday chart and trigger check. The app does not place trades or connect to a brokerage.

## Run locally on Windows

Use Python 3.10 or later. In PowerShell, from this folder:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

Choose **All US-listed securities** and select **Run US scan** for the full listing. The **Maximum symbols** control can limit the scan to the largest reported market caps for a quicker run; listings without a reported cap are placed last. **Refresh universe + prices** bypasses the app's caches. For a smaller scan, choose **Custom ticker list** and enter symbols such as `AAPL, MSFT, BRK.B`. Fictional demo mode is available for testing the screening rules.

## Data sources and coverage

- **Universe:** Nasdaq's public screener endpoint, paginated to retrieve its full listing. It returned 7,324 records in the implementation check; the count changes over time. The listing includes Nasdaq, NYSE, and NYSE American symbols and may include ETFs, ADRs, preferred shares, and other listed securities. OTC and unlisted securities are not included. It is not a curated common-stock-only index.
- **History:** Yahoo-compatible daily price history, fetched in batches of 100 symbols with at most four concurrent requests and a short pause between batches. A failed batch no longer aborts the scan: its symbols remain as insufficient-data results, progress advances, and the completed scan reports partial coverage and batch errors. Batch results (including unavailable records returned by the source) are cached for up to one hour; use **Refresh universe + prices** to bypass the cache and retry sooner. A full scan can take several minutes and may be partially limited by Yahoo.
- **Trigger detail:** Full-universe results are daily-only candidates; 15-minute bars are fetched when a result is opened. Trigger confirmations therefore are not calculated for every listing up front.
- **Reliability:** Neither endpoint is an official licensed real-time feed, and neither guarantees complete coverage, availability, or stable access. No API key is required. The Yahoo-compatible endpoints can be delayed, rate-limited, or changed without notice. Verify quotes with a properly licensed provider and your broker before acting.

## Deploy to Streamlit Community Cloud

1. Push this project to GitHub and select it from [Streamlit Community Cloud](https://share.streamlit.io/).
2. Set the main file to `app.py` and deploy.

No secrets or API keys are needed. Full-market scans can take several minutes on a hosted instance and are subject to the source limits above. Hosting/account availability and repository access are controlled by Streamlit.

## Daily JSON snapshots with GitHub Actions

The optional workflow runs on weekdays at 21:15 UTC and can also be started manually from the repository's **Actions** tab. It downloads the full US listing and saves a JSON artifact for 30 days. GitHub may delay scheduled runs, and the snapshot has the same source limitations as the app.

Run a full live snapshot locally:

```powershell
python scan.py --live --output snapshots\us.json
```

Run a smaller live scan:

```powershell
python scan.py --live --symbols AAPL,MSFT --output snapshots\us.json
```

Omit `--live` to use fictional demo data.

## Scope and limitations

The scanner evaluates VCP and Swing Pullback rules. Scores, statuses, and suggested trade levels are research heuristics, not investment advice or recommendations. The live full-universe screen calculates relative-strength rank against symbols whose daily history was successfully returned; partial upstream failures can affect that rank.

# Personal Stock Monitor

A Streamlit research screener for US and Bursa Malaysia symbols. It supports fictional demo data, configurable watchlists, Yahoo-compatible historical quotes, chart/rule breakdowns, and JSON scan snapshots. It does not place trades or connect to a brokerage.

## Run locally on Windows

Use Python 3.10 or later. In PowerShell, from this folder:

```powershell
py -3 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
streamlit run app.py
```

The app opens in your browser. Select a market and data source, edit the ticker list (commas, semicolons, or newlines), choose a strategy, then run or refresh the scan. Live responses are cached for up to 15 minutes; press **Refresh data** to request a refresh after that, or clear Streamlit's cache from its menu.

Demo data is the default and is entirely fictional. Yahoo-compatible data needs no API key, but it is unofficial and may be delayed, incomplete, rate-limited, or unavailable. It is not a real-time feed. Verify quotes and trading decisions with a properly licensed market-data provider and your broker. Bursa symbols commonly use the `.KL` suffix.

## Deploy to Streamlit Community Cloud

1. Push this project to a GitHub repository. Keep the repository private unless you intentionally want the source public.
2. Sign in to [Streamlit Community Cloud](https://share.streamlit.io/) with the GitHub account that can access the repository.
3. Choose **Create app**, select the repository and branch, set the main file to `app.py`, and deploy.
4. No secrets or API keys are required for demo or Yahoo-compatible mode. If you add a supported provider later, store its credentials in the app's Streamlit secrets and environment—not in source files.

The Streamlit app uses the same `requirements.txt` as local setup. Community Cloud hosting/account availability and its current private-repository limits are controlled by Streamlit.

## Daily JSON snapshots with GitHub Actions

The optional `.github/workflows/daily-market-snapshots.yml` workflow runs on weekdays: Malaysia at 09:15 UTC (17:15 MYT) and US at 21:15 UTC (close-relative timing can shift with daylight saving time). It can also be started manually from the repository's **Actions** tab. Each run stores a JSON artifact for 30 days; no credentials are needed. GitHub may delay scheduled runs, and the snapshot is still subject to Yahoo-compatible data limitations.

To run a snapshot locally:

```powershell
python scan.py --live --market US --symbols AAPL,MSFT --output snapshots\us.json
python scan.py --live --market Malaysia --symbols 1155.KL,1295.KL --output snapshots\malaysia.json
```

Omit `--live` to use fictional demo data. Without command-line options, `python scan.py` retains the original demo console scan.

## Scope and limitations

- The scanner evaluates VCP and Swing Pullback rules; its suggested levels and scores are research heuristics, not investment advice or recommendations.
- The default live watchlists are examples. Edit them in the app for your own symbols.
- The optional scheduled workflow saves downloadable artifacts; it does not send notifications or persist results to a database.
- No Malaysia-specific licensed data provider is configured. Use a vendor that explicitly supports Bursa Malaysia if Yahoo-compatible coverage is insufficient.

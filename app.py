import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from data_source import (
    DemoDataSource,
    NasdaqUniverseSource,
    YahooDataSource,
    fetch_daily_batches,
    parse_watchlist,
    preserve_universe_metrics,
    rank_relative_strength,
    sort_listings_by_market_cap,
)
from presentation import DISPLAY_LIMIT, make_selection_key, prepare_display_rows
from rules import scan_stock, sma


DEMO_SYMBOLS = ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"]
LIVE_CUSTOM_SYMBOLS = ["AAPL", "MSFT", "NVDA", "AMZN", "META", "TSLA"]
MARKET_ZONE = "America/New_York (ET)"
UNIVERSE_BATCH_SIZE = 100
MA_COLORS = {
    "SMA 10": "#a855f7",
    "SMA 20": "#38bdf8",
    "SMA 50": "#f59e0b",
    "SMA 150": "#ec4899",
    "SMA 200": "#94a3b8",
}
MA_WINDOWS = {
    "SMA 10": 10,
    "SMA 20": 20,
    "SMA 50": 50,
    "SMA 150": 150,
    "SMA 200": 200,
}
STATUS_BADGES = {
    "Triggered": ("#16a34a", "#dcfce7"),
    "Near trigger": ("#d97706", "#fef3c7"),
    "Watch": ("#2563eb", "#dbeafe"),
    "Not qualified": ("#64748b", "#f1f5f9"),
    "Insufficient data": ("#71717a", "#f4f4f5"),
}


@st.cache_data(ttl=900, show_spinner="Fetching market data...")
def fetch_barsets(data_source_name: str, watchlist: tuple[str, ...], refresh_token: int = 0):
    source = DemoDataSource() if data_source_name == "DEMO DATA" else YahooDataSource()
    return source.fetch(list(watchlist), "US")


@st.cache_data(ttl=86400, show_spinner=False)
def fetch_us_universe(refresh_token: int = 0):
    return NasdaqUniverseSource().fetch()


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_us_daily_batch(
    listings: tuple[tuple[str, str, float | None], ...],
    refresh_token: int = 0,
):
    rows = [
        {"symbol": symbol, "name": name, "market_cap": market_cap}
        for symbol, name, market_cap in listings
    ]
    return YahooDataSource().fetch_daily_batch(rows)


@st.cache_data(ttl=900, show_spinner=False)
def fetch_detail_barset(symbol: str, refresh_token: int = 0):
    return YahooDataSource().fetch([symbol], "US")[symbol]


def build_candlestick_figure(
    df: pd.DataFrame,
    title_name: str,
    currency: str,
    result,
    selected_mas: list[str],
    show_levels: bool,
    is_daily: bool,
) -> go.Figure:
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        row_heights=[0.74, 0.26],
        vertical_spacing=0.04,
    )
    fig.add_trace(
        go.Candlestick(
            x=df.index,
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name=title_name,
            increasing_line_color="#16a34a",
            decreasing_line_color="#ef4444",
        ),
        row=1,
        col=1,
    )

    close = df["close"].astype(float)
    if is_daily:
        for ma_label in selected_mas:
            window = MA_WINDOWS[ma_label]
            if len(close) >= window:
                fig.add_trace(
                    go.Scatter(
                        x=df.index,
                        y=sma(close, window),
                        mode="lines",
                        name=ma_label,
                        line=dict(color=MA_COLORS[ma_label], width=1.6),
                    ),
                    row=1,
                    col=1,
                )
    elif "SMA 20" in selected_mas and len(close) >= 20:
        fig.add_trace(
            go.Scatter(
                x=df.index,
                y=sma(close, 20),
                mode="lines",
                name="15m SMA 20",
                line=dict(color=MA_COLORS["SMA 20"], width=1.5),
            ),
            row=1,
            col=1,
        )

    vol_colors = [
        "#16a34a" if c >= o else "#ef4444"
        for o, c in zip(df["open"].astype(float), df["close"].astype(float))
    ]
    fig.add_trace(
        go.Bar(
            x=df.index,
            y=df["volume"],
            name="Volume",
            marker_color=vol_colors,
            opacity=0.65,
        ),
        row=2,
        col=1,
    )

    if show_levels and result.trigger_price > 0:
        if result.support > 0:
            fig.add_hrect(
                y0=min(result.support, result.trigger_price),
                y1=max(result.support, result.trigger_price),
                fillcolor="rgba(245, 158, 11, 0.10)",
                line_width=0,
                row=1,
                col=1,
            )
            fig.add_hline(
                y=result.support,
                line_dash="dot",
                line_color="#f59e0b",
                line_width=1.5,
                annotation_text=f"S&R Zone {result.support:.2f}",
                annotation_position="bottom left",
                row=1,
                col=1,
            )
        fig.add_hline(
            y=result.trigger_price,
            line_dash="solid",
            line_color="#16a34a",
            line_width=2,
            annotation_text=f"Suggested Buy {result.trigger_price:.2f}",
            annotation_position="top left",
            row=1,
            col=1,
        )
        if result.stop > 0:
            fig.add_hline(
                y=result.stop,
                line_dash="dash",
                line_color="#dc2626",
                line_width=1.8,
                annotation_text=f"Stop-Loss {result.stop:.2f}",
                annotation_position="bottom right",
                row=1,
                col=1,
            )
        if result.target > 0:
            fig.add_hline(
                y=result.target,
                line_dash="dash",
                line_color="#2563eb",
                line_width=1.8,
                annotation_text=f"Suggested Sell {result.target:.2f}",
                annotation_position="top right",
                row=1,
                col=1,
            )

    fig.update_layout(
        height=560,
        xaxis_rangeslider_visible=False,
        hovermode="x unified",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        margin=dict(l=16, r=16, t=42, b=16),
    )
    fig.update_xaxes(showgrid=True, gridcolor="rgba(148,163,184,0.15)")
    fig.update_yaxes(title_text=currency, row=1, col=1, showgrid=True, gridcolor="rgba(148,163,184,0.15)")
    fig.update_yaxes(title_text="Vol", row=2, col=1, showgrid=True, gridcolor="rgba(148,163,184,0.12)")
    return fig


def style_rule_result(val: str) -> str:
    if val == "pass":
        return "color: #16a34a; font-weight: 600;"
    if val == "fail":
        return "color: #dc2626; font-weight: 600;"
    return "color: #d97706; font-weight: 600;"


st.set_page_config(page_title="US Stock Monitor", layout="wide")
st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    .status-pill {
        display: inline-block;
        padding: 0.22rem 0.7rem;
        border-radius: 999px;
        font-size: 0.85rem;
        font-weight: 600;
        margin-left: 0.5rem;
        vertical-align: middle;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("US Stock Monitor")
st.caption("US-listed stock research screener — no trade execution or brokerage connection")

if "results" not in st.session_state:
    st.session_state.results = {}
if "alerts" not in st.session_state:
    st.session_state.alerts = []
if "seen_alert_keys" not in st.session_state:
    st.session_state.seen_alert_keys = set()
if "refresh_token" not in st.session_state:
    st.session_state.refresh_token = 0

c1, c2, c3, c4 = st.columns(4)
with c1:
    strategy = st.selectbox("Strategy", ["VCP", "Swing Pullback"], index=0)
with c2:
    data_source_name = st.selectbox(
        "Data source", ["DEMO DATA", "Yahoo-compatible live"], index=1
    )
with c3:
    universe_mode = (
        st.selectbox(
            "Universe",
            ["All US-listed securities", "Custom ticker list"],
            index=0,
        )
        if data_source_name == "Yahoo-compatible live"
        else "Custom ticker list"
    )
with c4:
    max_symbols = (
        st.selectbox(
            "Maximum symbols",
            ["All", 500, 1000, 2500],
            index=0,
            help="Limits the scan to the largest Nasdaq-reported market caps; symbols with unknown caps come last.",
        )
        if universe_mode == "All US-listed securities"
        else "All"
    )

if data_source_name == "DEMO DATA":
    st.info(
        "**DEMO DATA active** — Six fictional US symbols for testing the rules; "
        "this mode does not scan the live market."
    )
else:
    st.warning(
        "**Live source limits** — The universe comes from Nasdaq's public screener; "
        "historical prices come from unofficial Yahoo-compatible endpoints and may be delayed, "
        "incomplete, rate-limited, or unavailable. A full scan uses daily bars only; "
        "15-minute confirmation is fetched only when you open a stock. Verify prices independently."
    )

selected_watchlist = None
if universe_mode == "Custom ticker list":
    default_symbols = DEMO_SYMBOLS if data_source_name == "DEMO DATA" else LIVE_CUSTOM_SYMBOLS
    raw_watchlist = st.text_area(
        "US tickers (comma-, semicolon-, or newline-separated)",
        value=", ".join(default_symbols),
        height=72,
        help="Examples: AAPL, MSFT, BRK.B. Symbols are uppercased and duplicates removed.",
    )
    try:
        selected_watchlist = parse_watchlist(raw_watchlist)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()
else:
    st.caption(
        "The public screener currently returns about 7,300 listings, including securities "
        "listed on Nasdaq, NYSE, and NYSE American. Listings can include ETFs, ADRs, preferred shares, and other "
        "securities; OTC and unlisted securities are not included. The feed changes over time."
    )

scan_col, refresh_col = st.columns([1, 1])
with scan_col:
    run_clicked = st.button("Run US scan", type="primary", width="stretch")
with refresh_col:
    refresh_clicked = st.button("Refresh universe + prices", width="stretch")

if refresh_clicked:
    st.session_state.refresh_token += 1
run_scan = run_clicked or refresh_clicked
strategy_name = "Swing Pullback" if strategy == "Swing Pullback" else "VCP"

if run_scan:
    refresh_token = st.session_state.refresh_token
    if universe_mode == "All US-listed securities":
        with st.spinner("Loading the complete US listing..."):
            listings = sort_listings_by_market_cap(fetch_us_universe(refresh_token))
        total_listings = len(listings)
        if max_symbols != "All":
            listings = listings[:int(max_symbols)]
        if not listings:
            st.error("The US listing feed returned no securities.")
            st.stop()

        barsets = {}
        progress = st.progress(0.0, text=f"Downloading daily history for {len(listings):,} symbols...")

        def update_scan_progress(
            batch_index: int,
            batch_count: int,
            processed_count: int,
            unavailable_count: int,
        ) -> None:
            progress.progress(
                batch_index / batch_count,
                text=(
                    f"Daily history batch {batch_index:,}/{batch_count:,} · "
                    f"{processed_count:,}/{len(listings):,} symbols · "
                    f"{unavailable_count:,} unavailable"
                ),
            )

        def fetch_batch(batch: list[dict]):
            cache_records = tuple(
                (row["symbol"], row["name"], row.get("market_cap")) for row in batch
            )
            return fetch_us_daily_batch(cache_records, refresh_token)

        barsets, batch_errors = fetch_daily_batches(
            listings,
            fetch_batch,
            UNIVERSE_BATCH_SIZE,
            update_scan_progress,
        )
        progress.empty()
        rank_relative_strength(barsets)
        scan_symbols = [row["symbol"] for row in listings]
        is_full_universe = True
        universe_description = f"{len(listings):,} of {total_listings:,} US listings"
    else:
        scan_symbols = selected_watchlist
        barsets = fetch_barsets(
            data_source_name, tuple(scan_symbols), refresh_token
        )
        batch_errors = []
        rank_relative_strength(barsets) if data_source_name != "DEMO DATA" else None
        is_full_universe = False
        total_listings = len(scan_symbols)
        universe_description = f"{len(scan_symbols):,} custom symbols"

    results = [scan_stock(barsets[symbol], strategy_name) for symbol in scan_symbols]
    st.session_state.results = {
        "bars": barsets,
        "rows": results,
        "source": "DEMO DATA" if data_source_name == "DEMO DATA" else "Yahoo-compatible live",
        "market": "US",
        "strategy": strategy_name,
        "watchlist": scan_symbols,
        "symbols": scan_symbols,
        "universe": universe_description,
        "full_universe": is_full_universe,
        "max_symbols": max_symbols,
        "last_data": max(
            (b.timestamp for b in barsets.values() if b.timestamp is not None),
            default=None,
        ),
        "last_scan": pd.Timestamp.now().to_pydatetime(),
        "refresh_token": refresh_token,
        "batch_errors": batch_errors,
    }
    if not is_full_universe:
        for result in results:
            barset = barsets[result.symbol]
            bar_id = str(barset.intraday.index[-1]) if len(barset.intraday) else "missing"
            status_key = f"{result.symbol}|{strategy_name}|{bar_id}|{result.status}"
            if status_key not in st.session_state.seen_alert_keys:
                st.session_state.seen_alert_keys.add(status_key)
                if result.status in ("Triggered", "Near trigger", "Watch"):
                    st.session_state.alerts.insert(0, {
                        "Symbol": result.symbol,
                        "Name": result.name,
                        "Strategy": strategy_name,
                        "Timestamp": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Explanation": (
                            f"{result.symbol} ({result.name}) is {result.status.lower()} "
                            f"for {strategy_name}; suggested buy "
                            f"{result.trigger_price:.2f} {result.currency}"
                        ),
                    })

snapshot = st.session_state.results
if not snapshot:
    st.info("Choose the US universe or enter custom symbols, then run a scan.")
    st.stop()

current_full_universe = universe_mode == "All US-listed securities"
selection_changed = (
    snapshot.get("strategy") != strategy_name
    or snapshot.get("source") != data_source_name
    or snapshot.get("full_universe", False) != current_full_universe
    or (
        not current_full_universe
        and snapshot.get("watchlist") != selected_watchlist
    )
    or (
        current_full_universe
        and snapshot.get("max_symbols", "All") != max_symbols
    )
)
if selection_changed:
    st.info("The displayed results are from the previous scan. Run a new scan to apply the current selections.")

barsets = snapshot["bars"]
all_rows = snapshot["rows"]
scan_symbols = snapshot.get("symbols", snapshot.get("watchlist", list(barsets)))

unavailable = [
    symbol for symbol in scan_symbols
    if symbol in barsets and str(getattr(barsets[symbol], "quality", "")).startswith("unavailable:")
]
if unavailable:
    shown = ", ".join(unavailable[:12])
    suffix = f" and {len(unavailable) - 12:,} more" if len(unavailable) > 12 else ""
    batch_errors = snapshot.get("batch_errors", [])
    partial_scan = (
        f" {len(batch_errors):,} price-history batch(es) failed or returned no usable data; "
        "scan completed with partial data."
        if batch_errors
        else ""
    )
    st.warning(
        f"Daily history was unavailable for {len(unavailable):,} of {len(scan_symbols):,} "
        f"symbols: {shown}{suffix}. Failed symbols remain in the scan as insufficient data."
        f"{partial_scan}"
    )
    if batch_errors:
        with st.expander("Price-history batch failure details"):
            for error in batch_errors[:10]:
                st.write(error)
            if len(batch_errors) > 10:
                st.caption(f"{len(batch_errors) - 10:,} additional batch failures omitted.")
if snapshot.get("full_universe"):
    st.caption(
        f"Scan coverage: {snapshot.get('universe', len(scan_symbols))} · "
        "Daily-only results identify candidates; 15-minute trigger checks run when a row is opened."
    )

status_options = ["All", "Triggered", "Near trigger", "Watch", "Not qualified", "Insufficient data"]
filter_cols = st.columns(5)
with filter_cols[0]:
    status_filter = st.selectbox("Status filter", status_options)
with filter_cols[1]:
    entry_mode_filter = st.selectbox(
        "Entry mode filter", ["All", "Breakout", "Low-Volume Retest", "Shakeout", "None"]
    )
with filter_cols[2]:
    min_market_cap_b = st.number_input(
        "Minimum market cap (USD billions)", min_value=0.0, value=0.0, step=1.0
    )
with filter_cols[3]:
    min_avg_volume = st.number_input(
        "Minimum 50-day avg volume", min_value=0, value=0, step=100000
    )
with filter_cols[4]:
    symbol_query = st.text_input(
        "Search symbol",
        placeholder="e.g. AAPL",
        help="Searches all scanned results that match the other active filters, before the 500-row display limit.",
    )

rows = []
for row in all_rows:
    if status_filter != "All" and row.status != status_filter:
        continue
    if entry_mode_filter != "All" and row.entry_mode != entry_mode_filter:
        continue
    barset = barsets.get(row.symbol)
    market_cap = getattr(barset, "market_cap", None) if barset else None
    daily = getattr(barset, "daily", None) if barset else None
    average_volume = (
        float(daily["volume"].astype(float).tail(50).mean())
        if daily is not None and not daily.empty and "volume" in daily
        else 0.0
    )
    if min_market_cap_b and (market_cap is None or market_cap < min_market_cap_b * 1_000_000_000):
        continue
    if average_volume < min_avg_volume:
        continue
    rows.append(row)

display_rows, matching_count = prepare_display_rows(
    rows, barsets, symbol_query, DISPLAY_LIMIT
)

st.markdown("---")
counts = {
    "Scanned": len(all_rows),
    "Matches": matching_count,
    "Near trigger": sum(r.status == "Near trigger" for r in all_rows),
    "Triggered": sum(r.status == "Triggered" for r in all_rows),
    "Watch": sum(r.status == "Watch" for r in all_rows),
    "Profit/exit alerts": sum(
        r.status == "Triggered" and r.last_price >= r.target for r in all_rows
    ),
}
summary = st.columns(len(counts))
for column, (label, value) in zip(summary, counts.items()):
    column.metric(label, value)

table_rows = []
for r in display_rows:
    barset = barsets.get(r.symbol)
    market_cap = getattr(barset, "market_cap", None) if barset else None
    daily = getattr(barset, "daily", None) if barset else None
    average_volume = (
        float(daily["volume"].astype(float).tail(50).mean())
        if daily is not None and not daily.empty and "volume" in daily
        else 0.0
    )
    table_rows.append({
        "Symbol": r.symbol,
        "Name": r.name,
        "Last price": round(r.last_price, 2),
        "Currency": r.currency,
        "Daily change %": round(r.daily_change, 2),
        "Market cap ($B)": round(market_cap / 1_000_000_000, 2) if market_cap else None,
        "50-day avg volume": round(average_volume),
        "Status": r.status,
        "Entry mode": r.entry_mode,
        "Edge score": r.edge_score,
        "Distance to trigger %": round(r.distance_to_trigger, 2),
        "Suggested stop-loss %": round(r.stop_loss_pct, 2),
        "Rules passed": f"{sum(rule.result == 'pass' for rule in r.rules)}/{len(r.rules)}",
    })
table = pd.DataFrame(table_rows)
if table.empty:
    st.info("No stocks match these filters.")
else:
    selection_key = make_selection_key(
        status_filter,
        entry_mode_filter,
        min_market_cap_b,
        min_avg_volume,
        symbol_query,
        display_rows,
    )
    st.caption(
        f"Showing at most {DISPLAY_LIMIT:,} of {matching_count:,} matching results, ordered "
        "by status then market cap (largest first). Symbol search checks the scanned results "
        "before this display limit. Click a row to open its Watch view; opening a stock loads "
        "intraday data for trigger confirmation."
    )
    selection_event = st.dataframe(
        table,
        width="stretch",
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key=f"watchlist_table_US_{snapshot['strategy']}_{snapshot['source']}_{selection_key}",
        column_config={
            "Last price": st.column_config.NumberColumn(format="%.2f"),
            "Daily change %": st.column_config.NumberColumn(format="%.2f%%"),
            "Market cap ($B)": st.column_config.NumberColumn(format="%.2f"),
            "50-day avg volume": st.column_config.NumberColumn(format="%.0f"),
            "Distance to trigger %": st.column_config.NumberColumn(format="%.2f%%"),
            "Suggested stop-loss %": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )

    selected_rows = selection_event.selection.rows if selection_event and selection_event.selection else []
    if selected_rows:
        row_idx = selected_rows[0]
        if 0 <= row_idx < len(display_rows):
            result = display_rows[row_idx]
            selected_symbol = result.symbol
            barset = barsets[selected_symbol]
            if snapshot.get("source") != "DEMO DATA":
                with st.spinner(f"Loading daily and intraday detail for {selected_symbol}..."):
                    detail_barset = fetch_detail_barset(
                        selected_symbol, snapshot.get("refresh_token", 0)
                    )
                if str(detail_barset.quality).startswith("unavailable:"):
                    st.warning(
                        f"Intraday/detail history could not be loaded ({detail_barset.quality}); "
                        "showing the daily-only scan data."
                    )
                else:
                    preserve_universe_metrics(detail_barset, barsets[selected_symbol])
                    barset = detail_barset
                    result = scan_stock(barset, snapshot["strategy"])
            fg, bg = STATUS_BADGES.get(result.status, ("#334155", "#e2e8f0"))

            st.markdown("---")
            st.markdown(
                f"### Watch: {selected_symbol} — {result.name} "
                f"<span class='status-pill' style='color:{fg}; background:{bg};'>{result.status}</span>",
                unsafe_allow_html=True,
            )

            risk = max(result.trigger_price - result.stop, 0.0)
            reward = max(result.target - result.trigger_price, 0.0)
            rr_ratio = (reward / risk) if risk > 0 else 0.0

            p1, p2, p3, p4, p5 = st.columns(5)
            p1.metric("Last price", f"{result.last_price:.2f} {result.currency}", f"{result.daily_change:+.2f}%")
            p2.metric("Suggested Buy (Trigger)", f"{result.trigger_price:.2f} {result.currency}", result.entry_mode)
            p3.metric("Stop-Loss", f"{result.stop:.2f} {result.currency}", f"-{result.stop_loss_pct:.2f}%")
            p4.metric("Suggested Sell (Target)", f"{result.target:.2f} {result.currency}", f"R:R 1:{rr_ratio:.1f}")
            p5.metric("Edge score", f"{result.edge_score}/5", f"Quality: {barset.quality}")

            ctrl1, ctrl2 = st.columns([3, 1])
            with ctrl1:
                selected_mas = st.multiselect(
                    "Moving Averages (Daily)",
                    options=list(MA_WINDOWS.keys()),
                    default=["SMA 20", "SMA 50", "SMA 150", "SMA 200"],
                )
            with ctrl2:
                st.write("")
                show_levels = st.checkbox("Show Buy / Sell / Stop / S&R lines", value=True)

            detail_left, detail_right = st.columns([3, 2])
            with detail_left:
                daily_tab, chart_tab = st.tabs(["Daily chart", "15-minute chart"])
                with daily_tab:
                    if barset.daily.empty:
                        st.warning("No daily bars are available.")
                    else:
                        fig = build_candlestick_figure(
                            barset.daily,
                            "Daily",
                            result.currency,
                            result,
                            selected_mas,
                            show_levels,
                            is_daily=True,
                        )
                        st.plotly_chart(fig, width="stretch")
                        st.caption("Daily completed bars are used for trend, Moving Averages, and setup calculations.")
                with chart_tab:
                    if barset.intraday.empty:
                        st.warning(
                            "No intraday bars are available. This row's broad scan status "
                            "is based on daily data only."
                        )
                    else:
                        fig = build_candlestick_figure(
                            barset.intraday,
                            "15-minute",
                            result.currency,
                            result,
                            selected_mas,
                            show_levels,
                            is_daily=False,
                        )
                        st.plotly_chart(fig, width="stretch")
                        st.caption("Only completed 15-minute bars are used for trigger and Near-trigger decisions.")

            with detail_right:
                st.markdown("**Rule breakdown**")
                rules_table = pd.DataFrame([
                    {"Rule": r.name, "Actual": r.actual, "Threshold": r.threshold, "Result": r.result}
                    for r in result.rules
                ])
                st.dataframe(
                    rules_table.style.map(style_rule_result, subset=["Result"]),
                    width="stretch",
                    hide_index=True,
                    height=520,
                )
    else:
        st.info("Click any row in the scanned stock table above to display the Watch chart, Moving Averages, Buy/Sell lines, and rule breakdown.")

st.markdown("---")
st.subheader("Recent alerts")
if st.session_state.alerts:
    st.dataframe(pd.DataFrame(st.session_state.alerts), width="stretch", hide_index=True)
else:
    st.caption("No new alerts yet.")

st.markdown("---")
last_data = snapshot["last_data"]
st.caption(
    f"Latest returned bar: {last_data if last_data is not None else 'unavailable'}  |  "
    f"Scan calculated: {snapshot['last_scan']}  |  "
    f"Source: {snapshot['source']}  |  "
    f"Universe: {snapshot.get('universe', 'US')}  |  "
    f"Zone: {MARKET_ZONE}  |  "
    "Detail cache: up to 15 minutes; daily batches: up to 1 hour; universe: up to 24 hours"
)

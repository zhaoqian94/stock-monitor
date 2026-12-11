import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from data_source import DemoDataSource, YahooDataSource, parse_watchlist
from rules import scan_stock, sma


WATCHLISTS = {
    "US": ["AAA", "BBB", "CCC", "DDD", "EEE", "FFF"],
    "Malaysia": ["BERI.KL", "MAYA.KL", "NADI.KL", "PULAI.KL", "SAGA.KL", "UTAMA.KL"],
}
LIVE_WATCHLISTS = {
    "US": ["AAPL", "MSFT", "NVDA", "AMZN", "META", "TSLA"],
    "Malaysia": ["1155.KL", "1295.KL", "5225.KL", "5347.KL", "5398.KL", "6815.KL"],
}
MARKET_ZONES = {"US": "America/New_York (ET)", "Malaysia": "Asia/Kuala_Lumpur (MYT)"}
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
def fetch_barsets(data_source_name: str, watchlist: tuple[str, ...], market: str):
    source = DemoDataSource() if data_source_name == "DEMO DATA" else YahooDataSource()
    return source.fetch(list(watchlist), market)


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


st.set_page_config(page_title="Personal Stock Monitor", layout="wide")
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

st.title("Personal Stock Monitor")
st.caption("Personal research screener — no trade execution or brokerage connection")

if "results" not in st.session_state:
    st.session_state.results = {}
if "alerts" not in st.session_state:
    st.session_state.alerts = []
if "seen_alert_keys" not in st.session_state:
    st.session_state.seen_alert_keys = set()

with st.container():
    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        market = st.selectbox("Market", ["US", "Malaysia"])
    with c2:
        strategy = st.selectbox("Strategy", ["VCP", "Swing Pullback"], index=0)
    with c3:
        entry_mode = st.selectbox("Entry mode", ["All", "Breakout", "Low-Volume Retest", "Shakeout"])
    with c4:
        data_source_name = st.selectbox("Data source", ["DEMO DATA", "Yahoo-compatible live"], index=1)
    with c5:
        run_scan = st.button(
            "Run scan" if data_source_name == "DEMO DATA" else "Refresh data",
            type="primary",
            width="stretch",
        )

if data_source_name == "DEMO DATA":
    st.info("**DEMO DATA active** — Fictional prices and volume for testing the rules without a market data account.")
else:
    st.warning(
        "**Yahoo-compatible data** — Unofficial, potentially delayed or incomplete, and not a real-time feed. "
        "Results are cached for up to 15 minutes; verify prices with your broker before acting."
    )

default_watchlist = LIVE_WATCHLISTS[market] if data_source_name == "Yahoo-compatible live" else WATCHLISTS[market]
raw_watchlist = st.text_area(
    "Tickers (comma-, semicolon-, or newline-separated)",
    value=", ".join(default_watchlist),
    height=72,
    help="Examples: AAPL, MSFT or 1155.KL, 1295.KL. Symbols are uppercased and duplicates removed.",
)
try:
    selected_watchlist = parse_watchlist(raw_watchlist)
except ValueError as exc:
    st.error(str(exc))
    st.stop()

st.caption(f"Market time zone: {MARKET_ZONES[market]} · {len(selected_watchlist)} ticker(s)")
strategy_name = "Swing Pullback" if strategy == "Swing Pullback" else "VCP"
params_changed = (
    not st.session_state.results
    or st.session_state.results.get("market") != market
    or st.session_state.results.get("strategy") != strategy_name
    or st.session_state.results.get("source") != data_source_name
    or st.session_state.results.get("watchlist") != selected_watchlist
)

if run_scan or params_changed:
    barsets = fetch_barsets(data_source_name, tuple(selected_watchlist), market)
    results = [scan_stock(barsets[symbol], strategy_name) for symbol in selected_watchlist]
    st.session_state.results = {
        "bars": barsets,
        "rows": results,
        "source": data_source_name,
        "market": market,
        "strategy": strategy_name,
        "watchlist": selected_watchlist,
        "last_data": max(
            (b.timestamp for b in barsets.values() if b.timestamp is not None),
            default=None,
        ),
        "last_scan": pd.Timestamp.now().to_pydatetime(),
    }
    for result in results:
        barset = barsets[result.symbol]
        bar_id = str(barset.intraday.index[-1]) if len(barset.intraday) else "missing"
        status_key = f"{result.symbol}|{strategy_name}|{bar_id}|{result.status}"
        if status_key not in st.session_state.seen_alert_keys:
            st.session_state.seen_alert_keys.add(status_key)
            if result.status in ("Triggered", "Near trigger", "Watch"):
                explanation = (
                    f"{result.symbol} ({result.name}) is {result.status.lower()} for {strategy_name}; "
                    f"suggested buy {result.trigger_price:.2f} {result.currency}"
                )
                st.session_state.alerts.insert(0, {
                    "Symbol": result.symbol,
                    "Name": result.name,
                    "Strategy": strategy_name,
                    "Timestamp": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "Explanation": explanation,
                })

            if result.last_price >= result.target and result.status == "Triggered":
                profit_key = f"{result.symbol}|{strategy_name}|{bar_id}|profit-target"
                if profit_key not in st.session_state.seen_alert_keys:
                    st.session_state.seen_alert_keys.add(profit_key)
                    st.session_state.alerts.insert(0, {
                        "Symbol": result.symbol,
                        "Name": result.name,
                        "Strategy": strategy_name,
                        "Timestamp": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"),
                        "Explanation": f"{result.symbol} ({result.name}) reached or exceeded its provisional profit-target zone; consider trim/exit review.",
                    })

snapshot = st.session_state.results
barsets = snapshot["bars"]
rows = snapshot["rows"]

unavailable = [f"{symbol}: {barsets[symbol].quality}" for symbol in selected_watchlist
               if barsets[symbol].quality.startswith("unavailable:")]
if unavailable:
    st.warning("Some tickers could not be loaded:\n\n" + "\n".join(f"- {item}" for item in unavailable))
metadata_warnings = []
for symbol in selected_watchlist:
    metadata_error = getattr(barsets[symbol], "metadata_error", None)
    if metadata_error:
        metadata_warnings.append(f"{symbol}: {metadata_error}")
if metadata_warnings:
    st.warning(
        "Price bars loaded, but company metadata is unavailable; symbol and market currency are used instead:\n\n"
        + "\n".join(f"- {item}" for item in metadata_warnings)
    )

if entry_mode != "All":
    rows = [row for row in rows if row.entry_mode == entry_mode]

st.markdown("---")
counts = {
    "Scanned": len(rows),
    "Near trigger": sum(r.status == "Near trigger" for r in rows),
    "Triggered": sum(r.status == "Triggered" for r in rows),
    "Watch": sum(r.status == "Watch" for r in rows),
    "Profit/exit alerts": sum(r.status == "Triggered" and r.last_price >= r.target for r in rows),
}
summary = st.columns(len(counts))
for column, (label, value) in zip(summary, counts.items()):
    column.metric(label, value)

table = pd.DataFrame([
    {
        "Symbol": r.symbol,
        "Name": r.name,
        "Last price": round(r.last_price, 2),
        "Currency": r.currency,
        "Daily change %": round(r.daily_change, 2),
        "Status": r.status,
        "Entry mode": r.entry_mode,
        "Edge score": r.edge_score,
        "Distance to trigger %": round(r.distance_to_trigger, 2),
        "Suggested stop-loss %": round(r.stop_loss_pct, 2),
        "Rules passed": f"{sum(rule.result == 'pass' for rule in r.rules)}/{len(r.rules)}",
    }
    for r in rows
])
if table.empty:
    st.info("No stocks match this entry-mode filter.")
else:
    st.caption("Click any row in the table below to open its Watch view (Daily chart, Moving Averages, Buy/Sell levels, and Rule breakdown).")
    selection_event = st.dataframe(
        table,
        width="stretch",
        hide_index=True,
        on_select="rerun",
        selection_mode="single-row",
        key=f"watchlist_table_{market}_{strategy_name}_{data_source_name}",
        column_config={
            "Last price": st.column_config.NumberColumn(format="%.2f"),
            "Daily change %": st.column_config.NumberColumn(format="%.2f%%"),
            "Distance to trigger %": st.column_config.NumberColumn(format="%.2f%%"),
            "Suggested stop-loss %": st.column_config.NumberColumn(format="%.2f%%"),
        },
    )

    selected_rows = selection_event.selection.rows if selection_event and selection_event.selection else []
    if selected_rows:
        row_idx = selected_rows[0]
        if 0 <= row_idx < len(rows):
            result = rows[row_idx]
            selected_symbol = result.symbol
            barset = barsets[selected_symbol]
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
                        st.warning("No intraday bars are available.")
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
    f"Market: {snapshot['market']}  |  "
    f"Zone: {MARKET_ZONES[snapshot['market']]}  |  "
    "Live cache: up to 15 minutes"
)

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import yfinance as yf

# --- Page Configuration ---
st.set_page_config(
    page_title="PULSE // Equity & Portfolio Workstation",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Rich Multi-Color Dark Theme Palette ---
BG_MAIN = "#0B1120"       # Deep midnight slate (easy on eyes, not bright white)
BG_CARD = "#111827"       # Elevated card surface
BG_SUB = "#0F172A"        # Inset panel surface
BORDER_COL = "#1E293B"    # Subtle slate border

ACCENT_CYAN = "#06B6D4"
ACCENT_VIOLET = "#8B5CF6"
ACCENT_EMERALD = "#10B981"
ACCENT_AMBER = "#F59E0B"
ACCENT_ROSE = "#F43F5E"
ACCENT_SKY = "#38BDF8"
ACCENT_PINK = "#EC4899"

TEXT_PRIMARY = "#F1F5F9"
TEXT_MUTED = "#94A3B8"

PALETTE = [
    "#38BDF8",  # Sky Blue
    "#A855F7",  # Vivid Purple
    "#10B981",  # Emerald
    "#F59E0B",  # Warm Amber
    "#F43F5E",  # Coral Rose
    "#06B6D4",  # Cyan
    "#EC4899",  # Magenta
]

# --- Custom Multi-Color Dark CSS ---
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: #0B1120;
            color: #F1F5F9;
        }
        .stApp {
            background: radial-gradient(circle at top right, #172554 0%, #0B1120 42%, #090D16 100%);
        }
        .block-container {
            padding-top: 1.15rem;
            padding-bottom: 2.2rem;
            max-width: 1460px;
        }
        section[data-testid="stSidebar"] {
            background-color: #0F172A;
            border-right: 1px solid #1E293B;
        }
        section[data-testid="stSidebar"] h3 {
            background: linear-gradient(90deg, #38BDF8, #A855F7);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            font-weight: 700 !important;
        }
        section[data-testid="stSidebar"] h4,
        section[data-testid="stSidebar"] h5 {
            color: #38BDF8 !important;
            letter-spacing: 0.03em;
        }

        /* Colorful Gradient Workstation Header */
        .pulse-header {
            background: linear-gradient(120deg, #1E1B4B 0%, #172554 45%, #134E4A 100%);
            border: 1px solid rgba(139, 92, 246, 0.35);
            border-radius: 14px;
            padding: 1.1rem 1.4rem;
            margin-bottom: 0.65rem;
            box-shadow: 0 10px 28px -12px rgba(6, 182, 212, 0.28);
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.8rem;
        }
        .pulse-left {
            display: flex;
            align-items: center;
            gap: 0.75rem;
            flex-wrap: wrap;
        }
        .pulse-brand {
            background: linear-gradient(90deg, #06B6D4, #8B5CF6, #EC4899);
            color: #FFFFFF;
            font-family: 'JetBrains Mono', monospace;
            font-weight: 700;
            font-size: 0.78rem;
            padding: 0.28rem 0.7rem;
            border-radius: 999px;
            letter-spacing: 0.06em;
        }
        .pulse-title {
            color: #FFFFFF;
            font-weight: 700;
            font-size: 1.12rem;
            letter-spacing: -0.01em;
        }
        .pulse-tag {
            background: rgba(16, 185, 129, 0.16);
            color: #34D399;
            border: 1px solid rgba(52, 211, 153, 0.4);
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.76rem;
            font-weight: 600;
            padding: 0.2rem 0.6rem;
            border-radius: 999px;
        }
        .pulse-meta {
            color: #CBD5E1;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.78rem;
        }
        .pulse-meta span {
            color: #38BDF8;
            font-weight: 600;
        }

        /* Live Multi-Color Ticker Tape */
        .pulse-tape {
            background-color: rgba(15, 23, 42, 0.88);
            border: 1px solid #1E293B;
            border-radius: 10px;
            padding: 0.48rem 0.95rem;
            margin-bottom: 0.95rem;
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 1.25rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
        }
        .tape-item {
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
        }
        .tape-sym {
            color: #A78BFA;
            font-weight: 700;
        }
        .tape-px {
            color: #F8FAFC;
            font-weight: 600;
        }
        .tape-up {
            color: #34D399;
            font-weight: 600;
        }
        .tape-dn {
            color: #FB7185;
            font-weight: 600;
        }

        /* Panel Headers */
        .panel-hdr {
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #1E293B;
            padding-bottom: 0.5rem;
            margin-bottom: 0.8rem;
        }
        .panel-title {
            color: #F8FAFC;
            font-size: 0.88rem;
            font-weight: 700;
            letter-spacing: 0.02em;
        }
        .panel-pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 600;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            background: rgba(56, 189, 248, 0.14);
            color: #38BDF8;
            border: 1px solid rgba(56, 189, 248, 0.3);
        }

        /* Multi-Color Top Border KPI Cards */
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(1) div[data-testid="stMetric"] {
            border-top: 3px solid #38BDF8;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(2) div[data-testid="stMetric"] {
            border-top: 3px solid #A855F7;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(3) div[data-testid="stMetric"] {
            border-top: 3px solid #10B981;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(4) div[data-testid="stMetric"] {
            border-top: 3px solid #F59E0B;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(5) div[data-testid="stMetric"] {
            border-top: 3px solid #EC4899;
        }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(6) div[data-testid="stMetric"] {
            border-top: 3px solid #06B6D4;
        }

        div[data-testid="stMetric"] {
            background: linear-gradient(180deg, #131C31 0%, #0F172A 100%);
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 0.78rem 0.95rem;
            box-shadow: 0 4px 12px rgba(2, 6, 23, 0.35);
        }
        div[data-testid="stMetric"] label {
            color: #94A3B8 !important;
            font-size: 0.75rem !important;
            font-weight: 600 !important;
            letter-spacing: 0.04em;
        }
        div[data-testid="stMetricValue"] {
            color: #F8FAFC !important;
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.42rem !important;
            font-weight: 700 !important;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #111827;
            border: 1px solid #1E293B !important;
            border-radius: 14px !important;
            box-shadow: 0 6px 18px rgba(2, 6, 23, 0.3);
        }

        /* Signal Badges */
        .sig-badge {
            display: inline-block;
            padding: 0.28rem 0.85rem;
            font-family: 'JetBrains Mono', monospace;
            font-weight: 700;
            font-size: 0.8rem;
            letter-spacing: 0.05em;
            border-radius: 999px;
        }
        .sig-buy {
            background: rgba(16, 185, 129, 0.16);
            color: #34D399;
            border: 1px solid #10B981;
        }
        .sig-sell {
            background: rgba(244, 63, 94, 0.16);
            color: #FB7185;
            border: 1px solid #F43F5E;
        }
        .sig-hold {
            background: rgba(245, 158, 11, 0.16);
            color: #FBBF24;
            border: 1px solid #F59E0B;
        }

        /* Gradient Pill Tabs */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.4rem;
            background-color: #0F172A;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 0.28rem;
        }
        .stTabs [data-baseweb="tab"] {
            background-color: transparent;
            color: #94A3B8;
            border-radius: 9px;
            padding: 0.48rem 1.05rem;
            font-size: 0.82rem;
            font-weight: 600;
            border: none;
        }
        .stTabs [aria-selected="true"] {
            background: linear-gradient(90deg, #0284C7 0%, #7C3AED 100%) !important;
            color: #FFFFFF !important;
            box-shadow: 0 2px 10px rgba(124, 58, 237, 0.35);
        }

        /* Analyst Summary Callout */
        .analyst-box {
            background: linear-gradient(135deg, rgba(30, 27, 75, 0.55) 0%, rgba(15, 23, 42, 0.9) 100%);
            border: 1px solid #2E3A59;
            border-left: 4px solid #8B5CF6;
            border-radius: 10px;
            padding: 0.95rem 1.1rem;
            font-size: 0.88rem;
            line-height: 1.6;
            color: #E2E8F0;
        }
        .analyst-box strong {
            color: #FFFFFF;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def apply_chart_theme(fig, height=400, yaxis_title="", xaxis_title="", hovermode="x unified"):
    fig.update_layout(
        height=height,
        template="plotly_dark",
        paper_bgcolor=BG_CARD,
        plot_bgcolor=BG_SUB,
        font=dict(family="Inter, sans-serif", size=11.5, color=TEXT_PRIMARY),
        margin=dict(l=14, r=54, t=30, b=18),
        hovermode=hovermode,
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor=ACCENT_VIOLET,
            font=dict(family="JetBrains Mono, monospace", size=11, color="#FFFFFF"),
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.01,
            xanchor="left",
            x=0,
            bgcolor="rgba(17, 24, 39, 0.82)",
            font=dict(size=11),
        ),
        xaxis=dict(
            title=xaxis_title,
            showgrid=True,
            gridcolor="#1E293B",
            linecolor="#334155",
            zeroline=False,
        ),
        yaxis=dict(
            title=yaxis_title,
            side="right",
            showgrid=True,
            gridcolor="#1E293B",
            linecolor="#334155",
            zeroline=False,
        ),
    )
    return fig


def panel_header(title, badge):
    st.markdown(
        f"""
        <div class="panel-hdr">
            <span class="panel-title">{title}</span>
            <span class="panel-pill">{badge}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


@st.cache_data(ttl=1800, show_spinner=False)
def load_single_stock_ohlcv(ticker, period):
    raw = yf.download(ticker, period=period, interval="1d", auto_adjust=True, progress=False)
    if raw is None or raw.empty:
        return pd.DataFrame()
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    cols = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in raw.columns]
    return raw[cols].dropna(subset=["Close"])


@st.cache_data(ttl=1800, show_spinner=False)
def load_portfolio_prices(ticker_list, period):
    raw = yf.download(
        ticker_list,
        period=period,
        interval="1d",
        auto_adjust=True,
        progress=False,
        multi_level_index=True,
    )
    if raw is None or raw.empty:
        return pd.DataFrame()
    if isinstance(raw.columns, pd.MultiIndex):
        prices_df = raw["Close"].copy()
    else:
        prices_df = raw[["Close"]].copy()
        prices_df.columns = ticker_list[:1]
    return prices_df.reindex(columns=ticker_list).dropna(how="any")


@st.cache_data(ttl=600, show_spinner=False)
def load_tape_quotes(ticker_list):
    if not ticker_list:
        return []
    raw = yf.download(
        ticker_list,
        period="5d",
        interval="1d",
        auto_adjust=True,
        progress=False,
        multi_level_index=True,
    )
    if raw is None or raw.empty:
        return []
    if isinstance(raw.columns, pd.MultiIndex):
        closes = raw["Close"].copy()
    else:
        closes = raw[["Close"]].copy()
        closes.columns = ticker_list[:1]

    quotes = []
    for t in ticker_list:
        if t in closes.columns:
            s = closes[t].dropna()
            if len(s) >= 2:
                last_px = float(s.iloc[-1])
                prev_px = float(s.iloc[-2])
                chg_pct = (last_px / prev_px - 1.0) * 100.0
                quotes.append((t, last_px, chg_pct))
    return quotes


def compute_metrics(returns, rf):
    total_return = float((1 + returns).prod() - 1)
    ann_return = float((1 + returns.mean()) ** 252 - 1)
    ann_vol = float(returns.std() * np.sqrt(252))
    sharpe = (ann_return - rf) / ann_vol if ann_vol else np.nan
    return {
        "total_return": total_return,
        "ann_return": ann_return,
        "ann_vol": ann_vol,
        "sharpe": sharpe,
    }


# --- Sidebar Controls ---
with st.sidebar:
    st.markdown("### 🎛️ Workstation Controls")
    st.caption("Configure single-stock technicals and multi-asset portfolio.")

    st.markdown("#### 1 · Security Screener")
    stock_ticker = st.text_input("Security Ticker", value="NVDA").strip().upper()
    stock_period = st.selectbox("Lookback Horizon", ["3mo", "6mo", "1y", "2y"], index=1)
    chart_style = st.radio("Price Chart Style", ["Candlestick", "Line"], horizontal=True)

    st.divider()
    st.markdown("#### 2 · Portfolio & Benchmark")
    benchmark_ticker = st.text_input("Benchmark Ticker", value="SPY").strip().upper()
    portfolio_period = st.selectbox("Evaluation Period", ["6mo", "1y", "2y", "3y"], index=1)
    risk_free_rate = (
        st.slider("Risk-Free Rate (%)", min_value=0.0, max_value=10.0, value=4.0, step=0.25) / 100.0
    )
    starting_capital = st.number_input(
        "Hypothetical Capital ($)",
        min_value=1_000,
        max_value=50_000_000,
        value=10_000,
        step=1_000,
    )

    st.markdown("##### Holdings & Weights")
    default_holdings = pd.DataFrame(
        {
            "Ticker": ["AAPL", "ZETA", "MRNA", "JPM", "APLD"],
            "Weight": [0.25, 0.25, 0.20, 0.15, 0.15],
        }
    )
    edited_holdings = st.data_editor(
        default_holdings,
        num_rows="dynamic",
        hide_index=True,
        use_container_width=True,
        column_config={
            "Ticker": st.column_config.TextColumn("Ticker", required=True),
            "Weight": st.column_config.NumberColumn(
                "Weight", min_value=0.0, max_value=1.0, step=0.05, format="%.2f", required=True
            ),
        },
    )
    auto_normalize = st.checkbox("Auto-normalize weights to 100%", value=True)

# Clean holdings early so they populate the top live ticker strip
clean_df = edited_holdings.dropna(subset=["Ticker", "Weight"]).copy()
clean_df["Ticker"] = clean_df["Ticker"].astype(str).str.strip().str.upper()
clean_df = clean_df[(clean_df["Ticker"] != "") & (clean_df["Weight"] > 0)]
clean_df = clean_df.groupby("Ticker", as_index=False, sort=False)["Weight"].sum()

tape_symbols = list(
    dict.fromkeys([t for t in [stock_ticker, benchmark_ticker] + clean_df["Ticker"].tolist() if t])
)

# --- Colorful Workstation Header ---
st.markdown(
    f"""
    <div class="pulse-header">
        <div class="pulse-left">
            <span class="pulse-brand">PULSE QUANT</span>
            <span class="pulse-title">{stock_ticker or 'N/A'} Technicals &amp; {len(clean_df)}-Stock Portfolio Studio</span>
            <span class="pulse-tag">● LIVE EOD FEED</span>
        </div>
        <div class="pulse-meta">
            BENCH: <span>{benchmark_ticker or 'SPY'}</span> &nbsp;|&nbsp;
            RF: <span>{risk_free_rate:.2%}</span> &nbsp;|&nbsp;
            HORIZON: <span>{stock_period.upper()} / {portfolio_period.upper()}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Live Market Ticker Tape ---
tape_quotes = load_tape_quotes(tape_symbols)
if tape_quotes:
    tape_html = []
    for sym, px_val, chg in tape_quotes:
        cls = "tape-up" if chg >= 0 else "tape-dn"
        arrow = "▲" if chg >= 0 else "▼"
        tape_html.append(
            f"<span class='tape-item'><span class='tape-sym'>{sym}</span> "
            f"<span class='tape-px'>${px_val:,.2f}</span> "
            f"<span class='{cls}'>{arrow} {chg:+.2f}%</span></span>"
        )
    st.markdown(f"<div class='pulse-tape'>{''.join(tape_html)}</div>", unsafe_allow_html=True)

# --- Main Navigation Tabs ---
tab1, tab2 = st.tabs(
    [
        "📈 Part 1 · Single-Stock Technicals & Signal",
        "💼 Part 2 · Portfolio vs. Benchmark Studio",
    ]
)

# ==============================================================================
# TAB 1: SINGLE-SECURITY TECHNICAL WORKSTATION
# ==============================================================================
with tab1:
    if not stock_ticker:
        st.error("Enter a valid security ticker in the sidebar.")
    else:
        with st.spinner(f"Fetching {stock_period} OHLCV history for {stock_ticker}..."):
            ohlcv = load_single_stock_ohlcv(stock_ticker, stock_period)

        if ohlcv.empty or len(ohlcv) < 51:
            st.error(
                f"Insufficient trading history for **{stock_ticker}** over `{stock_period}` "
                "(requires at least 51 trading days for the 50-day moving average)."
            )
        else:
            close = ohlcv["Close"]
            ma_20 = close.rolling(20).mean()
            ma_50 = close.rolling(50).mean()

            current_price = float(close.iloc[-1])
            prev_price = float(close.iloc[-2])
            day_change_pct = (current_price / prev_price - 1.0) * 100.0
            latest_ma20 = float(ma_20.iloc[-1])
            latest_ma50 = float(ma_50.iloc[-1])

            if current_price > latest_ma20 > latest_ma50:
                trend = "Strong Uptrend"
            elif current_price < latest_ma20 < latest_ma50:
                trend = "Strong Downtrend"
            else:
                trend = "Mixed Trend"

            delta = close.diff()
            avg_gain = delta.clip(lower=0).rolling(14).mean()
            avg_loss = (-delta.clip(upper=0)).rolling(14).mean()
            rs = avg_gain / avg_loss.replace(0, np.nan)
            rsi_14 = 100 - (100 / (1 + rs))

            latest_rsi = float(rsi_14.iloc[-1])
            rsi_status = "Overbought" if latest_rsi > 70 else "Oversold" if latest_rsi < 30 else "Neutral"

            daily_returns = close.pct_change().dropna()
            vol_20d_annualized = float(daily_returns.rolling(20).std().iloc[-1] * np.sqrt(252))
            vol_status = "High" if vol_20d_annualized > 0.40 else "Medium" if vol_20d_annualized > 0.25 else "Low"

            if trend == "Strong Uptrend" and rsi_status != "Overbought" and vol_status != "High":
                recommendation = "Buy"
                rationale = "Price momentum is firmly upward without overbought RSI or extreme volatility."
                sig_cls = "sig-buy"
            elif trend == "Strong Downtrend" and rsi_status != "Oversold":
                recommendation = "Sell"
                rationale = "Price is trending downward below both moving averages and has not reached oversold territory."
                sig_cls = "sig-sell"
            else:
                recommendation = "Hold"
                rationale = "Signals are mixed, overextended, or carry elevated volatility; wait for a clearer setup."
                sig_cls = "sig-hold"

            # Multi-Color Top Border KPI Strip
            k1, k2, k3, k4, k5, k6 = st.columns(6)
            k1.metric(f"{stock_ticker} Price", f"${current_price:,.2f}", delta=f"{day_change_pct:+.2f}% 1D")
            k2.metric("20-Day MA", f"${latest_ma20:,.2f}", delta=f"{((current_price / latest_ma20) - 1):+.1%} vs Price")
            k3.metric("50-Day MA", f"${latest_ma50:,.2f}", delta=trend, delta_color="off")
            k4.metric("14-Day RSI", f"{latest_rsi:.2f}", delta=rsi_status, delta_color="off")
            k5.metric("20D Ann. Vol", f"{vol_20d_annualized * 100:.2f}%", delta=f"{vol_status} Vol", delta_color="off")
            k6.metric("Signal", recommendation.upper(), delta="Rule Engine", delta_color="off")

            st.markdown("")

            # Main Multi-Color Price / Volume / RSI Chart
            with st.container(border=True):
                hdr_l, hdr_r = st.columns([3.5, 1])
                with hdr_l:
                    panel_header(f"{stock_ticker} — Price Action, Moving Averages & 14-Day RSI ({trend})", "GP · RSI")
                with hdr_r:
                    st.markdown(
                        f"<div style='text-align:right;'><span class='sig-badge {sig_cls}'>SIGNAL: {recommendation.upper()}</span></div>",
                        unsafe_allow_html=True,
                    )

                has_volume = "Volume" in ohlcv.columns and ohlcv["Volume"].notna().any()
                rows = 3 if has_volume else 2
                row_heights = [0.58, 0.16, 0.26] if has_volume else [0.68, 0.32]
                rsi_row = 3 if has_volume else 2

                fig = make_subplots(
                    rows=rows,
                    cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.04,
                    row_heights=row_heights,
                )

                # Bullish / Bearish MA Ribbon Shading
                valid_ma = ma_20.notna() & ma_50.notna()
                ma50_valid = ma_50.where(valid_ma)
                ma_bull_top = pd.Series(
                    np.where(valid_ma, np.where(ma_20 >= ma_50, ma_20, ma_50), np.nan),
                    index=close.index,
                )
                ma_bear_bot = pd.Series(
                    np.where(valid_ma, np.where(ma_20 < ma_50, ma_20, ma_50), np.nan),
                    index=close.index,
                )
                fig.add_trace(
                    go.Scatter(x=close.index, y=ma50_valid, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"),
                    row=1, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=close.index, y=ma_bull_top, mode="lines", line=dict(width=0),
                        fill="tonexty", fillcolor="rgba(16, 185, 129, 0.14)", showlegend=False, hoverinfo="skip",
                    ),
                    row=1, col=1,
                )
                fig.add_trace(
                    go.Scatter(x=close.index, y=ma50_valid, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"),
                    row=1, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=close.index, y=ma_bear_bot, mode="lines", line=dict(width=0),
                        fill="tonexty", fillcolor="rgba(244, 63, 94, 0.14)", showlegend=False, hoverinfo="skip",
                    ),
                    row=1, col=1,
                )

                # Price Series (Candlestick or Colorful Gradient-Style Line)
                if chart_style == "Candlestick" and all(c in ohlcv.columns for c in ["Open", "High", "Low", "Close"]):
                    fig.add_trace(
                        go.Candlestick(
                            x=ohlcv.index,
                            open=ohlcv["Open"],
                            high=ohlcv["High"],
                            low=ohlcv["Low"],
                            close=ohlcv["Close"],
                            name=stock_ticker,
                            increasing_line_color=ACCENT_EMERALD,
                            decreasing_line_color=ACCENT_ROSE,
                            increasing_fillcolor=ACCENT_EMERALD,
                            decreasing_fillcolor=ACCENT_ROSE,
                        ),
                        row=1, col=1,
                    )
                else:
                    fig.add_trace(
                        go.Scatter(
                            x=close.index,
                            y=close,
                            mode="lines",
                            name="Closing Price",
                            line=dict(color=ACCENT_SKY, width=2.4),
                            fill="tozeroy",
                            fillcolor="rgba(56, 189, 248, 0.08)",
                            hovertemplate="<b>Close</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )

                fig.add_trace(
                    go.Scatter(
                        x=ma_20.index,
                        y=ma_20,
                        mode="lines",
                        name="20-Day MA",
                        line=dict(color=ACCENT_AMBER, width=2.0),
                        hovertemplate="<b>20-Day MA</b>: $%{y:,.2f}<extra></extra>",
                    ),
                    row=1, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=ma_50.index,
                        y=ma_50,
                        mode="lines",
                        name="50-Day MA",
                        line=dict(color=ACCENT_VIOLET, width=2.0, dash="dot"),
                        hovertemplate="<b>50-Day MA</b>: $%{y:,.2f}<extra></extra>",
                    ),
                    row=1, col=1,
                )

                # Colorful Volume Bars (Row 2)
                if has_volume:
                    vol_colors = np.where(
                        ohlcv["Close"] >= ohlcv["Open"] if "Open" in ohlcv.columns else close.diff().fillna(0) >= 0,
                        "rgba(16, 185, 129, 0.55)",
                        "rgba(244, 63, 94, 0.55)",
                    )
                    fig.add_trace(
                        go.Bar(
                            x=ohlcv.index,
                            y=ohlcv["Volume"],
                            name="Volume",
                            marker_color=vol_colors,
                            hovertemplate="<b>Volume</b>: %{y:,.0f}<extra></extra>",
                        ),
                        row=2, col=1,
                    )

                # 14-Day RSI (Bottom Row)
                fig.add_hrect(y0=70, y1=100, fillcolor="rgba(244, 63, 94, 0.12)", line_width=0, row=rsi_row, col=1)
                fig.add_hrect(y0=0, y1=30, fillcolor="rgba(16, 185, 129, 0.12)", line_width=0, row=rsi_row, col=1)
                fig.add_hline(y=70, line_dash="dash", line_color=ACCENT_ROSE, line_width=1.2, row=rsi_row, col=1)
                fig.add_hline(y=30, line_dash="dash", line_color=ACCENT_EMERALD, line_width=1.2, row=rsi_row, col=1)

                fig.add_trace(
                    go.Scatter(
                        x=rsi_14.index,
                        y=rsi_14,
                        mode="lines",
                        name="14-Day RSI",
                        line=dict(color=ACCENT_PINK, width=2.2),
                        fill="tozeroy",
                        fillcolor="rgba(236, 72, 153, 0.08)",
                        hovertemplate="<b>14-Day RSI</b>: %{y:.2f}<extra></extra>",
                    ),
                    row=rsi_row, col=1,
                )

                apply_chart_theme(fig, height=610)
                fig.update_layout(xaxis_rangeslider_visible=False)
                fig.update_yaxes(title_text="Price ($)", tickprefix="$", tickformat=",.0f", side="right", row=1, col=1)
                if has_volume:
                    fig.update_yaxes(title_text="Vol", side="right", gridcolor="#1E293B", row=2, col=1)
                fig.update_yaxes(
                    title_text="RSI",
                    range=[0, 100],
                    tickvals=[0, 30, 50, 70, 100],
                    side="right",
                    gridcolor="#1E293B",
                    row=rsi_row, col=1,
                )
                for r_i in range(1, rows + 1):
                    fig.update_xaxes(showgrid=True, gridcolor="#1E293B", linecolor="#334155", row=r_i, col=1)

                st.plotly_chart(fig, use_container_width=True)

            # Bottom Panels: Technical Matrix & Analyst Brief
            c1, c2 = st.columns([1.05, 1.15], gap="medium")
            with c1:
                with st.container(border=True):
                    panel_header("Technical Summary Metrics", "METRICS")
                    metrics_list = [
                        ("Ticker", stock_ticker),
                        ("Current Stock Price", f"${current_price:,.2f}"),
                        ("20-Day Moving Average", f"${latest_ma20:,.2f}"),
                        ("50-Day Moving Average", f"${latest_ma50:,.2f}"),
                        ("Trend Classification", trend),
                        ("14-Day RSI", f"{latest_rsi:.2f}"),
                        ("RSI Interpretation", rsi_status),
                        ("20-Day Annualized Volatility", f"{vol_20d_annualized * 100:.2f}%"),
                        ("Volatility Classification", vol_status),
                        ("Final Recommendation", recommendation),
                    ]
                    summary_p1 = pd.DataFrame(metrics_list, columns=["Metric", "Value"])
                    st.dataframe(summary_p1, hide_index=True, use_container_width=True)

            with c2:
                with st.container(border=True):
                    panel_header(f"Automated Analyst Brief — {stock_ticker}", "SIGNAL")
                    st.markdown(
                        f"<span class='sig-badge {sig_cls}'>RECOMMENDATION: {recommendation.upper()}</span>",
                        unsafe_allow_html=True,
                    )
                    st.markdown("")
                    st.markdown(
                        f"""
                        <div class="analyst-box">
                            <strong>{stock_ticker}</strong> is currently in a <strong>{trend}</strong> at
                            <strong>${current_price:,.2f}</strong> (20-day MA: <strong>${latest_ma20:,.2f}</strong>,
                            50-day MA: <strong>${latest_ma50:,.2f}</strong>). The 14-day RSI is
                            <strong>{latest_rsi:.2f} ({rsi_status})</strong>, and 20-day annualized volatility is
                            <strong>{vol_20d_annualized * 100:.2f}% ({vol_status})</strong>.<br><br>
                            <span style="color:#38BDF8; font-weight:700;">Rationale:</span> {rationale}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                    st.markdown("")
                    st.markdown("**Signal Decision Rules**")
                    st.code(
                        "Buy  : Strong Uptrend (Price > 20D MA > 50D MA) + RSI <= 70 + Volatility <= 40%\n"
                        "Sell : Strong Downtrend (Price < 20D MA < 50D MA) + RSI >= 30\n"
                        "Hold : Mixed trend alignment, overextended RSI, or high volatility",
                        language="text",
                    )

# ==============================================================================
# TAB 2: PORTFOLIO & BENCHMARK WORKSTATION
# ==============================================================================
with tab2:
    if clean_df.empty or not benchmark_ticker:
        st.error("Add at least one holding with positive weight and a valid benchmark ticker in the sidebar.")
    else:
        raw_sum = float(clean_df["Weight"].sum())
        if not np.isclose(raw_sum, 1.0, atol=1e-3):
            if auto_normalize:
                clean_df["Weight"] = clean_df["Weight"] / raw_sum
                st.caption(f"Weights summed to {raw_sum:.2f} and were automatically normalized to 100%.")
            else:
                st.error(
                    f"Weights sum to **{raw_sum:.2f}** (must equal **1.00**). Adjust weights or enable auto-normalize."
                )
                st.stop()

        weights = pd.Series(clean_df["Weight"].values, index=clean_df["Ticker"].values)
        tickers = list(weights.index)
        download_list = list(dict.fromkeys(tickers + [benchmark_ticker]))

        with st.spinner(f"Loading {portfolio_period} price history for portfolio & {benchmark_ticker}..."):
            price_data = load_portfolio_prices(download_list, portfolio_period)

        missing = [t for t in download_list if t not in price_data.columns]
        if price_data.empty or missing:
            st.error(
                f"Failed to download price history for: {', '.join(missing) if missing else 'selected tickers'}."
            )
        else:
            daily_rets = price_data.pct_change().dropna()
            stock_rets = daily_rets[tickers]
            benchmark_rets = daily_rets[benchmark_ticker]
            portfolio_rets = stock_rets.dot(weights)

            port = compute_metrics(portfolio_rets, rf=risk_free_rate)
            bench = compute_metrics(benchmark_rets, rf=risk_free_rate)

            # Multi-Color Top Portfolio KPI Strip
            p1, p2, p3, p4 = st.columns(4)
            p1.metric(
                f"Portfolio {portfolio_period.upper()} Return",
                f"{port['total_return']:.2%}",
                delta=f"{(port['total_return'] - bench['total_return']):+.2%} vs {benchmark_ticker}",
            )
            p2.metric(
                "Annualized Return",
                f"{port['ann_return']:.2%}",
                delta=f"{(port['ann_return'] - bench['ann_return']):+.2%} vs {benchmark_ticker}",
            )
            p3.metric(
                "Annualized Volatility",
                f"{port['ann_vol']:.2%}",
                delta=f"{(port['ann_vol'] - bench['ann_vol']):+.2%} vs {benchmark_ticker}",
                delta_color="inverse",
            )
            p4.metric(
                f"Sharpe Ratio (Rf = {risk_free_rate:.1%})",
                f"{port['sharpe']:.2f}",
                delta=f"{(port['sharpe'] - bench['sharpe']):+.2f} vs {benchmark_ticker}",
            )

            st.markdown("")

            # Cumulative Growth & Active Spread Chart
            with st.container(border=True):
                hdr_l, hdr_r = st.columns([3.2, 1.3])
                with hdr_l:
                    panel_header(
                        f"Cumulative Growth (${starting_capital:,.0f}) — Portfolio vs. {benchmark_ticker}",
                        "PERFORMANCE",
                    )
                with hdr_r:
                    show_constituents = st.toggle("Overlay Individual Stocks", value=False)

                port_curve = (1 + portfolio_rets).cumprod() * starting_capital
                bench_curve = (1 + benchmark_rets).cumprod() * starting_capital
                spread_pct = ((1 + portfolio_rets).cumprod() - (1 + benchmark_rets).cumprod()) * 100.0

                fig_perf = make_subplots(
                    rows=2,
                    cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.06,
                    row_heights=[0.72, 0.28],
                )

                fig_perf.add_trace(
                    go.Scatter(
                        x=port_curve.index,
                        y=port_curve,
                        mode="lines",
                        name=f"{len(tickers)}-Stock Portfolio",
                        line=dict(color=ACCENT_SKY, width=2.7),
                        fill="tozeroy",
                        fillcolor="rgba(56, 189, 248, 0.08)",
                        hovertemplate="<b>Portfolio</b>: $%{y:,.0f}<extra></extra>",
                    ),
                    row=1, col=1,
                )
                fig_perf.add_trace(
                    go.Scatter(
                        x=bench_curve.index,
                        y=bench_curve,
                        mode="lines",
                        name=f"Benchmark ({benchmark_ticker})",
                        line=dict(color=ACCENT_VIOLET, width=2.2, dash="dash"),
                        hovertemplate=f"<b>{benchmark_ticker}</b>: $%{{y:,.0f}}<extra></extra>",
                    ),
                    row=1, col=1,
                )

                if show_constituents:
                    for idx, t in enumerate(tickers):
                        stock_curve = (1 + stock_rets[t]).cumprod() * starting_capital
                        fig_perf.add_trace(
                            go.Scatter(
                                x=stock_curve.index,
                                y=stock_curve,
                                mode="lines",
                                name=t,
                                opacity=0.65,
                                line=dict(width=1.4, color=PALETTE[(idx + 2) % len(PALETTE)]),
                                hovertemplate=f"<b>{t}</b>: $%{{y:,.0f}}<extra></extra>",
                            ),
                            row=1, col=1,
                        )

                fig_perf.add_hline(y=0, line_color="#334155", line_width=1, row=2, col=1)
                is_outperforming = spread_pct.iloc[-1] >= 0
                fig_perf.add_trace(
                    go.Scatter(
                        x=spread_pct.index,
                        y=spread_pct,
                        mode="lines",
                        name="Active Spread (%)",
                        line=dict(color=ACCENT_EMERALD if is_outperforming else ACCENT_ROSE, width=2.0),
                        fill="tozeroy",
                        fillcolor="rgba(16, 185, 129, 0.15)" if is_outperforming else "rgba(244, 63, 94, 0.15)",
                        hovertemplate="<b>Active Spread</b>: %{y:+.2f}%<extra></extra>",
                    ),
                    row=2, col=1,
                )

                apply_chart_theme(fig_perf, height=490)
                fig_perf.update_yaxes(title_text="Value ($)", tickprefix="$", tickformat=",.0f", side="right", row=1, col=1)
                fig_perf.update_yaxes(title_text="Spread %", ticksuffix="%", side="right", gridcolor="#1E293B", row=2, col=1)
                fig_perf.update_xaxes(showgrid=True, gridcolor="#1E293B", linecolor="#334155", row=1, col=1)
                fig_perf.update_xaxes(showgrid=True, gridcolor="#1E293B", linecolor="#334155", row=2, col=1)
                st.plotly_chart(fig_perf, use_container_width=True)

            # Multi-Color Allocation Donut & Risk/Return Bars
            v1, v2 = st.columns([1.0, 1.35], gap="medium")
            with v1:
                with st.container(border=True):
                    panel_header("Target Weight Allocation", "WEIGHTS")
                    fig_donut = go.Figure(
                        data=[
                            go.Pie(
                                labels=tickers,
                                values=weights.values * 100,
                                hole=0.56,
                                marker=dict(colors=PALETTE[: len(tickers)], line=dict(color=BG_CARD, width=2.5)),
                                textinfo="label+percent",
                                textfont=dict(family="Inter, sans-serif", size=12, color="#FFFFFF"),
                                hovertemplate="<b>%{label}</b><br>Weight: %{value:.1f}%<extra></extra>",
                            )
                        ]
                    )
                    apply_chart_theme(fig_donut, height=325, hovermode="closest")
                    fig_donut.update_layout(showlegend=False, margin=dict(l=10, r=10, t=12, b=12))
                    st.plotly_chart(fig_donut, use_container_width=True)

            with v2:
                with st.container(border=True):
                    panel_header("Holdings Return vs. Annualized Volatility", "RISK / RETURN")
                    ind_ret = ((1 + stock_rets).prod() - 1) * 100
                    ind_vol = (stock_rets.std() * np.sqrt(252)) * 100

                    fig_bar = go.Figure()
                    fig_bar.add_trace(
                        go.Bar(
                            x=tickers,
                            y=ind_ret.values,
                            name=f"{portfolio_period.upper()} Return (%)",
                            marker_color=ACCENT_EMERALD,
                            hovertemplate="<b>%{x}</b><br>Return: %{y:+.2f}%<extra></extra>",
                        )
                    )
                    fig_bar.add_trace(
                        go.Bar(
                            x=tickers,
                            y=ind_vol.values,
                            name="Ann. Volatility (%)",
                            marker_color=ACCENT_AMBER,
                            hovertemplate="<b>%{x}</b><br>Volatility: %{y:.2f}%<extra></extra>",
                        )
                    )
                    apply_chart_theme(fig_bar, height=325, yaxis_title="Percentage (%)")
                    fig_bar.update_layout(barmode="group")
                    fig_bar.update_yaxes(ticksuffix="%", side="right")
                    st.plotly_chart(fig_bar, use_container_width=True)

            # Summary Tables
            t1, t2 = st.columns([1.05, 1.25], gap="medium")
            with t1:
                with st.container(border=True):
                    panel_header("Portfolio Holdings Summary", "HOLDINGS")
                    stock_summary = pd.DataFrame(
                        {
                            "Ticker": tickers,
                            "Weight": weights.values * 100,
                            f"{portfolio_period.upper()} Return": ((1 + stock_rets).prod() - 1).values * 100,
                            "Annualized Volatility": (stock_rets.std() * np.sqrt(252)).values * 100,
                        }
                    )
                    st.dataframe(
                        stock_summary,
                        hide_index=True,
                        use_container_width=True,
                        column_config={
                            "Weight": st.column_config.ProgressColumn(
                                "Weight", format="%.0f%%", min_value=0, max_value=100
                            ),
                            f"{portfolio_period.upper()} Return": st.column_config.NumberColumn(format="%.2f%%"),
                            "Annualized Volatility": st.column_config.NumberColumn(format="%.2f%%"),
                        },
                    )
                    st.download_button(
                        "⬇️ Export Holdings (CSV)",
                        data=stock_summary.to_csv(index=False).encode("utf-8"),
                        file_name="portfolio_holdings_summary.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )

            with t2:
                with st.container(border=True):
                    panel_header("Portfolio vs. Benchmark Performance", "ATTRIBUTION")
                    metric_rows = [
                        (f"Total {portfolio_period.upper()} Return", "total_return", "{:.2%}", "{:+.2%}"),
                        ("Annualized Return", "ann_return", "{:.2%}", "{:+.2%}"),
                        ("Annualized Volatility", "ann_vol", "{:.2%}", "{:+.2%}"),
                        (f"Sharpe Ratio (Rf = {risk_free_rate:.1%})", "sharpe", "{:.2f}", "{:+.2f}"),
                    ]
                    comparison_df = pd.DataFrame(
                        [
                            {
                                "Metric": label,
                                f"{len(tickers)}-Stock Portfolio": fmt.format(port[key]),
                                f"Benchmark ({benchmark_ticker})": fmt.format(bench[key]),
                                "Difference (Port - Bench)": diff_fmt.format(port[key] - bench[key]),
                            }
                            for label, key, fmt, diff_fmt in metric_rows
                        ]
                    )
                    st.dataframe(comparison_df, hide_index=True, use_container_width=True)
                    st.download_button(
                        "⬇️ Export Comparison (CSV)",
                        data=comparison_df.to_csv(index=False).encode("utf-8"),
                        file_name="portfolio_vs_benchmark.csv",
                        mime="text/csv",
                        use_container_width=True,
                    )

            # Portfolio Interpretation Card
            rel_perf = port["total_return"] - bench["total_return"]
            perf_label = "outperformed" if rel_perf > 0 else "underperformed"
            risk_label = "more volatile (riskier)" if port["ann_vol"] > bench["ann_vol"] else "less volatile (less risky)"
            eff_label = "higher" if port["sharpe"] > bench["sharpe"] else "lower"

            with st.container(border=True):
                panel_header("Portfolio Interpretation", "SUMMARY")
                st.markdown(
                    f"""
                    <div class="analyst-box">
                        Over the selected <strong>{portfolio_period}</strong> period, the
                        <strong>{len(tickers)}-stock portfolio</strong> returned
                        <strong>{port['total_return']:.2%}</strong> versus
                        <strong>{bench['total_return']:.2%}</strong> for <strong>{benchmark_ticker}</strong>
                        ({perf_label} by <strong>{abs(rel_perf) * 100:.2f} percentage points</strong>).
                        The portfolio was <strong>{risk_label}</strong> than {benchmark_ticker}
                        (<strong>{port['ann_vol']:.2%}</strong> vs. <strong>{bench['ann_vol']:.2%}</strong> annualized volatility).
                        With a Sharpe ratio of <strong>{port['sharpe']:.2f}</strong> compared to
                        <strong>{bench['sharpe']:.2f}</strong> for {benchmark_ticker}, the portfolio achieved
                        <strong>{eff_label}</strong> risk-adjusted efficiency.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

# --- End of app.py ---

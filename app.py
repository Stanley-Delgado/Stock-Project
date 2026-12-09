from datetime import datetime
import html

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import yfinance as yf

try:
    from scipy.optimize import minimize
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

# --- Page Configuration ---
st.set_page_config(
    page_title="PULSE QUANT // Equity & Portfolio Workstation",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

# --- Rich Multi-Color Dark Theme Palette ---
BG_MAIN = "#0B1120"
BG_CARD = "#111827"
BG_SUB = "#0F172A"
BORDER_COL = "#1E293B"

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
    "#84CC16",  # Lime
]

DEFAULT_PORTFOLIO = {
    "AAPL": 0.25,
    "ZETA": 0.25,
    "MRNA": 0.20,
    "JPM": 0.15,
    "APLD": 0.15,
}
DEFAULT_BENCHMARK = "SPY"
DEFAULT_RF = 4.0

# --- Session State Initialization ---
if "active_ticker" not in st.session_state:
    st.session_state.active_ticker = "NVDA"
if "sidebar_ticker_input" not in st.session_state:
    st.session_state.sidebar_ticker_input = "NVDA"
if "stock_period" not in st.session_state:
    st.session_state.stock_period = "6mo"
if "holdings_df" not in st.session_state:
    st.session_state.holdings_df = pd.DataFrame(
        {"Ticker": list(DEFAULT_PORTFOLIO.keys()), "Weight": list(DEFAULT_PORTFOLIO.values())}
    )
if "holdings_editor_ver" not in st.session_state:
    st.session_state.holdings_editor_ver = 0
if "last_refresh" not in st.session_state:
    st.session_state.last_refresh = datetime.now().strftime("%b %d, %Y · %I:%M:%S %p")


def select_ticker(sym: str):
    cleaned = sym.strip().upper()
    if cleaned:
        st.session_state.active_ticker = cleaned
        st.session_state.sidebar_ticker_input = cleaned


def on_sidebar_ticker_change():
    cleaned = st.session_state.sidebar_ticker_input.strip().upper()
    if cleaned:
        st.session_state.active_ticker = cleaned


def set_holdings_preset(new_df: pd.DataFrame):
    st.session_state.holdings_df = new_df.reset_index(drop=True)
    st.session_state.holdings_editor_ver += 1


# --- Custom Standalone App CSS ---
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@500;600;700&display=swap');

        /* Hide default Streamlit chrome so it feels like a native web app */
        #MainMenu {visibility: hidden;}
        footer {visibility: hidden;}
        header[data-testid="stHeader"] {
            background: rgba(11, 17, 32, 0.72);
            backdrop-filter: blur(10px);
        }
        div[data-testid="stToolbar"] {
            visibility: hidden;
            height: 0%;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
            background-color: #0B1120;
            color: #F1F5F9;
        }
        .stApp {
            background: radial-gradient(circle at top right, #172554 0%, #0B1120 42%, #080C17 100%);
        }
        .block-container {
            padding-top: 1.1rem;
            padding-bottom: 2.5rem;
            max-width: 1480px;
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

        /* Top Workstation Header */
        .pulse-header {
            background: linear-gradient(120deg, #1E1B4B 0%, #172554 48%, #134E4A 100%);
            border: 1px solid rgba(139, 92, 246, 0.38);
            border-radius: 14px;
            padding: 1.05rem 1.35rem;
            margin-bottom: 0.65rem;
            box-shadow: 0 10px 30px -14px rgba(6, 182, 212, 0.35);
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
            padding: 0.28rem 0.72rem;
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
            font-size: 0.74rem;
            font-weight: 600;
            padding: 0.18rem 0.6rem;
            border-radius: 999px;
        }
        .pulse-meta {
            color: #CBD5E1;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.76rem;
        }
        .pulse-meta span {
            color: #38BDF8;
            font-weight: 600;
        }

        /* Live Multi-Color Ticker Tape */
        .pulse-tape {
            background-color: rgba(15, 23, 42, 0.9);
            border: 1px solid #1E293B;
            border-radius: 10px;
            padding: 0.45rem 0.95rem;
            margin-bottom: 0.85rem;
            display: flex;
            align-items: center;
            flex-wrap: wrap;
            gap: 1.2rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.79rem;
        }
        .tape-item {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
        }
        .tape-sym { color: #A78BFA; font-weight: 700; }
        .tape-px { color: #F8FAFC; font-weight: 600; }
        .tape-up { color: #34D399; font-weight: 600; }
        .tape-dn { color: #FB7185; font-weight: 600; }

        /* Panel Header Bar */
        .panel-hdr {
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #1E293B;
            padding-bottom: 0.48rem;
            margin-bottom: 0.78rem;
        }
        .panel-title {
            color: #F8FAFC;
            font-size: 0.88rem;
            font-weight: 700;
            letter-spacing: 0.015em;
        }
        .panel-pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.71rem;
            font-weight: 600;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            background: rgba(56, 189, 248, 0.14);
            color: #38BDF8;
            border: 1px solid rgba(56, 189, 248, 0.3);
        }

        /* Multi-Color Top Border KPI Cards */
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(1) div[data-testid="stMetric"] { border-top: 3px solid #38BDF8; }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(2) div[data-testid="stMetric"] { border-top: 3px solid #A855F7; }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(3) div[data-testid="stMetric"] { border-top: 3px solid #10B981; }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(4) div[data-testid="stMetric"] { border-top: 3px solid #F59E0B; }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(5) div[data-testid="stMetric"] { border-top: 3px solid #EC4899; }
        div[data-testid="stHorizontalBlock"] > div[data-testid="column"]:nth-child(6) div[data-testid="stMetric"] { border-top: 3px solid #06B6D4; }

        div[data-testid="stMetric"] {
            background: linear-gradient(180deg, #131C31 0%, #0F172A 100%);
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 0.75rem 0.92rem;
            box-shadow: 0 4px 12px rgba(2, 6, 23, 0.35);
        }
        div[data-testid="stMetric"] label {
            color: #94A3B8 !important;
            font-size: 0.74rem !important;
            font-weight: 600 !important;
            letter-spacing: 0.04em;
        }
        div[data-testid="stMetricValue"] {
            color: #F8FAFC !important;
            font-family: 'JetBrains Mono', monospace;
            font-size: 1.38rem !important;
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
        .sig-buy { background: rgba(16, 185, 129, 0.16); color: #34D399; border: 1px solid #10B981; }
        .sig-sell { background: rgba(244, 63, 94, 0.16); color: #FB7185; border: 1px solid #F43F5E; }
        .sig-hold { background: rgba(245, 158, 11, 0.16); color: #FBBF24; border: 1px solid #F59E0B; }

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
            background: linear-gradient(135deg, rgba(30, 27, 75, 0.55) 0%, rgba(15, 23, 42, 0.92) 100%);
            border: 1px solid #2E3A59;
            border-left: 4px solid #8B5CF6;
            border-radius: 10px;
            padding: 0.95rem 1.1rem;
            font-size: 0.88rem;
            line-height: 1.62;
            color: #E2E8F0;
        }
        .analyst-box strong { color: #FFFFFF; }

        /* Fundamentals Snapshot Grid */
        .fund-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(135px, 1fr));
            gap: 0.65rem;
            margin-bottom: 0.85rem;
        }
        .fund-item {
            background: #0F172A;
            border: 1px solid #1E293B;
            border-radius: 10px;
            padding: 0.6rem 0.78rem;
        }
        .fund-lbl {
            color: #94A3B8;
            font-size: 0.7rem;
            text-transform: uppercase;
            letter-spacing: 0.05em;
            font-weight: 600;
        }
        .fund-val {
            color: #F8FAFC;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.95rem;
            font-weight: 700;
            margin-top: 0.2rem;
        }

        /* Range Bars (52-Week & Analyst Target) */
        .range-wrap {
            background: #0F172A;
            border: 1px solid #1E293B;
            border-radius: 10px;
            padding: 0.72rem 0.9rem;
            margin-bottom: 0.65rem;
        }
        .range-top {
            display: flex;
            justify-content: space-between;
            font-size: 0.76rem;
            color: #94A3B8;
            margin-bottom: 0.45rem;
        }
        .range-top strong { color: #F8FAFC; font-family: 'JetBrains Mono', monospace; }
        .range-track {
            position: relative;
            height: 8px;
            border-radius: 999px;
            background: linear-gradient(90deg, #F43F5E 0%, #F59E0B 50%, #10B981 100%);
            margin: 0.35rem 0;
        }
        .range-dot {
            position: absolute;
            top: -4px;
            width: 16px;
            height: 16px;
            border-radius: 50%;
            background: #FFFFFF;
            border: 3px solid #38BDF8;
            transform: translateX(-50%);
            box-shadow: 0 0 8px rgba(56, 189, 248, 0.8);
        }
        .range-mean-pin {
            position: absolute;
            top: -5px;
            width: 3px;
            height: 18px;
            background: #A855F7;
            transform: translateX(-50%);
        }

        /* Chart Legend & Indicator Descriptions */
        .legend-guide {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 0.55rem;
            margin-top: 0.65rem;
            padding-top: 0.65rem;
            border-top: 1px solid #1E293B;
        }
        .legend-card {
            background: #0F172A;
            border: 1px solid #1E293B;
            border-radius: 9px;
            padding: 0.52rem 0.72rem;
            display: flex;
            align-items: flex-start;
            gap: 0.55rem;
        }
        .legend-swatch {
            width: 11px;
            height: 11px;
            border-radius: 3px;
            margin-top: 0.22rem;
            flex-shrink: 0;
        }
        .legend-name {
            color: #F8FAFC;
            font-size: 0.78rem;
            font-weight: 700;
            line-height: 1.25;
        }
        .legend-desc {
            color: #94A3B8;
            font-size: 0.72rem;
            line-height: 1.38;
            margin-top: 0.14rem;
        }

        /* News Feed Cards */
        .news-card {
            background: #0F172A;
            border: 1px solid #1E293B;
            border-left: 3px solid #06B6D4;
            border-radius: 10px;
            padding: 0.65rem 0.85rem;
            margin-bottom: 0.55rem;
            transition: border-color 0.2s ease;
        }
        .news-card:hover { border-left-color: #A855F7; }
        .news-title a {
            color: #F1F5F9;
            text-decoration: none;
            font-size: 0.85rem;
            font-weight: 600;
            line-height: 1.38;
        }
        .news-title a:hover { color: #38BDF8; text-decoration: underline; }
        .news-meta {
            color: #94A3B8;
            font-size: 0.72rem;
            font-family: 'JetBrains Mono', monospace;
            margin-top: 0.25rem;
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
        font=dict(family="Inter, sans-serif", size=11.5, color="#F8FAFC"),
        margin=dict(l=14, r=58, t=46, b=20),
        hovermode=hovermode,
        hoverlabel=dict(
            bgcolor="#0F172A",
            bordercolor=ACCENT_VIOLET,
            font=dict(family="JetBrains Mono, monospace", size=11, color="#FFFFFF"),
        ),
        legend=dict(
            orientation="h",
            traceorder="normal",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(15, 23, 42, 0.92)",
            bordercolor="#1E293B",
            borderwidth=1,
            font=dict(family="Inter, sans-serif", size=11.5, color="#F8FAFC"),
            itemsizing="constant",
        ),
        xaxis=dict(
            title=dict(text=xaxis_title, font=dict(color="#CBD5E1")),
            tickfont=dict(color="#CBD5E1"),
            showgrid=True,
            gridcolor="#1E293B",
            linecolor="#334155",
            zeroline=False,
        ),
        yaxis=dict(
            title=dict(text=yaxis_title, font=dict(color="#CBD5E1")),
            tickfont=dict(color="#CBD5E1"),
            side="right",
            showgrid=True,
            gridcolor="#1E293B",
            linecolor="#334155",
            zeroline=False,
        ),
    )
    return fig


def render_legend_guide(items: list):
    cards = []
    for color, title, desc in items:
        cards.append(
            f"<div class='legend-card'>"
            f"<div class='legend-swatch' style='background:{color};'></div>"
            f"<div><div class='legend-name'>{html.escape(title)}</div>"
            f"<div class='legend-desc'>{html.escape(desc)}</div></div>"
            f"</div>"
        )
    st.markdown(f"<div class='legend-guide'>{''.join(cards)}</div>", unsafe_allow_html=True)


def panel_header(title: str, badge: str):
    st.markdown(
        f"""
        <div class="panel-hdr">
            <span class="panel-title">{title}</span>
            <span class="panel-pill">{badge}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def format_market_cap(val):
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "N/A"
    if val >= 1e12:
        return f"${val / 1e12:.2f}T"
    if val >= 1e9:
        return f"${val / 1e9:.2f}B"
    if val >= 1e6:
        return f"${val / 1e6:.1f}M"
    return f"${val:,.0f}"


def evaluate_technical_signal(close: pd.Series):
    """Exact technical & recommendation logic from presentation_project_2.py."""
    ma_20 = close.rolling(20).mean()
    ma_50 = close.rolling(50).mean()

    current_price = float(close.iloc[-1])
    prev_price = float(close.iloc[-2]) if len(close) >= 2 else current_price
    day_change_pct = (current_price / prev_price - 1.0) * 100.0 if prev_price else 0.0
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

    return {
        "ma_20": ma_20,
        "ma_50": ma_50,
        "rsi_14": rsi_14,
        "current_price": current_price,
        "day_change_pct": day_change_pct,
        "latest_ma20": latest_ma20,
        "latest_ma50": latest_ma50,
        "trend": trend,
        "latest_rsi": latest_rsi,
        "rsi_status": rsi_status,
        "vol_20d_annualized": vol_20d_annualized,
        "vol_status": vol_status,
        "recommendation": recommendation,
        "rationale": rationale,
        "sig_cls": sig_cls,
    }


def compute_metrics(returns: pd.Series, rf: float):
    """Exact portfolio & benchmark metric equations from presentation_project_2.py."""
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


def compute_extended_risk(port_rets: pd.Series, bench_rets: pd.Series, rf: float):
    """Extended institutional risk metrics: Beta, Alpha, Max Drawdown, 95% VaR."""
    aligned = pd.concat([port_rets.rename("p"), bench_rets.rename("b")], axis=1).dropna()
    bench_var = float(aligned["b"].var())
    beta = float(aligned["p"].cov(aligned["b"]) / bench_var) if bench_var > 0 else np.nan

    p_ann = float((1 + aligned["p"].mean()) ** 252 - 1)
    b_ann = float((1 + aligned["b"].mean()) ** 252 - 1)
    alpha = p_ann - (rf + beta * (b_ann - rf)) if not np.isnan(beta) else np.nan

    wealth = (1 + aligned["p"]).cumprod()
    dd_series = wealth / wealth.cummax() - 1.0
    max_dd = float(dd_series.min())
    var_95 = float(-np.quantile(aligned["p"], 0.05))
    return {
        "beta": beta,
        "alpha": alpha,
        "max_dd": max_dd,
        "var_95": var_95,
        "dd_series": dd_series,
    }


def optimize_max_sharpe(stock_rets: pd.DataFrame, rf: float):
    """Find long-only weights maximizing Sharpe ratio."""
    n = stock_rets.shape[1]
    mean_d = stock_rets.mean().values
    cov_a = stock_rets.cov().values * 252.0
    w0 = np.repeat(1.0 / n, n)

    def neg_sharpe(w):
        port_mean_d = float(w @ mean_d)
        ann_ret = (1.0 + port_mean_d) ** 252 - 1.0
        ann_vol = float(np.sqrt(max(w @ cov_a @ w, 1e-12)))
        return -(ann_ret - rf) / ann_vol

    if HAS_SCIPY:
        res = minimize(
            neg_sharpe,
            w0,
            method="SLSQP",
            bounds=[(0.0, 1.0)] * n,
            constraints=[{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}],
            options={"ftol": 1e-10, "maxiter": 1000},
        )
        if res.success:
            w_opt = np.clip(res.x, 0.0, 1.0)
            return w_opt / w_opt.sum()

    # Fallback Monte Carlo optimization if SciPy is unavailable
    rng = np.random.default_rng(42)
    draws = rng.dirichlet(np.ones(n), size=4000)
    scores = [neg_sharpe(w) for w in draws]
    best_w = draws[int(np.argmin(scores))]
    return best_w / best_w.sum()


@st.cache_data(ttl=1800, show_spinner=False)
def load_single_stock_ohlcv(ticker: str, fetch_period: str):
    raw = yf.download(ticker, period=fetch_period, interval="1d", auto_adjust=True, progress=False)
    if raw is None or raw.empty:
        return pd.DataFrame()
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    cols = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in raw.columns]
    return raw[cols].dropna(subset=["Close"])


@st.cache_data(ttl=1800, show_spinner=False)
def load_portfolio_prices(ticker_list: list, period: str):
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
def load_tape_quotes(ticker_list: list):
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


@st.cache_data(ttl=1800, show_spinner=False)
def load_company_profile(ticker: str):
    profile = {}
    news_items = []
    try:
        tk = yf.Ticker(ticker)
        info = tk.info or {}
        profile = {
            "name": info.get("shortName") or info.get("longName") or ticker,
            "sector": info.get("sector") or "N/A",
            "industry": info.get("industry") or "N/A",
            "marketCap": info.get("marketCap"),
            "trailingPE": info.get("trailingPE"),
            "forwardPE": info.get("forwardPE"),
            "dividendYield": info.get("dividendYield"),
            "dividendRate": info.get("dividendRate"),
            "beta": info.get("beta"),
            "fiftyTwoWeekLow": info.get("fiftyTwoWeekLow"),
            "fiftyTwoWeekHigh": info.get("fiftyTwoWeekHigh"),
            "targetLowPrice": info.get("targetLowPrice"),
            "targetMeanPrice": info.get("targetMeanPrice"),
            "targetHighPrice": info.get("targetHighPrice"),
            "analystCount": info.get("numberOfAnalystOpinions"),
            "consensus": info.get("recommendationKey"),
        }
    except Exception:
        profile = {"name": ticker, "sector": "N/A"}

    try:
        tk = yf.Ticker(ticker)
        raw_news = tk.news or []
        for item in raw_news[:5]:
            if isinstance(item, dict) and "content" in item and isinstance(item["content"], dict):
                c = item["content"]
                title = c.get("title") or ""
                provider = (c.get("provider") or {}).get("displayName") or "Market News"
                link = (
                    (c.get("canonicalUrl") or {}).get("url")
                    or (c.get("clickThroughUrl") or {}).get("url")
                    or "#"
                )
                pub_raw = c.get("pubDate") or ""
                pub_str = pub_raw[:10] if pub_raw else ""
            else:
                title = item.get("title") or ""
                provider = item.get("publisher") or "Market News"
                link = item.get("link") or "#"
                ts = item.get("providerPublishTime")
                pub_str = datetime.fromtimestamp(ts).strftime("%Y-%m-%d") if ts else ""
            if title:
                news_items.append({"title": title, "provider": provider, "link": link, "date": pub_str})
    except Exception:
        news_items = []

    return profile, news_items


def build_html_report(
    stock_ticker: str,
    p1_summary_df: pd.DataFrame,
    p1_interpretation: str,
    p2_holdings_df: pd.DataFrame,
    p2_comp_df: pd.DataFrame,
    p2_interpretation: str,
    generated_at: str,
):
    p1_table = p1_summary_df.to_html(index=False, classes="tbl") if p1_summary_df is not None else "<p>N/A</p>"
    p2_h_table = p2_holdings_df.to_html(index=False, classes="tbl") if p2_holdings_df is not None else "<p>N/A</p>"
    p2_c_table = p2_comp_df.to_html(index=False, classes="tbl") if p2_comp_df is not None else "<p>N/A</p>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>Pulse Quant Executive Report — {html.escape(stock_ticker)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #0F172A; background: #F8FAFC; margin: 0; padding: 32px; }}
  .container {{ max-width: 960px; margin: 0 auto; background: #FFFFFF; padding: 32px 40px; border-radius: 14px; box-shadow: 0 6px 24px rgba(15,23,42,0.08); }}
  .header {{ background: linear-gradient(120deg, #1E1B4B, #172554, #134E4A); color: #FFFFFF; padding: 22px 26px; border-radius: 12px; margin-bottom: 24px; }}
  .header h1 {{ margin: 0 0 6px 0; font-size: 22px; }}
  .header p {{ margin: 0; color: #CBD5E1; font-size: 13px; }}
  h2 {{ color: #1E293B; border-bottom: 2px solid #E2E8F0; padding-bottom: 6px; margin-top: 26px; font-size: 17px; }}
  .tbl {{ width: 100%; border-collapse: collapse; margin: 12px 0 18px 0; font-size: 13px; }}
  .tbl th {{ background: #F1F5F9; color: #334155; text-align: left; padding: 9px 12px; border: 1px solid #E2E8F0; }}
  .tbl td {{ padding: 8px 12px; border: 1px solid #E2E8F0; }}
  .callout {{ background: #F8FAFC; border-left: 4px solid #7C3AED; padding: 14px 16px; border-radius: 6px; font-size: 14px; line-height: 1.6; }}
  .foot {{ margin-top: 28px; color: #64748B; font-size: 12px; text-align: center; }}
</style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>PULSE QUANT — Equity &amp; Portfolio Executive Report</h1>
      <p>Generated: {html.escape(generated_at)} &nbsp;|&nbsp; Focus Security: {html.escape(stock_ticker)}</p>
    </div>
    <h2>Part 1: Single-Stock Technical Analysis ({html.escape(stock_ticker)})</h2>
    {p1_table}
    <div class="callout">{html.escape(p1_interpretation)}</div>
    <h2>Part 2: Portfolio Holdings Summary</h2>
    {p2_h_table}
    <h2>Part 2: Portfolio vs. Benchmark Performance</h2>
    {p2_c_table}
    <div class="callout">{html.escape(p2_interpretation)}</div>
    <div class="foot">Generated via Pulse Quant Workstation · Educational &amp; analytical use only.</div>
  </div>
</body>
</html>"""


# --- Sidebar Controls ---
with st.sidebar:
    st.markdown("### 🎛️ Pulse Quant Controls")
    st.caption("Configure focus security, portfolio holdings, and market parameters.")

    if st.button("🔄 Refresh Market Data", use_container_width=True):
        st.cache_data.clear()
        st.session_state.last_refresh = datetime.now().strftime("%b %d, %Y · %I:%M:%S %p")
        st.rerun()

    st.caption(f"Last updated: {st.session_state.last_refresh}")
    st.divider()

    st.markdown("#### 1 · Single-Stock Screener")
    st.text_input(
        "Focus Stock Ticker",
        key="sidebar_ticker_input",
        on_change=on_sidebar_ticker_change,
        help="Or click any ticker pill in the Watchlist bar on the main screen.",
    )
    stock_ticker = st.session_state.active_ticker

    st.divider()
    st.markdown("#### 2 · Portfolio & Benchmark")
    benchmark_ticker = st.text_input("Benchmark Ticker", value=DEFAULT_BENCHMARK).strip().upper()
    portfolio_period = st.selectbox("Portfolio Period", ["6mo", "1y", "2y", "3y"], index=1)
    risk_free_rate = (
        st.slider("Risk-Free Rate (%)", min_value=0.0, max_value=10.0, value=DEFAULT_RF, step=0.25)
        / 100.0
    )
    starting_capital = st.number_input(
        "Hypothetical Investment ($)",
        min_value=1_000,
        max_value=50_000_000,
        value=10_000,
        step=1_000,
    )

    st.markdown("##### Holdings & Weights")
    edited_holdings = st.data_editor(
        st.session_state.holdings_df,
        key=f"holdings_editor_{st.session_state.holdings_editor_ver}",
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

# Clean holdings early for Watchlist bar & Live Ticker Tape
clean_df = edited_holdings.dropna(subset=["Ticker", "Weight"]).copy()
clean_df["Ticker"] = clean_df["Ticker"].astype(str).str.strip().str.upper()
clean_df = clean_df[(clean_df["Ticker"] != "") & (clean_df["Weight"] > 0)]
clean_df = clean_df.groupby("Ticker", as_index=False, sort=False)["Weight"].sum()

watchlist_symbols = list(
    dict.fromkeys(["NVDA"] + clean_df["Ticker"].tolist() + ([stock_ticker] if stock_ticker else []))
)[:8]
tape_symbols = list(
    dict.fromkeys([t for t in [stock_ticker, benchmark_ticker] + clean_df["Ticker"].tolist() if t])
)

# --- Top Workstation Header ---
st.markdown(
    f"""
    <div class="pulse-header">
        <div class="pulse-left">
            <span class="pulse-brand">PULSE QUANT</span>
            <span class="pulse-title">Equity Technicals &amp; Portfolio Intelligence App</span>
            <span class="pulse-tag">● LIVE EOD</span>
        </div>
        <div class="pulse-meta">
            FOCUS: <span>{stock_ticker or 'N/A'}</span> &nbsp;|&nbsp;
            BENCH: <span>{benchmark_ticker or 'SPY'}</span> &nbsp;|&nbsp;
            RF: <span>{risk_free_rate:.1%}</span> &nbsp;|&nbsp;
            SYNCED: <span>{st.session_state.last_refresh}</span>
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

# Placeholders for One-Click HTML Report Export
report_p1_df = None
report_p1_text = ""
report_p2_holdings_df = None
report_p2_comp_df = None
report_p2_text = ""

# --- Main Navigation Tabs ---
tab1, tab2, tab3 = st.tabs(
    [
        "📈 Part 1 · Single-Stock Workstation",
        "💼 Part 2 · Portfolio & Benchmark",
        "🔍 Portfolio Signal Screener & Stress Test",
    ]
)

# ==============================================================================
# TAB 1: SINGLE-STOCK TECHNICALS, COMPANY PROFILE & NEWS
# ==============================================================================
with tab1:
    # Quick-Switch Watchlist Bar
    wl_cols = st.columns([1.15] + [1.0] * len(watchlist_symbols))
    wl_cols[0].markdown(
        "<div style='padding-top:0.42rem; font-size:0.78rem; color:#94A3B8; font-weight:600; letter-spacing:0.04em;'>WATCHLIST</div>",
        unsafe_allow_html=True,
    )
    for idx, sym in enumerate(watchlist_symbols):
        is_active = sym == stock_ticker
        wl_cols[idx + 1].button(
            sym,
            key=f"wl_btn_{sym}",
            on_click=select_ticker,
            args=(sym,),
            type="primary" if is_active else "secondary",
            use_container_width=True,
        )

    if not stock_ticker:
        st.error("Enter a valid ticker symbol in the sidebar.")
    else:
        # On-Screen In-Chart Toolbar
        tb1, tb2, tb3, tb4, tb5 = st.columns([1.4, 1.0, 1.0, 1.0, 1.0])
        with tb1:
            period_options = ["1mo", "3mo", "6mo", "ytd", "1y", "2y"]
            selected_period = st.selectbox(
                "Chart Horizon",
                period_options,
                index=period_options.index(st.session_state.stock_period)
                if st.session_state.stock_period in period_options
                else 2,
                label_visibility="collapsed",
            )
            st.session_state.stock_period = selected_period
        with tb2:
            chart_style = st.selectbox(
                "Style", ["Candlestick", "Line"], index=0, label_visibility="collapsed"
            )
        with tb3:
            show_bb = st.checkbox("Bollinger Bands", value=False)
        with tb4:
            show_ema = st.checkbox("EMA 9 / 21", value=False)
        with tb5:
            show_macd = st.checkbox("MACD Panel", value=False)

        # Fetch enough buffer history so 50D MA & RSI always work even on 1mo/3mo/ytd,
        # while using exact period on 6mo/1y/2y to match presentation_project_2.py identically.
        fetch_period = "6mo" if selected_period in ("1mo", "3mo", "ytd") else selected_period
        with st.spinner(f"Loading market data and profile for {stock_ticker}..."):
            ohlcv_full = load_single_stock_ohlcv(stock_ticker, fetch_period)
            profile, news_items = load_company_profile(stock_ticker)

        if ohlcv_full.empty or len(ohlcv_full) < 51:
            st.error(
                f"Not enough historical price data for **{stock_ticker}** "
                "(requires at least 51 trading days for the 50-day moving average)."
            )
        else:
            close_full = ohlcv_full["Close"]
            sig = evaluate_technical_signal(close_full)

            # Optional technical overlays computed on full history
            bb_mid = close_full.rolling(20).mean()
            bb_std = close_full.rolling(20).std()
            bb_upper = bb_mid + 2 * bb_std
            bb_lower = bb_mid - 2 * bb_std
            ema_9 = close_full.ewm(span=9, adjust=False).mean()
            ema_21 = close_full.ewm(span=21, adjust=False).mean()
            ema_12 = close_full.ewm(span=12, adjust=False).mean()
            ema_26 = close_full.ewm(span=26, adjust=False).mean()
            macd_line = ema_12 - ema_26
            macd_signal = macd_line.ewm(span=9, adjust=False).mean()
            macd_hist = macd_line - macd_signal

            # Slice display window if shorter horizon chosen
            if selected_period == "1mo":
                cutoff_dt = ohlcv_full.index.max() - pd.DateOffset(months=1)
            elif selected_period == "3mo":
                cutoff_dt = ohlcv_full.index.max() - pd.DateOffset(months=3)
            elif selected_period == "ytd":
                cutoff_dt = pd.Timestamp(year=ohlcv_full.index.max().year, month=1, day=1)
            else:
                cutoff_dt = ohlcv_full.index.min()

            mask = ohlcv_full.index >= cutoff_dt
            ohlcv = ohlcv_full.loc[mask]
            close = close_full.loc[mask]
            ma_20 = sig["ma_20"].loc[mask]
            ma_50 = sig["ma_50"].loc[mask]
            rsi_14 = sig["rsi_14"].loc[mask]

            # KPI Strip
            k1, k2, k3, k4, k5, k6 = st.columns(6)
            k1.metric(f"{stock_ticker} Price", f"${sig['current_price']:,.2f}", delta=f"{sig['day_change_pct']:+.2f}% 1D")
            k2.metric("20-Day MA", f"${sig['latest_ma20']:,.2f}", delta=f"{((sig['current_price'] / sig['latest_ma20']) - 1):+.1%} vs Px")
            k3.metric("50-Day MA", f"${sig['latest_ma50']:,.2f}", delta=sig["trend"], delta_color="off")
            k4.metric("14-Day RSI", f"{sig['latest_rsi']:.2f}", delta=sig["rsi_status"], delta_color="off")
            k5.metric("20D Ann. Vol", f"{sig['vol_20d_annualized'] * 100:.2f}%", delta=f"{sig['vol_status']} Vol", delta_color="off")
            k6.metric("Signal", sig["recommendation"].upper(), delta="Rule Engine", delta_color="off")

            st.markdown("")

            # Main Interactive Chart Container
            with st.container(border=True):
                hdr_l, hdr_r = st.columns([3.5, 1])
                with hdr_l:
                    comp_name = profile.get("name", stock_ticker)
                    panel_header(
                        f"{comp_name} ({stock_ticker}) — {selected_period.upper()} Technical Chart ({sig['trend']})",
                        "GP · RSI" + (" · MACD" if show_macd else ""),
                    )
                with hdr_r:
                    st.markdown(
                        f"<div style='text-align:right;'><span class='sig-badge {sig['sig_cls']}'>SIGNAL: {sig['recommendation'].upper()}</span></div>",
                        unsafe_allow_html=True,
                    )

                has_volume = "Volume" in ohlcv.columns and ohlcv["Volume"].notna().any()
                panel_list = ["price"]
                if has_volume:
                    panel_list.append("volume")
                panel_list.append("rsi")
                if show_macd:
                    panel_list.append("macd")

                height_map = {"price": 0.52 if show_macd else 0.58, "volume": 0.14, "rsi": 0.22, "macd": 0.20}
                raw_h = [height_map[p] for p in panel_list]
                row_heights = [h / sum(raw_h) for h in raw_h]

                fig = make_subplots(
                    rows=len(panel_list),
                    cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.035,
                    row_heights=row_heights,
                )

                # MA Trend Momentum Ribbon (green when 20D >= 50D, red when 20D < 50D)
                valid_ma = ma_20.notna() & ma_50.notna()
                ma50_valid = ma_50.where(valid_ma)
                ma_bull_top = pd.Series(
                    np.where(valid_ma, np.where(ma_20 >= ma_50, ma_20, ma_50), np.nan), index=close.index
                )
                ma_bear_bot = pd.Series(
                    np.where(valid_ma, np.where(ma_20 < ma_50, ma_20, ma_50), np.nan), index=close.index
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

                # Optional Bollinger Bands
                if show_bb:
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=bb_upper.loc[mask], mode="lines", name="BB Upper (20,2)",
                            line=dict(color="rgba(148, 163, 184, 0.45)", width=1.1, dash="dot"),
                            hovertemplate="<b>BB Upper</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=bb_lower.loc[mask], mode="lines", name="BB Lower (20,2)",
                            line=dict(color="rgba(148, 163, 184, 0.45)", width=1.1, dash="dot"),
                            fill="tonexty", fillcolor="rgba(148, 163, 184, 0.06)",
                            hovertemplate="<b>BB Lower</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )

                # Price Action
                if chart_style == "Candlestick" and all(c in ohlcv.columns for c in ["Open", "High", "Low", "Close"]):
                    fig.add_trace(
                        go.Candlestick(
                            x=ohlcv.index,
                            open=ohlcv["Open"], high=ohlcv["High"], low=ohlcv["Low"], close=ohlcv["Close"],
                            name=f"{stock_ticker} Price (OHLC)",
                            increasing_line_color=ACCENT_EMERALD, decreasing_line_color=ACCENT_ROSE,
                            increasing_fillcolor=ACCENT_EMERALD, decreasing_fillcolor=ACCENT_ROSE,
                        ),
                        row=1, col=1,
                    )
                else:
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=close, mode="lines", name=f"{stock_ticker} Closing Price",
                            line=dict(color=ACCENT_SKY, width=2.4),
                            fill="tozeroy", fillcolor="rgba(56, 189, 248, 0.08)",
                            hovertemplate="<b>Close</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )

                # Core 20-Day & 50-Day Moving Averages
                fig.add_trace(
                    go.Scatter(
                        x=ma_20.index, y=ma_20, mode="lines", name="20-Day MA (Short Trend)",
                        line=dict(color=ACCENT_AMBER, width=2.0),
                        hovertemplate="<b>20-Day MA</b>: $%{y:,.2f}<extra></extra>",
                    ),
                    row=1, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=ma_50.index, y=ma_50, mode="lines", name="50-Day MA (Med Trend)",
                        line=dict(color=ACCENT_VIOLET, width=2.0, dash="dashdot"),
                        hovertemplate="<b>50-Day MA</b>: $%{y:,.2f}<extra></extra>",
                    ),
                    row=1, col=1,
                )

                # Optional EMA 9 / 21
                if show_ema:
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=ema_9.loc[mask], mode="lines", name="EMA 9",
                            line=dict(color=ACCENT_CYAN, width=1.4),
                            hovertemplate="<b>EMA 9</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=ema_21.loc[mask], mode="lines", name="EMA 21",
                            line=dict(color=ACCENT_PINK, width=1.4, dash="dot"),
                            hovertemplate="<b>EMA 21</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )

                # Latest Closing Price Marker
                fig.add_trace(
                    go.Scatter(
                        x=[close.index[-1]], y=[sig["current_price"]],
                        mode="markers+text",
                        text=[f"  ${sig['current_price']:,.2f}"],
                        textposition="middle right",
                        textfont=dict(color="#FFFFFF", size=11, family="JetBrains Mono, monospace"),
                        marker=dict(color=ACCENT_SKY, size=8, line=dict(color="#FFFFFF", width=1.5)),
                        showlegend=False, hoverinfo="skip",
                    ),
                    row=1, col=1,
                )

                # Volume Subplot
                if "volume" in panel_list:
                    v_row = panel_list.index("volume") + 1
                    vol_colors = np.where(
                        ohlcv["Close"] >= ohlcv["Open"] if "Open" in ohlcv.columns else close.diff().fillna(0) >= 0,
                        "rgba(16, 185, 129, 0.55)",
                        "rgba(244, 63, 94, 0.55)",
                    )
                    fig.add_trace(
                        go.Bar(
                            x=ohlcv.index, y=ohlcv["Volume"], name="Volume (Shares)",
                            marker_color=vol_colors,
                            hovertemplate="<b>Volume</b>: %{y:,.0f}<extra></extra>",
                        ),
                        row=v_row, col=1,
                    )
                    fig.update_yaxes(title_text="Vol", side="right", gridcolor="#1E293B", row=v_row, col=1)

                # 14-Day RSI Subplot with Overbought/Oversold Zones
                rsi_row = panel_list.index("rsi") + 1
                fig.add_hrect(y0=70, y1=100, fillcolor="rgba(244, 63, 94, 0.12)", line_width=0, row=rsi_row, col=1)
                fig.add_hrect(y0=0, y1=30, fillcolor="rgba(16, 185, 129, 0.12)", line_width=0, row=rsi_row, col=1)
                fig.add_hline(y=70, line_dash="dash", line_color=ACCENT_ROSE, line_width=1.2, row=rsi_row, col=1)
                fig.add_hline(y=30, line_dash="dash", line_color=ACCENT_EMERALD, line_width=1.2, row=rsi_row, col=1)
                fig.add_trace(
                    go.Scatter(
                        x=rsi_14.index, y=rsi_14, mode="lines", name="14-Day RSI (Momentum)",
                        line=dict(color=ACCENT_PINK, width=2.1),
                        fill="tozeroy", fillcolor="rgba(236, 72, 153, 0.08)",
                        hovertemplate="<b>14-Day RSI</b>: %{y:.2f}<extra></extra>",
                    ),
                    row=rsi_row, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=[rsi_14.index[-1]], y=[sig["latest_rsi"]],
                        mode="markers+text",
                        text=[f"  {sig['latest_rsi']:.1f}"],
                        textposition="middle right",
                        textfont=dict(color=ACCENT_PINK, size=11, family="JetBrains Mono, monospace"),
                        marker=dict(color=ACCENT_PINK, size=7, line=dict(color="#FFFFFF", width=1.5)),
                        showlegend=False, hoverinfo="skip",
                    ),
                    row=rsi_row, col=1,
                )
                fig.update_yaxes(
                    title_text="RSI", range=[0, 100], tickvals=[0, 30, 50, 70, 100],
                    side="right", gridcolor="#1E293B", row=rsi_row, col=1,
                )

                # Optional MACD Subplot
                if "macd" in panel_list:
                    m_row = panel_list.index("macd") + 1
                    m_hist_s = macd_hist.loc[mask]
                    hist_cols = np.where(m_hist_s >= 0, "rgba(16, 185, 129, 0.65)", "rgba(244, 63, 94, 0.65)")
                    fig.add_trace(
                        go.Bar(x=close.index, y=m_hist_s, name="MACD Hist", marker_color=hist_cols),
                        row=m_row, col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=macd_line.loc[mask], mode="lines", name="MACD",
                            line=dict(color=ACCENT_SKY, width=1.8),
                        ),
                        row=m_row, col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=macd_signal.loc[mask], mode="lines", name="MACD Signal",
                            line=dict(color=ACCENT_AMBER, width=1.5, dash="dot"),
                        ),
                        row=m_row, col=1,
                    )
                    fig.update_yaxes(title_text="MACD", side="right", gridcolor="#1E293B", row=m_row, col=1)

                apply_chart_theme(fig, height=700 if show_macd else 600)
                fig.update_layout(xaxis_rangeslider_visible=False)
                fig.update_yaxes(title_text="Price ($)", tickprefix="$", tickformat=",.0f", side="right", row=1, col=1)
                for r_i in range(1, len(panel_list) + 1):
                    fig.update_xaxes(showgrid=True, gridcolor="#1E293B", linecolor="#334155", tickfont=dict(color="#CBD5E1"), row=r_i, col=1)
                    fig.update_yaxes(tickfont=dict(color="#CBD5E1"), title_font=dict(color="#CBD5E1"), row=r_i, col=1)

                st.plotly_chart(fig, use_container_width=True, theme=None)

                # Dynamic Indicator Key & Descriptions directly below the chart
                p1_legend_items = [
                    (
                        "linear-gradient(135deg, #10B981 50%, #F43F5E 50%)" if chart_style == "Candlestick" else ACCENT_SKY,
                        f"{stock_ticker} Price ({chart_style})",
                        "Green candles = closed higher than open; Red = closed lower." if chart_style == "Candlestick" else "Adjusted daily closing price over the selected horizon.",
                    ),
                    (
                        ACCENT_AMBER,
                        "20-Day Moving Average",
                        "Short-term (~1 month) trend line; price above signals near-term momentum.",
                    ),
                    (
                        ACCENT_VIOLET,
                        "50-Day Moving Average",
                        "Medium-term trend baseline; green cloud = bullish (20D >= 50D), red = bearish.",
                    ),
                ]
                if has_volume:
                    p1_legend_items.append(
                        (
                            "linear-gradient(135deg, #10B981 50%, #F43F5E 50%)",
                            "Daily Trading Volume",
                            "Shares traded per session; tall bars confirm strong buying or selling conviction.",
                        )
                    )
                p1_legend_items.append(
                    (
                        ACCENT_PINK,
                        "14-Day RSI (Momentum)",
                        "0–100 oscillator: above 70 = Overbought, below 30 = Oversold, 30–70 = Neutral.",
                    )
                )
                if show_bb:
                    p1_legend_items.append(
                        (
                            "#94A3B8",
                            "Bollinger Bands (20, 2)",
                            "20-day mean +/- 2 std dev; wide bands = high volatility, narrow = squeeze.",
                        )
                    )
                if show_ema:
                    p1_legend_items.append(
                        (
                            ACCENT_CYAN,
                            "EMA 9 / EMA 21",
                            "Faster exponential moving averages that react quickly to recent price shifts.",
                        )
                    )
                if show_macd:
                    p1_legend_items.append(
                        (
                            ACCENT_SKY,
                            "MACD (12, 26, 9)",
                            "Trend momentum spread; bars above zero signal upward acceleration.",
                        )
                    )
                render_legend_guide(p1_legend_items)

            # Live Company Fundamentals & Analyst Target Gauge
            with st.container(border=True):
                panel_header(f"Company Fundamentals & Street Targets — {stock_ticker}", "LIVE SNAPSHOT")

                pe_val = profile.get("trailingPE")
                fpe_val = profile.get("forwardPE")
                beta_val = profile.get("beta")
                div_rate = profile.get("dividendRate")
                div_y = profile.get("dividendYield")
                if div_rate and sig["current_price"] > 0:
                    div_str = f"{(div_rate / sig['current_price']) * 100:.2f}%"
                elif div_y is not None:
                    div_str = f"{div_y:.2f}%" if div_y > 1 else f"{div_y * 100:.2f}%"
                else:
                    div_str = "—"

                st.markdown(
                    f"""
                    <div class="fund-grid">
                        <div class="fund-item"><div class="fund-lbl">Market Cap</div><div class="fund-val">{format_market_cap(profile.get('marketCap'))}</div></div>
                        <div class="fund-item"><div class="fund-lbl">Trailing P/E</div><div class="fund-val">{f'{pe_val:.2f}x' if isinstance(pe_val, (int, float)) else 'N/A'}</div></div>
                        <div class="fund-item"><div class="fund-lbl">Forward P/E</div><div class="fund-val">{f'{fpe_val:.2f}x' if isinstance(fpe_val, (int, float)) else 'N/A'}</div></div>
                        <div class="fund-item"><div class="fund-lbl">Beta (5Y)</div><div class="fund-val">{f'{beta_val:.2f}' if isinstance(beta_val, (int, float)) else 'N/A'}</div></div>
                        <div class="fund-item"><div class="fund-lbl">Div. Yield</div><div class="fund-val">{div_str}</div></div>
                        <div class="fund-item"><div class="fund-lbl">Sector</div><div class="fund-val" style="font-size:0.82rem; font-family:Inter,sans-serif;">{html.escape(str(profile.get('sector', 'N/A')))}</div></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

                r1, r2 = st.columns(2, gap="medium")
                with r1:
                    wk_low = profile.get("fiftyTwoWeekLow")
                    wk_high = profile.get("fiftyTwoWeekHigh")
                    if isinstance(wk_low, (int, float)) and isinstance(wk_high, (int, float)) and wk_high > wk_low:
                        pos = float(np.clip((sig["current_price"] - wk_low) / (wk_high - wk_low) * 100.0, 2, 98))
                        st.markdown(
                            f"""
                            <div class="range-wrap">
                                <div class="range-top">
                                    <span>52W Low: <strong>${wk_low:,.2f}</strong></span>
                                    <span>52-Week Trading Range</span>
                                    <span>52W High: <strong>${wk_high:,.2f}</strong></span>
                                </div>
                                <div class="range-track"><div class="range-dot" style="left:{pos:.1f}%;"></div></div>
                                <div style="text-align:center; font-size:0.74rem; color:#CBD5E1; margin-top:0.25rem;">
                                    Current price sits at <strong>{pos:.0f}%</strong> of its 52-week range
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    else:
                        st.caption("52-week range data unavailable for this security.")

                with r2:
                    t_low = profile.get("targetLowPrice")
                    t_mean = profile.get("targetMeanPrice")
                    t_high = profile.get("targetHighPrice")
                    if all(isinstance(v, (int, float)) for v in (t_low, t_mean, t_high)) and t_high > t_low:
                        span_min = min(t_low, sig["current_price"])
                        span_max = max(t_high, sig["current_price"])
                        px_pos = float(np.clip((sig["current_price"] - span_min) / (span_max - span_min) * 100.0, 2, 98))
                        mean_pos = float(np.clip((t_mean - span_min) / (span_max - span_min) * 100.0, 2, 98))
                        upside = (t_mean / sig["current_price"] - 1.0) * 100.0
                        up_col = "#34D399" if upside >= 0 else "#FB7185"
                        n_an = profile.get("analystCount")
                        an_txt = f" ({n_an} analysts)" if n_an else ""
                        st.markdown(
                            f"""
                            <div class="range-wrap">
                                <div class="range-top">
                                    <span>Low: <strong>${t_low:,.2f}</strong></span>
                                    <span>Street Mean: <strong>${t_mean:,.2f}</strong>{an_txt}</span>
                                    <span>High: <strong>${t_high:,.2f}</strong></span>
                                </div>
                                <div class="range-track">
                                    <div class="range-mean-pin" style="left:{mean_pos:.1f}%;" title="Analyst Mean Target"></div>
                                    <div class="range-dot" style="left:{px_pos:.1f}%;" title="Current Price"></div>
                                </div>
                                <div style="text-align:center; font-size:0.74rem; color:#CBD5E1; margin-top:0.25rem;">
                                    Implied move to mean target: <strong style="color:{up_col};">{upside:+.1f}%</strong>
                                </div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    else:
                        st.caption("Wall Street analyst price target consensus unavailable for this security.")

            # Part 1 Exact Summary Table + Analyst Interpretation + Live News Feed
            c1, c2 = st.columns([1.0, 1.25], gap="medium")
            with c1:
                with st.container(border=True):
                    panel_header("Technical Summary Table", "PART 1 METRICS")
                    metrics_list = [
                        ("Ticker", stock_ticker),
                        ("Current Stock Price", f"${sig['current_price']:,.2f}"),
                        ("20-Day Moving Average", f"${sig['latest_ma20']:,.2f}"),
                        ("50-Day Moving Average", f"${sig['latest_ma50']:,.2f}"),
                        ("Trend Classification", sig["trend"]),
                        ("14-Day RSI", f"{sig['latest_rsi']:.2f}"),
                        ("RSI Interpretation", sig["rsi_status"]),
                        ("20-Day Annualized Volatility", f"{sig['vol_20d_annualized'] * 100:.2f}%"),
                        ("Volatility Classification", sig["vol_status"]),
                        ("Final Recommendation", sig["recommendation"]),
                    ]
                    summary_p1 = pd.DataFrame(metrics_list, columns=["Metric", "Value"])
                    report_p1_df = summary_p1
                    st.dataframe(summary_p1, hide_index=True, use_container_width=True)

            with c2:
                with st.container(border=True):
                    panel_header(f"Interpretation & Live News — {stock_ticker}", "BRIEF · NEWS")
                    report_p1_text = (
                        f"{stock_ticker} is currently in a {sig['trend']} at ${sig['current_price']:,.2f} "
                        f"(20-day MA: ${sig['latest_ma20']:,.2f}, 50-day MA: ${sig['latest_ma50']:,.2f}). "
                        f"The 14-day RSI is {sig['latest_rsi']:.2f} ({sig['rsi_status']}), and 20-day annualized volatility is "
                        f"{sig['vol_20d_annualized'] * 100:.2f}% ({sig['vol_status']}). "
                        f"Overall recommendation: {sig['recommendation']}. {sig['rationale']}"
                    )
                    st.markdown(
                        f"""
                        <div class="analyst-box">
                            <span class="sig-badge {sig['sig_cls']}" style="margin-bottom:0.55rem;">RECOMMENDATION: {sig['recommendation'].upper()}</span><br>
                            <strong>{stock_ticker}</strong> is currently in a <strong>{sig['trend']}</strong> at
                            <strong>${sig['current_price']:,.2f}</strong> (20-day MA: <strong>${sig['latest_ma20']:,.2f}</strong>,
                            50-day MA: <strong>${sig['latest_ma50']:,.2f}</strong>). The 14-day RSI is
                            <strong>{sig['latest_rsi']:.2f} ({sig['rsi_status']})</strong>, and 20-day annualized volatility is
                            <strong>{sig['vol_20d_annualized'] * 100:.2f}% ({sig['vol_status']})</strong>.<br><br>
                            <span style="color:#38BDF8; font-weight:700;">Overall recommendation: {sig['recommendation']}.</span> {sig['rationale']}
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                    st.markdown("<div style='height:0.65rem;'></div>", unsafe_allow_html=True)
                    st.markdown("**Latest Headlines**")
                    if news_items:
                        for item in news_items[:4]:
                            safe_title = html.escape(item["title"])
                            safe_prov = html.escape(item["provider"])
                            safe_date = html.escape(item["date"])
                            safe_url = html.escape(item["link"], quote=True)
                            st.markdown(
                                f"""
                                <div class="news-card">
                                    <div class="news-title"><a href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title} ↗</a></div>
                                    <div class="news-meta">{safe_prov}{f' · {safe_date}' if safe_date else ''}</div>
                                </div>
                                """,
                                unsafe_allow_html=True,
                            )
                    else:
                        st.caption("No live headlines returned by Yahoo Finance right now.")

# ==============================================================================
# SHARED PORTFOLIO DATA COMPUTATION (USED BY TAB 2 & TAB 3)
# ==============================================================================
portfolio_ready = False
if not clean_df.empty and benchmark_ticker:
    raw_sum = float(clean_df["Weight"].sum())
    if np.isclose(raw_sum, 1.0, atol=1e-3) or auto_normalize:
        norm_df = clean_df.copy()
        if not np.isclose(raw_sum, 1.0, atol=1e-3):
            norm_df["Weight"] = norm_df["Weight"] / raw_sum
        weights = pd.Series(norm_df["Weight"].values, index=norm_df["Ticker"].values)
        tickers = list(weights.index)
        download_list = list(dict.fromkeys(tickers + [benchmark_ticker]))

        with st.spinner(f"Loading {portfolio_period} prices for portfolio & {benchmark_ticker}..."):
            price_data = load_portfolio_prices(download_list, portfolio_period)

        missing_tickers = [t for t in download_list if t not in price_data.columns]
        if not price_data.empty and not missing_tickers:
            daily_rets = price_data.pct_change().dropna()
            stock_rets = daily_rets[tickers]
            benchmark_rets = daily_rets[benchmark_ticker]
            portfolio_rets = stock_rets.dot(weights)

            port = compute_metrics(portfolio_rets, rf=risk_free_rate)
            bench = compute_metrics(benchmark_rets, rf=risk_free_rate)
            ext_risk = compute_extended_risk(portfolio_rets, benchmark_rets, rf=risk_free_rate)
            bench_ext = compute_extended_risk(benchmark_rets, benchmark_rets, rf=risk_free_rate)
            portfolio_ready = True
    else:
        missing_tickers = []
else:
    missing_tickers = []

# ==============================================================================
# TAB 2: PORTFOLIO VS. BENCHMARK DASHBOARD
# ==============================================================================
with tab2:
    # One-Click Portfolio Allocation Presets
    pb1, pb2, pb3, pb4 = st.columns([1.2, 1.2, 1.35, 2.2])
    with pb1:
        if st.button("↩️ Reset Defaults", use_container_width=True, help="AAPL 25%, ZETA 25%, MRNA 20%, JPM 15%, APLD 15%"):
            set_holdings_preset(
                pd.DataFrame({"Ticker": list(DEFAULT_PORTFOLIO.keys()), "Weight": list(DEFAULT_PORTFOLIO.values())})
            )
            st.rerun()
    with pb2:
        if st.button("⚖️ Equal Weight", use_container_width=True, disabled=clean_df.empty):
            eq_w = np.round(1.0 / len(clean_df), 4)
            eq_df = pd.DataFrame({"Ticker": clean_df["Ticker"].tolist(), "Weight": [eq_w] * len(clean_df)})
            set_holdings_preset(eq_df)
            st.rerun()
    with pb3:
        if st.button("🚀 Max Sharpe Optimize", use_container_width=True, disabled=not portfolio_ready):
            w_opt = optimize_max_sharpe(stock_rets, rf=risk_free_rate)
            opt_df = pd.DataFrame({"Ticker": tickers, "Weight": np.round(w_opt, 4)})
            set_holdings_preset(opt_df)
            st.rerun()
    with pb4:
        if not clean_df.empty and not np.isclose(float(clean_df["Weight"].sum()), 1.0, atol=1e-3):
            if auto_normalize:
                st.caption(f"Weights summed to {clean_df['Weight'].sum():.2f} and were auto-normalized to 100%.")
            else:
                st.error(f"Weights sum to {clean_df['Weight'].sum():.2f} (must equal 1.00).")

    if not portfolio_ready:
        if clean_df.empty or not benchmark_ticker:
            st.error("Add at least one valid holding with a positive weight and a valid benchmark ticker in the sidebar.")
        elif missing_tickers:
            st.error(f"Could not download complete price history for: {', '.join(missing_tickers)}.")
    else:
        # 6-Tile Institutional KPI Strip
        p1, p2, p3, p4, p5, p6 = st.columns(6)
        p1.metric(
            f"Port {portfolio_period.upper()} Return",
            f"{port['total_return']:.2%}",
            delta=f"{(port['total_return'] - bench['total_return']):+.2%} vs {benchmark_ticker}",
        )
        p2.metric(
            "Annualized Return",
            f"{port['ann_return']:.2%}",
            delta=f"{(port['ann_return'] - bench['ann_return']):+.2%} vs {benchmark_ticker}",
        )
        p3.metric(
            "Ann. Volatility",
            f"{port['ann_vol']:.2%}",
            delta=f"{(port['ann_vol'] - bench['ann_vol']):+.2%} vs {benchmark_ticker}",
            delta_color="inverse",
        )
        p4.metric(
            f"Sharpe (Rf={risk_free_rate:.1%})",
            f"{port['sharpe']:.2f}",
            delta=f"{(port['sharpe'] - bench['sharpe']):+.2f} vs {benchmark_ticker}",
        )
        p5.metric(
            f"Beta vs {benchmark_ticker}",
            f"{ext_risk['beta']:.2f}" if not np.isnan(ext_risk["beta"]) else "N/A",
            delta=f"Alpha {ext_risk['alpha']:+.2%}" if not np.isnan(ext_risk["alpha"]) else None,
        )
        p6.metric(
            "Max Drawdown",
            f"{ext_risk['max_dd']:.2%}",
            delta=f"{(ext_risk['max_dd'] - bench_ext['max_dd']):+.2%} vs {benchmark_ticker}",
        )

        st.markdown("")

        # Cumulative Growth & Active Spread Chart
        with st.container(border=True):
            hdr_l, hdr_r = st.columns([3.2, 1.3])
            with hdr_l:
                panel_header(
                    f"Cumulative Growth (${starting_capital:,.0f}) — {len(tickers)}-Stock Portfolio vs. {benchmark_ticker}",
                    "PERFORMANCE",
                )
            with hdr_r:
                show_constituents = st.toggle("Overlay Individual Stocks", value=False)

            port_curve = (1 + portfolio_rets).cumprod() * starting_capital
            bench_curve = (1 + benchmark_rets).cumprod() * starting_capital
            spread_pct = ((1 + portfolio_rets).cumprod() - (1 + benchmark_rets).cumprod()) * 100.0

            fig_perf = make_subplots(
                rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.72, 0.28]
            )
            fig_perf.add_trace(
                go.Scatter(
                    x=port_curve.index, y=port_curve, mode="lines", name=f"{len(tickers)}-Stock Portfolio",
                    line=dict(color=ACCENT_SKY, width=2.7), fill="tozeroy", fillcolor="rgba(56, 189, 248, 0.08)",
                    hovertemplate="<b>Portfolio</b>: $%{y:,.0f}<extra></extra>",
                ),
                row=1, col=1,
            )
            fig_perf.add_trace(
                go.Scatter(
                    x=bench_curve.index, y=bench_curve, mode="lines", name=f"Benchmark ({benchmark_ticker})",
                    line=dict(color=ACCENT_VIOLET, width=2.2, dash="dash"),
                    hovertemplate=f"<b>{benchmark_ticker}</b>: $%{{y:,.0f}}<extra></extra>",
                ),
                row=1, col=1,
            )
            if show_constituents:
                for idx, t in enumerate(tickers):
                    s_curve = (1 + stock_rets[t]).cumprod() * starting_capital
                    fig_perf.add_trace(
                        go.Scatter(
                            x=s_curve.index, y=s_curve, mode="lines", name=t, opacity=0.65,
                            line=dict(width=1.4, color=PALETTE[(idx + 2) % len(PALETTE)]),
                            hovertemplate=f"<b>{t}</b>: $%{{y:,.0f}}<extra></extra>",
                        ),
                        row=1, col=1,
                    )

            fig_perf.add_hline(y=0, line_color="#334155", line_width=1, row=2, col=1)
            outperf = spread_pct.iloc[-1] >= 0
            fig_perf.add_trace(
                go.Scatter(
                    x=spread_pct.index, y=spread_pct, mode="lines", name="Active Spread (%)",
                    line=dict(color=ACCENT_EMERALD if outperf else ACCENT_ROSE, width=2.0),
                    fill="tozeroy",
                    fillcolor="rgba(16, 185, 129, 0.15)" if outperf else "rgba(244, 63, 94, 0.15)",
                    hovertemplate="<b>Active Spread</b>: %{y:+.2f}%<extra></extra>",
                ),
                row=2, col=1,
            )
            apply_chart_theme(fig_perf, height=490)
            fig_perf.update_yaxes(title_text="Value ($)", tickprefix="$", tickformat=",.0f", side="right", row=1, col=1)
            fig_perf.update_yaxes(title_text="Spread %", ticksuffix="%", side="right", gridcolor="#1E293B", row=2, col=1)
            fig_perf.update_xaxes(showgrid=True, gridcolor="#1E293B", linecolor="#334155", row=1, col=1)
            fig_perf.update_xaxes(showgrid=True, gridcolor="#1E293B", linecolor="#334155", row=2, col=1)
            for r_i in (1, 2):
                fig_perf.update_xaxes(tickfont=dict(color="#CBD5E1"), row=r_i, col=1)
                fig_perf.update_yaxes(tickfont=dict(color="#CBD5E1"), title_font=dict(color="#CBD5E1"), row=r_i, col=1)
            st.plotly_chart(fig_perf, use_container_width=True, theme=None)
            render_legend_guide(
                [
                    (ACCENT_SKY, f"{len(tickers)}-Stock Portfolio", f"Cumulative dollar value of ${starting_capital:,.0f} invested using your target weights."),
                    (ACCENT_VIOLET, f"Benchmark ({benchmark_ticker})", f"Cumulative value of ${starting_capital:,.0f} invested in {benchmark_ticker} over the same window."),
                    (ACCENT_EMERALD if outperf else ACCENT_ROSE, "Active Spread (%)", f"Portfolio cumulative return minus {benchmark_ticker} (above 0% = outperformance)."),
                ]
            )

        # Allocation Donut & Constituent Return vs Volatility
        v1, v2 = st.columns([1.0, 1.35], gap="medium")
        with v1:
            with st.container(border=True):
                panel_header("Target Allocation Breakdown", "WEIGHTS")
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
                apply_chart_theme(fig_donut, height=320, hovermode="closest")
                fig_donut.update_layout(showlegend=False, margin=dict(l=10, r=10, t=12, b=12))
                st.plotly_chart(fig_donut, use_container_width=True, theme=None)

        with v2:
            with st.container(border=True):
                panel_header("Holdings Return vs. Annualized Volatility", "RISK / RETURN")
                ind_ret = ((1 + stock_rets).prod() - 1) * 100
                ind_vol = (stock_rets.std() * np.sqrt(252)) * 100

                fig_bar = go.Figure()
                fig_bar.add_trace(
                    go.Bar(
                        x=tickers, y=ind_ret.values, name=f"{portfolio_period.upper()} Return (%)",
                        marker_color=ACCENT_EMERALD,
                        hovertemplate="<b>%{x}</b><br>Return: %{y:+.2f}%<extra></extra>",
                    )
                )
                fig_bar.add_trace(
                    go.Bar(
                        x=tickers, y=ind_vol.values, name="Ann. Volatility (%)",
                        marker_color=ACCENT_AMBER,
                        hovertemplate="<b>%{x}</b><br>Volatility: %{y:.2f}%<extra></extra>",
                    )
                )
                apply_chart_theme(fig_bar, height=320, yaxis_title="Percentage (%)")
                fig_bar.update_layout(barmode="group")
                fig_bar.update_yaxes(ticksuffix="%", side="right")
                st.plotly_chart(fig_bar, use_container_width=True, theme=None)

        # Drawdown Profile & Correlation Heatmap
        r_col1, r_col2 = st.columns([1.2, 1.0], gap="medium")
        with r_col1:
            with st.container(border=True):
                panel_header(f"Underwater Drawdown — Portfolio vs. {benchmark_ticker}", "DRAWDOWN")
                fig_dd = go.Figure()
                fig_dd.add_trace(
                    go.Scatter(
                        x=ext_risk["dd_series"].index, y=ext_risk["dd_series"] * 100,
                        mode="lines", name="Portfolio Drawdown",
                        line=dict(color=ACCENT_ROSE, width=2.0),
                        fill="tozeroy", fillcolor="rgba(244, 63, 94, 0.16)",
                        hovertemplate="<b>Portfolio DD</b>: %{y:.2f}%<extra></extra>",
                    )
                )
                fig_dd.add_trace(
                    go.Scatter(
                        x=bench_ext["dd_series"].index, y=bench_ext["dd_series"] * 100,
                        mode="lines", name=f"{benchmark_ticker} Drawdown",
                        line=dict(color=ACCENT_VIOLET, width=1.8, dash="dash"),
                        hovertemplate=f"<b>{benchmark_ticker} DD</b>: %{{y:.2f}}%<extra></extra>",
                    )
                )
                apply_chart_theme(fig_dd, height=320, yaxis_title="Drawdown (%)")
                fig_dd.update_yaxes(ticksuffix="%", side="right")
                st.plotly_chart(fig_dd, use_container_width=True, theme=None)

        with r_col2:
            with st.container(border=True):
                panel_header("Holdings Correlation Matrix", "CORR")
                corr = daily_rets[download_list].corr()
                fig_corr = px.imshow(
                    corr, text_auto=".2f", color_continuous_scale="RdBu_r", zmin=-1, zmax=1, aspect="auto"
                )
                apply_chart_theme(fig_corr, height=320, hovermode="closest")
                fig_corr.update_traces(
                    hovertemplate="<b>%{x} vs %{y}</b><br>Correlation: %{z:.2f}<extra></extra>"
                )
                fig_corr.update_yaxes(side="left")
                fig_corr.update_coloraxes(colorbar_title="Corr")
                st.plotly_chart(fig_corr, use_container_width=True, theme=None)

        # Exact Part 2 Summary Tables from presentation_project_2.py
        t1, t2 = st.columns([1.05, 1.25], gap="medium")
        period_lbl = "1-Year" if portfolio_period == "1y" else portfolio_period.upper()
        with t1:
            with st.container(border=True):
                panel_header("Portfolio Holdings Summary", "HOLDINGS")
                stock_summary_display = pd.DataFrame(
                    {
                        "Ticker": tickers,
                        "Weight": weights.values * 100,
                        f"{period_lbl} Return": ((1 + stock_rets).prod() - 1).values * 100,
                        "Annualized Volatility": (stock_rets.std() * np.sqrt(252)).values * 100,
                    }
                )
                report_p2_holdings_df = pd.DataFrame(
                    {
                        "Ticker": tickers,
                        "Weight": weights.map("{:.0%}".format).values,
                        f"{period_lbl} Return": ((1 + stock_rets).prod() - 1).map("{:.2%}".format).values,
                        "Annualized Volatility": (stock_rets.std() * np.sqrt(252)).map("{:.2%}".format).values,
                    }
                )
                st.dataframe(
                    stock_summary_display,
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "Weight": st.column_config.ProgressColumn("Weight", format="%.0f%%", min_value=0, max_value=100),
                        f"{period_lbl} Return": st.column_config.NumberColumn(format="%.2f%%"),
                        "Annualized Volatility": st.column_config.NumberColumn(format="%.2f%%"),
                    },
                )
                st.download_button(
                    "⬇️ Export Holdings (CSV)",
                    data=report_p2_holdings_df.to_csv(index=False).encode("utf-8"),
                    file_name="portfolio_holdings_summary.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

        with t2:
            with st.container(border=True):
                panel_header("Portfolio vs. Benchmark Performance", "ATTRIBUTION")
                metric_rows = [
                    (f"Total {period_lbl} Return", "total_return", "{:.2%}", "{:+.2%}"),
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
                report_p2_comp_df = comparison_df
                st.dataframe(comparison_df, hide_index=True, use_container_width=True)
                st.download_button(
                    "⬇️ Export Comparison (CSV)",
                    data=comparison_df.to_csv(index=False).encode("utf-8"),
                    file_name="portfolio_vs_benchmark.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

        # Exact Dynamic Portfolio Interpretation from presentation_project_2.py
        rel_perf = port["total_return"] - bench["total_return"]
        perf_label = "outperformed" if rel_perf > 0 else "underperformed"
        risk_label = "more volatile (riskier)" if port["ann_vol"] > bench["ann_vol"] else "less volatile (less risky)"
        eff_label = "higher" if port["sharpe"] > bench["sharpe"] else "lower"

        report_p2_text = (
            f"Over the selected {period_lbl} window, the {len(tickers)}-stock portfolio returned "
            f"{port['total_return']:.2%} versus {bench['total_return']:.2%} for {benchmark_ticker} "
            f"({perf_label} by {abs(rel_perf) * 100:.2f} percentage points). "
            f"The portfolio was {risk_label} than {benchmark_ticker} "
            f"({port['ann_vol']:.2%} vs. {bench['ann_vol']:.2%} annualized volatility). "
            f"With a Sharpe ratio of {port['sharpe']:.2f} compared to {bench['sharpe']:.2f} for {benchmark_ticker}, "
            f"the portfolio achieved {eff_label} risk-adjusted efficiency."
        )

        with st.container(border=True):
            panel_header("Portfolio Interpretation", "SUMMARY")
            st.markdown(
                f"""
                <div class="analyst-box">
                    Over the selected <strong>{period_lbl}</strong> window, the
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

# ==============================================================================
# TAB 3: PORTFOLIO-WIDE SIGNAL SCREENER & MARKET SHOCK SIMULATOR
# ==============================================================================
with tab3:
    if not portfolio_ready:
        st.warning("Configure valid portfolio holdings and a benchmark in the sidebar to run the screener and stress test.")
    else:
        # 1. Portfolio-Wide Signal Screener (runs Part 1 rules across all holdings + focus stock)
        with st.container(border=True):
            panel_header("Portfolio-Wide Technical Signal Screener", "CONNECTED ENGINE")
            st.caption(
                "Runs the exact Part 1 trend, 14-day RSI, 20-day volatility, and Buy/Hold/Sell rules across every holding in your portfolio."
            )

            screener_rows = []
            for sym in tickers:
                s_close = price_data[sym].dropna()
                if len(s_close) >= 51:
                    res = evaluate_technical_signal(s_close)
                    screener_rows.append(
                        {
                            "Ticker": sym,
                            "Weight": float(weights[sym]) * 100,
                            "Price": res["current_price"],
                            "1D Change": res["day_change_pct"],
                            "Trend": res["trend"],
                            "14D RSI": res["latest_rsi"],
                            "RSI State": res["rsi_status"],
                            "20D Ann. Vol": res["vol_20d_annualized"] * 100,
                            "Vol State": res["vol_status"],
                            "Signal": res["recommendation"],
                        }
                    )

            if screener_rows:
                scr_df = pd.DataFrame(screener_rows)
                buy_cnt = int((scr_df["Signal"] == "Buy").sum())
                hold_cnt = int((scr_df["Signal"] == "Hold").sum())
                sell_cnt = int((scr_df["Signal"] == "Sell").sum())

                sc_k1, sc_k2, sc_k3, sc_k4 = st.columns(4)
                sc_k1.metric("Holdings Scanned", f"{len(scr_df)}")
                sc_k2.metric("Buy Signals", f"{buy_cnt}")
                sc_k3.metric("Hold Signals", f"{hold_cnt}")
                sc_k4.metric("Sell Signals", f"{sell_cnt}")

                st.markdown("")
                st.dataframe(
                    scr_df,
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "Weight": st.column_config.ProgressColumn("Weight", format="%.1f%%", min_value=0, max_value=100),
                        "Price": st.column_config.NumberColumn("Price", format="$%.2f"),
                        "1D Change": st.column_config.NumberColumn("1D Chg", format="%+.2f%%"),
                        "14D RSI": st.column_config.NumberColumn("14D RSI", format="%.2f"),
                        "20D Ann. Vol": st.column_config.NumberColumn("20D Vol", format="%.2f%%"),
                    },
                )

                # Quick-Inspect Buttons
                st.caption("Click any holding below to jump straight to its full candlestick chart and news in Part 1:")
                jump_cols = st.columns(len(tickers))
                for i, sym in enumerate(tickers):
                    jump_cols[i].button(
                        f"Inspect {sym}",
                        key=f"scr_inspect_{sym}",
                        on_click=select_ticker,
                        args=(sym,),
                        use_container_width=True,
                    )

        # 2. Beta-Based Market Shock Simulator
        with st.container(border=True):
            panel_header(f"Market Shock Stress Simulator (Beta vs. {benchmark_ticker})", "WHAT-IF ENGINE")
            shock_pct = st.slider(
                f"Simulate an Instant Move in {benchmark_ticker} (%)",
                min_value=-25.0,
                max_value=25.0,
                value=-10.0,
                step=1.0,
            )

            bench_var = float(benchmark_rets.var())
            stock_betas = {
                t: float(stock_rets[t].cov(benchmark_rets) / bench_var) if bench_var > 0 else 1.0
                for t in tickers
            }

            shock_rows = []
            for t in tickers:
                beta_t = stock_betas[t]
                est_move_pct = beta_t * shock_pct
                alloc_dollars = float(weights[t]) * starting_capital
                dollar_impact = alloc_dollars * (est_move_pct / 100.0)
                shock_rows.append(
                    {
                        "Ticker": t,
                        "Weight (%)": float(weights[t]) * 100.0,
                        "Historical Beta": beta_t,
                        "Est. Stock Move (%)": est_move_pct,
                        "Est. Dollar P&L ($)": dollar_impact,
                    }
                )
            shock_df = pd.DataFrame(shock_rows)
            total_dollar_pnl = float(shock_df["Est. Dollar P&L ($)"].sum())
            total_port_pct = (total_dollar_pnl / starting_capital) * 100.0
            stressed_value = starting_capital + total_dollar_pnl

            sk1, sk2, sk3, sk4 = st.columns(4)
            sk1.metric(f"{benchmark_ticker} Shock", f"{shock_pct:+.1f}%")
            sk2.metric("Est. Portfolio Move", f"{total_port_pct:+.2f}%", delta=f"Port Beta {ext_risk['beta']:.2f}", delta_color="off")
            sk3.metric("Est. Dollar Impact", f"${total_dollar_pnl:+,.0f}")
            sk4.metric("Stressed Portfolio Value", f"${stressed_value:,.0f}")

            sh_c1, sh_c2 = st.columns([1.15, 1.05], gap="medium")
            with sh_c1:
                bar_colors = [ACCENT_EMERALD if v >= 0 else ACCENT_ROSE for v in shock_df["Est. Dollar P&L ($)"]]
                fig_shock = go.Figure(
                    data=[
                        go.Bar(
                            x=shock_df["Ticker"],
                            y=shock_df["Est. Dollar P&L ($)"],
                            marker_color=bar_colors,
                            hovertemplate="<b>%{x}</b><br>Est. P&L: $%{y:+,.0f}<extra></extra>",
                        )
                    ]
                )
                apply_chart_theme(fig_shock, height=300, yaxis_title="Est. Impact ($)")
                fig_shock.update_yaxes(tickprefix="$", tickformat="+,.0f", side="right")
                st.plotly_chart(fig_shock, use_container_width=True, theme=None)

            with sh_c2:
                st.dataframe(
                    shock_df,
                    hide_index=True,
                    use_container_width=True,
                    column_config={
                        "Weight (%)": st.column_config.NumberColumn(format="%.1f%%"),
                        "Historical Beta": st.column_config.NumberColumn(format="%.2f"),
                        "Est. Stock Move (%)": st.column_config.NumberColumn(format="%+.2f%%"),
                        "Est. Dollar P&L ($)": st.column_config.NumberColumn(format="$%+,.0f"),
                    },
                )

# --- Sidebar One-Click Executive HTML Report Export ---
with st.sidebar:
    st.divider()
    st.markdown("#### 📄 Export Report")
    html_report = build_html_report(
        stock_ticker=stock_ticker or "N/A",
        p1_summary_df=report_p1_df,
        p1_interpretation=report_p1_text or "No single-stock summary available.",
        p2_holdings_df=report_p2_holdings_df,
        p2_comp_df=report_p2_comp_df,
        p2_interpretation=report_p2_text or "No portfolio summary available.",
        generated_at=st.session_state.last_refresh,
    )
    st.download_button(
        "⬇️ Download Executive Report (HTML)",
        data=html_report.encode("utf-8"),
        file_name=f"pulse_quant_report_{(stock_ticker or 'report').lower()}.html",
        mime="text/html",
        use_container_width=True,
        help="Open in your browser and press Ctrl+P to save as PDF.",
    )

# --- End of app.py ---

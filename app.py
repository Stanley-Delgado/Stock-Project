from datetime import datetime, timedelta, timezone
import html
try:
    from zoneinfo import ZoneInfo
    MN_TZ = ZoneInfo("America/Chicago")
except Exception:
    MN_TZ = timezone(timedelta(hours=-6), name="CST")


def now_mn() -> datetime:
    return datetime.now(MN_TZ)


def format_mn_clock(dt: datetime = None) -> str:
    target = dt or now_mn()
    return target.strftime("%m/%d/%Y · %I:%M:%S %p %Z")


def format_mn_clock_compact(dt: datetime = None) -> str:
    target = dt or now_mn()
    return target.strftime("%m/%d/%Y %I:%M %p")


def now_mn_str() -> str:
    return format_mn_clock(now_mn())


def get_shared_mn_time(force_refresh: bool = False) -> str:
    if force_refresh or "shared_mn_dt" not in st.session_state or st.session_state["shared_mn_dt"] is None:
        dt = now_mn()
        st.session_state["shared_mn_dt"] = dt
        st.session_state["shared_mn_time"] = format_mn_clock(dt)
    return st.session_state["shared_mn_time"]


def mn_clock_short() -> str:
    dt = st.session_state.get("shared_mn_dt") or now_mn()
    return format_mn_clock_compact(dt)


def mn_market_status_label() -> str:
    dt = now_mn()
    tz_abbr = dt.strftime("%Z") or "CST"
    if dt.weekday() >= 5:
        return f"● MARKET CLOSED ({tz_abbr})"
    mins = dt.hour * 60 + dt.minute
    # NYSE/Nasdaq regular hours in Minnesota Central Time: 8:30 AM – 3:00 PM CT
    if 8 * 60 + 30 <= mins < 15 * 60:
        return f"● MARKET OPEN ({tz_abbr})"
    if 3 * 60 <= mins < 8 * 60 + 30:
        return f"● PRE-MARKET ({tz_abbr})"
    if 15 * 60 <= mins < 19 * 60:
        return f"● AFTER-HOURS ({tz_abbr})"
    return f"● MARKET CLOSED ({tz_abbr})" 
import json
import os
import random
import re
import time
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import streamlit.components.v1 as components
import yfinance as yf

try:
    from scipy.optimize import minimize
    HAS_SCIPY = True
except ImportError:
    HAS_SCIPY = False

# --- Page Configuration ---
st.set_page_config(
    page_title="BisonPulse // NDSU Equity & Portfolio Workstation",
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

STOCK_TIMEFRAMES = ["1D", "5D", "1M", "3M", "6M", "YTD", "1Y", "2Y"]
PORTFOLIO_TIMEFRAMES = ["1D", "5D", "1M", "3M", "6M", "YTD", "1Y", "2Y", "3Y"]
ASSET_CLASS_TIMEFRAMES = ["5D", "1M", "3M", "6M", "YTD", "1Y", "2Y", "3Y"]

NAV_VIEWS = [
    ("overview", "📋 Summary Overview & Filings"),
    ("part1", "📈 Part 1 · Technicals"),
    ("part2", "💼 Part 2 · Portfolio"),
    ("assets", "🌍 Asset Classes"),
    ("screener", "🔍 Screener & Stress"),
    ("pulse_ai", "🤖 PULSE AI"),
]

ASSET_CLASS_PROXIES = {
    "US Large-Cap (S&P 500)": {"ticker": "SPY", "category": "Equities", "color": "#38BDF8"},
    "US Tech (Nasdaq-100)": {"ticker": "QQQ", "category": "Equities", "color": "#A855F7"},
    "US Small-Cap (Russell 2000)": {"ticker": "IWM", "category": "Equities", "color": "#06B6D4"},
    "International Equities": {"ticker": "VXUS", "category": "Equities", "color": "#818CF8"},
    "US Aggregate Bonds": {"ticker": "AGG", "category": "Fixed Income", "color": "#94A3B8"},
    "20+ Yr US Treasuries": {"ticker": "TLT", "category": "Fixed Income", "color": "#64748B"},
    "US Real Estate (REITs)": {"ticker": "VNQ", "category": "Real Assets", "color": "#F59E0B"},
    "Gold": {"ticker": "GLD", "category": "Commodities", "color": "#FACC15"},
    "Broad Commodities": {"ticker": "DBC", "category": "Commodities", "color": "#FB923C"},
    "Bitcoin (Crypto)": {"ticker": "BTC-USD", "category": "Digital Assets", "color": "#EC4899"},
}

TAPE_ROTATION_POOL = [
    # Mega-Cap Tech, AI & Semiconductors
    "NVDA", "AAPL", "MSFT", "AMZN", "GOOGL", "META", "TSLA", "AVGO", "AMD", "MU",
    "ORCL", "CRM", "NFLX", "PLTR", "CRWD", "PANW", "SNOW", "ARM", "INTC", "QCOM",
    "TXN", "ADBE", "NOW", "INTU", "CSCO", "IBM", "DELL", "HPE", "MRVL", "ANET",
    "KLAC", "LRCX", "AMAT", "ASML", "TSM", "STX", "WDC", "SNDK", "FTNT", "SMCI",
    "NET", "DDOG", "MDB", "ZS", "OKTA", "TWLO", "APP", "NTAP", "FFIV", "LITE",
    "MPWR", "ADI", "NXPI", "ON", "MCHP", "JBL", "IONQ", "MSTR", "ZETA", "APLD",
    # Financials & Fintech
    "JPM", "GS", "BAC", "MS", "WFC", "C", "V", "MA", "AXP", "BLK",
    "SCHW", "PYPL", "COIN", "SOFI", "HOOD", "NU", "XYZ", "BRK-B", "SPGI", "ICE",
    "CME", "CBOE", "CPAY", "USB", "PNC", "CB", "PGR", "TRV", "MMC", "AON",
    # Healthcare & Biotech
    "MRNA", "LLY", "UNH", "JNJ", "ABBV", "PFE", "MRK", "AMGN", "TMO", "DHR",
    "ISRG", "GILD", "VRTX", "REGN", "BIIB", "BMY", "CRL", "HUM", "VTRS", "ILMN",
    "CNC", "DGX", "LH", "BSX",
    # Consumer, Media & Retail
    "COST", "WMT", "TGT", "HD", "LOW", "BBY", "NKE", "MCD", "SBUX", "CMG",
    "DIS", "SPOT", "SHOP", "ROKU", "DKNG", "RBLX", "U", "TTWO", "RDDT", "LYV",
    "UBER", "ABNB", "BKNG", "MAR", "HLT", "WYNN", "KO", "PEP", "PG", "SN",
    "LULU", "F", "GM", "RIVN", "GRAB",
    # Industrials, Energy, Materials & Utilities
    "XOM", "CVX", "COP", "MPC", "VLO", "PSX", "TRGP", "SLB", "EOG", "OXY",
    "APA", "CAT", "DE", "BA", "GE", "GEV", "HON", "LMT", "RTX", "PWR",
    "BE", "GNRC", "UPS", "FDX", "DAL", "UAL", "AAL", "NUE", "FCX", "NEM",
    "CF", "LIN", "CRH", "SWK", "NEE", "SO", "DUK", "HST", "BIP", "T",
    "VZ", "TMUS", "CMCSA", "PLUG",
    # Major Market & Sector ETFs
    "SPY", "QQQ", "IWM", "DIA", "VOO", "VTI", "TLT", "GLD", "SLV", "SMH",
    "XLK", "XLF", "XLE", "XLV", "ARKK",
]


def get_full_tape_pool() -> list:
    """Return an unbounded pool combining default tickers plus any custom session tickers."""
    extra = []
    try:
        custom = st.session_state.get("tape_custom_tickers") or []
        for sym in custom:
            s = str(sym).strip().upper()
            if s:
                extra.append(s)
    except Exception:
        pass
    return list(dict.fromkeys(TAPE_ROTATION_POOL + extra))

# --- Session State Initialization ---
if "entered_app" not in st.session_state:
    st.session_state.entered_app = False
if "launch_anim_pending" not in st.session_state:
    st.session_state.launch_anim_pending = False
if "active_ticker" not in st.session_state:
    st.session_state.active_ticker = "NVDA"
if "sidebar_ticker_input" not in st.session_state:
    st.session_state.sidebar_ticker_input = "NVDA"
if "main_ticker_input" not in st.session_state:
    st.session_state.main_ticker_input = "NVDA"
if "stock_timeframe" not in st.session_state:
    st.session_state.stock_timeframe = "6M"
if "tv_inline_tf_sel" not in st.session_state:
    st.session_state.tv_inline_tf_sel = st.session_state.stock_timeframe
if "tv_chart_style" not in st.session_state:
    st.session_state.tv_chart_style = "Candlestick"
if "tv_inline_style_sel" not in st.session_state:
    st.session_state.tv_inline_style_sel = st.session_state.tv_chart_style
if "overview_timeframe" not in st.session_state:
    st.session_state.overview_timeframe = "6M"
if "portfolio_timeframe" not in st.session_state:
    st.session_state.portfolio_timeframe = "1Y"
if "sidebar_portfolio_tf_sel" not in st.session_state:
    st.session_state.sidebar_portfolio_tf_sel = st.session_state.portfolio_timeframe
if "asset_class_timeframe" not in st.session_state:
    st.session_state.asset_class_timeframe = "1Y"
if "holdings_df" not in st.session_state:
    st.session_state.holdings_df = pd.DataFrame(
        {"Ticker": list(DEFAULT_PORTFOLIO.keys()), "Weight": list(DEFAULT_PORTFOLIO.values())}
    )
if "holdings_editor_ver" not in st.session_state:
    st.session_state.holdings_editor_ver = 0
if "pinned_tickers" not in st.session_state:
    st.session_state.pinned_tickers = []
if "global_search_query" not in st.session_state:
    st.session_state.global_search_query = ""
if "active_nav" not in st.session_state:
    st.session_state.active_nav = "part1"
if "nav_history" not in st.session_state:
    st.session_state.nav_history = []
if "tv_replay_bars" not in st.session_state:
    st.session_state.tv_replay_bars = 0
if "tv_alert_price" not in st.session_state:
    st.session_state.tv_alert_price = None
if "tv_trendline_enabled" not in st.session_state:
    st.session_state.tv_trendline_enabled = True
if "tv_custom_ma_len" not in st.session_state:
    st.session_state.tv_custom_ma_len = 20
if "tv_show_custom_ma" not in st.session_state:
    st.session_state.tv_show_custom_ma = False
if "tv_edit_mode" not in st.session_state:
    st.session_state.tv_edit_mode = False
if "stock_drilldown_active" not in st.session_state:
    st.session_state.stock_drilldown_active = False
if "last_refresh" not in st.session_state:
    st.session_state.last_refresh = now_mn_str()
if "report_cache" not in st.session_state:
    st.session_state.report_cache = {}
if "pulse_ai_messages" not in st.session_state:
    st.session_state.pulse_ai_messages = [
        {
            "role": "assistant",
            "content": (
                "👋 Welcome to **PULSE AI** — your live BisonPulse financial & portfolio copilot.\n\n"
                "Ask me anything about **any stock ticker**, **technical Buy/Hold/Sell signals**, **your portfolio performance vs. SPY**, "
                "**Max Sharpe / Lowest Variance weights**, **CAPM Beta & Alpha**, **market crash stress tests**, **financial statements & SEC 10-K filings**, "
                "or **side-by-side stock comparisons** (e.g., *\"Compare AAPL vs NVDA\"* or *\"What happens if SPY drops 15%?\"*)."
            ),
            "badge": "PULSE AI QUANT ENGINE",
        }
    ]
if "pulse_ai_pending_prompt" not in st.session_state:
    st.session_state.pulse_ai_pending_prompt = None
if "pulse_ai_provider" not in st.session_state:
    st.session_state.pulse_ai_provider = "Built-in PULSE Quant Engine (No API Key)"
if "pulse_ai_api_key" not in st.session_state:
    _env_gem = os.environ.get("GEMINI_API_KEY", "")
    _env_oai = os.environ.get("OPENAI_API_KEY", "")
    try:
        if not _env_gem and "GEMINI_API_KEY" in st.secrets:
            _env_gem = str(st.secrets["GEMINI_API_KEY"])
        if not _env_oai and "OPENAI_API_KEY" in st.secrets:
            _env_oai = str(st.secrets["OPENAI_API_KEY"])
    except Exception:
        pass
    if _env_gem:
        st.session_state.pulse_ai_provider = "Google Gemini API (Live LLM + BisonPulse Data)"
        st.session_state.pulse_ai_api_key = _env_gem
    elif _env_oai:
        st.session_state.pulse_ai_provider = "OpenAI API (Live LLM + BisonPulse Data)"
        st.session_state.pulse_ai_api_key = _env_oai
    else:
        st.session_state.pulse_ai_api_key = ""

# Handle clicks on Home logo (?home=1) or spinning ticker tape links (?ticker=SYM&view=overview)
try:
    qp_entered = st.query_params.get("entered")
    if isinstance(qp_entered, list):
        qp_entered = qp_entered[0] if qp_entered else None
    if qp_entered:
        st.session_state.entered_app = True
        st.session_state.launch_anim_pending = False
    qp_home = st.query_params.get("home")
    qp_ticker = st.query_params.get("ticker")
    qp_view = st.query_params.get("view")
    qp_from_nav = st.query_params.get("from_nav")
    qp_from_ticker = st.query_params.get("from_ticker")

    for var_name in ("qp_home", "qp_ticker", "qp_view", "qp_from_nav", "qp_from_ticker"):
        val = locals()[var_name]
        if isinstance(val, list):
            locals()[var_name] = val[0] if val else None

    if isinstance(qp_home, list):
        qp_home = qp_home[0] if qp_home else None
    if isinstance(qp_ticker, list):
        qp_ticker = qp_ticker[0] if qp_ticker else None
    if isinstance(qp_view, list):
        qp_view = qp_view[0] if qp_view else None
    if isinstance(qp_from_nav, list):
        qp_from_nav = qp_from_nav[0] if qp_from_nav else None
    if isinstance(qp_from_ticker, list):
        qp_from_ticker = qp_from_ticker[0] if qp_from_ticker else None

    if qp_home:
        st.session_state.entered_app = False
        st.session_state.launch_anim_pending = False
        st.session_state.active_nav = "part1"
        st.session_state.active_ticker = "NVDA"
        st.session_state.sidebar_ticker_input = "NVDA"
        st.session_state.main_ticker_input = "NVDA"
        st.session_state.stock_timeframe = "6M"
        st.session_state.tv_inline_tf_sel = "6M"
        st.session_state.overview_timeframe = "6M"
        st.session_state.global_search_query = ""
        st.session_state.nav_history = []
        st.session_state.stock_drilldown_active = False
        st.query_params.clear()
    elif qp_ticker:
        # Clicking a spinning ticker means the user is already inside BisonPulse
        st.session_state.entered_app = True
        st.session_state.launch_anim_pending = False
        prev_nav = str(qp_from_nav).strip() if qp_from_nav in ("overview", "part1", "part2", "assets", "screener", "pulse_ai") else st.session_state.active_nav
        prev_tk = str(qp_from_ticker).strip().upper() if qp_from_ticker else st.session_state.active_ticker
        cleaned_qp = str(qp_ticker).strip().upper()
        if cleaned_qp:
            if (prev_nav, prev_tk) != (qp_view or "overview", cleaned_qp):
                st.session_state.nav_history.append((prev_nav, prev_tk))
                st.session_state.nav_history = st.session_state.nav_history[-20:]
            st.session_state.active_ticker = cleaned_qp
            st.session_state.sidebar_ticker_input = cleaned_qp
            st.session_state.main_ticker_input = cleaned_qp
            st.session_state.stock_drilldown_active = True
        if qp_view in ("overview", "part1", "part2", "assets", "screener", "pulse_ai"):
            st.session_state.active_nav = qp_view
        st.query_params.clear()
except Exception:
    pass


TAPE_BATCH_SIZE = 24
TAPE_CYCLE_SECONDS = 45.0


def _build_shuffled_ring(seed: int) -> list:
    rng = random.Random(seed)
    order = list(get_full_tape_pool())
    rng.shuffle(order)
    return order


def get_tape_batch(cycle_idx: int = 1, count: int = TAPE_BATCH_SIZE) -> list:
    """Return a distinct batch of stocks from a shuffled cycle ring, reshuffling on wrap-around."""
    ring = st.session_state.get("tape_ring_order")
    if not ring:
        ring = _build_shuffled_ring(101)
        st.session_state.tape_ring_order = ring
    pos = int(st.session_state.get("tape_ring_pos", 0))
    n = len(ring)
    if n == 0:
        return []
    if pos + count <= n:
        batch = ring[pos : pos + count]
        next_pos = pos + count
    else:
        batch = ring[pos:]
        next_ring = _build_shuffled_ring(int(st.session_state.get("tape_rotation_num", 1)) * 997 + 13)
        st.session_state.tape_ring_order = next_ring
        rem = count - len(batch)
        # Avoid repeating tickers already in `batch` on the wrap-around slice
        extra = [t for t in next_ring if t not in batch][:rem]
        batch = batch + extra
        next_pos = rem
    st.session_state.tape_next_pos = next_pos % max(1, len(st.session_state.tape_ring_order))
    return batch


if "tape_rotation_num" not in st.session_state:
    st.session_state.tape_rotation_num = 1
if "tape_ring_order" not in st.session_state:
    st.session_state.tape_ring_order = _build_shuffled_ring(101)
if "tape_ring_pos" not in st.session_state:
    st.session_state.tape_ring_pos = 0
if "tape_next_pos" not in st.session_state:
    st.session_state.tape_next_pos = 0
if "tape_extra_tickers" not in st.session_state:
    st.session_state.tape_extra_tickers = get_tape_batch(1, TAPE_BATCH_SIZE)
if "tape_last_rotate_ts" not in st.session_state:
    st.session_state.tape_last_rotate_ts = time.time()


def rotate_tape_now():
    st.session_state.tape_rotation_num += 1
    st.session_state.tape_ring_pos = int(st.session_state.get("tape_next_pos", 0))
    st.session_state.tape_extra_tickers = get_tape_batch(st.session_state.tape_rotation_num, TAPE_BATCH_SIZE)
    st.session_state.tape_last_rotate_ts = time.time()


def _push_history():
    current_state = (st.session_state.active_nav, st.session_state.active_ticker)
    hist = st.session_state.nav_history
    if not hist or hist[-1] != current_state:
        hist.append(current_state)
        st.session_state.nav_history = hist[-20:]


def set_nav(view_key: str):
    if view_key in [k for k, _ in NAV_VIEWS]:
        if view_key != st.session_state.active_nav:
            _push_history()
        st.session_state.active_nav = view_key
        st.session_state.stock_drilldown_active = False


def select_ticker(sym: str, clear_search: bool = False, target_nav: str = None):
    cleaned = sym.strip().upper()
    if cleaned:
        is_drilldown = bool(target_nav) or clear_search
        next_nav = target_nav if (target_nav in [k for k, _ in NAV_VIEWS]) else st.session_state.active_nav
        if is_drilldown and (next_nav, cleaned) != (st.session_state.active_nav, st.session_state.active_ticker):
            _push_history()
        st.session_state.active_ticker = cleaned
        st.session_state.sidebar_ticker_input = cleaned
        st.session_state.main_ticker_input = cleaned
        if clear_search:
            st.session_state.global_search_query = ""
        st.session_state.active_nav = next_nav
        if is_drilldown:
            st.session_state.stock_drilldown_active = True


def enter_bison_pulse():
    st.session_state.entered_app = True
    st.session_state.launch_anim_pending = True


def show_welcome_screen():
    st.session_state.entered_app = False
    st.session_state.launch_anim_pending = False


def go_home():
    st.session_state.entered_app = False
    st.session_state.launch_anim_pending = False
    st.session_state.active_nav = "part1"
    st.session_state.active_ticker = "NVDA"
    st.session_state.sidebar_ticker_input = "NVDA"
    st.session_state.main_ticker_input = "NVDA"
    st.session_state.stock_timeframe = "6M"
    st.session_state.tv_inline_tf_sel = "6M"
    st.session_state.overview_timeframe = "6M"
    st.session_state.global_search_query = ""
    st.session_state.nav_history = []
    st.session_state.stock_drilldown_active = False


def go_back():
    if st.session_state.nav_history:
        prev_nav, prev_ticker = st.session_state.nav_history.pop()
        st.session_state.active_nav = prev_nav
        if prev_ticker:
            st.session_state.active_ticker = prev_ticker
            st.session_state.sidebar_ticker_input = prev_ticker
            st.session_state.main_ticker_input = prev_ticker
    else:
        st.session_state.active_nav = "part1"
    st.session_state.stock_drilldown_active = False


def toggle_pin_ticker(sym: str):
    cleaned = sym.strip().upper()
    if not cleaned:
        return
    if cleaned in st.session_state.pinned_tickers:
        st.session_state.pinned_tickers = [t for t in st.session_state.pinned_tickers if t != cleaned]
    else:
        st.session_state.pinned_tickers = [cleaned] + [t for t in st.session_state.pinned_tickers if t != cleaned]


def on_sidebar_ticker_change():
    select_ticker(st.session_state.sidebar_ticker_input)


def on_main_ticker_change():
    select_ticker(st.session_state.main_ticker_input)


def set_stock_timeframe(tf: str):
    if tf in STOCK_TIMEFRAMES:
        st.session_state.stock_timeframe = tf
        st.session_state.tv_inline_tf_sel = tf


def on_tv_inline_tf_change():
    tf = st.session_state.get("tv_inline_tf_sel")
    if tf in STOCK_TIMEFRAMES:
        st.session_state.stock_timeframe = tf


def on_tv_inline_style_change():
    style = st.session_state.get("tv_inline_style_sel")
    if style in ("Candlestick", "Line"):
        st.session_state.tv_chart_style = style


def set_overview_timeframe(tf: str):
    if tf in STOCK_TIMEFRAMES:
        st.session_state.overview_timeframe = tf


def set_portfolio_timeframe(tf: str):
    if tf in PORTFOLIO_TIMEFRAMES:
        st.session_state.portfolio_timeframe = tf
        st.session_state.sidebar_portfolio_tf_sel = tf


def on_sidebar_portfolio_tf_change():
    tf = st.session_state.get("sidebar_portfolio_tf_sel")
    if tf in PORTFOLIO_TIMEFRAMES:
        st.session_state.portfolio_timeframe = tf


def set_asset_class_timeframe(tf: str):
    if tf in ASSET_CLASS_TIMEFRAMES:
        st.session_state.asset_class_timeframe = tf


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
        /* Keep the sidebar collapse/expand button clearly visible in dark blue */
        button[data-testid="stSidebarCollapseButton"],
        div[data-testid="collapsedControl"] button,
        button[kind="headerNoPadding"] {
            visibility: visible !important;
            background-color: #0D1B2E !important;
            border: 1px solid #1E3A5F !important;
            border-radius: 8px !important;
            color: #38BDF8 !important;
        }
        button[data-testid="stSidebarCollapseButton"] svg,
        div[data-testid="collapsedControl"] button svg,
        button[kind="headerNoPadding"] svg {
            fill: #38BDF8 !important;
            color: #38BDF8 !important;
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

        /* BisonPulse Welcome Gate & Launch Animation */
        @keyframes bp-pulse-glow {
            0%, 100% {
                box-shadow: 0 0 0 0 rgba(16, 185, 129, 0.35), 0 20px 50px -15px rgba(2, 6, 23, 0.75);
            }
            50% {
                box-shadow: 0 0 36px 4px rgba(245, 158, 11, 0.25), 0 22px 55px -12px rgba(16, 185, 129, 0.25);
            }
        }
        @keyframes bp-sweep {
            0% { transform: translateX(-120%) skewX(-18deg); opacity: 0; }
            25% { opacity: 0.75; }
            100% { transform: translateX(260%) skewX(-18deg); opacity: 0; }
        }
        @keyframes bp-fade-up {
            0% { opacity: 0; transform: translateY(18px) scale(0.985); }
            100% { opacity: 1; transform: translateY(0) scale(1); }
        }
        @keyframes bp-ring-spin {
            0% { transform: rotate(0deg); }
            100% { transform: rotate(360deg); }
        }
        .bp-welcome-hero {
            position: relative;
            overflow: hidden;
            text-align: center !important;
            background:
                radial-gradient(circle at 12% 18%, rgba(16, 185, 129, 0.22), transparent 42%),
                radial-gradient(circle at 88% 15%, rgba(245, 158, 11, 0.20), transparent 44%),
                linear-gradient(135deg, #06281E 0%, #0F172A 48%, #1E1B4B 100%);
            border: 1px solid rgba(52, 211, 153, 0.38);
            border-top: 4px solid #F59E0B;
            border-radius: 20px;
            padding: 2.3rem 2.2rem 2.0rem 2.2rem;
            margin-top: 0.6rem;
            margin-bottom: 1.25rem;
            animation: bp-fade-up 0.55s cubic-bezier(0.22, 1, 0.36, 1) both, bp-pulse-glow 4.5s ease-in-out infinite;
        }
        .bp-welcome-hero::after {
            content: "";
            position: absolute;
            top: -20%;
            left: -40%;
            width: 32%;
            height: 140%;
            background: linear-gradient(90deg, transparent, rgba(255, 255, 255, 0.08), transparent);
            animation: bp-sweep 6.5s ease-in-out infinite;
            pointer-events: none;
        }
        .bp-kicker {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            gap: 0.45rem;
            background: rgba(245, 158, 11, 0.16);
            color: #FBBF24;
            border: 1px solid rgba(251, 191, 36, 0.42);
            border-radius: 999px;
            padding: 0.26rem 0.85rem;
            margin: 0 auto;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            text-transform: uppercase;
        }
        .bp-welcome-title {
            font-size: 2.6rem;
            font-weight: 800;
            letter-spacing: -0.03em;
            line-height: 1.12;
            margin: 0.85rem auto 0.55rem auto !important;
            padding: 0 !important;
            text-align: center !important;
            color: #FFFFFF;
        }
        .bp-welcome-title span {
            background: linear-gradient(90deg, #34D399 0%, #FBBF24 55%, #38BDF8 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .bp-welcome-sub {
            color: #CBD5E1;
            font-size: 1.0rem;
            line-height: 1.62;
            max-width: 780px;
            margin: 0 auto !important;
            text-align: center !important;
        }
        .bp-feature-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 0.8rem;
            margin-top: 1.45rem;
        }
        .bp-feature-card {
            background: rgba(15, 23, 42, 0.78);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 12px;
            padding: 0.85rem 1rem;
            text-align: center !important;
        }
        .bp-feature-title {
            color: #F8FAFC;
            font-weight: 700;
            font-size: 0.88rem;
            margin-bottom: 0.25rem;
            text-align: center !important;
        }
        .bp-feature-desc {
            color: #94A3B8;
            font-size: 0.78rem;
            line-height: 1.45;
            text-align: center !important;
        }
        .bp-start-wrap button[kind="primary"],
        .bp-start-wrap button[data-testid="baseButton-primary"] {
            background: linear-gradient(90deg, #059669 0%, #10B981 48%, #D97706 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid #FBBF24 !important;
            border-radius: 12px !important;
            padding: 0.75rem 1.4rem !important;
            box-shadow: 0 8px 24px rgba(16, 185, 129, 0.35) !important;
            transition: transform 0.16s ease, box-shadow 0.16s ease !important;
        }
        .bp-start-wrap button[kind="primary"]:hover,
        .bp-start-wrap button[data-testid="baseButton-primary"]:hover {
            transform: translateY(-2px) scale(1.01) !important;
            box-shadow: 0 12px 30px rgba(245, 158, 11, 0.38) !important;
        }
        .bp-start-wrap button[kind="primary"] p,
        .bp-start-wrap button[data-testid="baseButton-primary"] p {
            font-size: 0.98rem !important;
            font-weight: 800 !important;
            letter-spacing: 0.03em;
        }
        /* Charging Bison Stampede Reveal Overlay */
        @keyframes bp-curtain-wipe {
            0%   { clip-path: inset(0 0 0 0%); opacity: 1; }
            8%   { clip-path: inset(0 0 0 0%); opacity: 1; }
            82%  { clip-path: inset(0 0 0 100%); opacity: 1; }
            100% { clip-path: inset(0 0 0 100%); opacity: 0; visibility: hidden; }
        }
        @keyframes bp-bison-charge {
            0%   { transform: translateX(-26vw) translateY(0px) scale(0.96); opacity: 0; }
            6%   { opacity: 1; }
            90%  { opacity: 1; }
            100% { transform: translateX(118vw) translateY(0px) scale(1.02); opacity: 0; }
        }
        @keyframes bp-bison-gallop {
            0%, 100% { transform: translateY(0px) rotate(-1.5deg); }
            50%      { transform: translateY(-11px) rotate(2.5deg); }
        }
        @keyframes bp-leg-front {
            0%, 100% { transform: rotate(22deg); }
            50%      { transform: rotate(-24deg); }
        }
        @keyframes bp-leg-back {
            0%, 100% { transform: rotate(-24deg); }
            50%      { transform: rotate(22deg); }
        }
        @keyframes bp-dust-puff {
            0%   { transform: translateX(0px) translateY(0px) scale(0.6); opacity: 0.75; }
            100% { transform: translateX(-75px) translateY(-16px) scale(1.7); opacity: 0; }
        }
        @keyframes bp-overlay-hide {
            0%, 95% { opacity: 1; visibility: visible; }
            100%    { opacity: 0; visibility: hidden; }
        }
        @keyframes bp-app-stampede-reveal {
            0%   { opacity: 0.25; transform: scale(0.992); }
            100% { opacity: 1; transform: scale(1); }
        }
        .bp-stampede-overlay {
            position: fixed;
            inset: 0;
            z-index: 999999;
            pointer-events: none;
            overflow: hidden;
            animation: bp-overlay-hide 5.65s ease-out forwards;
        }
        .bp-stampede-curtain {
            position: absolute;
            inset: 0;
            background:
                radial-gradient(circle at 22% 35%, rgba(16, 185, 129, 0.28), transparent 45%),
                radial-gradient(circle at 78% 65%, rgba(245, 158, 11, 0.22), transparent 45%),
                linear-gradient(135deg, #06281E 0%, #0B1120 55%, #0F172A 100%);
            border-left: 4px solid #FBBF24;
            box-shadow: -12px 0 42px rgba(245, 158, 11, 0.45);
            display: flex;
            flex-direction: column;
            align-items: center;
            justify-content: center;
            will-change: clip-path;
            animation: bp-curtain-wipe 5.5s linear forwards;
        }
        .bp-curtain-brand {
            font-family: 'Inter', sans-serif;
            font-size: 2.3rem;
            font-weight: 800;
            letter-spacing: 0.06em;
            background: linear-gradient(90deg, #34D399 0%, #FBBF24 55%, #38BDF8 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            text-transform: uppercase;
        }
        .bp-curtain-sub {
            margin-top: 0.45rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
            color: #93C5FD;
            letter-spacing: 0.14em;
            text-transform: uppercase;
        }
        .bp-bison-runner {
            position: absolute;
            top: 50%;
            left: 0;
            margin-top: -85px;
            display: flex;
            align-items: center;
            will-change: transform;
            filter: drop-shadow(0 0 22px rgba(251, 191, 36, 0.65)) drop-shadow(0 0 10px rgba(16, 185, 129, 0.55));
            animation: bp-bison-charge 5.5s linear forwards;
        }
        .bp-bison-svg-wrap {
            animation: bp-bison-gallop 0.58s ease-in-out infinite;
        }
        .bp-bison-leg-f {
            transform-box: fill-box;
            transform-origin: top center;
            animation: bp-leg-front 0.58s ease-in-out infinite;
        }
        .bp-bison-leg-b {
            transform-box: fill-box;
            transform-origin: top center;
            animation: bp-leg-back 0.58s ease-in-out infinite;
        }
        .bp-speed-trail {
            display: flex;
            flex-direction: column;
            gap: 10px;
            margin-right: -18px;
            align-items: flex-end;
        }
        .bp-streak {
            height: 4px;
            border-radius: 999px;
            background: linear-gradient(90deg, transparent, #34D399 55%, #FBBF24 100%);
        }
        .bp-dust-cloud {
            position: absolute;
            left: 48px;
            bottom: 12px;
            display: flex;
            gap: 8px;
        }
        .bp-dust-dot {
            width: 14px;
            height: 14px;
            border-radius: 50%;
            background: radial-gradient(circle, rgba(251, 191, 36, 0.8), rgba(16, 185, 129, 0.25), transparent);
            animation: bp-dust-puff 0.85s ease-out infinite;
        }
        .bp-dust-dot:nth-child(2) { width: 10px; height: 10px; animation-delay: 0.28s; }
        .bp-dust-dot:nth-child(3) { width: 16px; height: 16px; animation-delay: 0.52s; }
        .bp-app-enter {
            animation: bp-app-stampede-reveal 2.4s ease-out both;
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
            background: linear-gradient(90deg, #059669, #10B981, #D97706);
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

        /* Live Scrolling & Rotating Market Ticker Tape (moves right-to-left) */
        @keyframes bp-slide-right-to-left {
            0% { transform: translateX(0%); }
            100% { transform: translateX(-50%); }
        }
        .pulse-tape-shell {
            background-color: rgba(15, 23, 42, 0.94);
            border: 1px solid #1E293B;
            border-radius: 10px;
            padding: 0.42rem 0.75rem;
            display: flex;
            align-items: center;
            gap: 0.75rem;
            overflow: hidden;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
        }
        .tape-live-badge {
            flex-shrink: 0;
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
            background: rgba(16, 185, 129, 0.16);
            color: #34D399;
            border: 1px solid rgba(52, 211, 153, 0.35);
            border-radius: 999px;
            padding: 0.14rem 0.6rem;
            font-size: 0.69rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            white-space: nowrap;
        }
        .pulse-tape-viewport {
            flex: 1;
            overflow: hidden;
            position: relative;
            mask-image: linear-gradient(to right, transparent, #000 2%, #000 98%, transparent);
            -webkit-mask-image: linear-gradient(to right, transparent, #000 2%, #000 98%, transparent);
        }
        .pulse-tape-viewport:hover .pulse-tape-track {
            animation-play-state: paused;
        }
        .pulse-tape-track {
            display: inline-flex;
            align-items: center;
            width: max-content;
            animation: bp-slide-right-to-left 72s linear infinite;
            will-change: transform;
        }
        .tape-group {
            display: inline-flex;
            align-items: center;
            gap: 1.1rem;
            padding-right: 0.75rem;
        }
        .tape-link {
            text-decoration: none !important;
            display: inline-flex;
            align-items: center;
            padding: 0.16rem 0.48rem;
            border-radius: 7px;
            transition: background 0.15s ease, box-shadow 0.15s ease, transform 0.15s ease;
            cursor: pointer;
        }
        .tape-link:hover {
            background: rgba(56, 189, 248, 0.18);
            box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.55);
            transform: translateY(-1px);
        }
        .tape-item {
            display: inline-flex;
            align-items: center;
            gap: 0.42rem;
            white-space: nowrap;
        }
        .tape-sep {
            color: #26354F;
            user-select: none;
        }
        .tape-sym { color: #8B9CE8; font-weight: 700; }
        .tape-sym-core { color: #5BA4CF; font-weight: 700; }
        .tape-px { color: #A5B4C6; font-weight: 600; }
        .tape-up { color: #4BA388; font-weight: 600; }
        .tape-dn { color: #C97A87; font-weight: 600; }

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
        div[data-testid="stMetricDelta"],
        [data-testid="stMetricDelta"] {
            background-color: #0D1B2E !important;
            background: #0D1B2E !important;
            border: 1px solid #1E3A5F !important;
            border-radius: 999px !important;
            padding: 0.16rem 0.62rem !important;
            color: #7DD3FC !important;
            width: fit-content !important;
        }
        div[data-testid="stMetricDelta"] > div,
        [data-testid="stMetricDelta"] > div {
            background-color: transparent !important;
            background: transparent !important;
            border: none !important;
            padding: 0 !important;
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 0.74rem !important;
            font-weight: 600 !important;
            color: #7DD3FC !important;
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

        /* High-Contrast Gradient Pill Tabs (overrides Streamlit light-mode inner <p> text) */
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.45rem;
            background-color: #0F172A;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 0.32rem;
        }
        .stTabs [data-baseweb="tab-highlight"],
        .stTabs [data-baseweb="tab-border"] {
            display: none !important;
        }
        .stTabs [data-baseweb="tab"] {
            background-color: #162033 !important;
            color: #E2E8F0 !important;
            border-radius: 9px !important;
            padding: 0.5rem 1.05rem !important;
            font-size: 0.83rem !important;
            font-weight: 600 !important;
            border: 1px solid #26354F !important;
            transition: all 0.15s ease;
        }
        .stTabs [data-baseweb="tab"] p,
        .stTabs [data-baseweb="tab"] span,
        .stTabs [data-baseweb="tab"] div {
            color: #E2E8F0 !important;
            font-weight: 600 !important;
        }
        .stTabs [data-baseweb="tab"]:hover {
            background-color: #1E293B !important;
            border-color: #38BDF8 !important;
        }
        .stTabs [data-baseweb="tab"]:hover p,
        .stTabs [data-baseweb="tab"]:hover span {
            color: #FFFFFF !important;
        }
        .stTabs [aria-selected="true"] {
            background: linear-gradient(90deg, #0284C7 0%, #7C3AED 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid #38BDF8 !important;
            box-shadow: 0 2px 12px rgba(124, 58, 237, 0.4);
        }
        .stTabs [aria-selected="true"] p,
        .stTabs [aria-selected="true"] span,
        .stTabs [aria-selected="true"] div {
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }

        /* Crisp Dark-Mode Checkboxes, Toggles, Widget Labels & Captions */
        div[data-testid="stCheckbox"] label,
        div[data-testid="stCheckbox"] label p,
        div[data-testid="stCheckbox"] span,
        div[data-testid="stToggle"] label,
        div[data-testid="stToggle"] label p,
        div[data-testid="stToggle"] span,
        div[data-testid="stWidgetLabel"] label,
        div[data-testid="stWidgetLabel"] p,
        div[data-testid="stRadio"] label p,
        section[data-testid="stSidebar"] label,
        section[data-testid="stSidebar"] p {
            color: #F1F5F9 !important;
        }
        div[data-testid="stCaptionContainer"],
        div[data-testid="stCaptionContainer"] p {
            color: #94A3B8 !important;
        }
        div[data-testid="stMarkdownContainer"] p,
        div[data-testid="stMarkdownContainer"] li {
            color: #E2E8F0;
        }

        /* Dark-Mode Buttons (Watchlist, Timeframes, Presets, Downloads) */
        .stButton button[kind="secondary"],
        .stButton button[data-testid="baseButton-secondary"],
        .stDownloadButton button {
            background-color: #0D1B2E !important;
            color: #93C5FD !important;
            border: 1px solid #334155 !important;
            border-radius: 9px !important;
            transition: all 0.15s ease;
        }
        .stButton button[kind="secondary"] p,
        .stButton button[data-testid="baseButton-secondary"] p,
        .stDownloadButton button p {
            color: #93C5FD !important;
            font-weight: 600 !important;
        }
        .stButton button[kind="secondary"]:hover,
        .stButton button[data-testid="baseButton-secondary"]:hover,
        .stDownloadButton button:hover {
            background-color: #1E293B !important;
            border-color: #38BDF8 !important;
            color: #FFFFFF !important;
        }
        .stButton button[kind="primary"],
        .stButton button[data-testid="baseButton-primary"] {
            background: linear-gradient(90deg, #0284C7 0%, #7C3AED 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid #38BDF8 !important;
            border-radius: 9px !important;
        }
        .stButton button[kind="primary"] p,
        .stButton button[data-testid="baseButton-primary"] p {
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }

        /* Global Streamlit Dark-Blue Theme Variables (eliminates Light Mode white bleed) */
        :root,
        .stApp,
        [data-testid="stAppViewContainer"],
        section[data-testid="stSidebar"] {
            --background-color: #0B1120;
            --secondary-background-color: #0D1B2E;
            --text-color: #E0F2FE;
            --st-background-color: #0B1120;
            --st-secondary-background-color: #0D1B2E;
            --st-text-color: #E0F2FE;
            --st-border-color: #1E3A5F;
            --code-background-color: #162B47;
            --st-code-background-color: #162B47;
        }

        /* Calm Blue Dark-Mode Inputs, Selectboxes, Multiselect, Dropdown Menus, Radio, Alerts & Expanders */
        html body div[data-baseweb="input"],
        html body div[data-baseweb="input"] > div,
        html body div[data-baseweb="base-input"],
        html body div[data-baseweb="base-input"] > div,
        html body div[data-testid="stTextInput"] > div > div,
        html body div[data-testid="stNumberInput"] > div > div,
        html body div[data-testid="stNumberInput"] button,
        html body div[data-testid="stNumberInputStepDown"],
        html body div[data-testid="stNumberInputStepUp"] {
            background-color: #0D1B2E !important;
            background: #0D1B2E !important;
            border-color: #1E3A5F !important;
            border-radius: 8px !important;
            color: #E0F2FE !important;
        }
        /* Selectbox & Multiselect: paint EVERY control layer dark blue so Streamlit Light Mode cannot bleed white */
        html body [data-testid="stSelectbox"] > div,
        html body [data-testid="stSelectbox"] > div > div,
        html body [data-testid="stSelectbox"] [data-baseweb="select"],
        html body [data-testid="stSelectbox"] [data-baseweb="select"] > div,
        html body [data-testid="stSelectbox"] [data-baseweb="select"] > div > div,
        html body [data-testid="stMultiSelect"] > div,
        html body [data-testid="stMultiSelect"] > div > div,
        html body [data-testid="stMultiSelect"] [data-baseweb="select"],
        html body [data-testid="stMultiSelect"] [data-baseweb="select"] > div,
        html body [data-testid="stMultiSelect"] [data-baseweb="select"] > div > div,
        html body div[data-baseweb="select"],
        html body div[data-baseweb="select"] > div,
        html body div[data-baseweb="select"] > div > div {
            background-color: #0D1B2E !important;
            background: #0D1B2E !important;
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
            border-radius: 8px !important;
        }
        html body [data-testid="stSelectbox"] [data-baseweb="select"] > div:first-child,
        html body [data-testid="stMultiSelect"] [data-baseweb="select"] > div:first-child,
        html body div[data-baseweb="select"] > div:first-child {
            border: 1px solid #1E3A5F !important;
        }
        html body [data-testid="stSelectbox"] > div,
        html body [data-testid="stMultiSelect"] > div {
            border: none !important;
            background: transparent !important;
        }
        html body [data-testid="stSelectbox"] input,
        html body [data-testid="stMultiSelect"] input,
        html body div[data-baseweb="select"] input,
        html body div[data-baseweb="select"] span,
        html body [data-testid="stSelectbox"] [role="combobox"],
        html body [data-testid="stMultiSelect"] [role="combobox"] {
            background-color: transparent !important;
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
            opacity: 1 !important;
            caret-color: #38BDF8 !important;
        }
        html body div[data-baseweb="input"] input,
        html body div[data-baseweb="base-input"] input,
        html body div[data-testid="stTextInput"] input,
        html body div[data-testid="stNumberInput"] input,
        html body div[data-testid="stNumberInput"] button {
            background-color: #0D1B2E !important;
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
            opacity: 1 !important;
            caret-color: #38BDF8 !important;
        }
        html body div[data-baseweb="input"] input::placeholder,
        html body div[data-baseweb="base-input"] input::placeholder,
        html body [data-testid="stSelectbox"] input::placeholder,
        html body [data-testid="stMultiSelect"] input::placeholder {
            color: #60A5FA !important;
            -webkit-text-fill-color: #60A5FA !important;
        }
        /* Crisp sky-blue icons without filling invisible SVG bounding boxes into solid squares */
        html body [data-testid="stSelectbox"] svg,
        html body [data-testid="stMultiSelect"] svg,
        html body div[data-baseweb="select"] svg,
        html body div[data-testid="stNumberInput"] button svg {
            color: #38BDF8 !important;
            fill: #38BDF8 !important;
            background: transparent !important;
        }
        html body [data-testid="stSelectbox"] svg path[fill="none"],
        html body [data-testid="stMultiSelect"] svg path[fill="none"],
        html body div[data-baseweb="select"] svg path[fill="none"] {
            fill: none !important;
            stroke: none !important;
        }

        /* Multiselect Tag Chips (Sleek Dark Blue with Bright Sky Border) */
        html body [data-testid="stMultiSelect"] span[data-baseweb="tag"],
        html body span[data-baseweb="tag"] {
            background-color: #163052 !important;
            background: #163052 !important;
            border: 1px solid #38BDF8 !important;
            border-radius: 6px !important;
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
        }
        html body [data-testid="stMultiSelect"] span[data-baseweb="tag"] span,
        html body span[data-baseweb="tag"] span {
            background-color: transparent !important;
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
        }
        html body [data-testid="stMultiSelect"] span[data-baseweb="tag"] svg,
        html body span[data-baseweb="tag"] svg {
            color: #93C5FD !important;
            fill: #93C5FD !important;
        }

        /* Dropdown Popover Option List (High-Contrast Bright Text on Dark Navy) */
        html body div[data-baseweb="popover"],
        html body div[data-baseweb="popover"] > div,
        html body ul[data-baseweb="menu"],
        html body ul[data-testid="stSelectboxVirtualDropdown"],
        html body div[data-testid="stSelectboxVirtualDropdown"],
        html body div[data-baseweb="popover"] ul,
        html body div[data-baseweb="menu"],
        html body div[role="listbox"],
        html body ul[role="listbox"],
        html body div[role="listbox"] ul {
            background-color: #0D1B2E !important;
            border-color: #38BDF8 !important;
            color: #F8FAFC !important;
            -webkit-text-fill-color: #F8FAFC !important;
        }
        html body ul[data-testid="stSelectboxVirtualDropdown"],
        html body ul[data-baseweb="menu"],
        html body ul[role="listbox"] {
            border: 1px solid #38BDF8 !important;
            border-radius: 10px !important;
            padding: 4px !important;
        }
        html body li[role="option"],
        html body ul[data-baseweb="menu"] li,
        html body ul[data-testid="stSelectboxVirtualDropdown"] li,
        html body div[role="listbox"] li,
        html body ul[role="listbox"] li {
            background-color: #0D1B2E !important;
            color: #F1F5F9 !important;
            -webkit-text-fill-color: #F1F5F9 !important;
            border-radius: 6px !important;
            opacity: 1 !important;
        }
        html body li[role="option"] *,
        html body ul[data-baseweb="menu"] li *,
        html body ul[data-testid="stSelectboxVirtualDropdown"] li *,
        html body div[role="listbox"] li *,
        html body ul[role="listbox"] li *,
        html body div[data-baseweb="popover"] li,
        html body div[data-baseweb="popover"] li * {
            background-color: transparent !important;
            color: #F1F5F9 !important;
            -webkit-text-fill-color: #F1F5F9 !important;
            font-weight: 500 !important;
            opacity: 1 !important;
        }
        html body li[role="option"]:hover,
        html body li[role="option"][aria-selected="true"],
        html body li[role="option"][data-highlighted="true"],
        html body ul[data-baseweb="menu"] li:hover,
        html body ul[data-testid="stSelectboxVirtualDropdown"] li:hover,
        html body ul[data-testid="stSelectboxVirtualDropdown"] li[aria-selected="true"],
        html body div[role="listbox"] li:hover,
        html body ul[role="listbox"] li:hover {
            background-color: #1E3A5F !important;
            color: #FFFFFF !important;
            -webkit-text-fill-color: #FFFFFF !important;
        }
        html body li[role="option"]:hover *,
        html body li[role="option"][aria-selected="true"] *,
        html body li[role="option"][data-highlighted="true"] *,
        html body ul[data-baseweb="menu"] li:hover *,
        html body ul[data-testid="stSelectboxVirtualDropdown"] li:hover *,
        html body ul[data-testid="stSelectboxVirtualDropdown"] li[aria-selected="true"] *,
        html body div[role="listbox"] li:hover *,
        html body ul[role="listbox"] li:hover * {
            background-color: transparent !important;
            color: #7DD3FC !important;
            -webkit-text-fill-color: #7DD3FC !important;
            font-weight: 700 !important;
        }

        /* Dark-Blue Readable Tooltips (fixes white-on-white unreadable help tooltips on Home & buttons) */
        html body div[data-testid="stTooltipContent"],
        html body div[data-baseweb="tooltip"],
        html body div[data-baseweb="tooltip"] > div,
        html body div[role="tooltip"],
        html body div[role="tooltip"] > div {
            background-color: #0D1B2E !important;
            background: #0D1B2E !important;
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
            border: 1px solid #38BDF8 !important;
            border-radius: 8px !important;
            box-shadow: 0 8px 24px rgba(2, 6, 23, 0.85) !important;
        }
        html body div[data-testid="stTooltipContent"] *,
        html body div[data-baseweb="tooltip"] *,
        html body div[role="tooltip"] * {
            background-color: transparent !important;
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
        }

        /* Dark-Blue Alerts, Info/Warning/Error Callouts & Expanders (No White Fillers) */
        html body div[data-testid="stAlert"],
        html body div[data-testid="stAlertContainer"],
        html body div[data-testid="stNotification"],
        html body div[data-testid="stException"] {
            background-color: #0D1B2E !important;
            border: 1px solid #1E3A5F !important;
            border-left: 4px solid #38BDF8 !important;
            border-radius: 10px !important;
            color: #E0F2FE !important;
        }
        html body div[data-testid="stAlert"] p,
        html body div[data-testid="stAlert"] span,
        html body div[data-testid="stAlertContainer"] p,
        html body div[data-testid="stAlertContainer"] span,
        html body div[data-testid="stException"] p,
        html body div[data-testid="stException"] pre {
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
        }
        html body div[data-testid="stExpander"] > div,
        html body div[data-testid="stExpanderDetails"] {
            background-color: #0D1B2E !important;
            color: #E0F2FE !important;
        }

        /* Dark-Blue Radio Circles & Expanders (No Bright White Circles) */
        div[data-testid="stRadio"] div[role="radiogroup"] label > div:first-child {
            background-color: #0D1B2E !important;
            border-color: #38BDF8 !important;
        }
        div[data-testid="stExpander"],
        details[data-testid="stExpander"] {
            background-color: #0D1B2E !important;
            border: 1px solid #1E3A5F !important;
            border-radius: 10px !important;
        }
        div[data-testid="stExpander"] summary,
        details[data-testid="stExpander"] summary {
            background-color: #10223A !important;
            color: #93C5FD !important;
            border-radius: 9px !important;
        }

        /* Step-1 Matching Dark-Blue Data Tables (100% Immune to Light Mode White Canvas) */
        .bp-tbl-wrap {
            background-color: #0D1B2E;
            border: 1px solid #1E3A5F;
            border-radius: 10px;
            overflow: auto;
            margin-bottom: 0.65rem;
            box-shadow: inset 0 1px 0 rgba(56, 189, 248, 0.08);
        }
        .bp-tbl {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.81rem;
            color: #CBD5E1;
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        .bp-tbl thead th {
            position: sticky;
            top: 0;
            z-index: 2;
            background-color: #132946;
            color: #38BDF8;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            text-align: left;
            padding: 0.62rem 0.8rem;
            border-bottom: 1px solid #1E3A5F;
            white-space: nowrap;
        }
        .bp-tbl tbody td {
            padding: 0.54rem 0.8rem;
            border-bottom: 1px solid rgba(30, 58, 95, 0.55);
            color: #E2E8F0;
            white-space: nowrap;
        }
        .bp-tbl tbody tr:nth-child(odd) {
            background-color: #0D1B2E;
        }
        .bp-tbl tbody tr:nth-child(even) {
            background-color: #10223A;
        }
        .bp-tbl tbody tr:hover {
            background-color: #163052;
        }
        .bp-tbl tbody td:first-child {
            color: #93C5FD;
            font-weight: 600;
        }
        .bp-tbl-num {
            font-family: 'JetBrains Mono', monospace;
            color: #E2E8F0;
        }
        .bp-tbl-pos {
            color: #34D399 !important;
            font-family: 'JetBrains Mono', monospace;
            font-weight: 600;
        }
        .bp-tbl-neg {
            color: #FB7185 !important;
            font-family: 'JetBrains Mono', monospace;
            font-weight: 600;
        }
        .bp-tbl a {
            color: #38BDF8;
            font-weight: 600;
            text-decoration: none;
        }
        .bp-tbl a:hover {
            color: #7DD3FC;
            text-decoration: underline;
        }
        .bp-prog-cell {
            display: inline-flex;
            align-items: center;
            gap: 0.45rem;
            min-width: 92px;
        }
        .bp-prog-track {
            flex: 1;
            height: 7px;
            background: #162E4E;
            border-radius: 999px;
            overflow: hidden;
            border: 1px solid #1E3A5F;
        }
        .bp-prog-fill {
            height: 100%;
            background: linear-gradient(90deg, #0284C7, #38BDF8);
            border-radius: 999px;
        }
        .bp-prog-lbl {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.76rem;
            color: #93C5FD;
            font-weight: 700;
            min-width: 34px;
            text-align: right;
        }

        /* Calm Blue Metric Delta Pills (Zero White Outer or Inner Wrapper) */
        html body [data-testid="stMetricDelta"],
        html body div[data-testid="stMetric"] [data-testid="stMetricDelta"] {
            background-color: #0D1B2E !important;
            background: #0D1B2E !important;
            border: 1px solid #1E3A5F !important;
            border-radius: 999px !important;
            padding: 0.16rem 0.62rem !important;
            color: #7DD3FC !important;
            width: fit-content !important;
        }
        html body [data-testid="stMetricDelta"] *,
        html body div[data-testid="stMetric"] [data-testid="stMetricDelta"] > div {
            background-color: transparent !important;
            background: transparent !important;
            border: none !important;
            color: #7DD3FC !important;
            -webkit-text-fill-color: #7DD3FC !important;
        }
        html body [data-testid="stMetricDelta"] svg {
            color: #7DD3FC !important;
            fill: #7DD3FC !important;
        }
        html body [data-testid="stMetricDelta"] svg path[fill="none"] {
            fill: none !important;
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

        /* High-Contrast Dark Popover Menu ("📈 Indicators") */
        div[data-testid="stPopoverBody"],
        div[data-baseweb="popover"] > div,
        ul[data-testid="stPopoverBody"] {
            background-color: #0F172A !important;
            color: #F8FAFC !important;
            border: 1px solid #38BDF8 !important;
            border-radius: 12px !important;
            box-shadow: 0 16px 40px rgba(2, 6, 23, 0.9) !important;
        }
        div[data-testid="stPopoverBody"] p,
        div[data-testid="stPopoverBody"] span,
        div[data-testid="stPopoverBody"] label,
        div[data-testid="stPopoverBody"] strong,
        div[data-testid="stPopoverBody"] div,
        div[data-baseweb="popover"] p,
        div[data-baseweb="popover"] span,
        div[data-baseweb="popover"] label,
        div[data-baseweb="popover"] strong,
        div[data-baseweb="popover"] div {
            color: #F8FAFC !important;
            -webkit-text-fill-color: #F8FAFC !important;
        }
        div[data-testid="stPopoverBody"] [data-testid="stSliderTickBarMin"],
        div[data-testid="stPopoverBody"] [data-testid="stSliderTickBarMax"],
        div[data-testid="stPopoverBody"] div[data-testid="stThumbValue"],
        div[data-baseweb="popover"] div[data-testid="stThumbValue"] {
            color: #38BDF8 !important;
            -webkit-text-fill-color: #38BDF8 !important;
            font-family: 'JetBrains Mono', monospace !important;
            font-weight: 700 !important;
        }
        div[data-testid="stPopover"] button {
            background-color: #162033 !important;
            color: #F8FAFC !important;
            border: 1px solid #38BDF8 !important;
            border-radius: 9px !important;
        }
        div[data-testid="stPopover"] button p,
        div[data-testid="stPopover"] button span {
            color: #F8FAFC !important;
            -webkit-text-fill-color: #F8FAFC !important;
            font-weight: 700 !important;
        }

        /* TradingView-Style In-Chart Top Toolbar */
        .tv-toolbar-shell {
            background: linear-gradient(90deg, rgba(15, 23, 42, 0.96) 0%, rgba(22, 32, 51, 0.96) 100%);
            border: 1px solid #26354F;
            border-radius: 10px;
            padding: 0.42rem 0.65rem;
            margin-bottom: 0.65rem;
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 0.5rem;
        }
        .tv-sym-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: rgba(16, 185, 129, 0.14);
            color: #34D399;
            border: 1px solid rgba(52, 211, 153, 0.35);
            border-radius: 8px;
            padding: 0.2rem 0.62rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            font-weight: 700;
        }
        .tv-divider {
            color: #334155;
            font-weight: 700;
            user-select: none;
        }

        /* Robinhood-Style Under-Chart Timeframe Selector */
        .rh-tf-bar-label {
            color: #94A3B8;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            padding-top: 0.42rem;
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

        /* Global Search Results Banner */
        .search-bar-hint {
            color: #94A3B8;
            font-size: 0.74rem;
            margin-top: -0.2rem;
            margin-bottom: 0.55rem;
        }
        .search-result-meta {
            color: #94A3B8;
            font-size: 0.72rem;
            font-family: 'JetBrains Mono', monospace;
        }

        /* Summary Overview & SEC Filing Cards */
        .overview-banner {
            background: linear-gradient(135deg, rgba(30, 27, 75, 0.72) 0%, rgba(15, 23, 42, 0.95) 60%, rgba(19, 78, 74, 0.45) 100%);
            border: 1px solid #2E3A59;
            border-radius: 14px;
            padding: 1.15rem 1.35rem;
            margin-bottom: 0.9rem;
        }
        .overview-name {
            color: #FFFFFF;
            font-size: 1.38rem;
            font-weight: 700;
            letter-spacing: -0.015em;
            margin: 0;
        }
        .overview-sub {
            color: #94A3B8;
            font-size: 0.82rem;
            margin-top: 0.28rem;
            font-family: 'JetBrains Mono', monospace;
        }
        .overview-sub a {
            color: #38BDF8;
            text-decoration: none;
        }
        .overview-sub a:hover { text-decoration: underline; }
        .overview-desc {
            color: #CBD5E1;
            font-size: 0.86rem;
            line-height: 1.62;
            margin-top: 0.7rem;
        }
        .filing-card {
            background: #0F172A;
            border: 1px solid #1E293B;
            border-left: 4px solid #38BDF8;
            border-radius: 10px;
            padding: 0.72rem 0.95rem;
            margin-bottom: 0.6rem;
        }
        .filing-card-10k { border-left-color: #10B981; }
        .filing-card-10q { border-left-color: #A855F7; }
        .filing-card-8k { border-left-color: #F59E0B; }
        .filing-tag {
            display: inline-block;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            font-weight: 700;
            padding: 0.14rem 0.5rem;
            border-radius: 999px;
            background: rgba(56, 189, 248, 0.16);
            color: #38BDF8;
            border: 1px solid rgba(56, 189, 248, 0.35);
            margin-right: 0.45rem;
        }
        .filing-link a {
            color: #F8FAFC;
            font-weight: 600;
            font-size: 0.86rem;
            text-decoration: none;
        }
        .filing-link a:hover { color: #38BDF8; text-decoration: underline; }
        .filing-meta {
            color: #94A3B8;
            font-size: 0.74rem;
            font-family: 'JetBrains Mono', monospace;
            margin-top: 0.25rem;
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

        /* Global Dark-Blue Inline Code & Markdown Headings (No White Pills or Invisible Dark Headings) */
        div[data-testid="stMarkdownContainer"] h1,
        div[data-testid="stMarkdownContainer"] h2,
        div[data-testid="stMarkdownContainer"] h3,
        div[data-testid="stMarkdownContainer"] h4,
        div[data-testid="stMarkdownContainer"] h5 {
            color: #F1F5F9 !important;
            -webkit-text-fill-color: #F1F5F9 !important;
        }
        div[data-testid="stMarkdownContainer"] code,
        div[data-testid="stChatMessage"] code {
            background-color: #152842 !important;
            background: #152842 !important;
            color: #7DD3FC !important;
            -webkit-text-fill-color: #7DD3FC !important;
            border: 1px solid #26456E !important;
            border-radius: 6px !important;
            padding: 0.12rem 0.42rem !important;
            font-family: 'JetBrains Mono', monospace !important;
            font-size: 0.82em !important;
            font-weight: 600 !important;
        }
        div[data-testid="stMarkdownContainer"] pre,
        div[data-testid="stChatMessage"] pre {
            background-color: #0B1628 !important;
            border: 1px solid #1E3557 !important;
            border-radius: 10px !important;
            padding: 0.75rem 0.95rem !important;
        }
        div[data-testid="stMarkdownContainer"] pre code,
        div[data-testid="stChatMessage"] pre code {
            background: transparent !important;
            border: none !important;
            padding: 0 !important;
        }

        /* PULSE AI Chat Interface — Calm, Eye-Friendly Midnight Blue Theme */
        .pulse-ai-banner {
            background:
                radial-gradient(circle at 12% 20%, rgba(56, 189, 248, 0.14), transparent 45%),
                radial-gradient(circle at 88% 25%, rgba(16, 185, 129, 0.12), transparent 45%),
                linear-gradient(125deg, #0D1B2E 0%, #10213A 55%, #162244 100%);
            border: 1px solid rgba(56, 189, 248, 0.28);
            border-top: 3px solid #38BDF8;
            border-radius: 14px;
            padding: 1.05rem 1.35rem;
            margin-bottom: 0.9rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.8rem;
            box-shadow: 0 6px 22px rgba(2, 6, 23, 0.35);
        }
        .pulse-ai-title {
            font-size: 1.24rem;
            font-weight: 800;
            letter-spacing: -0.02em;
            color: #F8FAFC;
        }
        .pulse-ai-title span {
            background: linear-gradient(90deg, #6EE7B7 0%, #7DD3FC 55%, #C4B5FD 100%);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .pulse-ai-sub {
            color: #B8C7DC;
            font-size: 0.83rem;
            margin-top: 0.24rem;
        }
        .pulse-ai-sub strong {
            color: #E2E8F0;
        }
        .pulse-ai-pill {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: rgba(56, 189, 248, 0.12);
            color: #7DD3FC;
            border: 1px solid rgba(125, 211, 252, 0.35);
            border-radius: 999px;
            padding: 0.24rem 0.75rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.71rem;
            font-weight: 700;
            letter-spacing: 0.05em;
        }

        /* Chat Message Cards (Soft Midnight Blue Surface + Crisp Legible Typography) */
        div[data-testid="stChatMessage"] {
            background: linear-gradient(180deg, #101F36 0%, #0C182B 100%) !important;
            border: 1px solid #1E3557 !important;
            border-radius: 14px !important;
            padding: 1.0rem 1.2rem !important;
            margin-bottom: 0.75rem !important;
            box-shadow: 0 4px 16px rgba(2, 6, 23, 0.32) !important;
        }
        /* Dark-Blue Avatar Badges (Eliminates Harsh White Squares Around Emoji Avatars) */
        div[data-testid="stChatMessageAvatarCustom"],
        div[data-testid="stChatMessageAvatarAssistant"],
        div[data-testid="stChatMessageAvatarUser"],
        div[data-testid^="chatAvatarIcon"] {
            background: linear-gradient(135deg, #163052 0%, #1E293B 100%) !important;
            background-color: #163052 !important;
            border: 1px solid #2C4E7C !important;
            border-radius: 10px !important;
            color: #E0F2FE !important;
            box-shadow: 0 2px 8px rgba(2, 6, 23, 0.45) !important;
        }
        div[data-testid="stChatMessage"] h1,
        div[data-testid="stChatMessage"] h2,
        div[data-testid="stChatMessage"] h3,
        div[data-testid="stChatMessage"] h4 {
            color: #E0F2FE !important;
            -webkit-text-fill-color: #E0F2FE !important;
            font-weight: 700 !important;
            letter-spacing: -0.01em !important;
            margin-top: 0.35rem !important;
            margin-bottom: 0.55rem !important;
        }
        div[data-testid="stChatMessage"] h3 {
            color: #7DD3FC !important;
            -webkit-text-fill-color: #7DD3FC !important;
            font-size: 1.08rem !important;
            border-bottom: 1px solid rgba(56, 189, 248, 0.18);
            padding-bottom: 0.35rem;
        }
        div[data-testid="stChatMessage"] [data-testid="stHeaderActionElements"] {
            display: none !important;
        }
        div[data-testid="stChatMessage"] p,
        div[data-testid="stChatMessage"] li,
        div[data-testid="stChatMessage"] td,
        div[data-testid="stChatMessage"] th {
            color: #D5E2F2 !important;
            line-height: 1.6 !important;
        }
        div[data-testid="stChatMessage"] strong {
            color: #F8FAFC !important;
        }
        div[data-testid="stChatMessage"] em {
            color: #94A3B8 !important;
            font-size: 0.84rem;
        }
        div[data-testid="stChatMessage"] blockquote {
            background: rgba(21, 40, 66, 0.65) !important;
            border-left: 3px solid #38BDF8 !important;
            border-radius: 0 8px 8px 0 !important;
            padding: 0.5rem 0.85rem !important;
            margin: 0.55rem 0 !important;
            color: #CBD5E1 !important;
        }
        div[data-testid="stChatMessage"] table {
            width: 100%;
            border-collapse: collapse;
            margin: 0.55rem 0;
            font-size: 0.82rem;
            border-radius: 8px;
            overflow: hidden;
        }
        div[data-testid="stChatMessage"] th {
            background-color: #142A48 !important;
            color: #7DD3FC !important;
            padding: 0.5rem 0.7rem;
            border: 1px solid #1E3A5F !important;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.76rem;
        }
        div[data-testid="stChatMessage"] td {
            background-color: #0B1628 !important;
            padding: 0.45rem 0.7rem;
            border: 1px solid #1E3557 !important;
        }
        div[data-testid="stChatMessage"] tbody tr:nth-child(even) td {
            background-color: #0E1C32 !important;
        }
        div[data-testid="stChatMessage"] a {
            color: #60A5FA !important;
            font-weight: 600;
            text-decoration: none;
        }
        div[data-testid="stChatMessage"] a:hover {
            color: #93C5FD !important;
            text-decoration: underline;
        }

        /* Eliminate the Harsh White Bottom Container Behind st.chat_input */
        html body [data-testid="stBottom"],
        html body .stBottom {
            background: linear-gradient(180deg, rgba(11, 17, 32, 0.82) 0%, rgba(11, 17, 32, 0.98) 38%) !important;
            background-color: #0B1120 !important;
            border-top: 1px solid rgba(30, 53, 87, 0.75) !important;
            backdrop-filter: blur(10px) !important;
        }
        html body [data-testid="stBottom"] > div,
        html body .stBottom > div,
        html body [data-testid="stBottomBlockContainer"] {
            background: transparent !important;
            background-color: transparent !important;
        }
        html body [data-testid="stBottomBlockContainer"] {
            padding-top: 0.7rem !important;
            padding-bottom: 0.95rem !important;
            padding-left: 1.25rem !important;
            padding-right: 1.25rem !important;
            max-width: 1180px !important;
            margin: 0 auto !important;
        }

        /* Calm Dark-Blue Chat Input Bar */
        html body div[data-testid="stChatInput"],
        html body div[data-testid="stChatInput"] > div {
            background-color: #0F1E34 !important;
            background: #0F1E34 !important;
            border-color: #274670 !important;
            border-radius: 14px !important;
            box-shadow: 0 6px 20px rgba(2, 6, 23, 0.45) !important;
        }
        html body div[data-testid="stChatInput"]:focus-within,
        html body div[data-testid="stChatInput"] > div:focus-within {
            border-color: #38BDF8 !important;
            box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.35), 0 6px 22px rgba(2, 6, 23, 0.5) !important;
        }
        html body div[data-testid="stChatInput"] textarea {
            background-color: transparent !important;
            background: transparent !important;
            color: #F1F5F9 !important;
            -webkit-text-fill-color: #F1F5F9 !important;
            caret-color: #38BDF8 !important;
            padding-left: 0.45rem !important;
        }
        html body div[data-testid="stChatInput"] textarea::placeholder {
            color: #7EA6D6 !important;
            -webkit-text-fill-color: #7EA6D6 !important;
            opacity: 0.9 !important;
        }
        html body div[data-testid="stChatInputSubmitButton"] button,
        html body div[data-testid="stChatInput"] button {
            background-color: #163052 !important;
            color: #7DD3FC !important;
            border: 1px solid #2E568A !important;
            border-radius: 10px !important;
            transition: all 0.15s ease !important;
        }
        html body div[data-testid="stChatInputSubmitButton"] button:hover,
        html body div[data-testid="stChatInput"] button:hover {
            background-color: #1E406E !important;
            border-color: #38BDF8 !important;
            color: #FFFFFF !important;
        }
        .pulse-ai-msg-tag {
            display: inline-block;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.67rem;
            font-weight: 700;
            letter-spacing: 0.06em;
            color: #7DD3FC;
            background: rgba(56, 189, 248, 0.12);
            border: 1px solid rgba(125, 211, 252, 0.32);
            border-radius: 999px;
            padding: 0.12rem 0.56rem;
            margin-bottom: 0.42rem;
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
            font=dict(family="JetBrains Mono, monospace", size=11, color="#38BDF8"),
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


def render_robinhood_plotly_chart(
    fig,
    series: pd.Series,
    primary_name: str,
    height: int = 500,
    secondary_series: pd.Series = None,
    secondary_name: str = None,
    is_intraday: bool = False,
    currency_decimals: int = 2,
):
    """
    Render a Plotly figure with true Robinhood-style press-and-hold drag measurement:
    - Press and hold anywhere on the chart and drag left/right to see live % and $ change.
    - Release the click/touch and the highlight band, pins, and % change badge vanish immediately.
    - Zero extra button bars above the chart and zero Streamlit rerun lag.
    """
    if series is None or series.empty:
        st.plotly_chart(fig, use_container_width=True, theme=None)
        return

    # Keep dragmode off by default so left-click-and-drag smoothly drives press-and-hold measuring
    fig.update_layout(dragmode=False)

    dt_fmt = "%m/%d/%Y %I:%M %p" if is_intraday else "%m/%d/%Y"
    points = []
    for ts, val in series.items():
        if pd.isna(val):
            continue
        ts_obj = pd.Timestamp(ts)
        sec_val = None
        if secondary_series is not None and ts in secondary_series.index:
            sv = secondary_series.loc[ts]
            if pd.notna(sv):
                sec_val = round(float(sv), 4)
        points.append(
            {
                "x": ts_obj.isoformat(),
                "ms": int(ts_obj.value // 1_000_000),
                "lbl": ts_obj.strftime(dt_fmt),
                "v": round(float(val), 4),
                "s": sec_val,
            }
        )

    fig_json = fig.to_json().replace("</", "<\/")
    pts_json = json.dumps(points).replace("</", "<\/")
    cfg_json = json.dumps(
        {
            "primaryName": str(primary_name),
            "secondaryName": str(secondary_name) if secondary_name else "",
            "isIntraday": bool(is_intraday),
            "decimals": int(currency_decimals),
        }
    ).replace("</", "<\/")

    html_code = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8" />
<style>
  html, body {{
    margin: 0;
    padding: 0;
    background: #111827;
    overflow: hidden;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
    user-select: none;
    -webkit-user-select: none;
  }}
  #bp-wrap {{
    position: relative;
    width: 100%;
    height: {int(height)}px;
    background: #111827;
  }}
  #bp-plot {{
    width: 100%;
    height: 100%;
  }}
  #bp-wrap.rh-dragging .hoverlayer {{
    opacity: 0 !important;
  }}
  #bp-wrap.rh-dragging {{
    cursor: col-resize !important;
  }}
  #bp-overlay {{
    position: absolute;
    inset: 0;
    pointer-events: none;
    z-index: 25;
    display: none;
  }}
  #bp-band {{
    position: absolute;
    pointer-events: none;
  }}
  .bp-pin {{
    position: absolute;
    width: 1.5px;
    pointer-events: none;
  }}
  .bp-dot {{
    position: absolute;
    width: 10px;
    height: 10px;
    border-radius: 50%;
    border: 2px solid #0B1120;
    transform: translate(-50%, -50%);
    pointer-events: none;
  }}
  .bp-dot-sec {{
    position: absolute;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #8B5CF6;
    border: 1.5px solid #0B1120;
    transform: translate(-50%, -50%);
    pointer-events: none;
    display: none;
  }}
  #bp-hud {{
    position: absolute;
    top: 8px;
    z-index: 30;
    background: rgba(13, 27, 46, 0.96);
    border: 1px solid #1E3A5F;
    border-left: 3.5px solid #10B981;
    border-radius: 9px;
    padding: 6px 11px;
    box-shadow: 0 8px 24px rgba(2, 6, 23, 0.85);
    color: #E0F2FE;
    font-size: 11.5px;
    line-height: 1.38;
    white-space: nowrap;
    pointer-events: none;
    display: none;
  }}
  .hud-dates {{
    font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
    font-size: 10.5px;
    color: #93C5FD;
    margin-bottom: 2px;
  }}
  .hud-row {{
    display: flex;
    align-items: baseline;
    gap: 8px;
    font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, monospace;
  }}
  .hud-lbl {{
    color: #94A3B8;
    font-size: 10.5px;
    font-weight: 600;
  }}
  .hud-pct {{
    font-weight: 800;
    font-size: 12.5px;
  }}
  .hud-vals {{
    color: #CBD5E1;
    font-size: 10.5px;
  }}
</style>
</head>
<body>
  <div id="bp-wrap">
    <div id="bp-plot"></div>
    <div id="bp-overlay">
      <div id="bp-band"></div>
      <div id="bp-pin-a" class="bp-pin"></div>
      <div id="bp-pin-b" class="bp-pin"></div>
      <div id="bp-dot-a" class="bp-dot"></div>
      <div id="bp-dot-b" class="bp-dot"></div>
      <div id="bp-dot-sa" class="bp-dot-sec"></div>
      <div id="bp-dot-sb" class="bp-dot-sec"></div>
      <div id="bp-hud"></div>
    </div>
  </div>
  <script>
    const SPEC = {fig_json};
    const POINTS = {pts_json};
    const CFG = {cfg_json};

    function fmtMoney(v) {{
      const d = CFG.decimals;
      return "$" + Number(v).toLocaleString("en-US", {{ minimumFractionDigits: d, maximumFractionDigits: d }});
    }}
    function fmtSignedMoney(v) {{
      const sign = v >= 0 ? "+" : "-";
      const d = CFG.decimals;
      return sign + "$" + Math.abs(Number(v)).toLocaleString("en-US", {{ minimumFractionDigits: d, maximumFractionDigits: d }});
    }}

    function loadPlotlyAndInit() {{
      if (window.Plotly) {{
        initChart(window.Plotly);
        return;
      }}
      const s = document.createElement("script");
      s.src = "https://cdn.plot.ly/plotly-2.35.2.min.js";
      s.onload = () => initChart(window.Plotly);
      s.onerror = () => {{
        const s2 = document.createElement("script");
        s2.src = "https://unpkg.com/plotly.js-dist-min@2.35.2/plotly.min.js";
        s2.onload = () => initChart(window.Plotly);
        document.head.appendChild(s2);
      }};
      document.head.appendChild(s);
    }}

    function initChart(PlotlyLib) {{
      const wrap = document.getElementById("bp-wrap");
      const gd = document.getElementById("bp-plot");
      const overlay = document.getElementById("bp-overlay");
      const band = document.getElementById("bp-band");
      const pinA = document.getElementById("bp-pin-a");
      const pinB = document.getElementById("bp-pin-b");
      const dotA = document.getElementById("bp-dot-a");
      const dotB = document.getElementById("bp-dot-b");
      const dotSA = document.getElementById("bp-dot-sa");
      const dotSB = document.getElementById("bp-dot-sb");
      const hud = document.getElementById("bp-hud");

      const config = {{
        responsive: true,
        displaylogo: false,
        modeBarButtonsToRemove: ["lasso2d", "select2d"]
      }};

      PlotlyLib.newPlot(gd, SPEC.data, SPEC.layout, config).then(() => {{
        let isDragging = false;
        let anchorIdx = -1;
        let activePointerId = null;

        function getAxes() {{
          const fl = gd._fullLayout;
          if (!fl || !fl.xaxis || !fl.yaxis) return null;
          return {{ xa: fl.xaxis, ya: fl.yaxis }};
        }}

        function pointToPixelX(xa, pt) {{
          try {{
            if (typeof xa.d2c === "function" && typeof xa.c2p === "function") {{
              const px = xa.c2p(xa.d2c(pt.x));
              if (Number.isFinite(px)) return px;
            }}
            if (typeof xa.d2p === "function") {{
              const px2 = xa.d2p(pt.ms);
              if (Number.isFinite(px2)) return px2;
            }}
          }} catch (e) {{}}
          return NaN;
        }}

        function valToPixelY(ya, val) {{
          try {{
            if (typeof ya.c2p === "function") {{
              const py = ya.c2p(val);
              if (Number.isFinite(py)) return py;
            }}
            if (typeof ya.d2p === "function") {{
              const py2 = ya.d2p(val);
              if (Number.isFinite(py2)) return py2;
            }}
          }} catch (e) {{}}
          return NaN;
        }}

        function nearestIndexForClientX(clientX) {{
          const axes = getAxes();
          if (!axes || !POINTS.length) return -1;
          const {{ xa }} = axes;
          const rect = gd.getBoundingClientRect();
          const relX = Math.max(0, Math.min(xa._length, (clientX - rect.left) - xa._offset));
          let bestIdx = 0;
          let bestDist = Infinity;
          for (let i = 0; i < POINTS.length; i++) {{
            const px = pointToPixelX(xa, POINTS[i]);
            if (!Number.isFinite(px)) continue;
            const d = Math.abs(px - relX);
            if (d < bestDist) {{
              bestDist = d;
              bestIdx = i;
            }}
          }}
          return bestIdx;
        }}

        function isInsidePrimaryPlot(clientX, clientY) {{
          const axes = getAxes();
          if (!axes) return false;
          const {{ xa, ya }} = axes;
          const rect = gd.getBoundingClientRect();
          const x = clientX - rect.left;
          const y = clientY - rect.top;
          return (
            x >= xa._offset &&
            x <= xa._offset + xa._length &&
            y >= ya._offset &&
            y <= ya._offset + ya._length
          );
        }}

        function renderSelection(currIdx) {{
          const axes = getAxes();
          if (!axes || anchorIdx < 0 || currIdx < 0) return;
          const {{ xa, ya }} = axes;

          const i0 = Math.min(anchorIdx, currIdx);
          const i1 = Math.max(anchorIdx, currIdx);
          const p0 = POINTS[i0];
          const p1 = POINTS[i1];

          const px0 = pointToPixelX(xa, p0);
          const px1 = pointToPixelX(xa, p1);
          const py0 = valToPixelY(ya, p0.v);
          const py1 = valToPixelY(ya, p1.v);
          if (![px0, px1, py0, py1].every(Number.isFinite)) return;

          const x0 = xa._offset + px0;
          const x1 = xa._offset + px1;
          const yTop = ya._offset;
          const yHeight = ya._length;
          const y0 = ya._offset + py0;
          const y1 = ya._offset + py1;

          const diff = p1.v - p0.v;
          const pct = p0.v ? (diff / p0.v) * 100 : 0;
          const isUp = pct >= 0;
          const accent = isUp ? "#10B981" : "#F43F5E";
          const txtCol = isUp ? "#34D399" : "#FB7185";
          const fillCol = isUp ? "rgba(16, 185, 129, 0.16)" : "rgba(244, 63, 94, 0.16)";
          const arrow = isUp ? "▲" : "▼";

          overlay.style.display = "block";
          band.style.left = x0 + "px";
          band.style.top = yTop + "px";
          band.style.width = Math.max(0, x1 - x0) + "px";
          band.style.height = yHeight + "px";
          band.style.background = fillCol;

          pinA.style.left = x0 + "px";
          pinA.style.top = yTop + "px";
          pinA.style.height = yHeight + "px";
          pinA.style.background = accent;

          pinB.style.display = i0 === i1 ? "none" : "block";
          pinB.style.left = x1 + "px";
          pinB.style.top = yTop + "px";
          pinB.style.height = yHeight + "px";
          pinB.style.background = accent;

          dotA.style.left = x0 + "px";
          dotA.style.top = y0 + "px";
          dotA.style.background = accent;

          dotB.style.display = i0 === i1 ? "none" : "block";
          dotB.style.left = x1 + "px";
          dotB.style.top = y1 + "px";
          dotB.style.background = accent;

          let secRowHtml = "";
          if (CFG.secondaryName && p0.s !== null && p1.s !== null) {{
            const sDiff = p1.s - p0.s;
            const sPct = p0.s ? (sDiff / p0.s) * 100 : 0;
            const sCol = sPct >= 0 ? "#34D399" : "#FB7185";
            const sArr = sPct >= 0 ? "▲" : "▼";
            const spread = pct - sPct;
            const spCol = spread >= 0 ? "#34D399" : "#FB7185";
            secRowHtml =
              `<div class="hud-row">` +
              `<span class="hud-lbl">${{CFG.secondaryName}}:</span>` +
              `<span class="hud-pct" style="color:${{sCol}};">${{sArr}} ${{sPct >= 0 ? "+" : ""}}${{sPct.toFixed(2)}}% (${{fmtSignedMoney(sDiff)}})</span>` +
              `<span class="hud-lbl" style="margin-left:6px;">Spread:</span>` +
              `<span class="hud-pct" style="color:${{spCol}};">${{spread >= 0 ? "+" : ""}}${{spread.toFixed(2)}}%</span>` +
              `</div>`;

            const pys0 = valToPixelY(ya, p0.s);
            const pys1 = valToPixelY(ya, p1.s);
            if (Number.isFinite(pys0) && Number.isFinite(pys1)) {{
              dotSA.style.display = "block";
              dotSA.style.left = x0 + "px";
              dotSA.style.top = (ya._offset + pys0) + "px";
              dotSB.style.display = i0 === i1 ? "none" : "block";
              dotSB.style.left = x1 + "px";
              dotSB.style.top = (ya._offset + pys1) + "px";
            }}
          }} else {{
            dotSA.style.display = "none";
            dotSB.style.display = "none";
          }}

          const bars = i1 - i0;
          const unit = CFG.isIntraday ? (bars === 1 ? "bar" : "bars") : (bars === 1 ? "trading day" : "trading days");
          hud.style.borderLeftColor = accent;
          if (i0 === i1) {{
            hud.innerHTML =
              `<div class="hud-dates">${{p0.lbl}} · Hold &amp; drag left/right to measure % change</div>` +
              `<div class="hud-row"><span class="hud-lbl">${{CFG.primaryName}}:</span><span class="hud-pct" style="color:#38BDF8;">${{fmtMoney(p0.v)}}</span></div>`;
          }} else {{
            hud.innerHTML =
              `<div class="hud-dates">${{p0.lbl}} → ${{p1.lbl}} · ${{bars}} ${{unit}}</div>` +
              `<div class="hud-row">` +
              `<span class="hud-lbl">${{CFG.primaryName}}:</span>` +
              `<span class="hud-pct" style="color:${{txtCol}};">${{arrow}} ${{pct >= 0 ? "+" : ""}}${{pct.toFixed(2)}}% (${{fmtSignedMoney(diff)}})</span>` +
              `<span class="hud-vals">${{fmtMoney(p0.v)}} → ${{fmtMoney(p1.v)}}</span>` +
              `</div>` +
              secRowHtml;
          }}

          hud.style.display = "block";
          hud.style.top = Math.max(4, yTop + 6) + "px";
          const hudW = hud.offsetWidth || 240;
          const midX = (x0 + x1) / 2;
          const minLeft = xa._offset + 6;
          const maxLeft = Math.max(minLeft, xa._offset + xa._length - hudW - 6);
          const clampedLeft = Math.max(minLeft, Math.min(maxLeft, midX - hudW / 2));
          hud.style.left = clampedLeft + "px";
        }}

        function clearSelection() {{
          if (!isDragging && overlay.style.display === "none") return;
          isDragging = false;
          anchorIdx = -1;
          if (activePointerId !== null && wrap.hasPointerCapture && wrap.hasPointerCapture(activePointerId)) {{
            try {{ wrap.releasePointerCapture(activePointerId); }} catch (e) {{}}
          }}
          activePointerId = null;
          wrap.classList.remove("rh-dragging");
          overlay.style.display = "none";
          hud.style.display = "none";
        }}

        wrap.addEventListener("pointerdown", (ev) => {{
          if (ev.button !== 0 && ev.pointerType === "mouse") return;
          // Respect Plotly modebar if user switched to zoom/pan
          const fl = gd._fullLayout;
          if (fl && fl.dragmode && fl.dragmode !== false) return;
          if (!isInsidePrimaryPlot(ev.clientX, ev.clientY)) return;
          const idx = nearestIndexForClientX(ev.clientX);
          if (idx < 0) return;
          isDragging = true;
          anchorIdx = idx;
          activePointerId = ev.pointerId;
          wrap.classList.add("rh-dragging");
          if (wrap.setPointerCapture) {{
            try {{ wrap.setPointerCapture(ev.pointerId); }} catch (e) {{}}
          }}
          renderSelection(idx);
          ev.preventDefault();
        }}, true);

        wrap.addEventListener("pointermove", (ev) => {{
          if (!isDragging) return;
          const idx = nearestIndexForClientX(ev.clientX);
          if (idx >= 0) renderSelection(idx);
        }}, true);

        window.addEventListener("pointerup", clearSelection, true);
        window.addEventListener("pointercancel", clearSelection, true);
        window.addEventListener("mouseup", clearSelection, true);
        window.addEventListener("touchend", clearSelection, true);
        window.addEventListener("blur", clearSelection);
        wrap.addEventListener("contextmenu", clearSelection);

        if (window.ResizeObserver) {{
          const ro = new ResizeObserver(() => {{
            try {{ PlotlyLib.Plots.resize(gd); }} catch (e) {{}}
          }});
          ro.observe(wrap);
        }}
      }});
    }}

    loadPlotlyAndInit();
  </script>
</body>
</html>"""
    components.html(html_code, height=int(height) + 4, scrolling=False)


def render_under_graph_timeframe_bar(
    timeframes: list,
    active_tf: str,
    on_click_fn,
    key_prefix: str,
    caption_text: str = "Select a timeframe below the chart to update the view (Robinhood style).",
):
    st.markdown("<div style='height:0.55rem;'></div>", unsafe_allow_html=True)
    cols = st.columns([1.05] + [0.85] * len(timeframes))
    cols[0].markdown("<div class='rh-tf-bar-label'>RANGE</div>", unsafe_allow_html=True)
    for idx, tf in enumerate(timeframes):
        cols[idx + 1].button(
            tf,
            key=f"{key_prefix}_tf_{tf}",
            on_click=on_click_fn,
            args=(tf,),
            type="primary" if active_tf == tf else "secondary",
            use_container_width=True,
        )
    if caption_text:
        st.caption(caption_text)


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


def render_blue_table(
    df: pd.DataFrame,
    formatters: dict = None,
    link_cols: dict = None,
    progress_cols: dict = None,
    col_renames: dict = None,
    max_height: int = 380,
):
    """Render a sleek Step-1 blue dark-mode HTML table (never renders white in Streamlit Light Mode)."""
    if df is None or df.empty:
        return
    formatters = formatters or {}
    link_cols = link_cols or {}
    progress_cols = progress_cols or {}
    col_renames = col_renames or {}

    headers = "".join(
        f"<th>{html.escape(str(col_renames.get(c, c)))}</th>" for c in df.columns
    )

    body_rows = []
    for _, row in df.iterrows():
        cells = []
        for idx_c, c in enumerate(df.columns):
            val = row[c]
            if c in link_cols:
                url_str = str(val or "").strip()
                link_lbl = link_cols[c]
                if url_str and url_str.startswith(("http://", "https://")):
                    cell_html = (
                        f"<td><a href='{html.escape(url_str, quote=True)}' target='_blank' "
                        f"rel='noopener noreferrer'>{html.escape(link_lbl)}</a></td>"
                    )
                else:
                    cell_html = "<td class='bp-tbl-num'>—</td>"
            elif c in progress_cols:
                pct_val = 0.0 if pd.isna(val) else float(val)
                bar_w = float(np.clip(pct_val, 0.0, 100.0))
                fmt_str = progress_cols[c]
                lbl_txt = fmt_str % pct_val
                cell_html = (
                    f"<td><div class='bp-prog-cell'>"
                    f"<div class='bp-prog-track'><div class='bp-prog-fill' style='width:{bar_w:.1f}%;'></div></div>"
                    f"<span class='bp-prog-lbl'>{html.escape(lbl_txt)}</span>"
                    f"</div></td>"
                )
            elif c in formatters:
                if pd.isna(val):
                    cell_html = "<td class='bp-tbl-num'>—</td>"
                else:
                    num_v = float(val)
                    txt = formatters[c](num_v) if callable(formatters[c]) else (formatters[c] % num_v)
                    cls = "bp-tbl-num"
                    if txt.startswith("+"):
                        cls = "bp-tbl-pos"
                    elif txt.startswith("-") and num_v < 0:
                        cls = "bp-tbl-neg"
                    cell_html = f"<td class='{cls}'>{html.escape(txt)}</td>"
            else:
                txt = "—" if pd.isna(val) else str(val)
                cls = "bp-tbl-num" if idx_c > 0 and (txt.startswith(("$", "-", "+")) or txt.endswith(("%", "x")) or txt == "—") else ""
                if idx_c > 0 and txt.startswith("+") and len(txt) > 1:
                    cls = "bp-tbl-pos"
                elif idx_c > 0 and txt.startswith("-") and len(txt) > 1 and txt != "—":
                    cls = "bp-tbl-neg"
                cls_attr = f" class='{cls}'" if cls else ""
                cell_html = f"<td{cls_attr}>{html.escape(txt)}</td>"
            cells.append(cell_html)
        body_rows.append(f"<tr>{''.join(cells)}</tr>")

    style_h = f"max-height:{max_height}px;" if max_height else ""
    st.markdown(
        f"<div class='bp-tbl-wrap' style='{style_h}'>"
        f"<table class='bp-tbl'><thead><tr>{headers}</tr></thead>"
        f"<tbody>{''.join(body_rows)}</tbody></table></div>",
        unsafe_allow_html=True,
    )


def format_signed_currency(val, decimals: int = 2) -> str:
    if val is None or pd.isna(val):
        return "—"
    v = float(val)
    if abs(v) < 0.005 and decimals == 2:
        return "$0.00"
    sign = "+" if v > 0 else "-" if v < 0 else ""
    return f"{sign}${abs(v):,.{decimals}f}"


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


def compute_ols_regression(y_rets: pd.Series, x_rets: pd.Series, rf_annual: float = 0.04):
    """
    Run OLS regression of y_rets on x_rets (CAPM Market Model & Excess-Return Regression).
    Returns alpha, beta, R-squared, correlation, t-stats, p-values (if scipy available),
    standard errors, residual std error, and fitted values.
    """
    aligned = pd.concat([y_rets.rename("y"), x_rets.rename("x")], axis=1).dropna()
    n = len(aligned)
    if n < 5:
        return None

    y = aligned["y"].values.astype(float)
    x = aligned["x"].values.astype(float)
    x_mean = float(np.mean(x))
    y_mean = float(np.mean(y))
    sxx = float(np.sum((x - x_mean) ** 2))
    syy = float(np.sum((y - y_mean) ** 2))
    sxy = float(np.sum((x - x_mean) * (y - y_mean)))
    if sxx <= 1e-18 or syy <= 1e-18:
        return None

    beta = sxy / sxx
    alpha_daily = y_mean - beta * x_mean
    alpha_ann = (1.0 + alpha_daily) ** 252 - 1.0

    # Excess-return CAPM Jensen's alpha: (R_p - R_f) = alpha + beta * (R_m - R_f)
    rf_daily = (1.0 + rf_annual) ** (1.0 / 252.0) - 1.0
    y_ex = y - rf_daily
    x_ex = x - rf_daily
    jensen_alpha_daily = float(np.mean(y_ex) - beta * np.mean(x_ex))
    jensen_alpha_ann = jensen_alpha_daily * 252.0

    y_hat = alpha_daily + beta * x
    resid = y - y_hat
    sse = float(np.sum(resid ** 2))
    r_squared = float(np.clip(1.0 - sse / syy, 0.0, 1.0))
    adj_r_squared = float(1.0 - (1.0 - r_squared) * (n - 1) / max(n - 2, 1))
    corr = float(np.sqrt(r_squared)) * (1.0 if beta >= 0 else -1.0)

    dof = max(n - 2, 1)
    mse = sse / dof
    std_err_reg = float(np.sqrt(mse))
    se_beta = float(np.sqrt(mse / sxx))
    se_alpha = float(np.sqrt(mse * (1.0 / n + (x_mean ** 2) / sxx)))

    t_beta = beta / se_beta if se_beta > 0 else np.nan
    t_alpha = alpha_daily / se_alpha if se_alpha > 0 else np.nan
    t_jensen = jensen_alpha_daily / se_alpha if se_alpha > 0 else np.nan

    p_beta = np.nan
    p_alpha = np.nan
    p_jensen = np.nan
    try:
        from scipy import stats as sp_stats
        if np.isfinite(t_beta):
            p_beta = float(2.0 * sp_stats.t.sf(abs(t_beta), df=dof))
        if np.isfinite(t_alpha):
            p_alpha = float(2.0 * sp_stats.t.sf(abs(t_alpha), df=dof))
        if np.isfinite(t_jensen):
            p_jensen = float(2.0 * sp_stats.t.sf(abs(t_jensen), df=dof))
    except Exception:
        pass

    return {
        "n": n,
        "dates": aligned.index,
        "x": x,
        "y": y,
        "y_hat": y_hat,
        "resid": resid,
        "alpha_daily": alpha_daily,
        "alpha_ann": alpha_ann,
        "jensen_alpha_daily": jensen_alpha_daily,
        "jensen_alpha_ann": jensen_alpha_ann,
        "beta": beta,
        "r_squared": r_squared,
        "adj_r_squared": adj_r_squared,
        "corr": corr,
        "std_err_reg": std_err_reg,
        "se_beta": se_beta,
        "se_alpha": se_alpha,
        "t_beta": t_beta,
        "t_alpha": t_alpha,
        "t_jensen": t_jensen,
        "p_beta": p_beta,
        "p_alpha": p_alpha,
        "p_jensen": p_jensen,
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


def optimize_min_variance(stock_rets: pd.DataFrame):
    """Find long-only weights minimizing annualized portfolio variance (lowest volatility)."""
    n = stock_rets.shape[1]
    cov_a = stock_rets.cov().values * 252.0
    w0 = np.repeat(1.0 / n, n)

    def port_var(w):
        return float(max(w @ cov_a @ w, 1e-12))

    if HAS_SCIPY:
        res = minimize(
            port_var,
            w0,
            method="SLSQP",
            bounds=[(0.0, 1.0)] * n,
            constraints=[{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}],
            options={"ftol": 1e-12, "maxiter": 1000},
        )
        if res.success:
            w_opt = np.clip(res.x, 0.0, 1.0)
            return w_opt / w_opt.sum()

    # Fallback Monte Carlo optimization if SciPy is unavailable
    rng = np.random.default_rng(42)
    draws = rng.dirichlet(np.ones(n), size=4000)
    scores = [port_var(w) for w in draws]
    best_w = draws[int(np.argmin(scores))]
    return best_w / best_w.sum()


def normalize_intraday_index(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()
    out = df.copy()
    if getattr(out.index, "tz", None) is not None:
        try:
            out.index = out.index.tz_convert("America/Chicago").tz_localize(None)
        except Exception:
            try:
                out.index = out.index.tz_convert(MN_TZ).tz_localize(None)
            except Exception:
                out.index = out.index.tz_localize(None)
    return out


@st.cache_data(ttl=1800, show_spinner=False)
def load_single_stock_ohlcv(ticker: str, fetch_period: str):
    raw = yf.download(ticker, period=fetch_period, interval="1d", auto_adjust=True, progress=False)
    if raw is None or raw.empty:
        return pd.DataFrame()
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    cols = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in raw.columns]
    return raw[cols].dropna(subset=["Close"])


@st.cache_data(ttl=300, show_spinner=False)
def load_single_stock_intraday(ticker: str, timeframe: str):
    interval = "5m" if timeframe == "1D" else "15m"
    raw = yf.download(ticker, period="5d", interval=interval, auto_adjust=True, progress=False)
    if raw is None or raw.empty:
        return pd.DataFrame()
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    cols = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in raw.columns]
    df = normalize_intraday_index(raw[cols].dropna(subset=["Close"]))
    if df.empty:
        return df
    if timeframe == "1D":
        last_day = df.index.normalize().max()
        day_df = df.loc[df.index.normalize() == last_day]
        if len(day_df) >= 2:
            return day_df
    return df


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


@st.cache_data(ttl=300, show_spinner=False)
def load_portfolio_intraday(ticker_list: list):
    raw = yf.download(
        ticker_list,
        period="5d",
        interval="5m",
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
    prices_df = normalize_intraday_index(prices_df.reindex(columns=ticker_list).ffill().dropna(how="any"))
    if prices_df.empty:
        return prices_df
    last_day = prices_df.index.normalize().max()
    day_df = prices_df.loc[prices_df.index.normalize() == last_day]
    return day_df if len(day_df) >= 2 else prices_df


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


@st.cache_data(ttl=600, show_spinner=False)
def search_yahoo_tickers(query: str, max_results: int = 8):
    """Search any ticker symbol or company name via yfinance.Search with Yahoo HTTP fallback."""
    q = (query or "").strip()
    if not q:
        return []

    raw_quotes = []
    # 1. Try built-in yfinance.Search (available in yfinance >= 0.2.50)
    try:
        if hasattr(yf, "Search"):
            s_obj = yf.Search(q, max_results=max_results, news_count=0)
            raw_quotes = getattr(s_obj, "quotes", None) or []
    except Exception:
        raw_quotes = []

    # 2. Fallback to Yahoo Finance public search JSON endpoint (no extra packages needed)
    if not raw_quotes:
        try:
            params = urllib.parse.urlencode({"q": q, "quotesCount": max_results, "newsCount": 0})
            url = f"https://query2.finance.yahoo.com/v1/finance/search?{params}"
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                raw_quotes = data.get("quotes", []) or []
        except Exception:
            raw_quotes = []

    results = []
    seen = set()
    for item in raw_quotes:
        if not isinstance(item, dict):
            continue
        sym = (item.get("symbol") or "").strip().upper()
        if not sym or sym in seen:
            continue
        seen.add(sym)
        name = item.get("shortname") or item.get("longname") or item.get("name") or sym
        qtype = item.get("typeDisp") or item.get("quoteType") or "Security"
        exch = item.get("exchDisp") or item.get("exchange") or ""
        results.append(
            {
                "symbol": sym,
                "name": str(name),
                "type": str(qtype),
                "exchange": str(exch),
            }
        )
        if len(results) >= max_results:
            break
    return results


@st.cache_data(ttl=1800, show_spinner=False)
def load_asset_class_prices(ticker_list: list, period: str):
    """Download asset class ETF & crypto proxy prices without dropping rows due to weekend/holiday differences."""
    if not ticker_list:
        return pd.DataFrame()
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
    prices_df = prices_df.reindex(columns=[t for t in ticker_list if t in prices_df.columns])
    return prices_df.sort_index().ffill()


def _parse_compact_number(raw_str):
    """Parse financial strings like '$3.14T', '24.15B', '0.77%', '13.95' into floats (percentages as decimals)."""
    if raw_str is None:
        return None
    s = str(raw_str).strip().replace(",", "").replace("$", "").replace(" ", "")
    if not s or s in ("-", "—", "N/A", "n/a", "None", "nan"):
        return None
    is_pct = s.endswith("%")
    if is_pct:
        s = s[:-1]
    mult = 1.0
    if s.endswith(("T", "t")):
        mult, s = 1e12, s[:-1]
    elif s.endswith(("B", "b")):
        mult, s = 1e9, s[:-1]
    elif s.endswith(("M", "m")):
        mult, s = 1e6, s[:-1]
    elif s.endswith(("K", "k")):
        mult, s = 1e3, s[:-1]
    try:
        val = float(s) * mult
        return (val / 100.0) if is_pct else val
    except Exception:
        return None


def _sic_to_sector(sic_code, sic_desc: str = "") -> str:
    """Map SEC 4-digit SIC code / description to a clean market sector label."""
    desc_l = (sic_desc or "").lower()
    if any(k in desc_l for k in ("semiconductor", "computer", "software", "electronic", "data processing", "prepackaged")):
        return "Technology"
    if any(k in desc_l for k in ("pharmaceutical", "biological", "medical", "surgical", "health", "hospital")):
        return "Healthcare"
    if any(k in desc_l for k in ("bank", "credit", "insurance", "investment", "security broker", "finance")):
        return "Financial Services"
    if any(k in desc_l for k in ("petroleum", "oil", "crude", "natural gas", "coal")):
        return "Energy"
    if any(k in desc_l for k in ("real estate", "reit")):
        return "Real Estate"
    if any(k in desc_l for k in ("electric", "utility", "water supply", "gas distribution")):
        return "Utilities"
    if any(k in desc_l for k in ("telecommunications", "broadcast", "motion picture", "cable", "telephone")):
        return "Communication Services"
    if any(k in desc_l for k in ("retail", "restaurant", "apparel", "motor vehicle", "hotel", "lodging")):
        return "Consumer Cyclical"
    if any(k in desc_l for k in ("food", "beverage", "grocery", "soap", "tobacco")):
        return "Consumer Defensive"
    if any(k in desc_l for k in ("mining", "metal", "chemical", "steel", "paper", "lumber")):
        return "Basic Materials"
    try:
        code = int(str(sic_code).strip())
    except Exception:
        return "N/A"
    if 1000 <= code <= 1499:
        return "Energy" if 1300 <= code <= 1399 else "Basic Materials"
    if 1500 <= code <= 1799 or 3700 <= code <= 3799 or 4000 <= code <= 4799:
        return "Industrials"
    if 2000 <= code <= 2199:
        return "Consumer Defensive"
    if 2830 <= code <= 2839 or 3840 <= code <= 3859 or 8000 <= code <= 8099:
        return "Healthcare"
    if 2900 <= code <= 2999:
        return "Energy"
    if 3570 <= code <= 3579 or 3660 <= code <= 3699 or 7370 <= code <= 7379:
        return "Technology"
    if 4800 <= code <= 4899:
        return "Communication Services"
    if 4900 <= code <= 4999:
        return "Utilities"
    if 5200 <= code <= 5999:
        return "Consumer Cyclical"
    if 6000 <= code <= 6499 or 6700 <= code <= 6799:
        return "Financial Services"
    if 6500 <= code <= 6599:
        return "Real Estate"
    return "Industrials"


def _fetch_finviz_fundamentals(ticker: str) -> dict:
    """Fetch public Finviz quote snapshot fundamentals as a live cloud fallback."""
    sym = (ticker or "").strip().upper()
    if not sym or "-" in sym or "^" in sym or "=" in sym:
        return {}
    out = {}
    try:
        url = f"https://finviz.com/quote.ashx?t={urllib.parse.quote(sym)}"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            page_html = resp.read().decode("utf-8", errors="ignore")
        cells = re.findall(
            r"<td[^>]*class=[\"'][^\"']*snapshot-td2[^\"']*[\"'][^>]*>(.*?)</td>",
            page_html,
            flags=re.S | re.I,
        )
        kv = {}
        for i in range(0, len(cells) - 1, 2):
            k = html.unescape(re.sub(r"<[^>]+>", "", cells[i])).strip()
            v = html.unescape(re.sub(r"<[^>]+>", "", cells[i + 1])).strip()
            if k and v:
                kv[k] = v

        if "Market Cap" in kv:
            out["marketCap"] = _parse_compact_number(kv["Market Cap"])
        if "P/E" in kv:
            out["trailingPE"] = _parse_compact_number(kv["P/E"])
        if "Forward P/E" in kv:
            out["forwardPE"] = _parse_compact_number(kv["Forward P/E"])
        if "Beta" in kv:
            out["beta"] = _parse_compact_number(kv["Beta"])
        if "P/B" in kv:
            out["priceToBook"] = _parse_compact_number(kv["P/B"])
        if "EPS (ttm)" in kv:
            out["trailingEps"] = _parse_compact_number(kv["EPS (ttm)"])
        if "EPS next Y" in kv and "%" not in kv["EPS next Y"]:
            out["forwardEps"] = _parse_compact_number(kv["EPS next Y"])
        if "Target Price" in kv:
            out["targetMeanPrice"] = _parse_compact_number(kv["Target Price"])
        if "Sales" in kv:
            out["totalRevenue"] = _parse_compact_number(kv["Sales"])
        if "Gross Margin" in kv:
            out["grossMargins"] = _parse_compact_number(kv["Gross Margin"])
        if "Oper. Margin" in kv:
            out["operatingMargins"] = _parse_compact_number(kv["Oper. Margin"])
        if "Profit Margin" in kv:
            out["profitMargins"] = _parse_compact_number(kv["Profit Margin"])
        if "ROE" in kv:
            out["returnOnEquity"] = _parse_compact_number(kv["ROE"])
        if "Debt/Eq" in kv:
            de = _parse_compact_number(kv["Debt/Eq"])
            if de is not None:
                out["debtToEquity"] = de * 100.0
        if "Employees" in kv:
            emp = _parse_compact_number(kv["Employees"])
            if emp is not None:
                out["employees"] = int(emp)
        for dk in ("Dividend %", "Dividend Est.", "Dividend TTM"):
            if dk in kv and kv[dk] not in ("-", "—"):
                raw_d = kv[dk]
                m_pct = re.search(r"(\d+(?:\.\d+)?)\s*%", raw_d)
                if m_pct:
                    out["dividendYield"] = float(m_pct.group(1)) / 100.0
                m_rate = re.match(r"^\s*\$?(\d+(?:\.\d+)?)", raw_d)
                if m_rate and dk != "Dividend %":
                    out["dividendRate"] = float(m_rate.group(1))
                if "dividendYield" in out:
                    break
        if "52W Range" in kv and "-" in kv["52W Range"]:
            parts = [p.strip() for p in kv["52W Range"].split("-", 1)]
            lo = _parse_compact_number(parts[0])
            hi = _parse_compact_number(parts[1])
            if lo is not None and hi is not None and hi > lo:
                out["fiftyTwoWeekLow"] = lo
                out["fiftyTwoWeekHigh"] = hi
        m_sec = re.search(r"f=sec_[^\"']+[\"'][^>]*>([^<]+)<", page_html, flags=re.I)
        if m_sec:
            out["sector"] = html.unescape(m_sec.group(1)).strip()
        m_ind = re.search(r"f=ind_[^\"']+[\"'][^>]*>([^<]+)<", page_html, flags=re.I)
        if m_ind:
            out["industry"] = html.unescape(m_ind.group(1)).strip()
    except Exception:
        return {}
    return {k: v for k, v in out.items() if v is not None}


def _fetch_stockanalysis_fundamentals(ticker: str) -> dict:
    """Fetch public StockAnalysis statistics table as a secondary live cloud fallback."""
    sym = (ticker or "").strip().upper()
    if not sym or "-" in sym or "^" in sym or "=" in sym:
        return {}
    out = {}
    try:
        url = f"https://stockanalysis.com/stocks/{urllib.parse.quote(sym.lower())}/statistics/"
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            page_html = resp.read().decode("utf-8", errors="ignore")
        rows = re.findall(
            r"<tr[^>]*>\s*<td[^>]*>(.*?)</td>\s*<td[^>]*>(.*?)</td>",
            page_html,
            flags=re.S | re.I,
        )
        kv = {}
        for k_raw, v_raw in rows:
            k = html.unescape(re.sub(r"<[^>]+>", "", k_raw)).strip().lower()
            v = html.unescape(re.sub(r"<[^>]+>", "", v_raw)).strip()
            if k and v and k not in kv:
                kv[k] = v

        mapping = [
            ("market cap", "marketCap"),
            ("enterprise value", "enterpriseValue"),
            ("pe ratio", "trailingPE"),
            ("forward pe", "forwardPE"),
            ("beta (5y)", "beta"),
            ("dividend yield", "dividendYield"),
            ("dividend per share", "dividendRate"),
            ("price target", "targetMeanPrice"),
            ("revenue", "totalRevenue"),
            ("gross margin", "grossMargins"),
            ("operating margin", "operatingMargins"),
            ("profit margin", "profitMargins"),
            ("return on equity (roe)", "returnOnEquity"),
            ("cash & cash equivalents", "totalCash"),
            ("total debt", "totalDebt"),
            ("free cash flow", "freeCashflow"),
            ("earnings per share (eps)", "trailingEps"),
        ]
        for label, field in mapping:
            if label in kv:
                val = _parse_compact_number(kv[label])
                if val is not None:
                    out[field] = val
        if "analyst count" in kv:
            ac = _parse_compact_number(kv["analyst count"])
            if ac is not None:
                out["analystCount"] = int(ac)
        if "debt / equity" in kv:
            de = _parse_compact_number(kv["debt / equity"])
            if de is not None:
                out["debtToEquity"] = de * 100.0
    except Exception:
        return {}
    return {k: v for k, v in out.items() if v is not None}


def _fetch_yahoo_search_metadata(ticker: str) -> dict:
    """Fetch company name, sector, industry, exchange & quoteType from Yahoo v1 search endpoint."""
    sym = (ticker or "").strip().upper()
    if not sym:
        return {}
    try:
        params = urllib.parse.urlencode({"q": sym, "quotesCount": 6, "newsCount": 0})
        url = f"https://query2.finance.yahoo.com/v1/finance/search?{params}"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"},
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        for item in (data.get("quotes") or []):
            if str(item.get("symbol", "")).strip().upper() == sym:
                return {
                    "name": item.get("longname") or item.get("shortname"),
                    "shortName": item.get("shortname") or item.get("longname"),
                    "sector": item.get("sectorDisp") or item.get("sector"),
                    "industry": item.get("industryDisp") or item.get("industry"),
                    "exchange": item.get("exchDisp") or item.get("exchange"),
                    "quoteType": item.get("quoteType"),
                }
    except Exception:
        pass
    return {}


def _compute_live_beta_5y(ticker: str):
    """Compute live 5-Year Monthly Beta vs. SPY (fallback to 1Y Daily Beta for recent IPOs)."""
    sym = (ticker or "").strip().upper()
    if not sym:
        return None
    if sym == "SPY":
        return 1.0
    try:
        raw_m = yf.download([sym, "SPY"], period="5y", interval="1mo", auto_adjust=True, progress=False, multi_level_index=True)
        if raw_m is not None and not raw_m.empty and isinstance(raw_m.columns, pd.MultiIndex) and "Close" in raw_m.columns:
            closes = raw_m["Close"]
            if sym in closes.columns and "SPY" in closes.columns:
                rets = closes[[sym, "SPY"]].pct_change().dropna()
                if len(rets) >= 12 and float(rets["SPY"].var()) > 0:
                    return float(rets[sym].cov(rets["SPY"]) / rets["SPY"].var())
    except Exception:
        pass
    try:
        raw_d = yf.download([sym, "SPY"], period="1y", interval="1d", auto_adjust=True, progress=False, multi_level_index=True)
        if raw_d is not None and not raw_d.empty and isinstance(raw_d.columns, pd.MultiIndex) and "Close" in raw_d.columns:
            closes = raw_d["Close"]
            if sym in closes.columns and "SPY" in closes.columns:
                rets = closes[[sym, "SPY"]].pct_change().dropna()
                if len(rets) >= 20 and float(rets["SPY"].var()) > 0:
                    return float(rets[sym].cov(rets["SPY"]) / rets["SPY"].var())
    except Exception:
        pass
    return None


def _extract_sec_latest_fundamentals(ticker: str, current_price: float = None) -> dict:
    """Backfill Sector, HQ, Market Cap, Trailing P/E, Revenue, Cash, Debt from official SEC EDGAR APIs."""
    sym = (ticker or "").strip().upper()
    if not sym or "-" in sym or "^" in sym:
        return {}
    out = {}
    try:
        cik_map = load_sec_cik_map()
        cik_str = cik_map.get(sym) or cik_map.get(sym.replace("-", "."))
        if not cik_str:
            return {}
        sub_url = f"https://data.sec.gov/submissions/CIK{cik_str}.json"
        req = urllib.request.Request(
            sub_url,
            headers={"User-Agent": "PulseQuantWorkstation/1.0 (analytics@pulsequant.app)"},
        )
        with urllib.request.urlopen(req, timeout=6) as resp:
            sub = json.loads(resp.read().decode("utf-8"))
        if sub.get("name"):
            out["name"] = str(sub["name"]).title() if str(sub["name"]).isupper() else str(sub["name"])
        sic_desc = str(sub.get("sicDescription") or "").strip()
        if sic_desc:
            out["industry"] = sic_desc.title() if sic_desc.isupper() else sic_desc
        sec_mapped = _sic_to_sector(sub.get("sic"), sic_desc)
        if sec_mapped and sec_mapped != "N/A":
            out["sector"] = sec_mapped
        exchs = sub.get("exchanges") or []
        if exchs and exchs[0]:
            out["exchange"] = str(exchs[0])
        biz_addr = ((sub.get("addresses") or {}).get("business")) or {}
        hq_parts = [biz_addr.get("city"), biz_addr.get("stateOrCountry")]
        hq_clean = ", ".join(str(p).strip() for p in hq_parts if p)
        if hq_clean:
            out["hq"] = hq_clean

        url_cf = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik_str}.json"
        req_cf = urllib.request.Request(
            url_cf,
            headers={"User-Agent": "PulseQuantWorkstation/1.0 (analytics@pulsequant.app)"},
        )
        with urllib.request.urlopen(req_cf, timeout=7) as resp_cf:
            cf_data = json.loads(resp_cf.read().decode("utf-8"))
        facts = cf_data.get("facts") or {}
        dei = facts.get("dei") or {}
        gaap = facts.get("us-gaap") or {}

        def _latest_instant(ns_dict, tags, unit_name):
            for tg in tags:
                obj = ns_dict.get(tg)
                if not isinstance(obj, dict):
                    continue
                entries = (obj.get("units") or {}).get(unit_name) or []
                valid = [e for e in entries if e.get("val") is not None and e.get("end")]
                if valid:
                    valid.sort(key=lambda e: (str(e.get("end", "")), str(e.get("filed", ""))), reverse=True)
                    return float(valid[0]["val"])
            return None

        def _ttm_flow(ns_dict, tags, unit_name):
            for tg in tags:
                obj = ns_dict.get(tg)
                if not isinstance(obj, dict):
                    continue
                entries = (obj.get("units") or {}).get(unit_name) or []
                q_by_end = {}
                ann_list = []
                for e in entries:
                    val, s_dt, e_dt = e.get("val"), e.get("start"), e.get("end")
                    if val is None or not s_dt or not e_dt:
                        continue
                    try:
                        days = (pd.to_datetime(e_dt) - pd.to_datetime(s_dt)).days
                    except Exception:
                        continue
                    filed = str(e.get("filed") or "")
                    if 60 <= days <= 115:
                        prev = q_by_end.get(e_dt)
                        if prev is None or filed > prev[0]:
                            q_by_end[e_dt] = (filed, float(val))
                    elif 300 <= days <= 400 and str(e.get("form") or "").upper().startswith(("10-K", "20-F")):
                        ann_list.append((e_dt, filed, float(val)))
                if len(q_by_end) >= 4:
                    latest_4 = sorted(q_by_end.items(), key=lambda x: x[0], reverse=True)[:4]
                    return sum(v[1][1] for v in latest_4)
                if ann_list:
                    ann_list.sort(key=lambda x: (x[0], x[1]), reverse=True)
                    return ann_list[0][2]
            return None

        shares = _latest_instant(dei, ["EntityCommonStockSharesOutstanding"], "shares")
        if shares is None:
            shares = _latest_instant(gaap, ["CommonStockSharesOutstanding", "WeightedAverageNumberOfDilutedSharesOutstanding"], "shares")
        if shares and shares > 0 and current_price and current_price > 0:
            out["marketCap"] = float(shares) * float(current_price)

        eps_ttm = _ttm_flow(gaap, ["EarningsPerShareDiluted", "EarningsPerShareBasic"], "USD/shares")
        ni_ttm = _ttm_flow(gaap, ["NetIncomeLoss"], "USD")
        if eps_ttm is None and ni_ttm is not None and shares and shares > 0:
            eps_ttm = ni_ttm / shares
        if eps_ttm is not None:
            out["trailingEps"] = eps_ttm
            if eps_ttm > 0 and current_price and current_price > 0:
                out["trailingPE"] = float(current_price) / float(eps_ttm)

        rev_ttm = _ttm_flow(gaap, ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"], "USD")
        if rev_ttm is not None:
            out["totalRevenue"] = rev_ttm
            if ni_ttm is not None and rev_ttm > 0:
                out["profitMargins"] = ni_ttm / rev_ttm
        cash_v = _latest_instant(gaap, ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsAndShortTermInvestments"], "USD")
        if cash_v is not None:
            out["totalCash"] = cash_v
        eq_v = _latest_instant(gaap, ["StockholdersEquity"], "USD")
        if eq_v and eq_v > 0 and out.get("marketCap"):
            out["priceToBook"] = out["marketCap"] / eq_v
            if ni_ttm is not None:
                out["returnOnEquity"] = ni_ttm / eq_v
    except Exception:
        pass
    return {k: v for k, v in out.items() if v is not None}


def _normalize_div_yield_decimal(raw_yield, div_rate=None, current_price=None):
    """Return dividend yield unambiguously as a decimal ratio (e.g. 0.0077 for 0.77%)."""
    if isinstance(div_rate, (int, float)) and not pd.isna(div_rate) and div_rate >= 0:
        if isinstance(current_price, (int, float)) and not pd.isna(current_price) and current_price > 0:
            return float(div_rate) / float(current_price)
    if isinstance(raw_yield, (int, float)) and not pd.isna(raw_yield) and raw_yield >= 0:
        v = float(raw_yield)
        if v == 0.0:
            return 0.0
        return (v / 100.0) if v > 0.25 else v
    return None


@st.cache_data(ttl=1800, show_spinner=False)
def load_company_profile(ticker: str):
    sym = (ticker or "").strip().upper()
    profile = {
        "name": sym,
        "shortName": sym,
        "quoteType": "EQUITY",
        "exchange": "",
        "sector": "N/A",
        "industry": "N/A",
        "hq": "N/A",
        "website": "",
        "employees": None,
        "summary": "",
        "marketCap": None,
        "enterpriseValue": None,
        "trailingPE": None,
        "forwardPE": None,
        "priceToBook": None,
        "trailingEps": None,
        "forwardEps": None,
        "totalRevenue": None,
        "grossMargins": None,
        "operatingMargins": None,
        "profitMargins": None,
        "returnOnEquity": None,
        "debtToEquity": None,
        "totalCash": None,
        "totalDebt": None,
        "freeCashflow": None,
        "dividendYield": None,
        "dividendRate": None,
        "expenseRatio": None,
        "beta": None,
        "fiftyTwoWeekLow": None,
        "fiftyTwoWeekHigh": None,
        "targetLowPrice": None,
        "targetMeanPrice": None,
        "targetHighPrice": None,
        "analystCount": None,
        "consensus": None,
        "volume24Hr": None,
        "averageVolume": None,
        "circulatingSupply": None,
        "dayHigh": None,
        "dayLow": None,
    }
    news_items = []
    current_price = None

    def _is_missing(key: str) -> bool:
        v = profile.get(key)
        if v is None:
            return True
        if isinstance(v, float) and np.isnan(v):
            return True
        if isinstance(v, str) and v.strip() in ("", "N/A", "—"):
            return True
        if key in ("name", "shortName") and str(v).strip().upper() == sym:
            return True
        return False

    def _fill(data_dict: dict):
        if not isinstance(data_dict, dict):
            return
        for k, v in data_dict.items():
            if k not in profile or v is None:
                continue
            if isinstance(v, float) and np.isnan(v):
                continue
            if isinstance(v, str) and v.strip() in ("", "N/A", "—"):
                continue
            if _is_missing(k):
                profile[k] = v

    # --- Tier 1: yfinance Ticker.info (primary) ---
    tk = None
    try:
        tk = yf.Ticker(sym)
        info = tk.info or {}
        if isinstance(info, dict) and info:
            current_price = info.get("currentPrice") or info.get("regularMarketPrice") or info.get("previousClose")
            city = info.get("city") or ""
            state = info.get("state") or ""
            country = info.get("country") or ""
            hq_parts = [p for p in (city, state, country) if p]
            raw_tady = info.get("trailingAnnualDividendYield")
            div_rate_info = info.get("dividendRate") or info.get("trailingAnnualDividendRate")
            if isinstance(raw_tady, (int, float)) and not pd.isna(raw_tady) and raw_tady >= 0:
                div_y_clean = float(raw_tady)
            else:
                div_y_clean = _normalize_div_yield_decimal(
                    info.get("dividendYield") or info.get("yield"),
                    div_rate=div_rate_info,
                    current_price=current_price,
                )
            _fill(
                {
                    "name": info.get("longName") or info.get("shortName"),
                    "shortName": info.get("shortName"),
                    "quoteType": info.get("quoteType"),
                    "exchange": info.get("exchange") or info.get("fullExchangeName"),
                    "sector": info.get("sector") or info.get("category"),
                    "industry": info.get("industry") or info.get("fundFamily"),
                    "hq": ", ".join(hq_parts) if hq_parts else None,
                    "website": info.get("website"),
                    "employees": info.get("fullTimeEmployees"),
                    "summary": info.get("longBusinessSummary") or info.get("description"),
                    "marketCap": info.get("marketCap") or info.get("totalAssets"),
                    "enterpriseValue": info.get("enterpriseValue"),
                    "trailingPE": info.get("trailingPE"),
                    "forwardPE": info.get("forwardPE"),
                    "priceToBook": info.get("priceToBook"),
                    "trailingEps": info.get("trailingEps"),
                    "forwardEps": info.get("forwardEps"),
                    "totalRevenue": info.get("totalRevenue"),
                    "grossMargins": info.get("grossMargins"),
                    "operatingMargins": info.get("operatingMargins"),
                    "profitMargins": info.get("profitMargins"),
                    "returnOnEquity": info.get("returnOnEquity"),
                    "debtToEquity": info.get("debtToEquity"),
                    "totalCash": info.get("totalCash"),
                    "totalDebt": info.get("totalDebt"),
                    "freeCashflow": info.get("freeCashflow"),
                    "dividendYield": div_y_clean,
                    "dividendRate": div_rate_info,
                    "expenseRatio": info.get("netExpenseRatio") or info.get("annualReportExpenseRatio"),
                    "beta": info.get("beta") or info.get("beta3Year"),
                    "fiftyTwoWeekLow": info.get("fiftyTwoWeekLow"),
                    "fiftyTwoWeekHigh": info.get("fiftyTwoWeekHigh"),
                    "targetLowPrice": info.get("targetLowPrice"),
                    "targetMeanPrice": info.get("targetMeanPrice"),
                    "targetHighPrice": info.get("targetHighPrice"),
                    "analystCount": info.get("numberOfAnalystOpinions"),
                    "consensus": info.get("recommendationKey"),
                    "volume24Hr": info.get("volume24Hr") or info.get("regularMarketVolume") or info.get("volume"),
                    "averageVolume": info.get("averageVolume") or info.get("averageDailyVolume10Day"),
                    "circulatingSupply": info.get("circulatingSupply"),
                    "dayHigh": info.get("dayHigh") or info.get("regularMarketDayHigh"),
                    "dayLow": info.get("dayLow") or info.get("regularMarketDayLow"),
                }
            )
    except Exception:
        pass

    # --- Tier 2: yfinance fast_info, analyst_price_targets & earnings_estimate ---
    core_keys = ("marketCap", "trailingPE", "forwardPE", "beta", "dividendYield", "sector", "fiftyTwoWeekLow", "targetMeanPrice")
    if any(_is_missing(k) for k in core_keys) and tk is not None:
        try:
            fi = tk.fast_info
            if fi is not None:
                fi_get = lambda k: fi.get(k) if hasattr(fi, "get") else getattr(fi, k, None)
                if not current_price:
                    current_price = fi_get("last_price") or fi_get("lastPrice") or fi_get("previous_close")
                _fill(
                    {
                        "marketCap": fi_get("market_cap") or fi_get("marketCap"),
                        "fiftyTwoWeekLow": fi_get("year_low") or fi_get("yearLow"),
                        "fiftyTwoWeekHigh": fi_get("year_high") or fi_get("yearHigh"),
                        "dayHigh": fi_get("day_high") or fi_get("dayHigh"),
                        "dayLow": fi_get("day_low") or fi_get("dayLow"),
                        "exchange": fi_get("exchange"),
                        "volume24Hr": fi_get("last_volume") or fi_get("lastVolume"),
                        "averageVolume": fi_get("three_month_average_volume") or fi_get("threeMonthAverageVolume"),
                    }
                )
        except Exception:
            pass

        if any(_is_missing(k) for k in ("targetLowPrice", "targetMeanPrice", "targetHighPrice")):
            try:
                apt = getattr(tk, "analyst_price_targets", None)
                if isinstance(apt, dict) and apt:
                    _fill(
                        {
                            "targetLowPrice": apt.get("low"),
                            "targetMeanPrice": apt.get("mean") or apt.get("median"),
                            "targetHighPrice": apt.get("high"),
                        }
                    )
            except Exception:
                pass

        if _is_missing("forwardPE") or _is_missing("forwardEps"):
            try:
                ee = getattr(tk, "earnings_estimate", None)
                if isinstance(ee, pd.DataFrame) and not ee.empty and "avg" in ee.columns:
                    fwd_eps = None
                    for row_k in ("+1y", "0y"):
                        if row_k in ee.index and pd.notna(ee.loc[row_k, "avg"]):
                            fwd_eps = float(ee.loc[row_k, "avg"])
                            break
                    if fwd_eps and fwd_eps > 0:
                        _fill({"forwardEps": fwd_eps})
                        if current_price and current_price > 0:
                            _fill({"forwardPE": float(current_price) / fwd_eps})
            except Exception:
                pass

    # Ensure we have a live current_price & 52W range from 1Y OHLCV
    if current_price is None or _is_missing("fiftyTwoWeekLow") or _is_missing("fiftyTwoWeekHigh"):
        try:
            ohlcv_1y_fb = load_single_stock_ohlcv(sym, "1y")
            if not ohlcv_1y_fb.empty and "Close" in ohlcv_1y_fb.columns:
                if current_price is None:
                    current_price = float(ohlcv_1y_fb["Close"].dropna().iloc[-1])
                lo_52 = float(ohlcv_1y_fb["Low"].min()) if "Low" in ohlcv_1y_fb.columns else float(ohlcv_1y_fb["Close"].min())
                hi_52 = float(ohlcv_1y_fb["High"].max()) if "High" in ohlcv_1y_fb.columns else float(ohlcv_1y_fb["Close"].max())
                _fill({"fiftyTwoWeekLow": lo_52, "fiftyTwoWeekHigh": hi_52})
        except Exception:
            pass

    # --- Tier 3: Yahoo Finance v1/finance/search (Name, Sector, Industry, Exchange) ---
    if any(_is_missing(k) for k in ("name", "sector", "industry", "exchange")):
        _fill(_fetch_yahoo_search_metadata(sym))

    # --- Tier 4: Live Finviz & StockAnalysis Fundamentals ---
    if any(_is_missing(k) for k in ("marketCap", "trailingPE", "forwardPE", "beta", "dividendYield", "sector", "targetMeanPrice")):
        _fill(_fetch_finviz_fundamentals(sym))
    if any(_is_missing(k) for k in ("marketCap", "trailingPE", "forwardPE", "beta", "dividendYield", "targetMeanPrice")):
        _fill(_fetch_stockanalysis_fundamentals(sym))

    # --- Tier 5: Official SEC EDGAR Submissions + XBRL CompanyFacts ---
    if any(_is_missing(k) for k in ("marketCap", "trailingPE", "sector", "industry", "totalRevenue")):
        _fill(_extract_sec_latest_fundamentals(sym, current_price=current_price))

    # --- Tier 6: Pure Live Price & Dividend Math (5Y Monthly Beta + TTM Dividends) ---
    if _is_missing("beta"):
        b_live = _compute_live_beta_5y(sym)
        if b_live is not None and np.isfinite(b_live):
            _fill({"beta": b_live})

    if _is_missing("dividendYield") and tk is not None:
        try:
            hist_div = tk.history(period="1y", interval="1d", actions=True, auto_adjust=False)
            if isinstance(hist_div, pd.DataFrame) and "Dividends" in hist_div.columns:
                ttm_div = float(hist_div["Dividends"].fillna(0.0).sum())
                if current_price and current_price > 0:
                    _fill({"dividendRate": ttm_div, "dividendYield": ttm_div / float(current_price)})
        except Exception:
            pass

    if profile["dividendRate"] is not None and current_price and current_price > 0 and profile["dividendYield"] is None:
        profile["dividendYield"] = float(profile["dividendRate"]) / float(current_price)

    # --- Live News Feed ---
    try:
        tk_n = tk or yf.Ticker(sym)
        raw_news = tk_n.news or []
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
                if pub_raw:
                    try:
                        dt_utc = datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
                        pub_str = dt_utc.astimezone(MN_TZ).strftime("%m/%d/%Y · %I:%M %p %Z")
                    except Exception:
                        pub_str = pub_raw[:10]
                else:
                    pub_str = ""
            else:
                title = item.get("title") or ""
                provider = item.get("publisher") or "Market News"
                link = item.get("link") or "#"
                ts = item.get("providerPublishTime")
                pub_str = datetime.fromtimestamp(ts, tz=MN_TZ).strftime("%m/%d/%Y · %I:%M %p %Z") if ts else ""
            if title:
                news_items.append({"title": title, "provider": provider, "link": link, "date": pub_str})
    except Exception:
        news_items = []

    return profile, news_items

def format_compact_currency(val, is_eps: bool = False) -> str:
    if val is None or pd.isna(val):
        return "—"
    try:
        v = float(val)
    except Exception:
        return "—"
    if is_eps:
        return f"${v:,.2f}"
    sign = "-" if v < 0 else ""
    av = abs(v)
    if av >= 1e12:
        return f"{sign}${av / 1e12:.2f}T"
    if av >= 1e9:
        return f"{sign}${av / 1e9:.2f}B"
    if av >= 1e6:
        return f"{sign}${av / 1e6:.2f}M"
    if av >= 1e3:
        return f"{sign}${av / 1e3:.1f}K"
    return f"{sign}${av:,.2f}"


def format_pct_ratio(val) -> str:
    if val is None or pd.isna(val):
        return "—"
    try:
        v = float(val)
    except Exception:
        return "—"
    return f"{v * 100:.2f}%"


@st.cache_data(ttl=3600, show_spinner=False)
def load_financial_statements(ticker: str):
    """Fetch Annual & Quarterly Income Statement, Balance Sheet, and Cash Flow Statement via yfinance."""
    result = {
        "income_annual": pd.DataFrame(),
        "income_quarterly": pd.DataFrame(),
        "balance_annual": pd.DataFrame(),
        "balance_quarterly": pd.DataFrame(),
        "cashflow_annual": pd.DataFrame(),
        "cashflow_quarterly": pd.DataFrame(),
    }
    try:
        tk = yf.Ticker(ticker)
        attr_map = [
            ("income_annual", ("income_stmt", "financials")),
            ("income_quarterly", ("quarterly_income_stmt", "quarterly_financials")),
            ("balance_annual", ("balance_sheet",)),
            ("balance_quarterly", ("quarterly_balance_sheet",)),
            ("cashflow_annual", ("cashflow", "cash_flow")),
            ("cashflow_quarterly", ("quarterly_cashflow", "quarterly_cash_flow")),
        ]
        for key, attrs in attr_map:
            for attr in attrs:
                try:
                    df = getattr(tk, attr, None)
                    if isinstance(df, pd.DataFrame) and not df.empty:
                        result[key] = df.copy()
                        break
                except Exception:
                    continue
    except Exception:
        pass
    return result


@st.cache_data(ttl=3600, show_spinner=False)
def load_sec_company_facts(ticker: str):
    """Fetch official SEC EDGAR XBRL CompanyFacts JSON to backfill any line items Yahoo Finance omits."""
    sym = (ticker or "").strip().upper()
    if not sym:
        return {}
    try:
        cik_map = load_sec_cik_map()
        cik_str = cik_map.get(sym) or cik_map.get(sym.replace("-", "."))
        if not cik_str:
            return {}
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik_str}.json"
        req = urllib.request.Request(
            url,
            headers={"User-Agent": "PulseQuantWorkstation/1.0 (analytics@pulsequant.app)"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return (data.get("facts") or {}).get("us-gaap") or {}
    except Exception:
        return {}


def _extract_sec_xbrl_series(us_gaap: dict, tag_list: list, unit_keys: tuple, target_cols: list, freq: str = "Annual"):
    """Match SEC EDGAR XBRL facts onto the statement's YYYY-MM-DD period columns."""
    if not us_gaap or not target_cols:
        return None
    want_annual = str(freq).lower().startswith("a")
    target_dts = []
    for c in target_cols:
        try:
            target_dts.append((c, pd.to_datetime(c)))
        except Exception:
            continue
    if not target_dts:
        return None

    matched = {}
    for tag in tag_list:
        tag_obj = us_gaap.get(tag)
        if not isinstance(tag_obj, dict):
            continue
        units = tag_obj.get("units") or {}
        entries = []
        for uk in unit_keys:
            if uk in units and isinstance(units[uk], list):
                entries = units[uk]
                break
        if not entries:
            continue

        # Collect candidates per end date; prefer 10-K/10-Q and exact duration
        candidates = []
        for e in entries:
            val = e.get("val")
            end_s = e.get("end")
            if val is None or not end_s:
                continue
            form = str(e.get("form") or "").upper()
            if want_annual and not form.startswith(("10-K", "20-F")):
                continue
            if (not want_annual) and not form.startswith(("10-Q", "10-K")):
                continue
            start_s = e.get("start")
            if start_s:
                try:
                    days = (pd.to_datetime(end_s) - pd.to_datetime(start_s)).days
                    if want_annual and not (300 <= days <= 400):
                        continue
                    if (not want_annual) and not (60 <= days <= 115):
                        continue
                except Exception:
                    pass
            try:
                end_dt = pd.to_datetime(end_s)
                filed_s = str(e.get("filed") or "")
                candidates.append((end_dt, filed_s, float(val)))
            except Exception:
                continue

        if not candidates:
            continue

        for col_lbl, col_dt in target_dts:
            if col_lbl in matched:
                continue
            # Allow up to 10-day calendar tolerance (e.g. Apple's 52/53-week fiscal calendar Sept 26 vs Sept 30)
            near = [c for c in candidates if abs((c[0] - col_dt).days) <= 10]
            if near:
                near.sort(key=lambda x: (abs((x[0] - col_dt).days), x[1]), reverse=False)
                # Prefer most recently filed among closest date matches
                best_gap = abs((near[0][0] - col_dt).days)
                same_gap = [c for c in near if abs((c[0] - col_dt).days) == best_gap]
                same_gap.sort(key=lambda x: x[1], reverse=True)
                matched[col_lbl] = same_gap[0][2]

        if len(matched) == len(target_dts):
            break

    if not matched:
        return None
    return pd.Series({c: matched.get(c, np.nan) for c in target_cols}, dtype=float)


def format_statement_value(row_name: str, val) -> str:
    """Format financial statement cell by unit type (rates as %, shares as count, EPS as $x.xx, currency as $x.xxB)."""
    if val is None or pd.isna(val):
        return "—"
    try:
        v = float(val)
    except Exception:
        return "—"

    upper = str(row_name).upper()
    if re.search(r"\b(?:TAX RATE|MARGIN|RATIO|PERCENT)\b", upper) and abs(v) <= 1000.0:
        return f"{v * 100:.2f}%" if abs(v) <= 1.5 else f"{v:.2f}%"
    if re.search(r"\b(?:EPS|PER SHARE)\b", upper):
        return f"${v:,.2f}"
    if re.search(r"\b(?:SHARES|SHARE ISSUED|ORDINARY SHARES|TREASURY SHARES)\b", upper):
        sign = "-" if v < 0 else ""
        av = abs(v)
        if av >= 1e9:
            return f"{sign}{av / 1e9:.2f}B"
        if av >= 1e6:
            return f"{sign}{av / 1e6:.2f}M"
        if av >= 1e3:
            return f"{sign}{av / 1e3:.1f}K"
        return f"{sign}{av:,.0f}"
    return format_compact_currency(v, is_eps=False)


def _find_matching_row(df: pd.DataFrame, candidates: list):
    """Find first row matching any candidate name (exact or case-insensitive)."""
    if df is None or df.empty:
        return None
    norm_map = {str(idx).strip().lower(): idx for idx in df.index}
    for cand in candidates:
        if cand in df.index:
            return df.loc[cand]
        key = cand.strip().lower()
        if key in norm_map:
            return df.loc[norm_map[key]]
    return None


def _ensure_statement_row(df: pd.DataFrame, target_name: str, series: pd.Series):
    """Insert or backfill NaN cells for target_name using series."""
    if series is None or series.dropna().empty:
        return df
    aligned = series.reindex(df.columns)
    if target_name in df.index:
        df.loc[target_name] = df.loc[target_name].combine_first(aligned)
    else:
        df.loc[target_name] = aligned
    return df


def clean_statement_df(
    raw_df: pd.DataFrame,
    priority_rows: list = None,
    stmt_type: str = None,
    ticker: str = None,
    freq: str = "Annual",
):
    """
    Clean financial statements:
    - Sort period columns newest-first and drop sparse/mostly-empty trailing Yahoo columns (e.g. all-'—' 5th year).
    - Auto-derive missing core rows (Total Revenue, Gross Profit, EBITDA, Basic/Diluted EPS, Free Cash Flow)
      from accounting identities and backfill from official SEC EDGAR XBRL when Yahoo Finance omits them.
    - Format values accurately by unit (currency, EPS, % rates, share counts) and sort core rows to the top.
    """
    if raw_df is None or raw_df.empty:
        return pd.DataFrame(), pd.DataFrame()
    df = raw_df.copy().apply(pd.to_numeric, errors="coerce").dropna(how="all")
    if df.empty:
        return pd.DataFrame(), pd.DataFrame()

    # Format column labels as YYYY-MM-DD sorted newest-first
    col_pairs = []
    for c in df.columns:
        try:
            dt = pd.to_datetime(c)
            col_pairs.append((dt, dt.strftime("%Y-%m-%d"), c))
        except Exception:
            col_pairs.append((pd.Timestamp.min, str(c), c))
    col_pairs.sort(key=lambda x: x[0], reverse=True)
    ordered_raw_cols = [x[2] for x in col_pairs]
    ordered_labels = [x[1] for x in col_pairs]
    df = df[ordered_raw_cols]
    df.columns = ordered_labels

    # Drop sparse trailing columns where almost every line item is NaN (Yahoo's notorious empty 5th year)
    if df.shape[1] > 1:
        min_populated = max(3, int(len(df) * 0.25)) if len(df) >= 6 else 1
        valid_cols = [c for c in df.columns if int(df[c].notna().sum()) >= min_populated]
        if valid_cols:
            df = df[valid_cols]

    df = df.dropna(how="all")
    if df.empty:
        return pd.DataFrame(), pd.DataFrame()

    # Auto-derive missing core accounting lines when Yahoo drops them
    st_kind = (stmt_type or "").lower()
    if st_kind == "income":
        rev_alias = _find_matching_row(df, ["Total Revenue", "Operating Revenue", "Revenue"])
        cor = _find_matching_row(df, ["Cost Of Revenue", "Reconciled Cost Of Revenue"])
        gp = _find_matching_row(df, ["Gross Profit"])
        op_inc = _find_matching_row(df, ["Operating Income", "Total Operating Income As Reported", "EBIT"])
        op_exp = _find_matching_row(df, ["Operating Expense"])
        ni = _find_matching_row(df, ["Net Income", "Net Income Common Stockholders", "Net Income Continuous Operations"])
        depr = _find_matching_row(df, ["Reconciled Depreciation", "Depreciation And Amortization"])
        ebitda = _find_matching_row(df, ["EBITDA", "Normalized EBITDA"])
        b_sh = _find_matching_row(df, ["Basic Average Shares"])
        d_sh = _find_matching_row(df, ["Diluted Average Shares"])

        if rev_alias is not None:
            df = _ensure_statement_row(df, "Total Revenue", rev_alias)
        if gp is not None and cor is not None:
            df = _ensure_statement_row(df, "Total Revenue", gp + cor)
        if "Total Revenue" in df.index and cor is not None:
            df = _ensure_statement_row(df, "Gross Profit", df.loc["Total Revenue"] - cor)
        if op_inc is not None:
            df = _ensure_statement_row(df, "Operating Income", op_inc)
        elif "Gross Profit" in df.index and op_exp is not None:
            df = _ensure_statement_row(df, "Operating Income", df.loc["Gross Profit"] - op_exp)
        if ebitda is not None:
            df = _ensure_statement_row(df, "EBITDA", ebitda)
        if "Operating Income" in df.index and depr is not None:
            df = _ensure_statement_row(df, "EBITDA", df.loc["Operating Income"] + depr)
        if ni is not None:
            df = _ensure_statement_row(df, "Net Income", ni)
        if "Net Income" in df.index and b_sh is not None:
            df = _ensure_statement_row(df, "Basic EPS", df.loc["Net Income"] / b_sh.replace(0, np.nan))
        if "Net Income" in df.index and d_sh is not None:
            df = _ensure_statement_row(df, "Diluted EPS", df.loc["Net Income"] / d_sh.replace(0, np.nan))

        # Backfill any still-missing core Income items (e.g. Basic/Diluted EPS, Total Revenue) from SEC EDGAR XBRL
        core_xbrl_income = [
            ("Total Revenue", ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"], ("USD",)),
            ("Operating Income", ["OperatingIncomeLoss"], ("USD",)),
            ("Net Income", ["NetIncomeLoss"], ("USD",)),
            ("Basic EPS", ["EarningsPerShareBasic"], ("USD/shares",)),
            ("Diluted EPS", ["EarningsPerShareDiluted"], ("USD/shares",)),
        ]
        needs_sec = [
            item for item in core_xbrl_income
            if (item[0] not in df.index) or (df.loc[item[0]].isna().any())
        ]
        if ticker and needs_sec:
            us_gaap = load_sec_company_facts(ticker)
            if us_gaap:
                for row_lbl, tags, units in needs_sec:
                    sec_s = _extract_sec_xbrl_series(us_gaap, tags, units, list(df.columns), freq=freq)
                    if sec_s is not None:
                        df = _ensure_statement_row(df, row_lbl, sec_s)

    elif st_kind == "balance":
        ta = _find_matching_row(df, ["Total Assets"])
        tl = _find_matching_row(df, ["Total Liabilities Net Minority Interest", "Total Liab"])
        eq = _find_matching_row(df, ["Stockholders Equity", "Common Stock Equity", "Total Equity Gross Minority Interest"])
        cash = _find_matching_row(df, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
        debt = _find_matching_row(df, ["Total Debt"])
        c_debt = _find_matching_row(df, ["Current Debt", "Current Debt And Capital Lease Obligation"])
        lt_debt = _find_matching_row(df, ["Long Term Debt", "Long Term Debt And Capital Lease Obligation"])

        if eq is not None:
            df = _ensure_statement_row(df, "Stockholders Equity", eq)
        if tl is not None:
            df = _ensure_statement_row(df, "Total Liabilities Net Minority Interest", tl)
        elif ta is not None and "Stockholders Equity" in df.index:
            df = _ensure_statement_row(df, "Total Liabilities Net Minority Interest", ta - df.loc["Stockholders Equity"])
        if debt is None and c_debt is not None and lt_debt is not None:
            df = _ensure_statement_row(df, "Total Debt", c_debt.fillna(0) + lt_debt.fillna(0))
        if "Total Debt" in df.index and cash is not None:
            df = _ensure_statement_row(df, "Net Debt", df.loc["Total Debt"] - cash)

    elif st_kind == "cashflow":
        ocf = _find_matching_row(df, ["Operating Cash Flow", "Cash Flow From Continuing Operating Activities"])
        capex = _find_matching_row(df, ["Capital Expenditure", "Purchase Of PPE"])
        if ocf is not None:
            df = _ensure_statement_row(df, "Operating Cash Flow", ocf)
        if capex is not None:
            df = _ensure_statement_row(df, "Capital Expenditure", capex)
        if "Operating Cash Flow" in df.index and "Capital Expenditure" in df.index:
            df = _ensure_statement_row(
                df,
                "Free Cash Flow",
                df.loc["Operating Cash Flow"] - df.loc["Capital Expenditure"].abs(),
            )

    # Order priority rows at top (case-insensitive), push noisy all-zero / helper rows to the bottom
    low_signal_rows = {"tax effect of unusual items", "tax rate for calcs"}
    if priority_rows:
        norm_idx = {str(idx).strip().lower(): idx for idx in df.index}
        top_rows = []
        seen_idx = set()
        for r in priority_rows:
            match = r if r in df.index else norm_idx.get(r.strip().lower())
            if match is not None and match not in seen_idx:
                top_rows.append(match)
                seen_idx.add(match)
        mid_rows = []
        tail_rows = []
        for idx in df.index:
            if idx in seen_idx:
                continue
            vals = df.loc[idx].dropna()
            is_all_zero = (not vals.empty) and bool((vals.abs() < 1e-12).all())
            if is_all_zero or str(idx).strip().lower() in low_signal_rows:
                tail_rows.append(idx)
            else:
                mid_rows.append(idx)
        df = df.loc[top_rows + mid_rows + tail_rows]

    # Build human-readable string table with unit-aware formatting
    disp_rows = []
    for row_name, row_vals in df.iterrows():
        row_dict = {"Line Item": str(row_name)}
        for col_lbl in df.columns:
            row_dict[col_lbl] = format_statement_value(row_name, row_vals[col_lbl])
        disp_rows.append(row_dict)

    return pd.DataFrame(disp_rows), df


def pick_row_series(numeric_df: pd.DataFrame, candidates: list):
    if numeric_df is None or numeric_df.empty:
        return None
    for c in candidates:
        if c in numeric_df.index:
            s = numeric_df.loc[c].dropna()
            if not s.empty:
                return s
    return None


@st.cache_data(ttl=86400, show_spinner=False)
def load_sec_cik_map():
    """Fetch official SEC ticker -> CIK mapping."""
    try:
        req = urllib.request.Request(
            "https://www.sec.gov/files/company_tickers.json",
            headers={"User-Agent": "PulseQuantWorkstation/1.0 (analytics@pulsequant.app)"},
        )
        with urllib.request.urlopen(req, timeout=8) as resp:
            raw = json.loads(resp.read().decode("utf-8"))
        mapping = {}
        for _, entry in raw.items():
            sym = str(entry.get("ticker", "")).strip().upper()
            cik = entry.get("cik_str")
            if sym and cik is not None:
                mapping[sym] = str(cik).zfill(10)
        return mapping
    except Exception:
        return {}


@st.cache_data(ttl=3600, show_spinner=False)
def load_sec_filings(ticker: str):
    """Fetch recent SEC filings (10-K, 10-Q, 8-K, DEF 14A) via yfinance with official SEC EDGAR fallback."""
    sym = (ticker or "").strip().upper()
    filings = []
    cik_str = None

    # 1. Try yfinance Ticker.sec_filings
    try:
        tk = yf.Ticker(sym)
        raw_sec = getattr(tk, "sec_filings", None)
        if callable(raw_sec):
            raw_sec = raw_sec()
        if isinstance(raw_sec, dict) and "filings" in raw_sec:
            raw_sec = raw_sec["filings"]
        if isinstance(raw_sec, list):
            for item in raw_sec:
                if not isinstance(item, dict):
                    continue
                ftype = str(item.get("type") or item.get("form") or "").strip().upper()
                fdate = str(item.get("date") or item.get("filingDate") or "")[:10]
                title = str(item.get("title") or item.get("description") or f"{ftype} Filing").strip()
                exhibits = item.get("exhibits") or {}
                url = ""
                if isinstance(exhibits, dict) and ftype in exhibits:
                    url = str(exhibits[ftype])
                elif isinstance(exhibits, dict) and exhibits:
                    url = str(next(iter(exhibits.values())))
                if not url:
                    url = str(item.get("edgarUrl") or item.get("url") or "")
                if ftype and fdate:
                    filings.append(
                        {
                            "Form": ftype,
                            "Filing Date": fdate,
                            "Report Date": str(item.get("epochDate") or "")[:10] if False else "—",
                            "Description": title,
                            "URL": url,
                        }
                    )
    except Exception:
        filings = []

    # 2. Fallback / Supplement via official SEC EDGAR Submissions API
    try:
        cik_map = load_sec_cik_map()
        cik_str = cik_map.get(sym) or cik_map.get(sym.replace("-", "."))
        if cik_str and not filings:
            sub_url = f"https://data.sec.gov/submissions/CIK{cik_str}.json"
            req = urllib.request.Request(
                sub_url,
                headers={"User-Agent": "PulseQuantWorkstation/1.0 (analytics@pulsequant.app)"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                sub_data = json.loads(resp.read().decode("utf-8"))
            recent = (sub_data.get("filings") or {}).get("recent") or {}
            forms = recent.get("form") or []
            fdates = recent.get("filingDate") or []
            rdates = recent.get("reportDate") or []
            accs = recent.get("accessionNumber") or []
            docs = recent.get("primaryDocument") or []
            descs = recent.get("primaryDocDescription") or []

            keep_forms = {"10-K", "10-K/A", "10-Q", "10-Q/A", "8-K", "20-F", "6-K", "DEF 14A"}
            cik_int = str(int(cik_str))
            for i in range(min(len(forms), 120)):
                fm = str(forms[i]).strip().upper()
                if fm not in keep_forms:
                    continue
                acc_nodash = str(accs[i]).replace("-", "")
                pdoc = str(docs[i]) if i < len(docs) else ""
                doc_url = (
                    f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{pdoc}"
                    if acc_nodash and pdoc
                    else f"https://www.sec.gov/edgar/browse/?CIK={cik_str}"
                )
                desc_txt = str(descs[i]).strip() if i < len(descs) and descs[i] else f"SEC Form {fm}"
                filings.append(
                    {
                        "Form": fm,
                        "Filing Date": str(fdates[i])[:10] if i < len(fdates) else "—",
                        "Report Date": str(rdates[i])[:10] if i < len(rdates) and rdates[i] else "—",
                        "Description": desc_txt,
                        "URL": doc_url,
                    }
                )
                if len(filings) >= 25:
                    break
    except Exception:
        pass

    edgar_portal = (
        f"https://www.sec.gov/edgar/browse/?CIK={cik_str}"
        if cik_str
        else f"https://www.sec.gov/edgar/searchedgar/companysearch"
    )
    return filings, edgar_portal


@st.cache_data(ttl=3600, show_spinner=False)
def extract_latest_statement_snapshot(ticker: str):
    """Build a compact 1-row snapshot of the latest annual/quarterly Income, Balance, Cash Flow, and 10-K/10-Q."""
    stmts = load_financial_statements(ticker)
    filings, edgar_portal = load_sec_filings(ticker)

    inc_df = stmts["income_annual"] if not stmts["income_annual"].empty else stmts["income_quarterly"]
    bal_df = stmts["balance_annual"] if not stmts["balance_annual"].empty else stmts["balance_quarterly"]
    cf_df = stmts["cashflow_annual"] if not stmts["cashflow_annual"].empty else stmts["cashflow_quarterly"]

    inc_freq = "Annual" if not stmts["income_annual"].empty else "Quarterly"
    bal_freq = "Annual" if not stmts["balance_annual"].empty else "Quarterly"
    cf_freq = "Annual" if not stmts["cashflow_annual"].empty else "Quarterly"
    _, inc_num = clean_statement_df(inc_df, stmt_type="income", ticker=ticker, freq=inc_freq)
    _, bal_num = clean_statement_df(bal_df, stmt_type="balance", ticker=ticker, freq=bal_freq)
    _, cf_num = clean_statement_df(cf_df, stmt_type="cashflow", ticker=ticker, freq=cf_freq)

    latest_period = inc_num.columns[0] if not inc_num.empty else (bal_num.columns[0] if not bal_num.empty else "N/A")
    rev_s = pick_row_series(inc_num, ["Total Revenue", "Operating Revenue", "Revenue"])
    net_s = pick_row_series(inc_num, ["Net Income", "Net Income Common Stockholders"])
    fcf_s = pick_row_series(cf_num, ["Free Cash Flow"])
    ocf_s = pick_row_series(cf_num, ["Operating Cash Flow"])
    debt_s = pick_row_series(bal_num, ["Total Debt", "Long Term Debt"])
    cash_s = pick_row_series(bal_num, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])

    rev_v = float(rev_s.iloc[0]) if rev_s is not None else np.nan
    net_v = float(net_s.iloc[0]) if net_s is not None else np.nan
    margin_v = (net_v / rev_v) if (pd.notna(rev_v) and pd.notna(net_v) and rev_v != 0) else np.nan
    fcf_v = float(fcf_s.iloc[0]) if fcf_s is not None else (float(ocf_s.iloc[0]) if ocf_s is not None else np.nan)
    debt_v = float(debt_s.iloc[0]) if debt_s is not None else np.nan
    cash_v = float(cash_s.iloc[0]) if cash_s is not None else np.nan

    latest_10k = next((f for f in filings if f["Form"].startswith("10-K") or f["Form"] == "20-F"), None)
    latest_10q = next((f for f in filings if f["Form"].startswith("10-Q") or f["Form"] == "6-K"), None)

    return {
        "Ticker": ticker,
        "Fiscal Period": latest_period,
        "Revenue": format_compact_currency(rev_v),
        "Net Income": format_compact_currency(net_v),
        "Net Margin": format_pct_ratio(margin_v),
        "Free Cash Flow": format_compact_currency(fcf_v),
        "Cash": format_compact_currency(cash_v),
        "Total Debt": format_compact_currency(debt_v),
        "Latest 10-K": latest_10k["Filing Date"] if latest_10k else "N/A",
        "Latest 10-Q": latest_10q["Filing Date"] if latest_10q else "N/A",
        "10-K Link": latest_10k["URL"] if (latest_10k and latest_10k.get("URL")) else edgar_portal,
    }


INCOME_PRIORITY = [
    "Total Revenue",
    "Cost Of Revenue",
    "Gross Profit",
    "Operating Expense",
    "Research And Development",
    "Selling General And Administration",
    "Operating Income",
    "Interest Expense",
    "Pretax Income",
    "Tax Provision",
    "Net Income",
    "EBITDA",
    "EBIT",
    "Basic EPS",
    "Diluted EPS",
    "Basic Average Shares",
    "Diluted Average Shares",
]
BALANCE_PRIORITY = [
    "Total Assets",
    "Current Assets",
    "Cash And Cash Equivalents",
    "Cash Cash Equivalents And Short Term Investments",
    "Accounts Receivable",
    "Inventory",
    "Total Non Current Assets",
    "Total Liabilities Net Minority Interest",
    "Current Liabilities",
    "Accounts Payable",
    "Long Term Debt",
    "Total Debt",
    "Net Debt",
    "Stockholders Equity",
    "Retained Earnings",
]
CASHFLOW_PRIORITY = [
    "Operating Cash Flow",
    "Depreciation And Amortization",
    "Stock Based Compensation",
    "Capital Expenditure",
    "Free Cash Flow",
    "Investing Cash Flow",
    "Financing Cash Flow",
    "Repurchase Of Capital Stock",
    "Cash Dividends Paid",
    "End Cash Position",
]


def render_statements_and_filings_panel(ticker: str, key_prefix: str, compact: bool = False):
    """Reusable interactive Income Statement, Balance Sheet, Cash Flow, and SEC 10-K/10-Q/8-K module."""
    with st.container(border=True):
        hdr_l, hdr_r = st.columns([3.2, 1.3])
        with hdr_l:
            panel_header(f"{ticker} — Most Recent Financial Statements & SEC Filings (10-K / 10-Q)", "STATEMENTS · 10-K")
        with hdr_r:
            freq = st.radio(
                "Statement Frequency",
                ["Annual", "Quarterly"],
                horizontal=True,
                key=f"{key_prefix}_stmt_freq_{ticker}",
                label_visibility="collapsed",
            )

        with st.spinner(f"Loading financial statements & SEC filings for {ticker}..."):
            stmts = load_financial_statements(ticker)
            filings, edgar_portal = load_sec_filings(ticker)

        inc_raw = stmts["income_annual"] if freq == "Annual" else stmts["income_quarterly"]
        bal_raw = stmts["balance_annual"] if freq == "Annual" else stmts["balance_quarterly"]
        cf_raw = stmts["cashflow_annual"] if freq == "Annual" else stmts["cashflow_quarterly"]

        st_tab1, st_tab2, st_tab3, st_tab4 = st.tabs(
            [
                "💵 Income Statement",
                "🏛️ Balance Sheet",
                "🌊 Cash Flow",
                "📑 SEC Filings (10-K / 10-Q / 8-K)",
            ]
        )

        # --- Income Statement ---
        with st_tab1:
            disp_inc, num_inc = clean_statement_df(inc_raw, INCOME_PRIORITY, stmt_type="income", ticker=ticker, freq=freq)
            if disp_inc.empty:
                st.info(
                    f"No corporate {freq.lower()} Income Statement available for **{ticker}** "
                    "(ETFs, indices, and cryptocurrencies do not file corporate income statements)."
                )
            else:
                if not compact:
                    rev_s = pick_row_series(num_inc, ["Total Revenue", "Operating Revenue", "Revenue"])
                    op_s = pick_row_series(num_inc, ["Operating Income", "EBIT"])
                    ni_s = pick_row_series(num_inc, ["Net Income", "Net Income Common Stockholders"])
                    if rev_s is not None or ni_s is not None:
                        periods_chron = list(reversed(num_inc.columns))
                        fig_inc = go.Figure()
                        if rev_s is not None:
                            fig_inc.add_trace(
                                go.Bar(
                                    x=periods_chron,
                                    y=[rev_s.get(p, np.nan) / 1e9 for p in periods_chron],
                                    name="Total Revenue ($B)",
                                    marker_color=ACCENT_SKY,
                                    hovertemplate="<b>Revenue</b>: $%{y:,.2f}B<extra></extra>",
                                )
                            )
                        if op_s is not None:
                            fig_inc.add_trace(
                                go.Bar(
                                    x=periods_chron,
                                    y=[op_s.get(p, np.nan) / 1e9 for p in periods_chron],
                                    name="Operating Income ($B)",
                                    marker_color=ACCENT_VIOLET,
                                    hovertemplate="<b>Operating Inc.</b>: $%{y:,.2f}B<extra></extra>",
                                )
                            )
                        if ni_s is not None:
                            fig_inc.add_trace(
                                go.Bar(
                                    x=periods_chron,
                                    y=[ni_s.get(p, np.nan) / 1e9 for p in periods_chron],
                                    name="Net Income ($B)",
                                    marker_color=ACCENT_EMERALD,
                                    hovertemplate="<b>Net Income</b>: $%{y:,.2f}B<extra></extra>",
                                )
                            )
                        apply_chart_theme(fig_inc, height=280, yaxis_title="USD ($ Billions)")
                        fig_inc.update_layout(barmode="group")
                        fig_inc.update_yaxes(tickprefix="$", ticksuffix="B", side="right")
                        st.plotly_chart(fig_inc, use_container_width=True, theme=None)

                render_blue_table(disp_inc.head(22 if compact else 50), max_height=460)
                st.download_button(
                    f"⬇️ Download {ticker} {freq} Income Statement (CSV)",
                    data=num_inc.to_csv().encode("utf-8"),
                    file_name=f"{ticker.lower()}_{freq.lower()}_income_statement.csv",
                    mime="text/csv",
                    key=f"{key_prefix}_dl_inc_{ticker}_{freq}",
                )

        # --- Balance Sheet ---
        with st_tab2:
            disp_bal, num_bal = clean_statement_df(bal_raw, BALANCE_PRIORITY, stmt_type="balance", ticker=ticker, freq=freq)
            if disp_bal.empty:
                st.info(f"No corporate {freq.lower()} Balance Sheet available for **{ticker}**.")
            else:
                if not compact:
                    ta_s = pick_row_series(num_bal, ["Total Assets"])
                    tl_s = pick_row_series(num_bal, ["Total Liabilities Net Minority Interest", "Total Liab"])
                    eq_s = pick_row_series(num_bal, ["Stockholders Equity", "Total Equity Gross Minority Interest"])
                    if ta_s is not None:
                        periods_chron = list(reversed(num_bal.columns))
                        fig_bal = go.Figure()
                        fig_bal.add_trace(
                            go.Bar(
                                x=periods_chron,
                                y=[ta_s.get(p, np.nan) / 1e9 for p in periods_chron],
                                name="Total Assets ($B)",
                                marker_color=ACCENT_CYAN,
                                hovertemplate="<b>Total Assets</b>: $%{y:,.2f}B<extra></extra>",
                            )
                        )
                        if tl_s is not None:
                            fig_bal.add_trace(
                                go.Bar(
                                    x=periods_chron,
                                    y=[tl_s.get(p, np.nan) / 1e9 for p in periods_chron],
                                    name="Total Liabilities ($B)",
                                    marker_color=ACCENT_ROSE,
                                    hovertemplate="<b>Total Liabilities</b>: $%{y:,.2f}B<extra></extra>",
                                )
                            )
                        if eq_s is not None:
                            fig_bal.add_trace(
                                go.Bar(
                                    x=periods_chron,
                                    y=[eq_s.get(p, np.nan) / 1e9 for p in periods_chron],
                                    name="Stockholders' Equity ($B)",
                                    marker_color=ACCENT_EMERALD,
                                    hovertemplate="<b>Equity</b>: $%{y:,.2f}B<extra></extra>",
                                )
                            )
                        apply_chart_theme(fig_bal, height=280, yaxis_title="USD ($ Billions)")
                        fig_bal.update_layout(barmode="group")
                        fig_bal.update_yaxes(tickprefix="$", ticksuffix="B", side="right")
                        st.plotly_chart(fig_bal, use_container_width=True, theme=None)

                render_blue_table(disp_bal.head(22 if compact else 50), max_height=460)
                st.download_button(
                    f"⬇️ Download {ticker} {freq} Balance Sheet (CSV)",
                    data=num_bal.to_csv().encode("utf-8"),
                    file_name=f"{ticker.lower()}_{freq.lower()}_balance_sheet.csv",
                    mime="text/csv",
                    key=f"{key_prefix}_dl_bal_{ticker}_{freq}",
                )

        # --- Cash Flow Statement ---
        with st_tab3:
            disp_cf, num_cf = clean_statement_df(cf_raw, CASHFLOW_PRIORITY, stmt_type="cashflow", ticker=ticker, freq=freq)
            if disp_cf.empty:
                st.info(f"No corporate {freq.lower()} Cash Flow Statement available for **{ticker}**.")
            else:
                if not compact:
                    ocf_s = pick_row_series(num_cf, ["Operating Cash Flow"])
                    fcf_s = pick_row_series(num_cf, ["Free Cash Flow"])
                    if ocf_s is not None or fcf_s is not None:
                        periods_chron = list(reversed(num_cf.columns))
                        fig_cf = go.Figure()
                        if ocf_s is not None:
                            fig_cf.add_trace(
                                go.Bar(
                                    x=periods_chron,
                                    y=[ocf_s.get(p, np.nan) / 1e9 for p in periods_chron],
                                    name="Operating Cash Flow ($B)",
                                    marker_color=ACCENT_AMBER,
                                    hovertemplate="<b>Operating CF</b>: $%{y:,.2f}B<extra></extra>",
                                )
                            )
                        if fcf_s is not None:
                            fig_cf.add_trace(
                                go.Bar(
                                    x=periods_chron,
                                    y=[fcf_s.get(p, np.nan) / 1e9 for p in periods_chron],
                                    name="Free Cash Flow ($B)",
                                    marker_color=ACCENT_EMERALD,
                                    hovertemplate="<b>Free CF</b>: $%{y:,.2f}B<extra></extra>",
                                )
                            )
                        apply_chart_theme(fig_cf, height=280, yaxis_title="USD ($ Billions)")
                        fig_cf.update_layout(barmode="group")
                        fig_cf.update_yaxes(tickprefix="$", ticksuffix="B", side="right")
                        st.plotly_chart(fig_cf, use_container_width=True, theme=None)

                render_blue_table(disp_cf.head(22 if compact else 50), max_height=460)
                st.download_button(
                    f"⬇️ Download {ticker} {freq} Cash Flow (CSV)",
                    data=num_cf.to_csv().encode("utf-8"),
                    file_name=f"{ticker.lower()}_{freq.lower()}_cash_flow.csv",
                    mime="text/csv",
                    key=f"{key_prefix}_dl_cf_{ticker}_{freq}",
                )

        # --- SEC Filings (10-K, 10-Q, 8-K) ---
        with st_tab4:
            latest_10k = next((f for f in filings if f["Form"].startswith("10-K") or f["Form"] == "20-F"), None)
            latest_10q = next((f for f in filings if f["Form"].startswith("10-Q") or f["Form"] == "6-K"), None)
            latest_8k = next((f for f in filings if f["Form"].startswith("8-K")), None)

            fc1, fc2, fc3 = st.columns(3, gap="medium")
            for col_obj, item, label_txt, card_cls in [
                (fc1, latest_10k, "Latest Annual Report (10-K)", "filing-card-10k"),
                (fc2, latest_10q, "Latest Quarterly Report (10-Q)", "filing-card-10q"),
                (fc3, latest_8k, "Latest Material Event (8-K)", "filing-card-8k"),
            ]:
                with col_obj:
                    if item:
                        safe_u = html.escape(item["URL"] or edgar_portal, quote=True)
                        safe_d = html.escape(item["Description"][:68])
                        st.markdown(
                            f"""
                            <div class="filing-card {card_cls}">
                                <div><span class="filing-tag">{html.escape(item['Form'])}</span>
                                <span style="color:#94A3B8; font-size:0.74rem;">{label_txt}</span></div>
                                <div class="filing-link" style="margin-top:0.35rem;">
                                    <a href="{safe_u}" target="_blank" rel="noopener noreferrer">Open Official Filing on SEC.gov ↗</a>
                                </div>
                                <div class="filing-meta">Filed: {html.escape(item['Filing Date'])} · {safe_d}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                    else:
                        st.markdown(
                            f"""
                            <div class="filing-card {card_cls}">
                                <div style="color:#94A3B8; font-size:0.78rem; font-weight:600;">{label_txt}</div>
                                <div class="filing-meta" style="margin-top:0.35rem;">Not available for {html.escape(ticker)} (ETF / Crypto / Foreign)</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

            if filings:
                filings_df = pd.DataFrame(filings)
                render_blue_table(
                    filings_df[["Form", "Filing Date", "Description", "URL"]].head(10 if compact else 20),
                    link_cols={"URL": "Open SEC Filing ↗"},
                    col_renames={"URL": "SEC Filing"},
                    max_height=340,
                )
            st.markdown(
                f"<div style='margin-top:0.35rem; font-size:0.8rem;'>"
                f"<a href='{html.escape(edgar_portal, quote=True)}' target='_blank' rel='noopener noreferrer' "
                f"style='color:#38BDF8; font-weight:600; text-decoration:none;'>Browse all {html.escape(ticker)} filings on SEC EDGAR ↗</a></div>",
                unsafe_allow_html=True,
            )


def render_portfolio_statements_hub(ticker_list: list, key_prefix: str):
    """Cross-holding most recent financial statements & 10-K/10-Q hub for portfolio tabs."""
    if not ticker_list:
        return
    with st.container(border=True):
        panel_header("Portfolio Holdings — Most Recent Financial Statements & SEC 10-K / 10-Q Hub", "STATEMENTS · 10-K")
        st.caption(
            "Latest reported revenue, net income, free cash flow, debt, and direct SEC 10-K / 10-Q filing links across your holdings."
        )
        with st.spinner("Loading latest financial statements & 10-K dates for portfolio holdings..."):
            snap_rows = [extract_latest_statement_snapshot(t) for t in ticker_list]
        snap_df = pd.DataFrame(snap_rows)
        render_blue_table(
            snap_df,
            link_cols={"10-K Link": "Open 10-K ↗"},
            col_renames={"10-K Link": "SEC 10-K"},
            max_height=320,
        )

        sel_col, btn_col = st.columns([2.2, 1.2])
        with sel_col:
            inspect_sym = st.selectbox(
                "Inspect Full Statements & 10-K / 10-Q For Holding:",
                options=ticker_list,
                key=f"{key_prefix}_holding_stmt_select",
            )
        with btn_col:
            st.markdown("<div style='height:1.68rem;'></div>", unsafe_allow_html=True)
            st.button(
                f"📋 Open {inspect_sym} Full Summary Overview",
                key=f"{key_prefix}_open_ov_{inspect_sym}",
                on_click=select_ticker,
                args=(inspect_sym, False, "overview"),
                use_container_width=True,
            )

    render_statements_and_filings_panel(inspect_sym, key_prefix=f"{key_prefix}_insp", compact=True)


def format_compact_number(val, suffix: str = "") -> str:
    if val is None or pd.isna(val):
        return None
    try:
        v = float(val)
    except Exception:
        return None
    av = abs(v)
    sign = "-" if v < 0 else ""
    if av >= 1e12:
        return f"{sign}{av / 1e12:.2f}T{suffix}"
    if av >= 1e9:
        return f"{sign}{av / 1e9:.2f}B{suffix}"
    if av >= 1e6:
        return f"{sign}{av / 1e6:.2f}M{suffix}"
    if av >= 1e3:
        return f"{sign}{av / 1e3:.1f}K{suffix}"
    return f"{sign}{av:,.2f}{suffix}"


def _is_valid_num(val) -> bool:
    return isinstance(val, (int, float, np.number)) and not pd.isna(val)


def build_overview_cards(ticker: str, profile: dict, ohlcv: pd.DataFrame, sig: dict, stmts: dict):
    """Build 6 top KPIs + 6 valuation/market grid tiles with ZERO blank '—' or 'N/A' cards for any asset type."""
    qtype = str(profile.get("quoteType") or "EQUITY").upper()
    is_crypto = qtype == "CRYPTOCURRENCY" or ticker.endswith("-USD")
    is_etf_or_idx = qtype in ("ETF", "MUTUALFUND", "INDEX")

    close = ohlcv["Close"] if (not ohlcv.empty and "Close" in ohlcv.columns) else pd.Series(dtype=float)
    last_px = float(close.iloc[-1]) if not close.empty else np.nan
    day_chg = (float(close.iloc[-1]) / float(close.iloc[-2]) - 1.0) * 100.0 if len(close) >= 2 else 0.0
    ret_6m = (float(close.iloc[-1]) / float(close.iloc[0]) - 1.0) * 100.0 if len(close) >= 2 else 0.0
    wealth_6m = (1.0 + close.pct_change().dropna()).cumprod() if len(close) >= 2 else pd.Series([1.0])
    max_dd_6m = float((wealth_6m / wealth_6m.cummax() - 1.0).min()) * 100.0 if len(wealth_6m) > 0 else 0.0
    ann_vol_6m = float(close.pct_change().dropna().std() * np.sqrt(252)) * 100.0 if len(close) >= 5 else 0.0
    avg_vol = (
        float(ohlcv["Volume"].tail(20).mean())
        if ("Volume" in ohlcv.columns and ohlcv["Volume"].notna().any())
        else profile.get("averageVolume")
    )
    last_vol = (
        float(ohlcv["Volume"].iloc[-1])
        if ("Volume" in ohlcv.columns and ohlcv["Volume"].notna().any())
        else profile.get("volume24Hr")
    )
    day_hi = (
        float(profile["dayHigh"])
        if _is_valid_num(profile.get("dayHigh"))
        else (float(ohlcv["High"].iloc[-1]) if ("High" in ohlcv.columns and not ohlcv.empty) else last_px)
    )
    day_lo = (
        float(profile["dayLow"])
        if _is_valid_num(profile.get("dayLow"))
        else (float(ohlcv["Low"].iloc[-1]) if ("Low" in ohlcv.columns and not ohlcv.empty) else last_px)
    )

    ma20_val = sig["latest_ma20"] if sig else (float(close.rolling(20, min_periods=1).mean().iloc[-1]) if not close.empty else np.nan)
    ma50_val = sig["latest_ma50"] if sig else (float(close.rolling(50, min_periods=1).mean().iloc[-1]) if not close.empty else np.nan)
    rsi_val = sig["latest_rsi"] if sig else np.nan
    rsi_lbl = sig["rsi_status"] if sig else "Neutral"
    vol20_pct = (sig["vol_20d_annualized"] * 100.0) if sig else ann_vol_6m
    vol_lbl = sig["vol_status"] if sig else ("High" if vol20_pct > 40 else "Medium" if vol20_pct > 25 else "Low")

    # Fallback pool of guaranteed real numbers so no card is ever blank
    fallback_pool = [
        ("6M Return", f"{ret_6m:+.2f}%", "Trailing 6M", "off"),
        ("20D Ann. Volatility", f"{vol20_pct:.2f}%", f"{vol_lbl} Vol", "off"),
        ("14-Day RSI", f"{rsi_val:.2f}" if pd.notna(rsi_val) else "50.00", rsi_lbl, "off"),
        ("6M Max Drawdown", f"{max_dd_6m:.2f}%", "Peak-to-Trough", "off"),
        ("20-Day MA", f"${ma20_val:,.2f}" if pd.notna(ma20_val) else "—", "Short Trend", "off"),
        ("50-Day MA", f"${ma50_val:,.2f}" if pd.notna(ma50_val) else "—", "Med Trend", "off"),
        ("Avg Daily Volume", format_compact_number(avg_vol) or "0", "20D Avg", "off"),
        ("Session High", f"${day_hi:,.2f}" if pd.notna(day_hi) else "—", "Latest Bar", "off"),
        ("Session Low", f"${day_lo:,.2f}" if pd.notna(day_lo) else "—", "Latest Bar", "off"),
    ]

    # --- 1. CRYPTOCURRENCY LAYOUT ---
    if is_crypto:
        vol_24h = profile.get("volume24Hr") or last_vol
        supply = profile.get("circulatingSupply")
        kpis = [
            (f"{ticker} Price", f"${last_px:,.2f}" if pd.notna(last_px) else "$0.00", f"{day_chg:+.2f}% 1D", "normal"),
            ("Market Cap", format_market_cap(profile.get("marketCap")) if _is_valid_num(profile.get("marketCap")) else f"{ret_6m:+.2f}%", f"6M: {ret_6m:+.2f}%", "off"),
            ("24h Volume", format_compact_currency(vol_24h) if _is_valid_num(vol_24h) else (format_compact_number(avg_vol) or "0"), "Trading Activity", "off"),
            ("Circulating Supply", format_compact_number(supply) if _is_valid_num(supply) else f"{max_dd_6m:.2f}%", "Coins Mined" if _is_valid_num(supply) else "6M Max DD", "off"),
            ("20D Ann. Volatility", f"{vol20_pct:.2f}%", f"{vol_lbl} Vol", "off"),
            ("14-Day RSI", f"{rsi_val:.2f}" if pd.notna(rsi_val) else "50.00", rsi_lbl, "off"),
        ]
        grid = [
            ("24h High", f"${day_hi:,.2f}" if pd.notna(day_hi) else "$0.00"),
            ("24h Low", f"${day_lo:,.2f}" if pd.notna(day_lo) else "$0.00"),
            ("20-Day MA", f"${ma20_val:,.2f}" if pd.notna(ma20_val) else "$0.00"),
            ("50-Day MA", f"${ma50_val:,.2f}" if pd.notna(ma50_val) else "$0.00"),
            ("6M Max Drawdown", f"{max_dd_6m:.2f}%"),
            ("6M Ann. Volatility", f"{ann_vol_6m:.2f}%"),
        ]
        return kpis, grid, "Crypto Market & Technical Snapshot", "CRYPTO METRICS"

    # --- 2. ETF / FUND / INDEX LAYOUT ---
    if is_etf_or_idx:
        aum = profile.get("marketCap")
        exp_r = profile.get("expenseRatio")
        div_y = profile.get("dividendYield")
        _dy_ov = _normalize_div_yield_decimal(div_y, div_rate=profile.get("dividendRate"), current_price=last_px); div_str = f"{_dy_ov * 100:.2f}%" if _dy_ov is not None else None
        beta_v = profile.get("beta")

        kpis = [
            (f"{ticker} Price", f"${last_px:,.2f}" if pd.notna(last_px) else "$0.00", f"{day_chg:+.2f}% 1D", "normal"),
            ("Net Assets / AUM" if _is_valid_num(aum) else "Avg Daily Volume", format_market_cap(aum) if _is_valid_num(aum) else (format_compact_number(avg_vol) or "0"), f"6M: {ret_6m:+.2f}%", "off"),
            ("6M Return", f"{ret_6m:+.2f}%", "Trailing 6M", "off"),
            ("20D Ann. Volatility", f"{vol20_pct:.2f}%", f"{vol_lbl} Vol", "off"),
            ("14-Day RSI", f"{rsi_val:.2f}" if pd.notna(rsi_val) else "50.00", rsi_lbl, "off"),
            ("6M Max Drawdown", f"{max_dd_6m:.2f}%", "Peak-to-Trough", "off"),
        ]
        grid = [
            ("Expense Ratio" if _is_valid_num(exp_r) else "Yield" if div_str else "Session High", format_pct_ratio(exp_r) if _is_valid_num(exp_r) else (div_str or f"${day_hi:,.2f}")),
            ("Beta (3Y)" if _is_valid_num(beta_v) else "Session Low", f"{beta_v:.2f}" if _is_valid_num(beta_v) else f"${day_lo:,.2f}"),
            ("Avg Daily Volume", format_compact_number(avg_vol) or "0"),
            ("20-Day MA", f"${ma20_val:,.2f}" if pd.notna(ma20_val) else "$0.00"),
            ("50-Day MA", f"${ma50_val:,.2f}" if pd.notna(ma50_val) else "$0.00"),
            ("6M Ann. Volatility", f"{ann_vol_6m:.2f}%"),
        ]
        return kpis, grid, "ETF / Fund Risk & Technical Snapshot", "FUND METRICS"

    # --- 3. CORPORATE EQUITY LAYOUT (with Statement + Technical Fallbacks so ZERO blanks) ---
    inc_df = stmts.get("income_annual") if not stmts.get("income_annual", pd.DataFrame()).empty else stmts.get("income_quarterly", pd.DataFrame())
    bal_df = stmts.get("balance_annual") if not stmts.get("balance_annual", pd.DataFrame()).empty else stmts.get("balance_quarterly", pd.DataFrame())
    cf_df = stmts.get("cashflow_annual") if not stmts.get("cashflow_annual", pd.DataFrame()).empty else stmts.get("cashflow_quarterly", pd.DataFrame())
    _, inc_num = clean_statement_df(inc_df, stmt_type="income", ticker=ticker, freq="Annual")
    _, bal_num = clean_statement_df(bal_df, stmt_type="balance", ticker=ticker, freq="Annual")
    _, cf_num = clean_statement_df(cf_df, stmt_type="cashflow", ticker=ticker, freq="Annual")

    rev_v = profile.get("totalRevenue")
    if not _is_valid_num(rev_v):
        s = pick_row_series(inc_num, ["Total Revenue", "Operating Revenue", "Revenue"])
        rev_v = float(s.iloc[0]) if s is not None else None

    pm_v = profile.get("profitMargins")
    if not _is_valid_num(pm_v) and _is_valid_num(rev_v) and rev_v != 0:
        s = pick_row_series(inc_num, ["Net Income", "Net Income Common Stockholders"])
        if s is not None:
            pm_v = float(s.iloc[0]) / float(rev_v)

    fcf_v = profile.get("freeCashflow")
    if not _is_valid_num(fcf_v):
        s = pick_row_series(cf_num, ["Free Cash Flow", "Operating Cash Flow"])
        fcf_v = float(s.iloc[0]) if s is not None else None

    cash_v = profile.get("totalCash")
    if not _is_valid_num(cash_v):
        s = pick_row_series(bal_num, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
        cash_v = float(s.iloc[0]) if s is not None else None

    debt_v = profile.get("totalDebt")
    if not _is_valid_num(debt_v):
        s = pick_row_series(bal_num, ["Total Debt", "Long Term Debt"])
        debt_v = float(s.iloc[0]) if s is not None else None

    used_labels = set()

    def next_fallback():
        for lbl, val, dlt, dc in fallback_pool:
            if lbl not in used_labels:
                used_labels.add(lbl)
                return (lbl, val, dlt, dc)
        return ("6M Return", f"{ret_6m:+.2f}%", "Trailing 6M", "off")

    kpis = [
        (f"{ticker} Price", f"${last_px:,.2f}" if pd.notna(last_px) else "$0.00", f"{day_chg:+.2f}% 1D", "normal"),
    ]
    used_labels.add(f"{ticker} Price")

    if _is_valid_num(profile.get("marketCap")):
        kpis.append(("Market Cap", format_market_cap(profile.get("marketCap")), f"6M: {ret_6m:+.2f}%", "off"))
    else:
        kpis.append(next_fallback())

    if _is_valid_num(rev_v):
        gm = profile.get("grossMargins")
        kpis.append(("Revenue", format_compact_currency(rev_v), f"Gross {format_pct_ratio(gm)}" if _is_valid_num(gm) else "Latest Reported", "off"))
    else:
        kpis.append(next_fallback())

    if _is_valid_num(pm_v):
        roe = profile.get("returnOnEquity")
        kpis.append(("Profit Margin", format_pct_ratio(pm_v), f"ROE {format_pct_ratio(roe)}" if _is_valid_num(roe) else "Net Margin", "off"))
    else:
        kpis.append(next_fallback())

    pe_v = profile.get("trailingPE")
    fpe_v = profile.get("forwardPE")
    if _is_valid_num(pe_v):
        kpis.append(("Trailing P/E", f"{pe_v:.2f}x", f"Fwd {fpe_v:.2f}x" if _is_valid_num(fpe_v) else "Earnings Mult.", "off"))
    elif _is_valid_num(fpe_v):
        kpis.append(("Forward P/E", f"{fpe_v:.2f}x", "Est. Earnings", "off"))
    else:
        kpis.append(next_fallback())

    if _is_valid_num(fcf_v):
        b_v = profile.get("beta")
        kpis.append(("Free Cash Flow", format_compact_currency(fcf_v), f"Beta {b_v:.2f}" if _is_valid_num(b_v) else "Cash Gen.", "off"))
    else:
        kpis.append(next_fallback())

    # 6-item Valuation & Balance Grid (auto-falls back to real technicals if any field is missing)
    grid_candidates = [
        ("Enterprise Val.", format_compact_currency(profile.get("enterpriseValue")) if _is_valid_num(profile.get("enterpriseValue")) else None),
        ("Trailing EPS", f"${profile['trailingEps']:,.2f}" if _is_valid_num(profile.get("trailingEps")) else None),
        ("Price / Book", f"{profile['priceToBook']:.2f}x" if _is_valid_num(profile.get("priceToBook")) else None),
        ("Total Cash", format_compact_currency(cash_v) if _is_valid_num(cash_v) else None),
        ("Total Debt", format_compact_currency(debt_v) if _is_valid_num(debt_v) else None),
        ("Debt / Equity", f"{profile['debtToEquity']:.1f}%" if _is_valid_num(profile.get("debtToEquity")) else None),
    ]
    grid = []
    for g_lbl, g_val in grid_candidates:
        if g_val is not None and g_val != "—":
            grid.append((g_lbl, g_val))
            used_labels.add(g_lbl)
        else:
            fb_lbl, fb_val, _, _ = next_fallback()
            grid.append((fb_lbl, fb_val))

    return kpis, grid, "Key Valuation, Balance & Range Snapshot", "VALUATION"


def _render_report_html_table(df: pd.DataFrame, link_cols: dict = None) -> str:
    """Format a DataFrame as a clean, print-ready HTML table with positive/negative value styling."""
    if df is None or df.empty:
        return "<p class='muted'>No data available for this section.</p>"
    link_cols = link_cols or {}
    ths = "".join(f"<th>{html.escape(str(c))}</th>" for c in df.columns)
    trs = []
    for _, row in df.iterrows():
        tds = []
        for idx_c, c in enumerate(df.columns):
            val = row[c]
            if c in link_cols:
                u = str(val or "").strip()
                if u.startswith(("http://", "https://")):
                    tds.append(
                        f"<td><a href='{html.escape(u, quote=True)}' target='_blank' rel='noopener noreferrer'>"
                        f"{html.escape(str(link_cols[c]))}</a></td>"
                    )
                else:
                    tds.append("<td class='num'>—</td>")
            else:
                txt = "—" if pd.isna(val) else str(val)
                cls = ""
                if idx_c == 0:
                    cls = "row-key"
                elif txt.startswith("+") and len(txt) > 1:
                    cls = "num pos"
                elif txt.startswith("-") and len(txt) > 1 and txt != "—":
                    cls = "num neg"
                elif txt.startswith("$") or txt.endswith(("%", "x")) or txt == "—":
                    cls = "num"
                elif txt.upper() in ("BUY", "STRONG UPTREND", "LOW"):
                    cls = "pos"
                elif txt.upper() in ("SELL", "STRONG DOWNTREND", "HIGH", "OVERBOUGHT"):
                    cls = "neg"
                cls_attr = f" class='{cls}'" if cls else ""
                tds.append(f"<td{cls_attr}>{html.escape(txt)}</td>")
        trs.append(f"<tr>{''.join(tds)}</tr>")
    return f"<table class='tbl'><thead><tr>{ths}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


@st.cache_data(ttl=1800, show_spinner=False)
def build_company_executive_html_report(
    ticker: str,
    benchmark_ticker: str,
    risk_free_rate: float,
    starting_capital: float,
    generated_at: str,
) -> str:
    """
    Generate an expanded, print-ready standalone HTML Executive Report for a single company:
    - Company Overview & Executive KPI Strip
    - Key Takeaways & Risk Summary (two-column executive brief)
    - Technical Screener Scorecard & Rule-Engine Rationale
    - Single-Company Market Shock Stress Simulator & CAPM Risk Metrics Table
    - Valuation & Fundamentals Snapshot, Financial Statements Highlights, and Recent SEC Filings
    """
    sym = (ticker or "N/A").strip().upper()
    bench_sym = (benchmark_ticker or "SPY").strip().upper()
    capital = float(starting_capital or 10_000.0)

    ohlcv_1y = load_single_stock_ohlcv(sym, "1y")
    profile, news_items = load_company_profile(sym)
    stmts = load_financial_statements(sym)
    filings, edgar_portal = load_sec_filings(sym)

    close_1y = ohlcv_1y["Close"].dropna() if (not ohlcv_1y.empty and "Close" in ohlcv_1y.columns) else pd.Series(dtype=float)
    sig = evaluate_technical_signal(close_1y) if len(close_1y) >= 51 else None

    last_px = float(close_1y.iloc[-1]) if not close_1y.empty else np.nan
    day_chg_pct = (float(close_1y.iloc[-1]) / float(close_1y.iloc[-2]) - 1.0) * 100.0 if len(close_1y) >= 2 else np.nan
    ret_1y = (float(close_1y.iloc[-1]) / float(close_1y.iloc[0]) - 1.0) * 100.0 if len(close_1y) >= 2 else np.nan
    close_6m = close_1y.loc[close_1y.index >= (close_1y.index.max() - pd.DateOffset(months=6))] if not close_1y.empty else pd.Series(dtype=float)
    ret_6m = (float(close_6m.iloc[-1]) / float(close_6m.iloc[0]) - 1.0) * 100.0 if len(close_6m) >= 2 else np.nan

    # Benchmark alignment & CAPM / Risk Analytics over 1Y daily returns
    reg_res = None
    ext_risk = None
    stock_m = None
    hist_beta = profile.get("beta") if _is_valid_num(profile.get("beta")) else np.nan
    if len(close_1y) >= 15:
        s_rets = close_1y.pct_change().dropna()
        stock_m = compute_metrics(s_rets, rf=risk_free_rate)
        dl_pair = list(dict.fromkeys([sym, bench_sym]))
        pair_px = load_portfolio_prices(dl_pair, "1y")
        if not pair_px.empty and sym in pair_px.columns and bench_sym in pair_px.columns:
            pair_rets = pair_px.pct_change().dropna()
            if len(pair_rets) >= 10:
                b_rets = pair_rets[bench_sym]
                y_rets = pair_rets[sym]
                ext_risk = compute_extended_risk(y_rets, b_rets, rf=risk_free_rate)
                if sym == bench_sym:
                    hist_beta = 1.0
                    reg_res = {
                        "n": len(y_rets),
                        "beta": 1.0,
                        "jensen_alpha_ann": 0.0,
                        "r_squared": 1.0,
                        "corr": 1.0,
                        "std_err_reg": 0.0,
                    }
                else:
                    reg_res = compute_ols_regression(y_rets, b_rets, rf_annual=risk_free_rate)
                    if reg_res is not None and np.isfinite(reg_res["beta"]):
                        hist_beta = float(reg_res["beta"])
        if ext_risk is None:
            wealth = (1.0 + s_rets).cumprod()
            max_dd = float((wealth / wealth.cummax() - 1.0).min())
            var_95 = float(-np.quantile(s_rets, 0.05))
            ext_risk = {"beta": hist_beta, "alpha": np.nan, "max_dd": max_dd, "var_95": var_95}

    if not _is_valid_num(hist_beta):
        hist_beta = 1.0

    # --- Company Header Metadata ---
    comp_name = str(profile.get("name") or sym)
    qtype = str(profile.get("quoteType") or "EQUITY").upper()
    exch = str(profile.get("exchange") or "")
    sector = str(profile.get("sector") or "N/A")
    industry = str(profile.get("industry") or "N/A")
    hq = str(profile.get("hq") or "N/A")
    emp = profile.get("employees")
    emp_str = f"{int(emp):,} employees" if _is_valid_num(emp) else ""
    meta_str = " · ".join([x for x in [f"{sym} ({qtype})", exch, sector, industry, hq, emp_str] if x and x != "N/A"])
    biz_summary = str(profile.get("summary") or "").strip()
    if len(biz_summary) > 580:
        biz_summary = biz_summary[:577].rsplit(" ", 1)[0] + "..."

    rec_label = sig["recommendation"] if sig else "N/A"
    rec_upper = rec_label.upper()
    badge_cls = "badge-buy" if rec_upper == "BUY" else "badge-sell" if rec_upper == "SELL" else "badge-hold"

    # --- 6-Tile Executive KPI Strip ---
    pe_val = profile.get("trailingPE")
    fpe_val = profile.get("forwardPE")
    pe_disp = f"{pe_val:.2f}x" if _is_valid_num(pe_val) else (f"{fpe_val:.2f}x (Fwd)" if _is_valid_num(fpe_val) else "N/A")
    vol_disp = f"{sig['vol_20d_annualized'] * 100:.2f}%" if sig else (f"{stock_m['ann_vol'] * 100:.2f}%" if stock_m else "N/A")
    kpi_cards = [
        ("Current Price", f"${last_px:,.2f}" if pd.notna(last_px) else "N/A", f"1D: {day_chg_pct:+.2f}% · 6M: {ret_6m:+.2f}%" if pd.notna(ret_6m) else "Latest Close"),
        ("Market Cap", format_market_cap(profile.get("marketCap")), f"1Y Return: {ret_1y:+.2f}%" if pd.notna(ret_1y) else sector),
        ("Valuation (P/E)", pe_disp, f"Fwd P/E: {fpe_val:.2f}x" if (_is_valid_num(pe_val) and _is_valid_num(fpe_val)) else "Earnings Multiple"),
        ("20D Ann. Volatility", vol_disp, f"Regime: {sig['vol_status']}" if sig else "Annualized"),
        (f"Beta vs. {bench_sym}", f"{hist_beta:.2f}", f"R²: {reg_res['r_squared']:.1%}" if reg_res else "Market Sensitivity"),
        ("Technical Signal", rec_upper, sig["trend"] if sig else "Rule Engine"),
    ]
    kpi_html = "".join(
        f"<div class='kpi-card'><div class='kpi-lbl'>{html.escape(lbl)}</div>"
        f"<div class='kpi-val'>{html.escape(val)}</div>"
        f"<div class='kpi-sub'>{html.escape(sub)}</div></div>"
        for lbl, val, sub in kpi_cards
    )

    # --- Latest Financial Statement Snapshot (for Key Takeaways & Statements section) ---
    inc_raw = stmts["income_annual"] if not stmts["income_annual"].empty else stmts["income_quarterly"]
    bal_raw = stmts["balance_annual"] if not stmts["balance_annual"].empty else stmts["balance_quarterly"]
    cf_raw = stmts["cashflow_annual"] if not stmts["cashflow_annual"].empty else stmts["cashflow_quarterly"]
    inc_freq = "Annual" if not stmts["income_annual"].empty else "Quarterly"
    bal_freq = "Annual" if not stmts["balance_annual"].empty else "Quarterly"
    cf_freq = "Annual" if not stmts["cashflow_annual"].empty else "Quarterly"

    disp_inc, num_inc = clean_statement_df(inc_raw, INCOME_PRIORITY, stmt_type="income", ticker=sym, freq=inc_freq)
    disp_bal, num_bal = clean_statement_df(bal_raw, BALANCE_PRIORITY, stmt_type="balance", ticker=sym, freq=bal_freq)
    disp_cf, num_cf = clean_statement_df(cf_raw, CASHFLOW_PRIORITY, stmt_type="cashflow", ticker=sym, freq=cf_freq)

    rev_s = pick_row_series(num_inc, ["Total Revenue", "Operating Revenue", "Revenue"])
    ni_s = pick_row_series(num_inc, ["Net Income", "Net Income Common Stockholders"])
    fcf_s = pick_row_series(num_cf, ["Free Cash Flow", "Operating Cash Flow"])
    rev_latest = float(rev_s.iloc[0]) if rev_s is not None else profile.get("totalRevenue")
    ni_latest = float(ni_s.iloc[0]) if ni_s is not None else None
    fcf_latest = float(fcf_s.iloc[0]) if fcf_s is not None else profile.get("freeCashflow")

    # --- 1. Key Takeaways & Risk Summary Bullets ---
    takeaways = []
    if sig:
        ma20_spread = (sig["current_price"] / sig["latest_ma20"] - 1.0) * 100.0
        ma50_spread = (sig["current_price"] / sig["latest_ma50"] - 1.0) * 100.0
        takeaways.append(
            f"<strong>Technical Posture ({rec_upper}):</strong> {sym} trades at <strong>${sig['current_price']:,.2f}</strong> "
            f"in a <strong>{sig['trend']}</strong> ({ma20_spread:+.1f}% vs. 20D MA; {ma50_spread:+.1f}% vs. 50D MA) "
            f"with a 14-day RSI of <strong>{sig['latest_rsi']:.1f} ({sig['rsi_status']})</strong>."
        )
    if pd.notna(ret_6m) and pd.notna(ret_1y):
        takeaways.append(
            f"<strong>Performance Momentum:</strong> Delivered <strong>{ret_6m:+.2f}%</strong> over 6 months and "
            f"<strong>{ret_1y:+.2f}%</strong> over the trailing 1-year window."
        )
    wk_low = profile.get("fiftyTwoWeekLow")
    wk_high = profile.get("fiftyTwoWeekHigh")
    if pd.notna(last_px) and _is_valid_num(wk_low) and _is_valid_num(wk_high) and wk_high > wk_low:
        wk_pos = float(np.clip((last_px - wk_low) / (wk_high - wk_low) * 100.0, 0, 100))
        takeaways.append(
            f"<strong>52-Week Positioning:</strong> Currently sits at the <strong>{wk_pos:.0f}th percentile</strong> "
            f"of its 52-week range (${wk_low:,.2f} – ${wk_high:,.2f})."
        )
    t_mean = profile.get("targetMeanPrice")
    if pd.notna(last_px) and _is_valid_num(t_mean) and last_px > 0:
        upside = (float(t_mean) / last_px - 1.0) * 100.0
        n_an = profile.get("analystCount")
        an_note = f" across {int(n_an)} analysts" if _is_valid_num(n_an) else ""
        takeaways.append(
            f"<strong>Wall Street Consensus:</strong> Mean price target of <strong>${float(t_mean):,.2f}</strong>{an_note} "
            f"implies <strong>{upside:+.1f}%</strong> from current levels."
        )
    if _is_valid_num(rev_latest) or _is_valid_num(fcf_latest):
        fin_bits = []
        if _is_valid_num(rev_latest):
            fin_bits.append(f"Revenue {format_compact_currency(rev_latest)}")
        if _is_valid_num(ni_latest):
            fin_bits.append(f"Net Income {format_compact_currency(ni_latest)}")
        if _is_valid_num(fcf_latest):
            fin_bits.append(f"Free Cash Flow {format_compact_currency(fcf_latest)}")
        takeaways.append(f"<strong>Fundamental Scale:</strong> Latest reported {', '.join(fin_bits)}.")
    if not takeaways:
        takeaways.append(f"Live market snapshot compiled for <strong>{sym}</strong> as of {html.escape(generated_at)}.")

    risks = []
    if sig:
        risks.append(
            f"<strong>Volatility Regime ({sig['vol_status']}):</strong> 20-day annualized realized volatility is "
            f"<strong>{sig['vol_20d_annualized'] * 100:.2f}%</strong>."
        )
    beta_stance = (
        "aggressive (amplifies market swings)"
        if hist_beta > 1.1
        else "defensive (dampens market swings)"
        if hist_beta < 0.9
        else "market-aligned"
    )
    if reg_res is not None:
        sys_pct = reg_res["r_squared"] * 100.0
        idio_pct = max(0.0, 100.0 - sys_pct)
        risks.append(
            f"<strong>Market Sensitivity (β = {hist_beta:.2f}):</strong> {sym} behaves as a <strong>{beta_stance}</strong> "
            f"security vs. {bench_sym}. Systematic market moves explain <strong>{sys_pct:.1f}%</strong> of variance "
            f"(<strong>{idio_pct:.1f}%</strong> stock-specific risk); annualized Jensen's Alpha is "
            f"<strong>{reg_res['jensen_alpha_ann']:+.2%}</strong>."
        )
    else:
        risks.append(
            f"<strong>Market Sensitivity (β = {hist_beta:.2f}):</strong> Estimated as <strong>{beta_stance}</strong> vs. {bench_sym}."
        )
    if ext_risk is not None:
        risks.append(
            f"<strong>Tail &amp; Drawdown Risk:</strong> Trailing 1Y Max Drawdown is <strong>{ext_risk['max_dd']:.2%}</strong>, "
            f"with a historical 95% 1-Day Value-at-Risk (VaR) of <strong>-{ext_risk['var_95']:.2%}</strong> "
            f"(approx. <strong>-${ext_risk['var_95'] * capital:,.0f}</strong> on a ${capital:,.0f} position)."
        )
    crash_move = hist_beta * -20.0
    crash_pnl = capital * (crash_move / 100.0)
    risks.append(
        f"<strong>Severe Stress Impact:</strong> A sudden <strong>-20%</strong> {bench_sym} drawdown implies an estimated "
        f"<strong>{crash_move:+.1f}%</strong> move in {sym} (<strong>${crash_pnl:+,.0f}</strong> on ${capital:,.0f})."
    )

    takeaways_li = "".join(f"<li>{item}</li>" for item in takeaways)
    risks_li = "".join(f"<li>{item}</li>" for item in risks)

    # --- 2. Technical Screener Scorecard Table ---
    if sig:
        screener_rows = [
            ("Ticker / Security", f"{sym} — {comp_name}"),
            ("Current Price", f"${sig['current_price']:,.2f}"),
            ("1-Day Price Change", f"{sig['day_change_pct']:+.2f}%"),
            ("6-Month / 1-Year Return", f"{ret_6m:+.2f}% / {ret_1y:+.2f}%" if (pd.notna(ret_6m) and pd.notna(ret_1y)) else "N/A"),
            ("20-Day Moving Average", f"${sig['latest_ma20']:,.2f} ({(sig['current_price']/sig['latest_ma20']-1)*100:+.2f}% vs. Price)"),
            ("50-Day Moving Average", f"${sig['latest_ma50']:,.2f} ({(sig['current_price']/sig['latest_ma50']-1)*100:+.2f}% vs. Price)"),
            ("Trend Classification", sig["trend"]),
            ("14-Day RSI & State", f"{sig['latest_rsi']:.2f} ({sig['rsi_status']})"),
            ("20-Day Annualized Volatility", f"{sig['vol_20d_annualized'] * 100:.2f}% ({sig['vol_status']})"),
            ("Rule-Engine Recommendation", sig["recommendation"]),
        ]
        screener_df = pd.DataFrame(screener_rows, columns=["Screener Indicator", "Current Reading"])
        screener_table_html = _render_report_html_table(screener_df)
        rationale_html = (
            f"<div class='callout'><strong>Signal Rationale ({html.escape(sig['recommendation'].upper())}):</strong> "
            f"{html.escape(sig['rationale'])}</div>"
        )
    else:
        screener_table_html = "<p class='muted'>Insufficient trading history (fewer than 51 sessions) to evaluate 50-day moving average technical signals.</p>"
        rationale_html = ""

    # --- 3. Single-Company Market Shock Stress Simulator Table ---
    stress_scenarios = [
        ("Severe Bear Crash", -20.0),
        ("Market Correction (Base)", -10.0),
        ("Mild Pullback", -5.0),
        ("Market Rally", +5.0),
        ("Strong Bull Surge", +10.0),
    ]
    stress_rows = []
    for scen_name, shock_pct in stress_scenarios:
        est_move = hist_beta * shock_pct
        implied_px = last_px * (1.0 + est_move / 100.0) if pd.notna(last_px) else np.nan
        est_pnl = capital * (est_move / 100.0)
        stressed_val = max(0.0, capital + est_pnl)
        stress_rows.append(
            {
                "Stress Scenario": scen_name,
                f"{bench_sym} Shock": f"{shock_pct:+.1f}%",
                "Beta": f"{hist_beta:.2f}",
                f"Est. {sym} Move": f"{est_move:+.2f}%",
                f"Implied {sym} Price": f"${max(0.0, implied_px):,.2f}" if pd.notna(implied_px) else "N/A",
                f"Est. P&L (${capital:,.0f})": f"${est_pnl:+,.0f}",
                "Stressed Value": f"${stressed_val:,.0f}",
            }
        )
    stress_df = pd.DataFrame(stress_rows)
    stress_table_html = _render_report_html_table(stress_df)

    # CAPM / Quantitative Risk Summary Table
    risk_rows = [
        ("Annualized Return (1Y)", f"{stock_m['ann_return']:.2%}" if stock_m else "N/A"),
        ("Annualized Volatility (1Y)", f"{stock_m['ann_vol']:.2%}" if stock_m else "N/A"),
        (f"Sharpe Ratio (Rf = {risk_free_rate:.1%})", f"{stock_m['sharpe']:.2f}" if (stock_m and pd.notna(stock_m["sharpe"])) else "N/A"),
        (f"CAPM Beta vs. {bench_sym}", f"{hist_beta:.2f}"),
        ("Annualized Jensen's Alpha", f"{reg_res['jensen_alpha_ann']:+.2%}" if reg_res else "N/A"),
        (f"R-Squared / Correlation vs. {bench_sym}", f"{reg_res['r_squared']:.1%} / {reg_res['corr']:+.2f}" if reg_res else "N/A"),
        ("Trailing 1Y Max Drawdown", f"{ext_risk['max_dd']:.2%}" if ext_risk else "N/A"),
        ("95% 1-Day Historical VaR", f"-{ext_risk['var_95']:.2%}" if ext_risk else "N/A"),
    ]
    risk_metrics_df = pd.DataFrame(risk_rows, columns=["Risk & CAPM Metric", "Value"])
    risk_metrics_html = _render_report_html_table(risk_metrics_df)

    # --- 4. Valuation, Financial Statements Highlights & SEC Filings ---
    div_y = profile.get("dividendYield")
    _dy_rep = _normalize_div_yield_decimal(div_y, div_rate=profile.get("dividendRate"), current_price=last_px); div_str = f"{_dy_rep * 100:.2f}%" if _dy_rep is not None else "—"
    fund_rows = [
        ("Market Cap", format_market_cap(profile.get("marketCap")), "Enterprise Value", format_compact_currency(profile.get("enterpriseValue"))),
        ("Trailing P/E", f"{pe_val:.2f}x" if _is_valid_num(pe_val) else "—", "Forward P/E", f"{fpe_val:.2f}x" if _is_valid_num(fpe_val) else "—"),
        ("Price / Book", f"{profile['priceToBook']:.2f}x" if _is_valid_num(profile.get("priceToBook")) else "—", "Trailing EPS", format_compact_currency(profile.get("trailingEps"), is_eps=True)),
        ("Total Revenue", format_compact_currency(rev_latest), "Gross Margin", format_pct_ratio(profile.get("grossMargins"))),
        ("Operating Margin", format_pct_ratio(profile.get("operatingMargins")), "Profit Margin", format_pct_ratio(profile.get("profitMargins"))),
        ("Return on Equity", format_pct_ratio(profile.get("returnOnEquity")), "Debt / Equity", f"{profile['debtToEquity']:.1f}%" if _is_valid_num(profile.get("debtToEquity")) else "—"),
        ("Total Cash", format_compact_currency(profile.get("totalCash")), "Total Debt", format_compact_currency(profile.get("totalDebt"))),
        ("Free Cash Flow", format_compact_currency(fcf_latest), "Dividend Yield", div_str),
    ]
    fund_df = pd.DataFrame(fund_rows, columns=["Metric", "Value", "Metric ", "Value "])
    fund_table_html = _render_report_html_table(fund_df)

    stmt_sections = []
    if not disp_inc.empty:
        stmt_sections.append(f"<h3>Income Statement Highlights ({inc_freq})</h3>{_render_report_html_table(disp_inc.head(10))}")
    if not disp_bal.empty:
        stmt_sections.append(f"<h3>Balance Sheet Highlights ({bal_freq})</h3>{_render_report_html_table(disp_bal.head(8))}")
    if not disp_cf.empty:
        stmt_sections.append(f"<h3>Cash Flow Highlights ({cf_freq})</h3>{_render_report_html_table(disp_cf.head(6))}")
    statements_block_html = (
        "".join(stmt_sections)
        if stmt_sections
        else "<p class='muted'>Corporate financial statements are not filed for this security type (ETF, Index, or Crypto).</p>"
    )

    if filings:
        filings_df = pd.DataFrame(filings)[["Form", "Filing Date", "Description", "URL"]].head(8)
        filings_table_html = _render_report_html_table(filings_df, link_cols={"URL": "Open on SEC.gov ↗"})
    else:
        filings_table_html = (
            f"<p class='muted'>No recent SEC 10-K / 10-Q / 8-K filings returned for {html.escape(sym)}. "
            f"<a href='{html.escape(edgar_portal, quote=True)}' target='_blank' rel='noopener noreferrer'>Browse SEC EDGAR ↗</a></p>"
        )

    news_html = ""
    if news_items:
        n_lis = "".join(
            f"<li><a href='{html.escape(n['link'], quote=True)}' target='_blank' rel='noopener noreferrer'>"
            f"{html.escape(n['title'])}</a> <span class='muted'>({html.escape(n['provider'])}"
            f"{(' · ' + html.escape(n['date'])) if n.get('date') else ''})</span></li>"
            for n in news_items[:4]
        )
        news_html = f"<div class='section'><h2>Latest Market Headlines</h2><ul class='clean-list'>{n_lis}</ul></div>"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>BisonPulse Executive Report — {html.escape(sym)}</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Inter, sans-serif;
    color: #0F172A;
    background: #F1F5F9;
    margin: 0;
    padding: 28px 18px;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .container {{
    max-width: 1020px;
    margin: 0 auto;
    background: #FFFFFF;
    padding: 32px 38px;
    border-radius: 16px;
    box-shadow: 0 10px 30px rgba(15, 23, 42, 0.08);
  }}
  .header {{
    background: linear-gradient(125deg, #06281E 0%, #0F172A 52%, #1E1B4B 100%);
    border-top: 4px solid #F59E0B;
    color: #FFFFFF;
    padding: 22px 26px;
    border-radius: 12px;
    margin-bottom: 20px;
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    gap: 16px;
    flex-wrap: wrap;
  }}
  .kicker {{
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    color: #FBBF24;
    text-transform: uppercase;
    margin-bottom: 6px;
  }}
  .header h1 {{ margin: 0 0 6px 0; font-size: 22px; letter-spacing: -0.02em; }}
  .header p {{ margin: 0; color: #CBD5E1; font-size: 12.5px; line-height: 1.45; }}
  .badge {{
    display: inline-block;
    padding: 6px 14px;
    border-radius: 999px;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 12px;
    font-weight: 800;
    letter-spacing: 0.06em;
    white-space: nowrap;
  }}
  .badge-buy {{ background: rgba(16, 185, 129, 0.22); color: #34D399; border: 1px solid #10B981; }}
  .badge-sell {{ background: rgba(244, 63, 94, 0.22); color: #FB7185; border: 1px solid #F43F5E; }}
  .badge-hold {{ background: rgba(245, 158, 11, 0.22); color: #FBBF24; border: 1px solid #F59E0B; }}
  .kpi-grid {{
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 10px;
    margin-bottom: 18px;
  }}
  .kpi-card {{
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-top: 3px solid #0284C7;
    border-radius: 10px;
    padding: 10px 12px;
  }}
  .kpi-card:nth-child(2) {{ border-top-color: #7C3AED; }}
  .kpi-card:nth-child(3) {{ border-top-color: #059669; }}
  .kpi-card:nth-child(4) {{ border-top-color: #D97706; }}
  .kpi-card:nth-child(5) {{ border-top-color: #EC4899; }}
  .kpi-card:nth-child(6) {{ border-top-color: #0891B2; }}
  .kpi-lbl {{ font-size: 10.5px; color: #64748B; text-transform: uppercase; font-weight: 700; letter-spacing: 0.04em; }}
  .kpi-val {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 16px; font-weight: 800; color: #0F172A; margin-top: 3px; }}
  .kpi-sub {{ font-size: 10.5px; color: #475569; margin-top: 2px; }}
  .exec-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    margin: 14px 0 22px 0;
  }}
  .exec-card {{
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 15px 18px;
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  .exec-takeaways {{ border-left: 4px solid #059669; }}
  .exec-risk {{ border-left: 4px solid #E11D48; }}
  .exec-card h3 {{ margin: 0 0 10px 0; font-size: 14.5px; color: #0F172A; }}
  .exec-card ul {{ margin: 0; padding-left: 18px; font-size: 13px; line-height: 1.55; color: #334155; }}
  .exec-card li {{ margin-bottom: 6px; }}
  .biz-box {{
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 13px 16px;
    font-size: 13px;
    line-height: 1.58;
    color: #334155;
    margin-bottom: 18px;
  }}
  h2 {{
    color: #0F172A;
    border-bottom: 2px solid #E2E8F0;
    padding-bottom: 6px;
    margin-top: 26px;
    margin-bottom: 12px;
    font-size: 16.5px;
    letter-spacing: -0.01em;
  }}
  h3 {{ color: #1E293B; font-size: 14px; margin: 16px 0 8px 0; }}
  .section {{ break-inside: avoid; page-break-inside: avoid; margin-bottom: 16px; }}
  .tbl {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 14px 0;
    font-size: 12.5px;
  }}
  .tbl th {{
    background: #0F172A;
    color: #E0F2FE;
    text-align: left;
    padding: 8px 11px;
    border: 1px solid #1E293B;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    font-size: 11.5px;
  }}
  .tbl td {{
    padding: 7.5px 11px;
    border: 1px solid #E2E8F0;
    color: #1E293B;
  }}
  .tbl tbody tr:nth-child(even) {{ background: #F8FAFC; }}
  .row-key {{ font-weight: 600; color: #0F172A; }}
  .num {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .pos {{ color: #047857 !important; font-weight: 700; }}
  .neg {{ color: #BE123C !important; font-weight: 700; }}
  .callout {{
    background: #F5F3FF;
    border: 1px solid #DDD6FE;
    border-left: 4px solid #7C3AED;
    padding: 12px 15px;
    border-radius: 8px;
    font-size: 13px;
    line-height: 1.58;
    color: #1E293B;
    margin-bottom: 16px;
  }}
  .clean-list {{ padding-left: 18px; font-size: 13px; line-height: 1.6; }}
  .clean-list li {{ margin-bottom: 6px; }}
  a {{ color: #0284C7; text-decoration: none; font-weight: 600; }}
  a:hover {{ text-decoration: underline; }}
  .muted {{ color: #64748B; font-size: 12px; }}
  .foot {{
    margin-top: 28px;
    padding-top: 14px;
    border-top: 1px solid #E2E8F0;
    color: #64748B;
    font-size: 11.5px;
    text-align: center;
  }}
  @media (max-width: 820px) {{
    .kpi-grid {{ grid-template-columns: repeat(2, 1fr); }}
    .exec-grid {{ grid-template-columns: 1fr; }}
  }}
  @media print {{
    body {{ background: #FFFFFF; padding: 0; }}
    .container {{ box-shadow: none; padding: 12px 18px; max-width: 100%; }}
    .page-break {{ page-break-before: always; break-before: page; }}
  }}
</style>
</head>
<body>
  <div class="container">
    <div class="header">
      <div>
        <div class="kicker">BISONPULSE · NDSU QUANT STUDIO · INDIVIDUAL COMPANY EXECUTIVE REPORT</div>
        <h1>{html.escape(comp_name)} ({html.escape(sym)})</h1>
        <p>{html.escape(meta_str)}<br>Generated: {html.escape(generated_at)} &nbsp;|&nbsp; Benchmark: {html.escape(bench_sym)} &nbsp;|&nbsp; Risk-Free Rate: {risk_free_rate:.1%} &nbsp;|&nbsp; Position Basis: ${capital:,.0f}</p>
      </div>
      <div>
        <span class="badge {badge_cls}">SIGNAL: {html.escape(rec_upper)}</span>
      </div>
    </div>

    <div class="kpi-grid">{kpi_html}</div>

    {f"<div class='biz-box'><strong>Business Overview:</strong> {html.escape(biz_summary)}</div>" if biz_summary else ""}

    <div class="exec-grid">
      <div class="exec-card exec-takeaways">
        <h3>Key Takeaways</h3>
        <ul>{takeaways_li}</ul>
      </div>
      <div class="exec-card exec-risk">
        <h3>Risk Summary</h3>
        <ul>{risks_li}</ul>
      </div>
    </div>

    <div class="section">
      <h2>1. Technical Screener Scorecard ({html.escape(sym)})</h2>
      {screener_table_html}
      {rationale_html}
    </div>

    <div class="section">
      <h2>2. Market Shock Stress Test &amp; CAPM Risk Analysis (vs. {html.escape(bench_sym)})</h2>
      <p class="muted">Estimated single-stock price and dollar P&amp;L impact on a <strong>${capital:,.0f}</strong> position across market shock scenarios using historical OLS Beta (β = {hist_beta:.2f}).</p>
      {stress_table_html}
      <h3>Quantitative Risk &amp; CAPM Metrics (Trailing 1-Year Daily)</h3>
      {risk_metrics_html}
    </div>

    <div class="section page-break">
      <h2>3. Valuation &amp; Fundamentals Snapshot</h2>
      {fund_table_html}
    </div>

    <div class="section">
      <h2>4. Most Recent Financial Statements Highlights</h2>
      {statements_block_html}
    </div>

    <div class="section">
      <h2>5. Recent SEC Filings (10-K / 10-Q / 8-K)</h2>
      {filings_table_html}
    </div>

    {news_html}

    <div class="foot">
      Generated via BisonPulse · NDSU Equity &amp; Portfolio Workstation · Print or press Ctrl+P → Save as PDF · Educational &amp; analytical use only.
    </div>
  </div>
</body>
</html>"""


def build_html_report(
    stock_ticker: str,
    p1_summary_df: pd.DataFrame,
    p1_interpretation: str,
    p2_holdings_df: pd.DataFrame,
    p2_comp_df: pd.DataFrame,
    p2_interpretation: str,
    generated_at: str,
    asset_class_df: pd.DataFrame = None,
    asset_class_text: str = "",
    screener_df: pd.DataFrame = None,
    stress_df: pd.DataFrame = None,
    stress_summary: str = "",
):
    p1_table = _render_report_html_table(p1_summary_df) if p1_summary_df is not None else "<p class='muted'>N/A</p>"
    p2_h_table = _render_report_html_table(p2_holdings_df) if p2_holdings_df is not None else "<p class='muted'>N/A</p>"
    p2_c_table = _render_report_html_table(p2_comp_df) if p2_comp_df is not None else "<p class='muted'>N/A</p>"
    ac_section = ""
    if asset_class_df is not None and not asset_class_df.empty:
        ac_section = (
            f"<div class='section'><h2>Portfolio vs. Asset Classes Scorecard</h2>"
            f"{_render_report_html_table(asset_class_df)}"
            f"<div class='callout'>{html.escape(asset_class_text)}</div></div>"
        )
    scr_section = ""
    if screener_df is not None and not screener_df.empty:
        scr_section = (
            f"<div class='section'><h2>Portfolio Technical Signal Screener</h2>"
            f"{_render_report_html_table(screener_df)}</div>"
        )
    stress_section = ""
    if stress_df is not None and not stress_df.empty:
        stress_note = f"<div class='callout'>{html.escape(stress_summary)}</div>" if stress_summary else ""
        stress_section = (
            f"<div class='section'><h2>Portfolio Market Shock Stress Test</h2>"
            f"{_render_report_html_table(stress_df)}{stress_note}</div>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>BisonPulse Executive Report — {html.escape(stock_ticker)}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; color: #0F172A; background: #F8FAFC; margin: 0; padding: 32px; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
  .container {{ max-width: 980px; margin: 0 auto; background: #FFFFFF; padding: 32px 40px; border-radius: 14px; box-shadow: 0 6px 24px rgba(15,23,42,0.08); }}
  .header {{ background: linear-gradient(125deg, #06281E, #0F172A, #1E1B4B); border-top: 4px solid #F59E0B; color: #FFFFFF; padding: 22px 26px; border-radius: 12px; margin-bottom: 24px; }}
  .header h1 {{ margin: 0 0 6px 0; font-size: 22px; }}
  .header p {{ margin: 0; color: #CBD5E1; font-size: 13px; }}
  h2 {{ color: #1E293B; border-bottom: 2px solid #E2E8F0; padding-bottom: 6px; margin-top: 26px; font-size: 17px; }}
  .section {{ break-inside: avoid; page-break-inside: avoid; }}
  .tbl {{ width: 100%; border-collapse: collapse; margin: 12px 0 18px 0; font-size: 13px; }}
  .tbl th {{ background: #0F172A; color: #E0F2FE; text-align: left; padding: 9px 12px; border: 1px solid #1E293B; }}
  .tbl td {{ padding: 8px 12px; border: 1px solid #E2E8F0; }}
  .tbl tbody tr:nth-child(even) {{ background: #F8FAFC; }}
  .row-key {{ font-weight: 600; color: #0F172A; }}
  .num {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; }}
  .pos {{ color: #047857 !important; font-weight: 700; }}
  .neg {{ color: #BE123C !important; font-weight: 700; }}
  .callout {{ background: #F8FAFC; border-left: 4px solid #7C3AED; padding: 14px 16px; border-radius: 6px; font-size: 14px; line-height: 1.6; }}
  .muted {{ color: #64748B; font-size: 12.5px; }}
  .foot {{ margin-top: 28px; color: #64748B; font-size: 12px; text-align: center; }}
  @media print {{ body {{ background: #FFFFFF; padding: 0; }} .container {{ box-shadow: none; padding: 14px; }} }}
</style>
</head>
<body>
  <div class="container">
    <div class="header">
      <h1>BISONPULSE — Full Workstation Executive Report</h1>
      <p>Generated: {html.escape(generated_at)} &nbsp;|&nbsp; Focus Security: {html.escape(stock_ticker)}</p>
    </div>
    <div class="section">
      <h2>Part 1: Single-Stock Technical Analysis ({html.escape(stock_ticker)})</h2>
      {p1_table}
      <div class="callout">{html.escape(p1_interpretation)}</div>
    </div>
    <div class="section">
      <h2>Part 2: Portfolio Holdings Summary</h2>
      {p2_h_table}
    </div>
    <div class="section">
      <h2>Part 2: Portfolio vs. Benchmark Performance</h2>
      {p2_c_table}
      <div class="callout">{html.escape(p2_interpretation)}</div>
    </div>
    {ac_section}
    {scr_section}
    {stress_section}
    <div class="foot">Generated via BisonPulse Workstation · Press Ctrl+P to save as PDF · Educational &amp; analytical use only.</div>
  </div>
</body>
</html>"""



# ==============================================================================
# PULSE AI — LIVE QUANT INTELLIGENCE & OPTIONAL LLM COPILOT ENGINE
# ==============================================================================
PULSE_AI_STOPWORDS = {
    "A", "AI", "ALL", "AM", "AN", "AND", "ANY", "ARE", "AS", "AT", "BE", "BETA",
    "BEST", "BIG", "BUY", "BY", "CAN", "CAP", "CAPM", "CASH", "CEO", "CFO", "CHG",
    "COMPARE", "CRASH", "CST", "CDT", "DATA", "DAY", "DEBT", "DO", "DOES", "DOWN",
    "DROP", "DROPS", "EPS", "ETF", "FCF", "FOR", "FROM", "GET", "GIVE", "GO", "GOOD",
    "HAS", "HAVE", "HELP", "HIGH", "HOLD", "HOW", "I", "IF", "IN", "INFO", "IS", "IT",
    "ITS", "KEY", "LOW", "MA", "MACD", "MAX", "ME", "MIN", "MORE", "MY", "NET", "NEWS",
    "NO", "NOT", "NOW", "OF", "ON", "OR", "OUR", "OUT", "PE", "PNL", "PORT", "PRICE",
    "PRO", "PULSE", "RATE", "RET", "RETURN", "RF", "RISK", "ROE", "RSI", "RUN", "SEC",
    "SELL", "SHARPE", "SHOCK", "SHOULD", "SHOW", "SMA", "SO", "STOCK", "STRESS", "SUM",
    "TELL", "TEST", "THAN", "THAT", "THE", "THEIR", "THEM", "THIS", "TO", "TOP", "TREND",
    "UP", "US", "USA", "USD", "VAR", "VOL", "VS", "VWAP", "WE", "WHAT", "WHEN", "WHERE",
    "WHICH", "WHO", "WHY", "WILL", "WITH", "WORTH", "YTD", "1D", "5D", "1M", "3M", "6M",
    "1Y", "2Y", "3Y", "10K", "10Q", "8K", "EMA", "BB", "OHLC", "OLS", "PDF", "HTML",
}

PULSE_AI_COMPANY_ALIASES = {
    "nvidia": "NVDA", "apple": "AAPL", "microsoft": "MSFT", "amazon": "AMZN",
    "google": "GOOGL", "alphabet": "GOOGL", "meta": "META", "facebook": "META",
    "tesla": "TSLA", "broadcom": "AVGO", "amd": "AMD", "micron": "MU",
    "oracle": "ORCL", "salesforce": "CRM", "netflix": "NFLX", "palantir": "PLTR",
    "jpmorgan": "JPM", "jp morgan": "JPM", "goldman": "GS", "moderna": "MRNA",
    "zeta": "ZETA", "applied digital": "APLD", "bitcoin": "BTC-USD", "btc": "BTC-USD",
    "ethereum": "ETH-USD", "eth": "ETH-USD", "gold": "GLD", "sp500": "SPY",
    "s&p 500": "SPY", "s&p": "SPY", "nasdaq": "QQQ", "costco": "COST", "walmart": "WMT",
    "disney": "DIS", "uber": "UBER", "coinbase": "COIN", "boeing": "BA", "exxon": "XOM",
    "pfizer": "PFE", "lilly": "LLY", "eli lilly": "LLY", "berkshire": "BRK-B",
    "intel": "INTC", "qualcomm": "QCOM", "crowdstrike": "CRWD", "snowflake": "SNOW",
    "robinhood": "HOOD", "sofi": "SOFI", "spotify": "SPOT", "shopify": "SHOP",
}

PULSE_AI_CONCEPTS = [
    (
        ("sharpe",),
        r"**Sharpe Ratio** measures risk-adjusted return: $$\text{Sharpe} = \frac{R_p - R_f}{\sigma_p}$$"
        " — how much excess return above the risk-free rate you earn per unit of annualized volatility. "
        "Generally, **> 1.0** is solid, **> 1.5** is strong, and **< 0** means the asset lagged the risk-free rate.",
    ),
    (
        ("jensen", "alpha"),
        r"**Jensen's Alpha ($\alpha$)** is the annualized return above or below what CAPM predicts for your level of market risk: "
        r"$$\alpha = R_p - [R_f + \beta(R_m - R_f)]$$ Positive alpha means outperformance beyond market exposure.",
    ),
    (
        ("beta",),
        r"**Beta ($\beta$)** measures sensitivity to the benchmark (e.g., `SPY`). A **β = 1.0** moves in line with the market, "
        "**β > 1.0** amplifies market swings (more aggressive), and **β < 1.0** dampens swings (more defensive).",
    ),
    (
        ("r-squared", "r squared", "r2", "r²"),
        "**R-Squared ($R^2$)** shows the percentage of a stock or portfolio's daily return variance explained by the benchmark. "
        "For example, an **$R^2$ of 65%** means 65% of movement is systematic market risk and 35% is company-specific (idiosyncratic) risk.",
    ),
    (
        ("rsi", "relative strength"),
        "**14-Day RSI (Relative Strength Index)** is a 0–100 momentum oscillator comparing recent gains vs. losses. "
        "In BisonPulse: **> 70 = Overbought**, **< 30 = Oversold**, and **30–70 = Neutral**.",
    ),
    (
        ("moving average", "20-day", "50-day", "20d ma", "50d ma", "golden cross"),
        "**Moving Averages (20D & 50D MA)** smooth daily price noise to classify trend. "
        "In BisonPulse, **Price > 20D MA > 50D MA** is a **Strong Uptrend**, **Price < 20D MA < 50D MA** is a **Strong Downtrend**, and anything else is a **Mixed Trend**.",
    ),
    (
        ("var", "value at risk"),
        "**95% 1-Day Historical VaR** estimates the single-day loss threshold that was only exceeded on the worst 5% of trading days in the lookback window.",
    ),
    (
        ("drawdown",),
        "**Max Drawdown** measures the largest peak-to-trough percentage decline over the selected window, capturing worst-case downside pain.",
    ),
    (
        ("p/e", "pe ratio", "price to earnings", "price-to-earnings"),
        "**P/E Ratio** divides share price by earnings per share (EPS). **Trailing P/E** uses the past 12 months of reported earnings, while **Forward P/E** uses analyst consensus next-12-month estimates.",
    ),
    (
        ("10-k", "10-q", "8-k", "sec filing"),
        "**SEC Filings:** A **10-K** is a company's audited annual report, a **10-Q** is its unaudited quarterly report, and an **8-K** discloses major unscheduled material events (earnings releases, M&A, leadership changes).",
    ),
    (
        ("min variance", "lowest variance", "max sharpe", "efficient frontier"),
        "**Max Sharpe vs. Lowest Variance:** **Max Sharpe** selects long-only weights maximizing return per unit of risk, while **Lowest Variance** minimizes total annualized portfolio volatility regardless of expected return.",
    ),
]


def _extract_tickers_from_prompt(prompt: str, known_tickers: list, fallback_ticker: str) -> list:
    """Detect explicit $TICKERs, company aliases, known symbols, and uppercase ticker tokens in a question."""
    text = (prompt or "").strip()
    lower = text.lower()
    found = []

    # 1. Explicit $TICKER syntax
    for m in re.findall(r"\$([A-Za-z]{1,5}(?:-[A-Za-z]{1,4})?)\b", text):
        sym = m.upper()
        if sym not in found:
            found.append(sym)

    # 2. Company name aliases
    for alias, sym in PULSE_AI_COMPANY_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", lower):
            if sym not in found:
                found.append(sym)

    # 3. Known pool + portfolio tickers (case-insensitive for unambiguous 2+ char tickers, or exact uppercase)
    known_set = {str(t).upper() for t in (known_tickers or []) if t} | set(get_full_tape_pool())
    for raw_tok in re.findall(r"\b[A-Za-z]{1,5}(?:-[A-Za-z]{1,4})?\b", text):
        u_tok = raw_tok.upper()
        if u_tok in PULSE_AI_STOPWORDS:
            continue
        if u_tok in known_set:
            if u_tok not in found:
                found.append(u_tok)
        elif raw_tok.isupper() and 2 <= len(raw_tok) <= 5 and raw_tok.isalpha():
            if u_tok not in found:
                found.append(u_tok)

    if not found and fallback_ticker:
        found.append(fallback_ticker.strip().upper())
    return found[:4]


def _extract_shock_pct_from_prompt(prompt: str, default_val: float = -10.0) -> float:
    lower = (prompt or "").lower()
    m = re.search(r"([+-]?\d+(?:\.\d+)?)\s*%", lower)
    if not m:
        m = re.search(r"(?:drops?|falls?|down|crash(?:es)?|rall(?:y|ies)|up|gains?|moves?)\s+(?:by\s+)?([+-]?\d+(?:\.\d+)?)", lower)
    if not m:
        return default_val
    val = float(m.group(1))
    if any(w in lower for w in ("drop", "fall", "down", "crash", "selloff", "sell-off", "decline", "lose", "bear")):
        val = -abs(val)
    elif any(w in lower for w in ("rally", "rallies", "gain", "surge", "bull", "jump", "rise", "up")) and val < 0:
        val = abs(val)
    return float(np.clip(val, -50.0, 50.0))


def _build_live_pulse_ai_context(
    focus_ticker: str,
    benchmark_ticker: str,
    risk_free_rate: float,
    starting_capital: float,
    portfolio_ctx: dict,
    mentioned_tickers: list,
) -> str:
    """Assemble a concise, live numerical context string from BisonPulse for LLM grounding."""
    lines = [
        f"Current Time (MN): {now_mn_str()}",
        f"Active Focus Security: {focus_ticker} | Benchmark: {benchmark_ticker} | Risk-Free Rate: {risk_free_rate:.2%} | Capital Basis: ${starting_capital:,.0f}",
    ]
    if portfolio_ctx and portfolio_ctx.get("ready"):
        p_m = portfolio_ctx["port"]
        b_m = portfolio_ctx["bench"]
        er = portfolio_ctx["ext_risk"]
        w_str = ", ".join(f"{t} {w:.0%}" for t, w in portfolio_ctx["weights"].items())
        lines.append(
            f"Active Portfolio ({portfolio_ctx['period']}): Holdings [{w_str}] | "
            f"Total Return {p_m['total_return']:.2%} vs {benchmark_ticker} {b_m['total_return']:.2%} | "
            f"Ann. Return {p_m['ann_return']:.2%} | Ann. Vol {p_m['ann_vol']:.2%} | "
            f"Sharpe {p_m['sharpe']:.2f} vs Bench {b_m['sharpe']:.2f} | "
            f"Beta {er['beta']:.2f} | Alpha {er['alpha']:+.2%} | Max DD {er['max_dd']:.2%} | 95% 1D VaR -{er['var_95']:.2%}"
        )

    inspect_list = list(dict.fromkeys(([focus_ticker] if focus_ticker else []) + (mentioned_tickers or [])))[:3]
    for sym in inspect_list:
        ohlcv = load_single_stock_ohlcv(sym, "1y")
        prof, _ = load_company_profile(sym)
        if not ohlcv.empty and len(ohlcv) >= 51:
            c = ohlcv["Close"].dropna()
            s = evaluate_technical_signal(c)
            ret_1y = (float(c.iloc[-1]) / float(c.iloc[0]) - 1.0) * 100.0
            pe = prof.get("trailingPE")
            fpe = prof.get("forwardPE")
            pe_s = f"{pe:.2f}x" if _is_valid_num(pe) else "N/A"
            fpe_s = f"{fpe:.2f}x" if _is_valid_num(fpe) else "N/A"
            b_v = prof.get("beta")
            b_s = f"{b_v:.2f}" if _is_valid_num(b_v) else "N/A"
            lines.append(
                f"Stock {sym} ({prof.get('name', sym)}): Price ${s['current_price']:,.2f} ({s['day_change_pct']:+.2f}% 1D, {ret_1y:+.2f}% 1Y) | "
                f"20D MA ${s['latest_ma20']:,.2f} | 50D MA ${s['latest_ma50']:,.2f} | Trend: {s['trend']} | "
                f"14D RSI: {s['latest_rsi']:.2f} ({s['rsi_status']}) | 20D Ann Vol: {s['vol_20d_annualized']*100:.2f}% ({s['vol_status']}) | "
                f"Rule Signal: {s['recommendation']} | Market Cap: {format_market_cap(prof.get('marketCap'))} | "
                f"P/E: {pe_s} (Fwd {fpe_s}) | Beta: {b_s} | Target Mean: {format_compact_currency(prof.get('targetMeanPrice'), is_eps=True)}"
            )
    return "\n".join(lines)


def _call_optional_llm_api(
    provider: str,
    api_key: str,
    model_name: str,
    prompt: str,
    context_text: str,
    history: list,
):
    """Optional zero-dependency REST call to Google Gemini or OpenAI APIs using urllib.request."""
    key = (api_key or "").strip()
    if not key:
        return None, "No API key provided."

    sys_prompt = (
        "You are PULSE AI, the built-in quantitative equity and portfolio copilot inside BisonPulse (NDSU Quant Studio). "
        "Be sharp, concise, structured, and ground every number in the live BisonPulse data below. "
        "Use Markdown tables or bullet points when comparing numbers. Remind users briefly that analysis is educational, not personalized investment advice.\n\n"
        f"LIVE BISONPULSE CONTEXT:\n{context_text}"
    )

    try:
        if "Gemini" in provider:
            m_id = (model_name or "gemini-3.8-flash").strip()
            if m_id.startswith("models/"):
                m_id = m_id[len("models/"):]
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{urllib.parse.quote(m_id)}:generateContent"
            contents = []
            for msg in (history or [])[-6:]:
                role = "model" if msg.get("role") == "assistant" else "user"
                contents.append({"role": role, "parts": [{"text": str(msg.get("content", ""))[:1800]}]})
            contents.append({"role": "user", "parts": [{"text": prompt}]})
            payload = {
                "system_instruction": {"parts": [{"text": sys_prompt}]},
                "contents": contents,
                "generationConfig": {"temperature": 0.35, "maxOutputTokens": 900},
            }
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "x-goog-api-key": key},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=22) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            cands = data.get("candidates") or []
            if cands:
                parts = ((cands[0].get("content") or {}).get("parts")) or []
                txt = "".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
                if txt:
                    return txt, None
            return None, "Gemini returned an empty response."

        if "OpenAI" in provider:
            m_id = (model_name or "gpt-4o-mini").strip()
            url = "https://api.openai.com/v1/chat/completions"
            messages = [{"role": "system", "content": sys_prompt}]
            for msg in (history or [])[-6:]:
                role = "assistant" if msg.get("role") == "assistant" else "user"
                messages.append({"role": role, "content": str(msg.get("content", ""))[:1800]})
            messages.append({"role": "user", "content": prompt})
            payload = {"model": m_id, "messages": messages, "temperature": 0.35, "max_tokens": 900}
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=22) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            choices = data.get("choices") or []
            if choices:
                txt = ((choices[0].get("message") or {}).get("content") or "").strip()
                if txt:
                    return txt, None
            return None, "OpenAI returned an empty response."
    except Exception as exc:
        return None, str(exc)

    return None, "Unsupported LLM provider."


def answer_with_pulse_ai_quant_engine(
    prompt: str,
    focus_ticker: str,
    benchmark_ticker: str,
    risk_free_rate: float,
    starting_capital: float,
    portfolio_ctx: dict,
) -> tuple:
    """
    Built-in live-data PULSE AI Quant Engine (works out-of-the-box with zero API key).
    Returns (markdown_answer, badge_label).
    """
    q = (prompt or "").strip()
    lower = q.lower()
    bench_sym = (benchmark_ticker or DEFAULT_BENCHMARK).strip().upper()
    capital = float(starting_capital or 10_000.0)
    known_tks = ([focus_ticker] if focus_ticker else []) + (portfolio_ctx.get("tickers", []) if portfolio_ctx else [])
    mentioned = _extract_tickers_from_prompt(q, known_tks, focus_ticker or "NVDA")
    primary_sym = mentioned[0] if mentioned else (focus_ticker or "NVDA")

    # 1. Concept / Education Questions (when user asks "what is", "explain", "how does", "define")
    is_concept_q = any(p in lower for p in ("what is ", "what's ", "explain ", "define ", "how does ", "how do you calculate", "formula for"))
    if is_concept_q and not any(w in lower for w in ("my portfolio", "compare ", " vs ", "stress", "shock", "drop", "news", "10-k for", "revenue of")):
        matched_defs = []
        for keys, desc in PULSE_AI_CONCEPTS:
            if any(k in lower for k in keys):
                matched_defs.append(desc)
        if matched_defs:
            extra_ctx = ""
            if portfolio_ctx and portfolio_ctx.get("ready"):
                p_m = portfolio_ctx["port"]
                er = portfolio_ctx["ext_risk"]
                extra_ctx = (
                    f"\n\n**In Your Current BisonPulse Portfolio:** Sharpe Ratio = **{p_m['sharpe']:.2f}**, "
                    f"Beta vs. `{bench_sym}` = **{er['beta']:.2f}**, Annualized Alpha = **{er['alpha']:+.2%}**, "
                    f"Max Drawdown = **{er['max_dd']:.2%}**, and 95% 1D VaR = **-{er['var_95']:.2%}**."
                )
            return "\n\n".join(matched_defs) + extra_ctx, "QUANT CONCEPT GUIDE"

    # 2. Multi-Ticker Side-by-Side Comparison ("compare AAPL vs MSFT", "NVDA vs AMD")
    if (len(mentioned) >= 2 and any(w in lower for w in ("compare", " vs ", "versus", "better", "between", "or "))) or (
        "compare" in lower and len(mentioned) >= 2
    ):
        rows = []
        for sym in mentioned[:4]:
            ohlcv = load_single_stock_ohlcv(sym, "1y")
            prof, _ = load_company_profile(sym)
            if ohlcv.empty or len(ohlcv) < 51:
                continue
            c = ohlcv["Close"].dropna()
            s = evaluate_technical_signal(c)
            c6 = c.loc[c.index >= (c.index.max() - pd.DateOffset(months=6))]
            r6 = (float(c6.iloc[-1]) / float(c6.iloc[0]) - 1.0) * 100.0 if len(c6) >= 2 else np.nan
            r1y = (float(c.iloc[-1]) / float(c.iloc[0]) - 1.0) * 100.0 if len(c) >= 2 else np.nan
            pe = prof.get("trailingPE")
            b_v = prof.get("beta")
            rows.append(
                {
                    "sym": sym,
                    "px": f"${s['current_price']:,.2f}",
                    "r6": r6,
                    "r1y": r1y,
                    "mcap": format_market_cap(prof.get("marketCap")),
                    "pe": f"{pe:.1f}x" if _is_valid_num(pe) else "—",
                    "beta": f"{b_v:.2f}" if _is_valid_num(b_v) else "—",
                    "rsi": f"{s['latest_rsi']:.1f} ({s['rsi_status']})",
                    "vol": f"{s['vol_20d_annualized']*100:.1f}%",
                    "sig": s["recommendation"],
                }
            )
        if len(rows) >= 2:
            tbl = [
                "| Ticker | Price | 6M Ret | 1Y Ret | Mkt Cap | P/E | Beta | 14D RSI | 20D Vol | Signal |",
                "|---|---|---|---|---|---|---|---|---|---|",
            ]
            for r in rows:
                r6_s = f"{r['r6']:+.1f}%" if pd.notna(r["r6"]) else "—"
                r1_s = f"{r['r1y']:+.1f}%" if pd.notna(r["r1y"]) else "—"
                tbl.append(
                    f"| **{r['sym']}** | {r['px']} | {r6_s} | {r1_s} | {r['mcap']} | {r['pe']} | {r['beta']} | {r['rsi']} | {r['vol']} | **{r['sig']}** |"
                )
            valid_1y = [r for r in rows if pd.notna(r["r1y"])]
            leader = max(valid_1y, key=lambda x: x["r1y"]) if valid_1y else rows[0]
            ans = (
                f"### Side-by-Side Comparison: {' vs. '.join(r['sym'] for r in rows)}\n\n"
                + "\n".join(tbl)
                + f"\n\n**PULSE AI Takeaway:** **{leader['sym']}** leads trailing 1-year momentum at **{leader['r1y']:+.1f}%** "
                f"with a **{leader['sig']}** technical signal. Click any ticker in the Watchlist or sidebar to inspect its full chart and SEC filings."
            )
            return ans, "LIVE COMPARISON ENGINE"

    # 3. Stress Test / Market Shock Simulation ("what happens if SPY drops 15%", "crash", "stress test")
    if any(w in lower for w in ("stress", "shock", "crash", "drops", "drop ", "falls", "selloff", "sell-off", "correction", "what if")):
        shock_pct = _extract_shock_pct_from_prompt(q, default_val=-10.0)
        is_port_scope = any(w in lower for w in ("portfolio", "my holdings", "holdings", "my stocks"))
        if is_port_scope and portfolio_ctx and portfolio_ctx.get("ready"):
            tks = portfolio_ctx["tickers"]
            wts = portfolio_ctx["weights"]
            s_rets = portfolio_ctx["stock_rets_full"]
            b_rets = portfolio_ctx["benchmark_rets_full"]
            b_var = float(b_rets.var())
            rows_md = [
                f"| Ticker | Weight | Beta vs. {bench_sym} | Est. Move | Est. Dollar P&L (${capital:,.0f} Base) |",
                "|---|---|---|---|---|",
            ]
            total_pnl = 0.0
            for t in tks:
                bt = float(s_rets[t].cov(b_rets) / b_var) if b_var > 0 else 1.0
                mv = bt * shock_pct
                pnl = float(wts[t]) * capital * (mv / 100.0)
                total_pnl += pnl
                rows_md.append(f"| **{t}** | {wts[t]:.0%} | {bt:.2f} | {mv:+.2f}% | ${pnl:+,.0f} |")
            port_mv = (total_pnl / capital) * 100.0
            stressed_v = max(0.0, capital + total_pnl)
            ans = (
                f"### Portfolio Stress Test: `{bench_sym}` {shock_pct:+.1f}% Shock\n\n"
                f"- **Estimated Portfolio Move:** **{port_mv:+.2f}%** (Portfolio Beta: **{portfolio_ctx['ext_risk']['beta']:.2f}**)\n"
                f"- **Estimated Dollar Impact:** **${total_pnl:+,.0f}** (Stressed Value: **${stressed_v:,.0f}** on ${capital:,.0f})\n\n"
                + "\n".join(rows_md)
            )
            return ans, "PORTFOLIO STRESS SIMULATOR"

        # Single-stock stress test
        ohlcv = load_single_stock_ohlcv(primary_sym, "1y")
        prof, _ = load_company_profile(primary_sym)
        last_px = float(ohlcv["Close"].dropna().iloc[-1]) if (not ohlcv.empty and "Close" in ohlcv.columns) else np.nan
        pair_px = load_portfolio_prices(list(dict.fromkeys([primary_sym, bench_sym])), "1y")
        beta_v = prof.get("beta") if _is_valid_num(prof.get("beta")) else 1.0
        if not pair_px.empty and primary_sym in pair_px.columns and bench_sym in pair_px.columns:
            pr = pair_px.pct_change().dropna()
            if primary_sym == bench_sym:
                beta_v = 1.0
            elif len(pr) >= 10:
                reg = compute_ols_regression(pr[primary_sym], pr[bench_sym], rf_annual=risk_free_rate)
                if reg and np.isfinite(reg["beta"]):
                    beta_v = float(reg["beta"])
        est_mv = beta_v * shock_pct
        est_pnl = capital * (est_mv / 100.0)
        imp_px = max(0.0, last_px * (1.0 + est_mv / 100.0)) if pd.notna(last_px) else np.nan
        ans = (
            f"### {primary_sym} Market Shock Estimate (`{bench_sym}` {shock_pct:+.1f}%)\n\n"
            f"- **Historical OLS Beta vs. `{bench_sym}`:** **{beta_v:.2f}**\n"
            f"- **Estimated `{primary_sym}` Move:** **{est_mv:+.2f}%**\n"
            f"- **Implied Share Price:** **${imp_px:,.2f}** (from ${last_px:,.2f})\n"
            f"- **Position P&L on ${capital:,.0f}:** **${est_pnl:+,.0f}** (Stressed Value: **${max(0.0, capital + est_pnl):,.0f}**)"
            if pd.notna(imp_px)
            else f"Could not load enough price history to stress test **{primary_sym}**."
        )
        return ans, "SINGLE-STOCK STRESS ENGINE"

    # 4. Portfolio Performance, Weights, Optimization & CAPM Regression
    is_portfolio_q = any(
        w in lower
        for w in (
            "portfolio", "my holdings", "my stocks", "max sharpe", "lowest variance",
            "min variance", "rebalance", "optimize", "allocation", "weights", "screener",
        )
    )
    if is_portfolio_q:
        if not portfolio_ctx or not portfolio_ctx.get("ready"):
            return (
                "Your portfolio currently has no valid holdings loaded. Add tickers and weights in the left sidebar under **2 · Portfolio & Benchmark**, then ask me again!",
                "PORTFOLIO ENGINE",
            )
        p_m = portfolio_ctx["port"]
        b_m = portfolio_ctx["bench"]
        er = portfolio_ctx["ext_risk"]
        tks = portfolio_ctx["tickers"]
        wts = portfolio_ctx["weights"]
        period = portfolio_ctx["period"]

        # Optimization intent
        if any(w in lower for w in ("max sharpe", "lowest variance", "min variance", "optimize", "rebalance")):
            s_rets = portfolio_ctx["stock_rets_full"]
            w_ms = optimize_max_sharpe(s_rets, rf=risk_free_rate)
            w_mv = optimize_min_variance(s_rets)
            ms_m = compute_metrics(s_rets.dot(w_ms), rf=risk_free_rate)
            mv_m = compute_metrics(s_rets.dot(w_mv), rf=risk_free_rate)
            tbl = [
                "| Ticker | Current Weight | Max Sharpe Weight | Lowest Variance Weight |",
                "|---|---|---|---|",
            ]
            for i, t in enumerate(tks):
                tbl.append(f"| **{t}** | {wts[t]:.0%} | {w_ms[i]:.0%} | {w_mv[i]:.0%} |")
            ans = (
                f"### Portfolio Weight Optimization ({len(tks)} Holdings · Rf = {risk_free_rate:.1%})\n\n"
                + "\n".join(tbl)
                + f"\n\n- **Current Portfolio:** Ann. Return **{p_m['ann_return']:.2%}**, Vol **{p_m['ann_vol']:.2%}**, Sharpe **{p_m['sharpe']:.2f}**\n"
                f"- **Max Sharpe Portfolio:** Ann. Return **{ms_m['ann_return']:.2%}**, Vol **{ms_m['ann_vol']:.2%}**, Sharpe **{ms_m['sharpe']:.2f}**\n"
                f"- **Lowest Variance Portfolio:** Ann. Return **{mv_m['ann_return']:.2%}**, Vol **{mv_m['ann_vol']:.2%}**, Sharpe **{mv_m['sharpe']:.2f}**\n\n"
                f"Tip: You can apply either allocation in one click inside **💼 Part 2 · Portfolio**."
            )
            return ans, "PORTFOLIO OPTIMIZER"

        # Portfolio Regression / Performance summary
        reg_p = compute_ols_regression(portfolio_ctx["portfolio_rets"], portfolio_ctx["benchmark_rets"], rf_annual=risk_free_rate)
        diff_ret = p_m["total_return"] - b_m["total_return"]
        stance = "outperformed" if diff_ret >= 0 else "underperformed"
        w_str = ", ".join(f"**{t}** ({wts[t]:.0%})" for t in tks)
        reg_line = (
            f"- **CAPM OLS Regression vs. `{bench_sym}`:** Beta = **{reg_p['beta']:.2f}**, "
            f"Jensen's Alpha = **{reg_p['jensen_alpha_ann']:+.2%}**, $R^2$ = **{reg_p['r_squared']:.1%}** (t-stat β = {reg_p['t_beta']:+.2f})\n"
            if reg_p
            else ""
        )
        ans = (
            f"### Portfolio Health Check ({period} vs. `{bench_sym}`)\n\n"
            f"**Holdings:** {w_str}\n\n"
            f"| Metric | Portfolio | {bench_sym} | Spread |\n"
            f"|---|---|---|---|\n"
            f"| Total Return ({period}) (%) | {p_m['total_return']:.2%} | {b_m['total_return']:.2%} | {diff_ret:+.2%} |\n"
            f"| Total Return ({period}) ($) | {format_signed_currency(p_m['total_return'] * capital)} | {format_signed_currency(b_m['total_return'] * capital)} | {format_signed_currency(diff_ret * capital)} |\n"
            f"| Ending Value (${capital:,.0f} Base) | ${(1 + p_m['total_return']) * capital:,.2f} | ${(1 + b_m['total_return']) * capital:,.2f} | {format_signed_currency(diff_ret * capital)} |\n"
            f"| Annualized Return | {p_m['ann_return']:.2%} | {b_m['ann_return']:.2%} | {(p_m['ann_return']-b_m['ann_return']):+.2%} |\n"
            f"| Annualized Volatility | {p_m['ann_vol']:.2%} | {b_m['ann_vol']:.2%} | {(p_m['ann_vol']-b_m['ann_vol']):+.2%} |\n"
            f"| Sharpe Ratio | {p_m['sharpe']:.2f} | {b_m['sharpe']:.2f} | {(p_m['sharpe']-b_m['sharpe']):+.2f} |\n"
            f"| Max Drawdown | {er['max_dd']:.2%} | — | 95% 1D VaR: -{er['var_95']:.2%} |\n\n"
            + reg_line
            + f"- **Takeaway:** Your portfolio **{stance}** `{bench_sym}` by **{abs(diff_ret)*100:.2f} percentage points** over `{period}`."
        )
        return ans, "LIVE PORTFOLIO ANALYTICS"

    # 5. Live News Intent
    if any(w in lower for w in ("news", "headline", "headlines", "catalyst", "happening")):
        prof, news_items = load_company_profile(primary_sym)
        if not news_items:
            return f"No live Yahoo Finance headlines were returned for **{primary_sym}** right now.", "LIVE NEWS FEED"
        bullets = [
            f"- [{n['title']}]({n['link']}) — *{n['provider']}*" + (f" ({n['date']})" if n.get("date") else "")
            for n in news_items[:5]
        ]
        return f"### Latest Headlines for {prof.get('name', primary_sym)} ({primary_sym})\n\n" + "\n".join(bullets), "LIVE NEWS FEED"

    # 6. Financial Statements, Fundamentals & SEC 10-K / 10-Q Filings Intent
    if any(
        w in lower
        for w in (
            "10-k", "10k", "10-q", "10q", "8-k", "filing", "sec", "revenue", "income",
            "balance sheet", "cash flow", "fcf", "debt", "margin", "valuation", "p/e",
            "fundamental", "earnings", "eps", "financials", "statement",
        )
    ):
        prof, _ = load_company_profile(primary_sym)
        stmts = load_financial_statements(primary_sym)
        filings, edgar_portal = load_sec_filings(primary_sym)
        inc_raw = stmts["income_annual"] if not stmts["income_annual"].empty else stmts["income_quarterly"]
        bal_raw = stmts["balance_annual"] if not stmts["balance_annual"].empty else stmts["balance_quarterly"]
        cf_raw = stmts["cashflow_annual"] if not stmts["cashflow_annual"].empty else stmts["cashflow_quarterly"]
        _, inc_num = clean_statement_df(inc_raw, INCOME_PRIORITY, stmt_type="income", ticker=primary_sym, freq="Annual")
        _, bal_num = clean_statement_df(bal_raw, BALANCE_PRIORITY, stmt_type="balance", ticker=primary_sym, freq="Annual")
        _, cf_num = clean_statement_df(cf_raw, CASHFLOW_PRIORITY, stmt_type="cashflow", ticker=primary_sym, freq="Annual")

        rev_s = pick_row_series(inc_num, ["Total Revenue", "Operating Revenue", "Revenue"])
        ni_s = pick_row_series(inc_num, ["Net Income", "Net Income Common Stockholders"])
        fcf_s = pick_row_series(cf_num, ["Free Cash Flow", "Operating Cash Flow"])
        cash_s = pick_row_series(bal_num, ["Cash And Cash Equivalents", "Cash Cash Equivalents And Short Term Investments"])
        debt_s = pick_row_series(bal_num, ["Total Debt", "Long Term Debt"])

        rev_v = float(rev_s.iloc[0]) if rev_s is not None else prof.get("totalRevenue")
        ni_v = float(ni_s.iloc[0]) if ni_s is not None else None
        fcf_v = float(fcf_s.iloc[0]) if fcf_s is not None else prof.get("freeCashflow")
        cash_v = float(cash_s.iloc[0]) if cash_s is not None else prof.get("totalCash")
        debt_v = float(debt_s.iloc[0]) if debt_s is not None else prof.get("totalDebt")
        pe_v = prof.get("trailingPE")
        fpe_v = prof.get("forwardPE")

        latest_10k = next((f for f in filings if f["Form"].startswith("10-K") or f["Form"] == "20-F"), None)
        latest_10q = next((f for f in filings if f["Form"].startswith("10-Q") or f["Form"] == "6-K"), None)
        filing_lines = []
        if latest_10k:
            filing_lines.append(f"- **Latest {latest_10k['Form']}:** Filed `{latest_10k['Filing Date']}` — [Open on SEC.gov]({latest_10k['URL'] or edgar_portal})")
        if latest_10q:
            filing_lines.append(f"- **Latest {latest_10q['Form']}:** Filed `{latest_10q['Filing Date']}` — [Open on SEC.gov]({latest_10q['URL'] or edgar_portal})")
        if not filing_lines:
            filing_lines.append(f"- [Browse SEC EDGAR Portal for {primary_sym}]({edgar_portal})")

        ans = (
            f"### {prof.get('name', primary_sym)} ({primary_sym}) — Fundamentals, Statements & SEC Filings\n\n"
            f"| Metric | Value | Metric | Value |\n"
            f"|---|---|---|---|\n"
            f"| Market Cap | {format_market_cap(prof.get('marketCap'))} | Trailing / Fwd P/E | "
            f"{f'{pe_v:.2f}x' if _is_valid_num(pe_v) else '—'} / {f'{fpe_v:.2f}x' if _is_valid_num(fpe_v) else '—'} |\n"
            f"| Latest Revenue | {format_compact_currency(rev_v)} | Latest Net Income | {format_compact_currency(ni_v)} |\n"
            f"| Free Cash Flow | {format_compact_currency(fcf_v)} | Profit / Gross Margin | "
            f"{format_pct_ratio(prof.get('profitMargins'))} / {format_pct_ratio(prof.get('grossMargins'))} |\n"
            f"| Total Cash | {format_compact_currency(cash_v)} | Total Debt | {format_compact_currency(debt_v)} |\n"
            f"| ROE | {format_pct_ratio(prof.get('returnOnEquity'))} | Analyst Mean Target | "
            f"{format_compact_currency(prof.get('targetMeanPrice'), is_eps=True)} |\n\n"
            f"**SEC Filings:**\n" + "\n".join(filing_lines)
        )
        return ans, "FUNDAMENTALS & SEC ENGINE"

    # 7. Default / Technical Signal & Full Executive Brief for Primary Ticker
    ohlcv = load_single_stock_ohlcv(primary_sym, "1y")
    prof, _ = load_company_profile(primary_sym)
    if ohlcv.empty or len(ohlcv) < 51:
        # Try Yahoo search in case user typed a company name we didn't alias
        hits = search_yahoo_tickers(q, max_results=3)
        if hits:
            alt = hits[0]["symbol"]
            ohlcv = load_single_stock_ohlcv(alt, "1y")
            prof, _ = load_company_profile(alt)
            primary_sym = alt

    if ohlcv.empty or len(ohlcv) < 51:
        return (
            f"I couldn't find enough live price data for **{primary_sym}**. Try asking with a valid ticker symbol "
            f"(for example: *\"Analyze NVDA technicals\"*, *\"Compare AAPL vs MSFT\"*, or *\"How is my portfolio performing vs SPY?\"*).",
            "PULSE AI QUANT ENGINE",
        )

    c = ohlcv["Close"].dropna()
    s = evaluate_technical_signal(c)
    c6 = c.loc[c.index >= (c.index.max() - pd.DateOffset(months=6))]
    r6 = (float(c6.iloc[-1]) / float(c6.iloc[0]) - 1.0) * 100.0 if len(c6) >= 2 else 0.0
    r1y = (float(c.iloc[-1]) / float(c.iloc[0]) - 1.0) * 100.0 if len(c) >= 2 else 0.0
    pe_v = prof.get("trailingPE")
    t_mean = prof.get("targetMeanPrice")
    upside_str = (
        f" (Street target **${t_mean:,.2f}**, **{(t_mean / s['current_price'] - 1) * 100:+.1f}%**)"
        if _is_valid_num(t_mean) and s["current_price"] > 0
        else ""
    )

    ans = (
        f"### {prof.get('name', primary_sym)} ({primary_sym}) — PULSE AI Live Brief\n\n"
        f"- **Rule-Engine Signal:** **{s['recommendation'].upper()}** — {s['rationale']}\n"
        f"- **Price & Momentum:** **${s['current_price']:,.2f}** (`{s['day_change_pct']:+.2f}%` 1D | `{r6:+.2f}%` 6M | `{r1y:+.2f}%` 1Y){upside_str}\n"
        f"- **Moving Averages & Trend:** 20D MA **${s['latest_ma20']:,.2f}** | 50D MA **${s['latest_ma50']:,.2f}** → **{s['trend']}**\n"
        f"- **RSI & Volatility:** 14D RSI **{s['latest_rsi']:.2f} ({s['rsi_status']})** | 20D Ann. Volatility **{s['vol_20d_annualized']*100:.2f}% ({s['vol_status']})**\n"
        f"- **Scale & Valuation:** Market Cap **{format_market_cap(prof.get('marketCap'))}** | Trailing P/E **{f'{pe_v:.2f}x' if _is_valid_num(pe_v) else 'N/A'}** | Sector: **{prof.get('sector', 'N/A')}**\n\n"
        f"*Educational analysis only. Ask me to stress-test `{primary_sym}`, pull its `10-K`/financials, or compare it against another ticker.*"
    )
    return ans, "PULSE AI QUANT ENGINE"


# --- Sidebar Controls ---
with st.sidebar:
    st.markdown(
        """
        <div style="background: linear-gradient(120deg, #0D1B2E 0%, #132946 100%);
                    border: 1px solid #1E3A5F; border-left: 4px solid #38BDF8;
                    border-radius: 10px; padding: 0.65rem 0.85rem; margin-bottom: 0.55rem;">
            <div style="font-size: 1.18rem; font-weight: 800; color: #38BDF8; letter-spacing: -0.01em;">
                🦬 BisonPulse
            </div>
            <div style="font-size: 0.72rem; color: #93C5FD; font-family: 'JetBrains Mono', monospace;">
                NDSU Equity &amp; Portfolio Workstation
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    with st.expander("🎛️ Pulse Quant Controls", expanded=True):
        st.caption("Configure focus security, portfolio holdings, and market parameters.")

        sb_b1, sb_b2 = st.columns(2)
        with sb_b1:
            st.button(
                "🏠 Home",
                key="sidebar_home_btn",
                on_click=go_home,
                type="primary",
                use_container_width=True,
                help="Return to the BisonPulse Start Screen.",
            )
        with sb_b2:
            if st.button("🔄 Refresh", use_container_width=True, help="Refresh live market data and rotate ticker tape."):
                st.cache_data.clear()
                rotate_tape_now()
                st.session_state.last_refresh = get_shared_mn_time(force_refresh=True)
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
        if st.session_state.get("sidebar_portfolio_tf_sel") != st.session_state.portfolio_timeframe:
            st.session_state.sidebar_portfolio_tf_sel = st.session_state.portfolio_timeframe
        st.selectbox(
            "Portfolio Timeframe",
            PORTFOLIO_TIMEFRAMES,
            key="sidebar_portfolio_tf_sel",
            on_change=on_sidebar_portfolio_tf_change,
            help="Or click the quick timeframe strip (1D, 5D, 1M, 3M, 6M, YTD, 1Y, 2Y, 3Y) under the Portfolio chart.",
        )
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
        _h_ver = st.session_state.holdings_editor_ver
        _base_h = st.session_state.holdings_df.reset_index(drop=True)
        _hh1, _hh2, _hh3 = st.columns([1.25, 1.15, 0.45])
        _hh1.markdown("<div style='font-size:0.7rem; color:#38BDF8; font-weight:700; letter-spacing:0.05em;'>TICKER</div>", unsafe_allow_html=True)
        _hh2.markdown("<div style='font-size:0.7rem; color:#38BDF8; font-weight:700; letter-spacing:0.05em;'>WEIGHT</div>", unsafe_allow_html=True)

        _edited_rows = []
        _rm_idx = None
        for _i, _r in _base_h.iterrows():
            _rc1, _rc2, _rc3 = st.columns([1.25, 1.15, 0.45])
            _tk_in = _rc1.text_input(
                f"Ticker {_i}",
                value=str(_r["Ticker"]),
                key=f"h_tk_{_h_ver}_{_i}",
                label_visibility="collapsed",
                placeholder="SYM",
            )
            _raw_w = float(_r["Weight"]) if pd.notna(_r["Weight"]) else 0.0
            _wt_str = _rc2.text_input(
                f"Weight {_i}",
                value=f"{_raw_w:.2f}",
                key=f"h_wt_{_h_ver}_{_i}",
                label_visibility="collapsed",
                placeholder="0.20",
            )
            _wt_clean = _wt_str.strip().replace("%", "")
            try:
                _wt_num = float(_wt_clean)
                if "%" in _wt_str or _wt_num > 1.0:
                    _wt_num = _wt_num / 100.0
            except Exception:
                _wt_num = _raw_w
            _wt_num = float(np.clip(_wt_num, 0.0, 1.0))

            if _rc3.button("✕", key=f"h_rm_{_h_ver}_{_i}", help="Remove holding", disabled=len(_base_h) <= 1, use_container_width=True):
                _rm_idx = _i
            _edited_rows.append({"Ticker": _tk_in, "Weight": _wt_num})

        edited_holdings = pd.DataFrame(_edited_rows)
        st.session_state.holdings_df = edited_holdings.copy()

        if _rm_idx is not None:
            st.session_state.holdings_df = edited_holdings.drop(index=_rm_idx).reset_index(drop=True)
            st.session_state.holdings_editor_ver += 1
            st.rerun()

        _add_c, _tot_c = st.columns([1.2, 1.1])
        if _add_c.button("＋ Add Stock", key=f"h_add_{_h_ver}", use_container_width=True):
            st.session_state.holdings_df = pd.concat(
                [edited_holdings, pd.DataFrame([{"Ticker": "", "Weight": 0.00}])],
                ignore_index=True,
            )
            st.session_state.holdings_editor_ver += 1
            st.rerun()
        _tot_w = float(edited_holdings["Weight"].sum()) if not edited_holdings.empty else 0.0
        _tot_c.markdown(
            f"<div style='text-align:right; padding-top:0.42rem; font-family:JetBrains Mono,monospace; "
            f"font-size:0.76rem; color:#38BDF8; font-weight:700;'>Total: {_tot_w:.0%}</div>",
            unsafe_allow_html=True,
        )
        auto_normalize = st.checkbox("Auto-normalize weights to 100%", value=True)
# Clean holdings early for Watchlist bar & Live Ticker Tape
clean_df = edited_holdings.dropna(subset=["Ticker", "Weight"]).copy()
clean_df["Ticker"] = clean_df["Ticker"].astype(str).str.strip().str.upper()
clean_df["Weight"] = pd.to_numeric(clean_df["Weight"], errors="coerce").fillna(0.0).clip(lower=0.0, upper=1.0)
clean_df = clean_df[clean_df["Ticker"] != ""]
clean_df = clean_df.groupby("Ticker", as_index=False, sort=False)["Weight"].sum()

watchlist_symbols = list(
    dict.fromkeys(
        ["NVDA"]
        + clean_df["Ticker"].tolist()
        + st.session_state.pinned_tickers
        + ([stock_ticker] if stock_ticker else [])
    )
)[:10]
tape_symbols = list(
    dict.fromkeys([t for t in [stock_ticker, benchmark_ticker] + clean_df["Ticker"].tolist() if t])
)

# --- Welcome Screen Gate ("Welcome to BisonPulse" -> Start -> Animated Entry) ---
if not st.session_state.get("entered_app", False):
    st.markdown(
        f"""
        <div class="bp-welcome-hero">
            <span class="bp-kicker">🦬 NORTH DAKOTA STATE UNIVERSITY · QUANT STUDIO</span>
            <h1 class="bp-welcome-title">Welcome to <span>BisonPulse</span></h1>
            <p class="bp-welcome-sub">
                Interactive stock technicals (moving averages, RSI, volatility &amp; Buy/Hold/Sell signals),
                5-stock portfolio benchmarking, cross-asset class comparisons, live SEC 10-K / financial statements,
                and a rotating live ticker tape—synced to <strong>{html.escape(now_mn_str())}</strong>.
            </p>
            <div class="bp-feature-grid">
                <div class="bp-feature-card">
                    <div class="bp-feature-title">📈 Technical Signal Engine</div>
                    <div class="bp-feature-desc">20D &amp; 50D moving averages, 14D RSI, annualized volatility, and automated Buy/Hold/Sell calls.</div>
                </div>
                <div class="bp-feature-card">
                    <div class="bp-feature-title">💼 Portfolio &amp; Asset Classes</div>
                    <div class="bp-feature-desc">Benchmark your holdings against SPY and 10 asset classes with Beta, Alpha, drawdown &amp; stress tests.</div>
                </div>
                <div class="bp-feature-card">
                    <div class="bp-feature-title">📑 Statements &amp; 10-K Filings</div>
                    <div class="bp-feature-desc">Inspect annual &amp; quarterly income statements, balance sheets, cash flows, and SEC filings in one click.</div>
                </div>
                <div class="bp-feature-card">
                    <div class="bp-feature-title">🤖 PULSE AI Copilot</div>
                    <div class="bp-feature-desc">Ask natural-language questions on any stock, portfolio risk, stress shocks, comparisons, or 10-K filings.</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, start_mid, _ = st.columns([1.6, 2.2, 1.6])
    with start_mid:
        st.markdown('<div class="bp-start-wrap">', unsafe_allow_html=True)
        if st.button(
            "🚀 START BISONPULSE",
            key="welcome_start_btn",
            on_click=enter_bison_pulse,
            type="primary",
            use_container_width=True,
        ):
            st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)
    st.stop()

if st.session_state.get("launch_anim_pending", False):
    st.session_state.launch_anim_pending = False
    _bison_anim_html = (
        '<div class="bp-stampede-overlay" aria-hidden="true">'
        '<div class="bp-stampede-curtain">'
        '<div class="bp-curtain-brand">BISONPULSE</div>'
        '<div class="bp-curtain-sub">CHARGING LIVE MARKET ANALYTICS...</div>'
        '</div>'
        '<div class="bp-bison-runner">'
        '<div class="bp-speed-trail">'
        '<div class="bp-streak" style="width:150px; opacity:0.85;"></div>'
        '<div class="bp-streak" style="width:210px; opacity:0.95;"></div>'
        '<div class="bp-streak" style="width:125px; opacity:0.75;"></div>'
        '</div>'
        '<div class="bp-dust-cloud">'
        '<span class="bp-dust-dot"></span><span class="bp-dust-dot"></span><span class="bp-dust-dot"></span>'
        '</div>'
        '<div class="bp-bison-svg-wrap">'
        '<svg width="230" height="150" viewBox="0 0 240 155" xmlns="http://www.w3.org/2000/svg">'
        '<defs>'
        '<linearGradient id="bpBisonBody" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#059669"/>'
        '<stop offset="55%" stop-color="#10B981"/>'
        '<stop offset="100%" stop-color="#F59E0B"/>'
        '</linearGradient>'
        '<linearGradient id="bpBisonMane" x1="0%" y1="0%" x2="100%" y2="100%">'
        '<stop offset="0%" stop-color="#064E3B"/>'
        '<stop offset="100%" stop-color="#D97706"/>'
        '</linearGradient>'
        '</defs>'
        # Tail streaming back
        '<path d="M 38 66 Q 16 58 10 46 Q 22 50 38 59 Z" fill="#FBBF24"/>'
        # Back legs (animated)
        '<g class="bp-bison-leg-b">'
        '<path d="M 52 94 L 36 134 L 46 136 L 64 98 Z" fill="#047857"/>'
        '<path d="M 66 96 L 58 138 L 69 139 L 78 98 Z" fill="#059669"/>'
        '</g>'
        # Front legs (animated)
        '<g class="bp-bison-leg-f">'
        '<path d="M 142 96 L 160 138 L 171 135 L 154 92 Z" fill="#059669"/>'
        '<path d="M 156 92 L 182 130 L 192 124 L 168 86 Z" fill="#D97706"/>'
        '</g>'
        # Muscular hindquarters & torso
        '<path d="M 36 66 C 42 50, 68 46, 98 44 C 118 28, 148 22, 174 34 C 188 41, 194 56, 192 74 C 188 92, 168 104, 142 104 C 116 104, 96 96, 74 98 C 52 100, 34 86, 36 66 Z" fill="url(#bpBisonBody)"/>'
        # Shaggy shoulder hump & mane
        '<path d="M 104 42 C 122 20, 158 18, 184 36 C 198 46, 204 66, 198 86 C 188 98, 170 104, 152 100 C 138 96, 126 86, 118 72 Z" fill="url(#bpBisonMane)" opacity="0.92"/>'
        # Charging lowered head, snout & beard
        '<path d="M 178 44 C 194 42, 212 52, 222 68 C 226 76, 222 88, 212 92 C 202 96, 190 106, 180 112 C 176 104, 174 96, 174 88 Z" fill="#064E3B"/>'
        # Golden curved horns pointing forward
        '<path d="M 192 46 C 204 30, 220 26, 232 34 C 222 36, 210 42, 202 52 Z" fill="#FBBF24"/>'
        '<path d="M 185 43 C 194 28, 208 22, 220 26 C 211 30, 201 37, 194 47 Z" fill="#FDE68A" opacity="0.9"/>'
        # Glowing eye
        '<circle cx="204" cy="64" r="3.4" fill="#FBBF24"/>'
        '<circle cx="205" cy="63.5" r="1.4" fill="#FFFFFF"/>'
        # Nose flare
        '<ellipse cx="217" cy="79" rx="3" ry="2" fill="#34D399"/>'
        '</svg>'
        '</div>'
        '</div>'
        '</div>'
    )
    st.markdown(_bison_anim_html, unsafe_allow_html=True)

st.markdown('<div class="bp-app-enter">', unsafe_allow_html=True)

# --- Top Workstation Header (Live 1-Second Tick via @st.fragment(run_every="1s")) ---
def _render_pulse_header_body(focus_sym: str, bench_sym: str, rf_val: float):
    live_mn = get_shared_mn_time(force_refresh=True)
    st.markdown(
        f"""
        <div class="pulse-header">
            <div class="pulse-left">
                <a href="?home=1" target="_self" style="text-decoration:none;" title="Return to the BisonPulse Start Screen"><span class="pulse-brand">🏠 BISONPULSE</span></a>
                <span class="pulse-title">BisonPulse · NDSU Equity &amp; Portfolio Workstation</span>
                <span class="pulse-tag">{mn_market_status_label()}</span>
            </div>
            <div class="pulse-meta">
                FOCUS: <span>{html.escape(focus_sym or 'N/A')}</span> &nbsp;|&nbsp;
                BENCH: <span>{html.escape(bench_sym or 'SPY')}</span> &nbsp;|&nbsp;
                RF: <span>{rf_val:.1%}</span> &nbsp;|&nbsp;
                MN TIME: <span>{html.escape(live_mn)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


if hasattr(st, "fragment"):
    @st.fragment(run_every="1s")
    def render_pulse_header_live(focus_sym: str, bench_sym: str, rf_val: float):
        _render_pulse_header_body(focus_sym, bench_sym, rf_val)
else:
    def render_pulse_header_live(focus_sym: str, bench_sym: str, rf_val: float):
        _render_pulse_header_body(focus_sym, bench_sym, rf_val)

render_pulse_header_live(stock_ticker, benchmark_ticker, risk_free_rate)

# --- Live Scrolling & Auto-Rotating Market Ticker Tape ---
def _render_rotating_tape_body(core_symbols: list):
    now_ts = time.time()
    if now_ts - st.session_state.tape_last_rotate_ts >= (TAPE_CYCLE_SECONDS - 0.4):
        rotate_tape_now()

    active_batch = st.session_state.tape_extra_tickers or get_tape_batch(1, TAPE_BATCH_SIZE)
    tape_quotes = load_tape_quotes(active_batch)

    if tape_quotes:
        items_html = []
        for sym, px_val, chg in tape_quotes:
            cls = "tape-up" if chg >= 0 else "tape-dn"
            arrow = "▲" if chg >= 0 else "▼"
            href_url = (
                f"?entered=1&ticker={urllib.parse.quote(sym)}&view=overview"
                f"&from_nav={urllib.parse.quote(st.session_state.active_nav)}"
                f"&from_ticker={urllib.parse.quote(st.session_state.active_ticker)}"
            )
            items_html.append(
                f"<a class='tape-link' href='{href_url}' target='_self' "
                f"title='Click to open {html.escape(sym)} Summary Overview, Income Statement &amp; 10-K'>"
                f"<span class='tape-item'>"
                f"<span class='tape-sym'>{html.escape(sym)}</span>"
                f"<span class='tape-px'>${px_val:,.2f}</span>"
                f"<span class='{cls}'>{arrow} {chg:+.2f}%</span>"
                f"</span></a><span class='tape-sep'>|</span>"
            )
        group_str = "".join(items_html)
        cycle_token = f"{st.session_state.tape_rotation_num}-{','.join(t for t, _, _ in tape_quotes)}"
        st.markdown(
            f"""
            <div class="pulse-tape-shell" title="Live daily movers tape · Tickers scroll right-to-left and rotate in fresh stocks each cycle">
                <span class="tape-live-badge">● DAILY MOVERS · {mn_clock_short()}</span>
                <div class="pulse-tape-viewport">
                    <div class="pulse-tape-track" data-cycle="{html.escape(cycle_token)}">
                        <div class="tape-group">{group_str}</div>
                        <div class="tape-group" aria-hidden="true">{group_str}</div>
                    </div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )


if hasattr(st, "fragment"):
    @st.fragment(run_every="1s")
    def render_live_ticker_tape(core_symbols: list):
        _render_rotating_tape_body(core_symbols)
else:
    def render_live_ticker_tape(core_symbols: list):
        _render_rotating_tape_body(core_symbols)

render_live_ticker_tape(tape_symbols)
st.markdown("<div style='height:0.45rem;'></div>", unsafe_allow_html=True)



# ==============================================================================
# SHARED PORTFOLIO DATA COMPUTATION (USED BY TAB 2 & TAB 3)
# ==============================================================================
portfolio_tf = st.session_state.portfolio_timeframe
port_fetch_map = {
    "1D": "1y",
    "5D": "1y",
    "1M": "1y",
    "3M": "1y",
    "6M": "6mo",
    "YTD": "1y",
    "1Y": "1y",
    "2Y": "2y",
    "3Y": "3y",
}
portfolio_fetch_period = port_fetch_map[portfolio_tf]
portfolio_period = portfolio_tf  # Human-friendly label for headings & tables
active_ac_tf = st.session_state.asset_class_timeframe if st.session_state.asset_class_timeframe in ASSET_CLASS_TIMEFRAMES else "1Y"

portfolio_ready = False
using_port_intraday = False
port_intraday_prices = pd.DataFrame()

if not clean_df.empty and benchmark_ticker:
    raw_sum = float(clean_df["Weight"].sum())
    if np.isclose(raw_sum, 1.0, atol=1e-3) or auto_normalize:
        norm_df = clean_df.copy()
        if not np.isclose(raw_sum, 1.0, atol=1e-3):
            norm_df["Weight"] = norm_df["Weight"] / raw_sum
        weights = pd.Series(norm_df["Weight"].values, index=norm_df["Ticker"].values)
        tickers = list(weights.index)
        download_list = list(dict.fromkeys(tickers + [benchmark_ticker]))

        with st.spinner(f"Loading {portfolio_tf} prices for portfolio & {benchmark_ticker}..."):
            price_data_full = load_portfolio_prices(download_list, portfolio_fetch_period)
            if portfolio_tf == "1D":
                port_intraday_prices = load_portfolio_intraday(download_list)

        missing_tickers = [t for t in download_list if t not in price_data_full.columns]
        if not price_data_full.empty and not missing_tickers:
            # Keep full daily history (at least 6mo/1y) for Tab 3 50D MA Screener & Beta Stress Test
            daily_rets_full = price_data_full.pct_change().dropna()
            stock_rets_full = daily_rets_full[tickers]
            benchmark_rets_full = daily_rets_full[benchmark_ticker]
            portfolio_rets_full = stock_rets_full.dot(weights)

            # Slice active window for Tab 2 based on clicked timeframe
            if portfolio_tf == "1D" and not port_intraday_prices.empty and all(t in port_intraday_prices.columns for t in download_list):
                using_port_intraday = True
                price_data = price_data_full
                intra_rets = port_intraday_prices.pct_change().dropna()
                stock_rets_intra = intra_rets[tickers]
                bench_rets_intra = intra_rets[benchmark_ticker]
                port_rets_intra = stock_rets_intra.dot(weights)

                # Use 1Y daily data for annualized risk ratios, and 1D intraday for total 1D return
                daily_rets = daily_rets_full
                stock_rets = stock_rets_full
                benchmark_rets = benchmark_rets_full
                portfolio_rets = portfolio_rets_full

                port = compute_metrics(portfolio_rets_full, rf=risk_free_rate)
                bench = compute_metrics(benchmark_rets_full, rf=risk_free_rate)
                port["total_return"] = float((1 + port_rets_intra).prod() - 1)
                bench["total_return"] = float((1 + bench_rets_intra).prod() - 1)
                ext_risk = compute_extended_risk(portfolio_rets_full, benchmark_rets_full, rf=risk_free_rate)
                bench_ext = compute_extended_risk(benchmark_rets_full, benchmark_rets_full, rf=risk_free_rate)
            else:
                if portfolio_tf == "5D":
                    p_cutoff = price_data_full.index[-min(6, len(price_data_full))]
                elif portfolio_tf == "1M":
                    p_cutoff = price_data_full.index.max() - pd.DateOffset(months=1)
                elif portfolio_tf == "3M":
                    p_cutoff = price_data_full.index.max() - pd.DateOffset(months=3)
                elif portfolio_tf == "YTD":
                    p_cutoff = pd.Timestamp(year=price_data_full.index.max().year, month=1, day=1)
                else:
                    p_cutoff = price_data_full.index.min()

                price_data = price_data_full.loc[price_data_full.index >= p_cutoff]
                if len(price_data) < 3:
                    price_data = price_data_full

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

# Placeholders for One-Click HTML Report Export (persisted across tab switches)
report_p1_df = st.session_state.report_cache.get("p1_df")
report_p1_text = st.session_state.report_cache.get("p1_text", "")
report_p2_holdings_df = st.session_state.report_cache.get("p2_holdings_df")
report_p2_comp_df = st.session_state.report_cache.get("p2_comp_df")
report_p2_text = st.session_state.report_cache.get("p2_text", "")
report_ac_df = st.session_state.report_cache.get("ac_df")
report_ac_text = st.session_state.report_cache.get("ac_text", "")

# --- Stateful Main Navigation Bar (Back appears only after clicking a stock) ---
show_back_btn = bool(st.session_state.stock_drilldown_active and st.session_state.nav_history)
if show_back_btn:
    nav_cols = st.columns([0.72, 0.72] + [1.12] * len(NAV_VIEWS))
    nav_cols[0].button(
        "🏠 Home",
        key="main_home_btn",
        on_click=go_home,
        type="secondary",
        use_container_width=True,
        help="Return to the BisonPulse Start Screen.",
    )
    prev_v, prev_t = st.session_state.nav_history[-1]
    nav_cols[1].button(
        "← Back",
        key="main_back_btn",
        on_click=go_back,
        type="primary",
        use_container_width=True,
        help=f"Go back to {prev_t} ({prev_v})",
    )
    tab_offset = 2
else:
    nav_cols = st.columns([0.76] + [1.15] * len(NAV_VIEWS))
    nav_cols[0].button(
        "🏠 Home",
        key="main_home_btn",
        on_click=go_home,
        type="secondary",
        use_container_width=True,
        help="Return to the BisonPulse Start Screen.",
    )
    tab_offset = 1

for idx, (nav_key, nav_label) in enumerate(NAV_VIEWS):
    nav_cols[idx + tab_offset].button(
        nav_label,
        key=f"main_nav_{nav_key}",
        on_click=set_nav,
        args=(nav_key,),
        type="primary" if st.session_state.active_nav == nav_key else "secondary",
        use_container_width=True,
    )

st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)
active_nav = st.session_state.active_nav

# ==============================================================================
# VIEW 0: SUMMARY OVERVIEW, FINANCIAL STATEMENTS & 10-K FILINGS
# ==============================================================================
if active_nav == "overview":
    # Watchlist Strip for instant switching inside Summary Overview too
    wl_ov = st.columns([1.15] + [0.95] * len(watchlist_symbols))
    wl_ov[0].markdown(
        "<div style='padding-top:0.42rem; font-size:0.76rem; color:#94A3B8; font-weight:700; letter-spacing:0.05em;'>WATCHLIST</div>",
        unsafe_allow_html=True,
    )
    for idx, sym in enumerate(watchlist_symbols):
        wl_ov[idx + 1].button(
            sym,
            key=f"ov_wl_btn_{sym}",
            on_click=select_ticker,
            args=(sym, False, "overview"),
            type="primary" if sym == stock_ticker else "secondary",
            use_container_width=True,
        )

    if not stock_ticker:
        st.error("Enter or click a ticker to view its Summary Overview.")
    else:
        ov_tf = st.session_state.overview_timeframe if st.session_state.overview_timeframe in STOCK_TIMEFRAMES else "6M"
        ov_fetch_map = {
            "1D": "6mo", "5D": "6mo", "1M": "6mo", "3M": "6mo",
            "6M": "6mo", "YTD": "1y", "1Y": "1y", "2Y": "2y",
        }
        ov_is_intraday = ov_tf in ("1D", "5D")
        with st.spinner(f"Building Summary Overview ({ov_tf}) for {stock_ticker}..."):
            ov_ohlcv = load_single_stock_ohlcv(stock_ticker, ov_fetch_map[ov_tf])
            ov_intraday = load_single_stock_intraday(stock_ticker, ov_tf) if ov_is_intraday else pd.DataFrame()
            ov_profile, ov_news = load_company_profile(stock_ticker)
            ov_stmts = load_financial_statements(stock_ticker)

        ov_close = ov_ohlcv["Close"] if (not ov_ohlcv.empty and "Close" in ov_ohlcv.columns) else pd.Series(dtype=float)
        ov_sig = evaluate_technical_signal(ov_close) if len(ov_close) >= 51 else None
        ov_last_px = float(ov_close.iloc[-1]) if not ov_close.empty else np.nan
        ov_1d_chg = (
            (float(ov_close.iloc[-1]) / float(ov_close.iloc[-2]) - 1.0) * 100.0
            if len(ov_close) >= 2
            else 0.0
        )
        ov_6m_chg = (
            (float(ov_close.iloc[-1]) / float(ov_close.iloc[0]) - 1.0) * 100.0
            if len(ov_close) >= 2
            else 0.0
        )

        # Slice chart series to active Overview timeframe
        ov_using_intraday = ov_is_intraday and not ov_intraday.empty and len(ov_intraday) >= 5
        if ov_using_intraday:
            ov_plot_close = ov_intraday["Close"]
            ov_plot_ma20 = ov_plot_close.rolling(20, min_periods=2).mean()
            ov_plot_ma50 = None
            ov_start_px = float(ov_intraday["Open"].iloc[0]) if "Open" in ov_intraday.columns else float(ov_plot_close.iloc[0])
            ov_tf_chg = (float(ov_plot_close.iloc[-1]) / ov_start_px - 1.0) * 100.0 if ov_start_px else 0.0
        elif not ov_close.empty:
            if ov_tf in ("1D", "5D"):
                ov_cut = ov_close.index[-min(5, len(ov_close))]
            elif ov_tf == "1M":
                ov_cut = ov_close.index.max() - pd.DateOffset(months=1)
            elif ov_tf == "3M":
                ov_cut = ov_close.index.max() - pd.DateOffset(months=3)
            elif ov_tf == "YTD":
                ov_cut = pd.Timestamp(year=ov_close.index.max().year, month=1, day=1)
            else:
                ov_cut = ov_close.index.min()
            ov_mask = ov_close.index >= ov_cut
            ov_plot_close = ov_close.loc[ov_mask]
            ov_plot_ma20 = ov_sig["ma_20"].loc[ov_mask] if ov_sig else None
            ov_plot_ma50 = ov_sig["ma_50"].loc[ov_mask] if ov_sig else None
            ov_tf_chg = (
                (float(ov_plot_close.iloc[-1]) / float(ov_plot_close.iloc[0]) - 1.0) * 100.0
                if len(ov_plot_close) >= 2
                else 0.0
            )
        else:
            ov_plot_close = pd.Series(dtype=float)
            ov_plot_ma20 = None
            ov_plot_ma50 = None
            ov_tf_chg = 0.0

        # Executive Company Overview Banner
        comp_title = html.escape(str(ov_profile.get("name") or stock_ticker))
        qtype = html.escape(str(ov_profile.get("quoteType") or "EQUITY").upper())
        exch = html.escape(str(ov_profile.get("exchange") or ""))
        sector = html.escape(str(ov_profile.get("sector") or "N/A"))
        industry = html.escape(str(ov_profile.get("industry") or "N/A"))
        hq_str = html.escape(str(ov_profile.get("hq") or "N/A"))
        emp_val = ov_profile.get("employees")
        emp_str = f"{emp_val:,} employees" if isinstance(emp_val, (int, float)) else ""
        web_url = str(ov_profile.get("website") or "")
        web_html = (
            f" · <a href='{html.escape(web_url, quote=True)}' target='_blank' rel='noopener noreferrer'>{html.escape(web_url.replace('https://', '').replace('http://', '').rstrip('/'))} ↗</a>"
            if web_url
            else ""
        )
        raw_desc = str(ov_profile.get("summary") or "")
        desc_html = (
            html.escape(raw_desc)
            if raw_desc
            else f"Live market summary and financial overview for {html.escape(stock_ticker)}."
        )

        b_left, b_right = st.columns([4.4, 1.35])
        with b_left:
            meta_bits = [b for b in [f"{stock_ticker} ({qtype})", exch, sector, industry, hq_str, emp_str] if b and b != "N/A"]
            st.markdown(
                f"""
                <div class="overview-banner">
                    <div class="overview-name">{comp_title}</div>
                    <div class="overview-sub">{' · '.join(meta_bits)}{web_html}</div>
                    <div class="overview-desc">{desc_html}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with b_right:
            if ov_sig:
                st.markdown(
                    f"<div style='text-align:center; margin-bottom:0.55rem;'><span class='sig-badge {ov_sig['sig_cls']}'>TECHNICAL SIGNAL: {ov_sig['recommendation'].upper()}</span></div>",
                    unsafe_allow_html=True,
                )
            st.button(
                f"📈 Open {stock_ticker} Full Chart",
                key="ov_jump_part1",
                on_click=set_nav,
                args=("part1",),
                type="primary",
                use_container_width=True,
            )
            st.markdown("<div style='height:0.3rem;'></div>", unsafe_allow_html=True)
            if st.session_state.stock_drilldown_active and st.session_state.nav_history:
                ov_h1, ov_h2 = st.columns(2)
                ov_h1.button(
                    "🏠 Home",
                    key="ov_home_btn",
                    on_click=go_home,
                    use_container_width=True,
                    help="Return to the BisonPulse Start Screen.",
                )
                ov_h2.button(
                    "← Back",
                    key="ov_back_btn",
                    on_click=go_back,
                    type="secondary",
                    use_container_width=True,
                    help="Return to your previous screen/stock.",
                )
            else:
                st.button(
                    "🏠 Home",
                    key="ov_home_btn",
                    on_click=go_home,
                    use_container_width=True,
                    help="Return to the BisonPulse Start Screen.",
                )
            st.markdown("<div style='height:0.3rem;'></div>", unsafe_allow_html=True)
            is_ov_pinned = stock_ticker in st.session_state.pinned_tickers
            st.button(
                "★ Pinned to Watchlist" if is_ov_pinned else "☆ Pin to Watchlist",
                key="ov_pin_btn",
                on_click=toggle_pin_ticker,
                args=(stock_ticker,),
                use_container_width=True,
            )
            st.markdown("<div style='height:0.3rem;'></div>", unsafe_allow_html=True)
            _ov_company_html = build_company_executive_html_report(
                ticker=stock_ticker,
                benchmark_ticker=benchmark_ticker or DEFAULT_BENCHMARK,
                risk_free_rate=risk_free_rate,
                starting_capital=starting_capital,
                generated_at=st.session_state.last_refresh,
            )
            st.download_button(
                f"📄 {stock_ticker} Executive Report",
                data=_ov_company_html.encode("utf-8"),
                file_name=f"bisonpulse_{stock_ticker.lower()}_executive_report.html",
                mime="text/html",
                key=f"ov_dl_company_report_{stock_ticker}",
                use_container_width=True,
                help=f"Download the expanded Executive HTML Report for {stock_ticker} (Key Takeaways, Risk Summary, Technical Screener, Stress Test, Statements & SEC Filings).",
            )

        # Executive Summary KPI Strip (Asset-Aware — Zero Blank Tiles)
        ov_kpis, ov_grid, ov_grid_title, ov_grid_badge = build_overview_cards(
            stock_ticker, ov_profile, ov_ohlcv, ov_sig, ov_stmts
        )
        ok_cols = st.columns(6)
        for idx, (lbl, val, dlt, dcol) in enumerate(ov_kpis[:6]):
            ok_cols[idx].metric(lbl, val, delta=dlt, delta_color=dcol)

        st.markdown("")

        # Price Sparkline + Valuation & Analyst Ranges
        oc1, oc2 = st.columns([1.35, 1.05], gap="medium")
        with oc1:
            with st.container(border=True):
                panel_header(f"{stock_ticker} — {ov_tf} Price & Moving Average Snapshot ({ov_tf_chg:+.2f}%)", f"{ov_tf} OVERVIEW")
                if not ov_plot_close.empty:
                    fig_ov = go.Figure()
                    is_up_ov = ov_tf_chg >= 0
                    fig_ov.add_trace(
                        go.Scatter(
                            x=ov_plot_close.index,
                            y=ov_plot_close,
                            mode="lines",
                            name=f"{stock_ticker} Close",
                            line=dict(color=ACCENT_EMERALD if is_up_ov else ACCENT_ROSE, width=2.4),
                            fill="tozeroy",
                            fillcolor="rgba(16, 185, 129, 0.12)" if is_up_ov else "rgba(244, 63, 94, 0.12)",
                            hovertemplate="<b>Close</b>: $%{y:,.2f}<extra></extra>",
                        )
                    )
                    if ov_plot_ma20 is not None:
                        fig_ov.add_trace(
                            go.Scatter(
                                x=ov_plot_ma20.index,
                                y=ov_plot_ma20,
                                mode="lines",
                                name="20-Bar SMA" if ov_using_intraday else "20-Day MA",
                                line=dict(color=ACCENT_AMBER, width=1.8),
                            )
                        )
                    if ov_plot_ma50 is not None:
                        fig_ov.add_trace(
                            go.Scatter(
                                x=ov_plot_ma50.index,
                                y=ov_plot_ma50,
                                mode="lines",
                                name="50-Day MA",
                                line=dict(color=ACCENT_VIOLET, width=1.8),
                            )
                        )
                    apply_chart_theme(fig_ov, height=300, yaxis_title="Price ($)")
                    fig_ov.update_yaxes(tickprefix="$", tickformat=",.2f" if ov_using_intraday else ",.0f", side="right")
                    if ov_using_intraday and ov_tf == "5D":
                        fig_ov.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"]), dict(bounds=[15, 8.5], pattern="hour")])
                    st.plotly_chart(fig_ov, use_container_width=True, theme=None)
                    render_under_graph_timeframe_bar(
                        STOCK_TIMEFRAMES,
                        ov_tf,
                        set_overview_timeframe,
                        key_prefix="rh_ov",
                        caption_text=f"Showing {ov_tf} overview chart for {stock_ticker} — click any range above to switch timeframes.",
                    )
                else:
                    st.caption("No recent price history returned for this ticker.")

        with oc2:
            with st.container(border=True):
                panel_header(ov_grid_title, ov_grid_badge)
                grid_html = "".join(
                    f"<div class='fund-item'><div class='fund-lbl'>{html.escape(lbl)}</div>"
                    f"<div class='fund-val'>{html.escape(str(val))}</div></div>"
                    for lbl, val in ov_grid[:6]
                )
                st.markdown(f"<div class='fund-grid'>{grid_html}</div>", unsafe_allow_html=True)

                wk_low = ov_profile.get("fiftyTwoWeekLow")
                wk_high = ov_profile.get("fiftyTwoWeekHigh")
                range_lbl = "52-Week Range"
                if not (_is_valid_num(wk_low) and _is_valid_num(wk_high) and wk_high > wk_low) and not ov_close.empty:
                    wk_low = float(ov_close.min())
                    wk_high = float(ov_close.max())
                    range_lbl = "6-Month Range"
                if pd.notna(ov_last_px) and _is_valid_num(wk_low) and _is_valid_num(wk_high) and wk_high > wk_low:
                    pos = float(np.clip((ov_last_px - wk_low) / (wk_high - wk_low) * 100.0, 2, 98))
                    st.markdown(
                        f"""
                        <div class="range-wrap">
                            <div class="range-top">
                                <span>52W Low: <strong>${wk_low:,.2f}</strong></span>
                                <span>{range_lbl} ({pos:.0f}%)</span>
                                <span>52W High: <strong>${wk_high:,.2f}</strong></span>
                            </div>
                            <div class="range-track"><div class="range-dot" style="left:{pos:.1f}%;"></div></div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                t_low = ov_profile.get("targetLowPrice")
                t_mean = ov_profile.get("targetMeanPrice")
                t_high = ov_profile.get("targetHighPrice")
                if pd.notna(ov_last_px) and all(isinstance(v, (int, float)) for v in (t_low, t_mean, t_high)) and t_high > t_low:
                    span_min = min(t_low, ov_last_px)
                    span_max = max(t_high, ov_last_px)
                    px_pos = float(np.clip((ov_last_px - span_min) / (span_max - span_min) * 100.0, 2, 98))
                    mean_pos = float(np.clip((t_mean - span_min) / (span_max - span_min) * 100.0, 2, 98))
                    upside = (t_mean / ov_last_px - 1.0) * 100.0
                    up_col = "#34D399" if upside >= 0 else "#FB7185"
                    st.markdown(
                        f"""
                        <div class="range-wrap">
                            <div class="range-top">
                                <span>Low: <strong>${t_low:,.2f}</strong></span>
                                <span>Target: <strong>${t_mean:,.2f}</strong> (<span style="color:{up_col};">{upside:+.1f}%</span>)</span>
                                <span>High: <strong>${t_high:,.2f}</strong></span>
                            </div>
                            <div class="range-track">
                                <div class="range-mean-pin" style="left:{mean_pos:.1f}%;"></div>
                                <div class="range-dot" style="left:{px_pos:.1f}%;"></div>
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        # Full Interactive Financial Statements (Income, Balance Sheet, Cash Flow) + SEC Filings (10-K / 10-Q / 8-K)
        render_statements_and_filings_panel(stock_ticker, key_prefix="ov", compact=False)

        # Live Headlines for Active Ticker
        if ov_news:
            with st.container(border=True):
                panel_header(f"Latest News Headlines — {stock_ticker}", "LIVE NEWS")
                n_cols = st.columns(2)
                for idx, item in enumerate(ov_news[:4]):
                    safe_title = html.escape(item["title"])
                    safe_prov = html.escape(item["provider"])
                    safe_date = html.escape(item["date"])
                    safe_url = html.escape(item["link"], quote=True)
                    with n_cols[idx % 2]:
                        st.markdown(
                            f"""
                            <div class="news-card">
                                <div class="news-title"><a href="{safe_url}" target="_blank" rel="noopener noreferrer">{safe_title} ↗</a></div>
                                <div class="news-meta">{safe_prov}{f' · {safe_date}' if safe_date else ''}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

# ==============================================================================
# VIEW 1: SINGLE-STOCK TECHNICALS, COMPANY PROFILE & NEWS (PART 1)
# ==============================================================================
elif active_nav == "part1":
    # Part 1 focuses on NVDA only
    wl_cols = st.columns([1.85, 1.0, 5.0])
    with wl_cols[0]:
        st.text_input(
            "Ticker Search",
            key="main_ticker_input",
            on_change=on_main_ticker_change,
            placeholder="NVDA",
            label_visibility="collapsed",
        )
    wl_cols[1].button(
        "NVDA",
        key="wl_btn_NVDA",
        on_click=select_ticker,
        args=("NVDA",),
        type="primary" if stock_ticker == "NVDA" else "secondary",
        use_container_width=True,
    )

    if not stock_ticker:
        st.error("Enter a valid ticker symbol above or in the sidebar.")
    else:
        selected_tf = st.session_state.stock_timeframe

        # Always fetch at least 6mo daily data so exact Part 1 daily metrics (20D MA, 50D MA,
        # 14D RSI, 20D Vol, Buy/Hold/Sell signal) stay 100% consistent with presentation_project_2.py.
        daily_fetch_map = {
            "1D": "6mo",
            "5D": "6mo",
            "1M": "6mo",
            "3M": "6mo",
            "6M": "6mo",
            "YTD": "1y",
            "1Y": "1y",
            "2Y": "2y",
        }
        daily_fetch_period = daily_fetch_map[selected_tf]
        is_intraday = selected_tf in ("1D", "5D")

        with st.spinner(f"Loading {selected_tf} market data and profile for {stock_ticker}..."):
            ohlcv_daily = load_single_stock_ohlcv(stock_ticker, daily_fetch_period)
            ohlcv_intraday = load_single_stock_intraday(stock_ticker, selected_tf) if is_intraday else pd.DataFrame()
            profile, news_items = load_company_profile(stock_ticker)

        if ohlcv_daily.empty or len(ohlcv_daily) < 51:
            st.error(
                f"Not enough historical price data for **{stock_ticker}** "
                "(requires at least 51 trading days for the 50-day moving average)."
            )
        else:
            close_daily = ohlcv_daily["Close"]
            sig = evaluate_technical_signal(close_daily)

            # Decide chart series: Intraday (1D/5D) vs Daily (1M/3M/6M/YTD/1Y/2Y)
            using_intraday_chart = is_intraday and not ohlcv_intraday.empty and len(ohlcv_intraday) >= 5
            if using_intraday_chart:
                ohlcv = ohlcv_intraday.copy()
                close = ohlcv["Close"]
                ma_short = close.rolling(20, min_periods=2).mean()
                if "Volume" in ohlcv.columns and ohlcv["Volume"].sum() > 0:
                    typical_px = (ohlcv["High"] + ohlcv["Low"] + ohlcv["Close"]) / 3.0 if all(
                        c in ohlcv.columns for c in ["High", "Low", "Close"]
                    ) else close
                    cum_vol = ohlcv["Volume"].cumsum().replace(0, np.nan)
                    ma_long = (typical_px * ohlcv["Volume"]).cumsum() / cum_vol
                    long_label = "Session VWAP"
                else:
                    ma_long = close.rolling(50, min_periods=2).mean()
                    long_label = "50-Bar SMA"
                short_label = "20-Bar SMA"

                # Intraday 14-bar RSI
                d_intra = close.diff()
                g_intra = d_intra.clip(lower=0).rolling(14, min_periods=2).mean()
                l_intra = (-d_intra.clip(upper=0)).rolling(14, min_periods=2).mean()
                rsi_plot = 100 - (100 / (1 + g_intra / l_intra.replace(0, np.nan)))
                rsi_label = "14-Bar Intraday RSI"

                # Overlays on intraday bars
                bb_mid_p = close.rolling(20, min_periods=2).mean()
                bb_std_p = close.rolling(20, min_periods=2).std()
                bb_upper_p = bb_mid_p + 2 * bb_std_p
                bb_lower_p = bb_mid_p - 2 * bb_std_p
                ema_9_p = close.ewm(span=9, adjust=False).mean()
                ema_21_p = close.ewm(span=21, adjust=False).mean()
                macd_line_p = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
                macd_signal_p = macd_line_p.ewm(span=9, adjust=False).mean()
                macd_hist_p = macd_line_p - macd_signal_p

                chart_last_px = float(close.iloc[-1])
                chart_start_px = float(ohlcv["Open"].iloc[0]) if "Open" in ohlcv.columns else float(close.iloc[0])
                tf_chg_pct = (chart_last_px / chart_start_px - 1.0) * 100.0 if chart_start_px else 0.0
                latest_rsi_plot = float(rsi_plot.dropna().iloc[-1]) if not rsi_plot.dropna().empty else sig["latest_rsi"]
            else:
                if is_intraday:
                    st.caption(f"Intraday bars unavailable for {stock_ticker}; showing recent daily bars instead.")
                # Optional technical overlays computed on full daily history before slicing
                bb_mid_full = close_daily.rolling(20).mean()
                bb_std_full = close_daily.rolling(20).std()
                bb_upper_full = bb_mid_full + 2 * bb_std_full
                bb_lower_full = bb_mid_full - 2 * bb_std_full
                ema_9_full = close_daily.ewm(span=9, adjust=False).mean()
                ema_21_full = close_daily.ewm(span=21, adjust=False).mean()
                macd_line_full = close_daily.ewm(span=12, adjust=False).mean() - close_daily.ewm(span=26, adjust=False).mean()
                macd_signal_full = macd_line_full.ewm(span=9, adjust=False).mean()
                macd_hist_full = macd_line_full - macd_signal_full

                if selected_tf == "1D":
                    cutoff_dt = ohlcv_daily.index[-min(5, len(ohlcv_daily))]
                elif selected_tf == "5D":
                    cutoff_dt = ohlcv_daily.index[-min(5, len(ohlcv_daily))]
                elif selected_tf == "1M":
                    cutoff_dt = ohlcv_daily.index.max() - pd.DateOffset(months=1)
                elif selected_tf == "3M":
                    cutoff_dt = ohlcv_daily.index.max() - pd.DateOffset(months=3)
                elif selected_tf == "YTD":
                    cutoff_dt = pd.Timestamp(year=ohlcv_daily.index.max().year, month=1, day=1)
                else:
                    cutoff_dt = ohlcv_daily.index.min()

                mask = ohlcv_daily.index >= cutoff_dt
                ohlcv = ohlcv_daily.loc[mask]
                close = close_daily.loc[mask]
                ma_short = sig["ma_20"].loc[mask]
                ma_long = sig["ma_50"].loc[mask]
                rsi_plot = sig["rsi_14"].loc[mask]
                short_label = "20-Day MA (Short Trend)"
                long_label = "50-Day MA (Med Trend)"
                rsi_label = "14-Day RSI (Momentum)"

                bb_upper_p = bb_upper_full.loc[mask]
                bb_lower_p = bb_lower_full.loc[mask]
                ema_9_p = ema_9_full.loc[mask]
                ema_21_p = ema_21_full.loc[mask]
                macd_line_p = macd_line_full.loc[mask]
                macd_signal_p = macd_signal_full.loc[mask]
                macd_hist_p = macd_hist_full.loc[mask]

                chart_last_px = float(close.iloc[-1])
                chart_start_px = float(close.iloc[0])
                tf_chg_pct = (chart_last_px / chart_start_px - 1.0) * 100.0 if chart_start_px else 0.0
                latest_rsi_plot = sig["latest_rsi"]

            # KPI Strip (shows selected timeframe move on Price tile + daily technicals)
            k1, k2, k3, k4, k5, k6 = st.columns(6)
            k1.metric(
                f"{stock_ticker} Price",
                f"${chart_last_px:,.2f}",
                delta=f"{tf_chg_pct:+.2f}% ({selected_tf})",
            )
            k2.metric("20-Day MA", f"${sig['latest_ma20']:,.2f}", delta=f"{((sig['current_price'] / sig['latest_ma20']) - 1):+.1%} vs Px")
            k3.metric("50-Day MA", f"${sig['latest_ma50']:,.2f}", delta=sig["trend"], delta_color="off")
            k4.metric("14-Day RSI", f"{sig['latest_rsi']:.2f}", delta=sig["rsi_status"], delta_color="off")
            k5.metric("20D Ann. Vol", f"{sig['vol_20d_annualized'] * 100:.2f}%", delta=f"{sig['vol_status']} Vol", delta_color="off")
            k6.metric("Signal", sig["recommendation"].upper(), delta="Rule Engine", delta_color="off")

            st.markdown("")

            # TradingView-Style In-Chart Toolbar & Interactive Chart Container
            with st.container(border=True):
                # Read current TradingView inline controls from session state
                chart_style = st.session_state.get("tv_chart_style", "Candlestick")
                show_bb = bool(st.session_state.get("tv_show_bb", False))
                show_ema = bool(st.session_state.get("tv_show_ema", False))
                show_macd = bool(st.session_state.get("tv_show_macd", False))
                show_custom_ma = bool(st.session_state.get("tv_show_custom_ma", False))
                custom_ma_len = int(st.session_state.get("tv_custom_ma_len", 20))
                show_trendline = bool(st.session_state.get("tv_trendline_enabled", True))
                alert_px = st.session_state.get("tv_alert_price", None)
                replay_bars = int(st.session_state.get("tv_replay_bars", 0))

                # Apply Bar Replay slice if active
                if replay_bars > 0 and len(ohlcv) > replay_bars + 10:
                    ohlcv = ohlcv.iloc[:-replay_bars].copy()
                    close = ohlcv["Close"]
                    ma_short = ma_short.reindex(close.index)
                    ma_long = ma_long.reindex(close.index)
                    rsi_plot = rsi_plot.reindex(close.index)
                    bb_upper_p = bb_upper_p.reindex(close.index)
                    bb_lower_p = bb_lower_p.reindex(close.index)
                    ema_9_p = ema_9_p.reindex(close.index)
                    ema_21_p = ema_21_p.reindex(close.index)
                    macd_line_p = macd_line_p.reindex(close.index)
                    macd_signal_p = macd_signal_p.reindex(close.index)
                    macd_hist_p = macd_hist_p.reindex(close.index)
                    chart_last_px = float(close.iloc[-1])
                    chart_start_px = float(ohlcv["Open"].iloc[0]) if (using_intraday_chart and "Open" in ohlcv.columns) else float(close.iloc[0])
                    tf_chg_pct = (chart_last_px / chart_start_px - 1.0) * 100.0 if chart_start_px else 0.0
                    latest_rsi_plot = float(rsi_plot.dropna().iloc[-1]) if not rsi_plot.dropna().empty else sig["latest_rsi"]

                comp_name = profile.get("name", stock_ticker)
                interval_tag = "5m CT" if (using_intraday_chart and selected_tf == "1D") else "15m CT" if using_intraday_chart else "1D Bars"

                # Top row: Title + Signal badge
                hdr_l, hdr_r = st.columns([3.5, 1])
                with hdr_l:
                    panel_header(
                        f"{comp_name} ({stock_ticker}) — {selected_tf} Chart ({tf_chg_pct:+.2f}%) · {sig['trend']}",
                        f"{selected_tf} · {interval_tag}" + (f" · REPLAY -{replay_bars}" if replay_bars > 0 else ""),
                    )
                with hdr_r:
                    st.markdown(
                        f"<div style='text-align:right;'><span class='sig-badge {sig['sig_cls']}'>SIGNAL: {sig['recommendation'].upper()}</span></div>",
                        unsafe_allow_html=True,
                    )

                # TradingView-style inline toolbar inside the chart container
                tv1, tv2, tv3, tv4, tv5, tv6 = st.columns([1.35, 0.55, 0.95, 1.15, 1.05, 1.05])
                with tv1:
                    tv_sym_in = st.text_input(
                        "TV Ticker",
                        value=stock_ticker,
                        key=f"tv_inline_sym_{stock_ticker}_{active_nav}",
                        label_visibility="collapsed",
                        placeholder="Ticker...",
                    )
                    if tv_sym_in.strip().upper() and tv_sym_in.strip().upper() != stock_ticker:
                        select_ticker(tv_sym_in.strip().upper())
                        st.rerun()
                with tv2:
                    if st.button("＋", key="tv_plus_edit_btn", help="Open inline chart editor (price alert, custom MA, trendline)", use_container_width=True):
                        st.session_state.tv_edit_mode = not st.session_state.get("tv_edit_mode", False)
                        st.rerun()
                with tv3:
                    if st.session_state.get("tv_inline_tf_sel") != selected_tf:
                        st.session_state.tv_inline_tf_sel = selected_tf
                    st.selectbox(
                        "TV TF",
                        STOCK_TIMEFRAMES,
                        key="tv_inline_tf_sel",
                        on_change=on_tv_inline_tf_change,
                        label_visibility="collapsed",
                    )
                with tv4:
                    if st.session_state.get("tv_inline_style_sel") != chart_style:
                        st.session_state.tv_inline_style_sel = chart_style
                    st.selectbox(
                        "TV Style",
                        ["Candlestick", "Line"],
                        key="tv_inline_style_sel",
                        on_change=on_tv_inline_style_change,
                        label_visibility="collapsed",
                    )
                with tv5:
                    if hasattr(st, "popover"):
                        with st.popover("📈 Indicators", use_container_width=True):
                            st.markdown("**TradingView Chart Studies**")
                            c_bb = st.checkbox("Bollinger Bands (20, 2)", value=show_bb, key="tv_pop_bb")
                            c_ema = st.checkbox("EMA 9 / EMA 21", value=show_ema, key="tv_pop_ema")
                            c_macd = st.checkbox("MACD (12, 26, 9)", value=show_macd, key="tv_pop_macd")
                            c_tl = st.checkbox("Trendline Overlay", value=show_trendline, key="tv_pop_tl")
                            c_cma = st.checkbox("Custom SMA", value=show_custom_ma, key="tv_pop_cma")
                            c_len = st.slider("Custom SMA Length", 5, 100, custom_ma_len, step=1, key="tv_pop_cma_len")
                            if (
                                c_bb != show_bb
                                or c_ema != show_ema
                                or c_macd != show_macd
                                or c_tl != show_trendline
                                or c_cma != show_custom_ma
                                or c_len != custom_ma_len
                            ):
                                st.session_state.tv_show_bb = c_bb
                                st.session_state.tv_show_ema = c_ema
                                st.session_state.tv_show_macd = c_macd
                                st.session_state.tv_trendline_enabled = c_tl
                                st.session_state.tv_show_custom_ma = c_cma
                                st.session_state.tv_custom_ma_len = c_len
                                st.rerun()
                    else:
                        st.session_state.tv_edit_mode = True
                with tv6:
                    replay_active = replay_bars > 0
                    if st.button(
                        f"⏪ Replay ({replay_bars})" if replay_active else "⏪ Replay",
                        key="tv_replay_toggle_btn",
                        type="primary" if replay_active else "secondary",
                        use_container_width=True,
                        help="Toggle TradingView-style bar replay scrubber.",
                    ):
                        if replay_active:
                            st.session_state.tv_replay_bars = 0
                        else:
                            st.session_state.tv_replay_bars = min(15, max(1, len(ohlcv) // 6))
                        st.rerun()

                # Expandable In-Chart Editor Drawer (triggered via ＋ button or fallback)
                if st.session_state.get("tv_edit_mode", False):
                    with st.container(border=True):
                        st.caption("✏️ **In-Chart Editor** — Customize studies, place a horizontal price alert line, or reset edits.")
                        ed1, ed2, ed3, ed4 = st.columns([1.2, 1.2, 1.3, 1.0])
                        with ed1:
                            e_bb = st.checkbox("Bollinger Bands", value=show_bb, key="tv_ed_bb")
                            e_ema = st.checkbox("EMA 9 / 21", value=show_ema, key="tv_ed_ema")
                        with ed2:
                            e_macd = st.checkbox("MACD Panel", value=show_macd, key="tv_ed_macd")
                            e_tl = st.checkbox("Trendline", value=show_trendline, key="tv_ed_tl")
                        with ed3:
                            default_alert = float(alert_px) if alert_px is not None else round(chart_last_px * 1.02, 2)
                            e_alert = st.number_input("Price Alert ($)", value=default_alert, step=0.5, format="%.2f", key="tv_ed_alert")
                            e_alert_on = st.checkbox("Show Alert Line", value=alert_px is not None, key="tv_ed_alert_on")
                        with ed4:
                            e_cma = st.checkbox("Custom SMA", value=show_custom_ma, key="tv_ed_cma")
                            e_len = st.number_input("SMA Bars", min_value=5, max_value=100, value=custom_ma_len, step=1, key="tv_ed_cma_len")

                        act_l, act_r = st.columns([1, 1])
                        if act_l.button("✅ Apply Chart Edits", key="tv_apply_edits_btn", type="primary", use_container_width=True):
                            st.session_state.tv_show_bb = e_bb
                            st.session_state.tv_show_ema = e_ema
                            st.session_state.tv_show_macd = e_macd
                            st.session_state.tv_trendline_enabled = e_tl
                            st.session_state.tv_show_custom_ma = e_cma
                            st.session_state.tv_custom_ma_len = int(e_len)
                            st.session_state.tv_alert_price = float(e_alert) if e_alert_on else None
                            st.session_state.tv_edit_mode = False
                            st.rerun()
                        if act_r.button("↺ Reset Edits", key="tv_reset_edits_btn", use_container_width=True):
                            st.session_state.tv_show_bb = False
                            st.session_state.tv_show_ema = False
                            st.session_state.tv_show_macd = False
                            st.session_state.tv_show_custom_ma = False
                            st.session_state.tv_trendline_enabled = True
                            st.session_state.tv_alert_price = None
                            st.session_state.tv_replay_bars = 0
                            st.session_state.tv_edit_mode = False
                            st.rerun()

                # Bar Replay Scrubber when Replay mode is active
                if replay_bars > 0:
                    max_rb = max(1, len(ohlcv_daily if not using_intraday_chart else ohlcv_intraday) - 12)
                    new_rb = st.slider(
                        "⏪ Bar Replay — Scrub back in time (bars hidden from right edge):",
                        min_value=0,
                        max_value=min(60, max_rb),
                        value=min(replay_bars, min(60, max_rb)),
                        key="tv_replay_slider",
                    )
                    if new_rb != replay_bars:
                        st.session_state.tv_replay_bars = int(new_rb)
                        st.rerun()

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

                # Trend Momentum Ribbon (green when short >= long, red when short < long)
                valid_ma = ma_short.notna() & ma_long.notna()
                ma_long_valid = ma_long.where(valid_ma)
                ma_bull_top = pd.Series(
                    np.where(valid_ma, np.where(ma_short >= ma_long, ma_short, ma_long), np.nan), index=close.index
                )
                ma_bear_bot = pd.Series(
                    np.where(valid_ma, np.where(ma_short < ma_long, ma_short, ma_long), np.nan), index=close.index
                )
                fig.add_trace(
                    go.Scatter(x=close.index, y=ma_long_valid, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"),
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
                    go.Scatter(x=close.index, y=ma_long_valid, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"),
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
                            x=close.index, y=bb_upper_p, mode="lines", name="BB Upper (20,2)",
                            line=dict(color="rgba(148, 163, 184, 0.55)", width=1.2),
                            hovertemplate="<b>BB Upper</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=bb_lower_p, mode="lines", name="BB Lower (20,2)",
                            line=dict(color="rgba(148, 163, 184, 0.55)", width=1.2),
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

                # Core Moving Averages / Intraday VWAP
                fig.add_trace(
                    go.Scatter(
                        x=ma_short.index, y=ma_short, mode="lines", name=short_label,
                        line=dict(color=ACCENT_AMBER, width=2.0),
                        hovertemplate=f"<b>{short_label}</b>: $%{{y:,.2f}}<extra></extra>",
                    ),
                    row=1, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=ma_long.index, y=ma_long, mode="lines", name=long_label,
                        line=dict(color=ACCENT_VIOLET, width=2.0),
                        hovertemplate=f"<b>{long_label}</b>: $%{{y:,.2f}}<extra></extra>",
                    ),
                    row=1, col=1,
                )

                # Optional EMA 9 / 21
                if show_ema:
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=ema_9_p, mode="lines", name="EMA 9",
                            line=dict(color=ACCENT_CYAN, width=1.4),
                            hovertemplate="<b>EMA 9</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=ema_21_p, mode="lines", name="EMA 21",
                            line=dict(color=ACCENT_PINK, width=1.5),
                            hovertemplate="<b>EMA 21</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )

                # Optional Custom SMA & Trendline & Price Alert
                if show_custom_ma:
                    cma_series = close.rolling(custom_ma_len, min_periods=1).mean()
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=cma_series, mode="lines", name=f"SMA {custom_ma_len}",
                            line=dict(color="#34D399", width=1.8),
                            hovertemplate=f"<b>SMA {custom_ma_len}</b>: $%{{y:,.2f}}<extra></extra>",
                        ),
                        row=1, col=1,
                    )
                if show_trendline and len(close) >= 2:
                    fig.add_trace(
                        go.Scatter(
                            x=[close.index[0], close.index[-1]],
                            y=[float(close.iloc[0]), float(close.iloc[-1])],
                            mode="lines",
                            name="Trendline",
                            line=dict(color="rgba(251, 191, 36, 0.65)", width=1.4),
                            hovertemplate="<b>Trendline</b>: $%{y:,.2f}<extra></extra>",
                        ),
                        row=1, col=1,
                    )
                if alert_px is not None:
                    fig.add_hline(
                        y=float(alert_px),
                        line_dash="solid",
                        line_color="#FBBF24",
                        line_width=1.6,
                        annotation_text=f"🔔 Alert ${float(alert_px):,.2f}",
                        annotation_position="top left",
                        annotation_font=dict(color="#FBBF24", size=11, family="JetBrains Mono, monospace"),
                        row=1, col=1,
                    )

                # Latest Closing Price Marker
                fig.add_trace(
                    go.Scatter(
                        x=[close.index[-1]], y=[chart_last_px],
                        mode="markers+text",
                        text=[f"  ${chart_last_px:,.2f}"],
                        textposition="middle right",
                        textfont=dict(color="#38BDF8", size=11, family="JetBrains Mono, monospace"),
                        marker=dict(color=ACCENT_SKY, size=8, line=dict(color="#38BDF8", width=1.5)),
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

                # RSI Subplot with Overbought/Oversold Zones
                rsi_row = panel_list.index("rsi") + 1
                fig.add_hrect(y0=70, y1=100, fillcolor="rgba(244, 63, 94, 0.12)", line_width=0, row=rsi_row, col=1)
                fig.add_hrect(y0=0, y1=30, fillcolor="rgba(16, 185, 129, 0.12)", line_width=0, row=rsi_row, col=1)
                fig.add_hline(y=70, line_dash="solid", line_color="rgba(244, 63, 94, 0.65)", line_width=1.1, row=rsi_row, col=1)
                fig.add_hline(y=30, line_dash="solid", line_color="rgba(16, 185, 129, 0.65)", line_width=1.1, row=rsi_row, col=1)
                fig.add_trace(
                    go.Scatter(
                        x=rsi_plot.index, y=rsi_plot, mode="lines", name=rsi_label,
                        line=dict(color=ACCENT_PINK, width=2.1),
                        fill="tozeroy", fillcolor="rgba(236, 72, 153, 0.08)",
                        hovertemplate=f"<b>{rsi_label}</b>: %{{y:.2f}}<extra></extra>",
                    ),
                    row=rsi_row, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=[rsi_plot.index[-1]], y=[latest_rsi_plot],
                        mode="markers+text",
                        text=[f"  {latest_rsi_plot:.1f}"],
                        textposition="middle right",
                        textfont=dict(color=ACCENT_PINK, size=11, family="JetBrains Mono, monospace"),
                        marker=dict(color=ACCENT_PINK, size=7, line=dict(color="#38BDF8", width=1.5)),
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
                    hist_cols = np.where(macd_hist_p >= 0, "rgba(16, 185, 129, 0.65)", "rgba(244, 63, 94, 0.65)")
                    fig.add_trace(
                        go.Bar(x=close.index, y=macd_hist_p, name="MACD Hist", marker_color=hist_cols),
                        row=m_row, col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=macd_line_p, mode="lines", name="MACD",
                            line=dict(color=ACCENT_SKY, width=1.8),
                        ),
                        row=m_row, col=1,
                    )
                    fig.add_trace(
                        go.Scatter(
                            x=close.index, y=macd_signal_p, mode="lines", name="MACD Signal",
                            line=dict(color=ACCENT_AMBER, width=1.6),
                        ),
                        row=m_row, col=1,
                    )
                    fig.update_yaxes(title_text="MACD", side="right", gridcolor="#1E293B", row=m_row, col=1)

                apply_chart_theme(fig, height=700 if show_macd else 600)
                fig.update_layout(xaxis_rangeslider_visible=False)
                fig.update_yaxes(title_text="Price ($)", tickprefix="$", tickformat=",.2f" if using_intraday_chart else ",.0f", side="right", row=1, col=1)

                # Hide non-trading gaps on intraday 5D charts so candles flow smoothly
                x_rangebreaks = []
                if using_intraday_chart and selected_tf == "5D":
                    x_rangebreaks = [
                        dict(bounds=["sat", "mon"]),
                        dict(bounds=[15, 8.5], pattern="hour"),
                    ]

                for r_i in range(1, len(panel_list) + 1):
                    fig.update_xaxes(
                        showgrid=True,
                        gridcolor="#1E293B",
                        linecolor="#334155",
                        tickfont=dict(color="#CBD5E1"),
                        rangebreaks=x_rangebreaks if x_rangebreaks else None,
                        row=r_i, col=1,
                    )
                    fig.update_yaxes(tickfont=dict(color="#CBD5E1"), title_font=dict(color="#CBD5E1"), row=r_i, col=1)

                render_robinhood_plotly_chart(
                    fig=fig,
                    series=close,
                    primary_name=stock_ticker,
                    height=700 if show_macd else 600,
                    is_intraday=using_intraday_chart,
                    currency_decimals=2,
                )

                render_under_graph_timeframe_bar(
                    STOCK_TIMEFRAMES,
                    selected_tf,
                    set_stock_timeframe,
                    key_prefix="rh_stock",
                    caption_text=f"Showing {selected_tf} chart for {stock_ticker} — click any range above to switch timeframes.",
                )

                # Dynamic Indicator Key & Descriptions directly below the chart
                p1_legend_items = [
                    (
                        "linear-gradient(135deg, #10B981 50%, #F43F5E 50%)" if chart_style == "Candlestick" else ACCENT_SKY,
                        f"{stock_ticker} Price ({chart_style} · {selected_tf})",
                        "Green candles = closed higher than open; Red = closed lower." if chart_style == "Candlestick" else "Adjusted price path over the selected timeframe.",
                    ),
                    (
                        ACCENT_AMBER,
                        short_label,
                        "Rolling 20-bar intraday moving average for short-term momentum." if using_intraday_chart else "Short-term (~1 month) trend line; price above signals near-term momentum.",
                    ),
                    (
                        ACCENT_VIOLET,
                        long_label,
                        "Volume-Weighted Average Price (institutional intraday fair-value benchmark)." if (using_intraday_chart and long_label == "Session VWAP") else "Medium-term trend baseline; green cloud = bullish (20D >= 50D), red = bearish.",
                    ),
                ]
                if has_volume:
                    p1_legend_items.append(
                        (
                            "linear-gradient(135deg, #10B981 50%, #F43F5E 50%)",
                            "Trading Volume",
                            "Shares traded per bar; tall bars confirm strong buying or selling conviction.",
                        )
                    )
                p1_legend_items.append(
                    (
                        ACCENT_PINK,
                        rsi_label,
                        "0–100 oscillator: above 70 = Overbought, below 30 = Oversold, 30–70 = Neutral.",
                    )
                )
                if show_bb:
                    p1_legend_items.append(
                        (
                            "#94A3B8",
                            "Bollinger Bands (20, 2)",
                            "20-period mean +/- 2 std dev; wide bands = high volatility, narrow = squeeze.",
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
                div_y_dec = _normalize_div_yield_decimal(div_y, div_rate=div_rate, current_price=sig["current_price"])
                if div_y_dec is not None:
                    div_str = f"{div_y_dec * 100:.2f}%"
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
                    elif isinstance(t_mean, (int, float)) and not pd.isna(t_mean) and sig["current_price"] > 0:
                        upside = (float(t_mean) / sig["current_price"] - 1.0) * 100.0
                        up_col = "#34D399" if upside >= 0 else "#FB7185"
                        n_an = profile.get("analystCount")
                        an_txt = f" ({int(n_an)} analysts)" if isinstance(n_an, (int, float)) and not pd.isna(n_an) else ""
                        bar_pos = float(np.clip(50.0 + upside * 0.5, 8, 92))
                        st.markdown(
                            f"""
                            <div class="range-wrap">
                                <div class="range-top">
                                    <span>Current: <strong>${sig['current_price']:,.2f}</strong></span>
                                    <span>Street Mean Target{an_txt}</span>
                                    <span>Target: <strong>${float(t_mean):,.2f}</strong></span>
                                </div>
                                <div class="range-track"><div class="range-dot" style="left:{bar_pos:.1f}%;"></div></div>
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
                    render_blue_table(summary_p1, max_height=420)
                    _p1_company_html = build_company_executive_html_report(
                        ticker=stock_ticker,
                        benchmark_ticker=benchmark_ticker or DEFAULT_BENCHMARK,
                        risk_free_rate=risk_free_rate,
                        starting_capital=starting_capital,
                        generated_at=st.session_state.last_refresh,
                    )
                    st.download_button(
                        f"⬇️ Download {stock_ticker} Executive Report (HTML)",
                        data=_p1_company_html.encode("utf-8"),
                        file_name=f"bisonpulse_{stock_ticker.lower()}_executive_report.html",
                        mime="text/html",
                        key=f"p1_dl_company_report_{stock_ticker}",
                        use_container_width=True,
                        help=f"Full {stock_ticker} Executive Report with Key Takeaways, Risk Summary, Screener Scorecard, Stress Test & SEC Filings (open in browser → Ctrl+P to save as PDF).",
                    )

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

            st.session_state.report_cache["p1_df"] = report_p1_df
            st.session_state.report_cache["p1_text"] = report_p1_text

            # Most Recent Financial Statements & SEC 10-K / 10-Q inside Part 1
            render_statements_and_filings_panel(stock_ticker, key_prefix="p1", compact=True)

# ==============================================================================
# TAB 2: PORTFOLIO VS. BENCHMARK DASHBOARD
# ==============================================================================
elif active_nav == "part2":
    # One-Click Portfolio Allocation Presets
    pb1, pb2, pb3, pb4, pb5 = st.columns([1.08, 1.05, 1.25, 1.25, 1.55])
    can_opt = not clean_df.empty and benchmark_ticker != ""
    with pb1:
        if st.button("↩️ Reset Defaults", use_container_width=True, help="AAPL 25%, ZETA 25%, MRNA 20%, JPM 15%, APLD 15%"):
            set_holdings_preset(
                pd.DataFrame({"Ticker": list(DEFAULT_PORTFOLIO.keys()), "Weight": list(DEFAULT_PORTFOLIO.values())})
            )
            st.rerun()
    with pb2:
        if st.button("⚖️ Equal Weight", key="btn_equal_weight_p2", use_container_width=True, disabled=clean_df.empty):
            n_eq = len(clean_df)
            base_w = round(1.0 / n_eq, 2)
            eq_weights = [base_w] * n_eq
            if n_eq > 0:
                eq_weights[-1] = round(max(0.0, 1.0 - sum(eq_weights[:-1])), 2)
            eq_df = pd.DataFrame({"Ticker": clean_df["Ticker"].tolist(), "Weight": eq_weights})
            set_holdings_preset(eq_df)
            st.rerun()
    with pb3:
        if st.button(
            "🚀 Max Sharpe",
            key="btn_max_sharpe_p2",
            use_container_width=True,
            disabled=not can_opt,
            help="Optimize long-only weights to maximize portfolio Sharpe Ratio.",
        ):
            all_tks = clean_df["Ticker"].tolist()
            opt_dl = list(dict.fromkeys(all_tks + [benchmark_ticker]))
            opt_px = load_portfolio_prices(opt_dl, portfolio_fetch_period)
            if not opt_px.empty and all(t in opt_px.columns for t in all_tks):
                opt_rets = opt_px[all_tks].pct_change().dropna()
                if len(opt_rets) >= 5:
                    w_opt = optimize_max_sharpe(opt_rets, rf=risk_free_rate)
                    w_2dec = [round(float(x), 2) for x in w_opt]
                    diff_w = round(1.0 - sum(w_2dec), 2)
                    if len(w_2dec) > 0 and diff_w != 0.0:
                        max_idx = int(np.argmax(w_2dec))
                        w_2dec[max_idx] = round(max(0.0, w_2dec[max_idx] + diff_w), 2)
                    opt_df = pd.DataFrame({"Ticker": all_tks, "Weight": w_2dec})
                    set_holdings_preset(opt_df)
                    st.rerun()
    with pb4:
        if st.button(
            "🛡️ Lowest Variance",
            key="btn_min_var_p2",
            use_container_width=True,
            disabled=not can_opt,
            help="Optimize long-only weights to minimize annualized portfolio variance (lowest risk/volatility).",
        ):
            all_tks = clean_df["Ticker"].tolist()
            opt_dl = list(dict.fromkeys(all_tks + [benchmark_ticker]))
            opt_px = load_portfolio_prices(opt_dl, portfolio_fetch_period)
            if not opt_px.empty and all(t in opt_px.columns for t in all_tks):
                opt_rets = opt_px[all_tks].pct_change().dropna()
                if len(opt_rets) >= 5:
                    w_opt = optimize_min_variance(opt_rets)
                    w_2dec = [round(float(x), 2) for x in w_opt]
                    diff_w = round(1.0 - sum(w_2dec), 2)
                    if len(w_2dec) > 0 and diff_w != 0.0:
                        max_idx = int(np.argmax(w_2dec))
                        w_2dec[max_idx] = round(max(0.0, w_2dec[max_idx] + diff_w), 2)
                    opt_df = pd.DataFrame({"Ticker": all_tks, "Weight": w_2dec})
                    set_holdings_preset(opt_df)
                    st.rerun()
    with pb5:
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
        # Dollar Return & Ending Value on Hypothetical Investment Basis
        port_dollar_ret = port["total_return"] * float(starting_capital)
        bench_dollar_ret = bench["total_return"] * float(starting_capital)
        diff_dollar_ret = port_dollar_ret - bench_dollar_ret
        port_end_val = float(starting_capital) + port_dollar_ret
        bench_end_val = float(starting_capital) + bench_dollar_ret

        # 6-Tile Institutional KPI Strip
        p1, p2, p3, p4, p5, p6 = st.columns(6)
        p1.metric(
            f"Port {portfolio_period.upper()} Return",
            f"{port['total_return']:.2%}",
            delta=f"{format_signed_currency(port_dollar_ret)} ({(port['total_return'] - bench['total_return']):+.2%} vs {benchmark_ticker})",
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

            if using_port_intraday:
                st.caption("1D view displays 5-minute intraday moves in Minnesota Central Time (CST/CDT) from the latest trading session; annualized return, volatility, Sharpe, Beta, and drawdown use the trailing 1-year daily baseline.")
                active_port_r = port_rets_intra
                active_bench_r = bench_rets_intra
                active_stock_r = stock_rets_intra
            else:
                active_port_r = portfolio_rets
                active_bench_r = benchmark_rets
                active_stock_r = stock_rets

            port_curve = (1 + active_port_r).cumprod() * starting_capital
            bench_curve = (1 + active_bench_r).cumprod() * starting_capital
            spread_pct = ((1 + active_port_r).cumprod() - (1 + active_bench_r).cumprod()) * 100.0

            fig_perf = make_subplots(
                rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.06, row_heights=[0.72, 0.28]
            )
            fig_perf.add_trace(
                go.Scatter(
                    x=port_curve.index, y=port_curve, mode="lines", name=f"{len(tickers)}-Stock Portfolio",
                    line=dict(color=ACCENT_SKY, width=2.7),
                    fill="tozeroy", fillcolor="rgba(56, 189, 248, 0.08)",
                    hovertemplate="<b>Portfolio</b>: $%{y:,.0f}<extra></extra>",
                ),
                row=1, col=1,
            )
            fig_perf.add_trace(
                go.Scatter(
                    x=bench_curve.index, y=bench_curve, mode="lines", name=f"Benchmark ({benchmark_ticker})",
                    line=dict(color=ACCENT_VIOLET, width=2.3),
                    hovertemplate=f"<b>{benchmark_ticker}</b>: $%{{y:,.0f}}<extra></extra>",
                ),
                row=1, col=1,
            )
            if show_constituents:
                for idx, t in enumerate(tickers):
                    s_curve = (1 + active_stock_r[t]).cumprod() * starting_capital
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
            render_robinhood_plotly_chart(
                fig=fig_perf,
                series=port_curve,
                primary_name="Portfolio",
                height=490,
                secondary_series=bench_curve,
                secondary_name=benchmark_ticker,
                is_intraday=using_port_intraday,
                currency_decimals=0,
            )
            render_under_graph_timeframe_bar(
                PORTFOLIO_TIMEFRAMES,
                portfolio_tf,
                set_portfolio_timeframe,
                key_prefix="rh_port",
                caption_text=f"Showing {portfolio_tf} portfolio growth vs. {benchmark_ticker} — click any range above to switch timeframes.",
            )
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
                pos_mask = weights.values > 0.0001
                pos_tickers = [t for t, m in zip(tickers, pos_mask) if m]
                pos_weights = [float(w) * 100.0 for w, m in zip(weights.values, pos_mask) if m]

                part1_donut_colors = [ACCENT_SKY, ACCENT_EMERALD, ACCENT_VIOLET, ACCENT_AMBER, ACCENT_CYAN]
                slice_colors = [part1_donut_colors[i % len(part1_donut_colors)] for i in range(len(pos_tickers))]

                if pos_tickers:
                    fig_donut = go.Figure(
                        data=[
                            go.Pie(
                                labels=pos_tickers,
                                values=pos_weights,
                                hole=0.52,
                                marker=dict(colors=slice_colors, line=dict(color="#080E1A", width=2.5)),
                                textinfo="label+percent" if len(pos_tickers) > 1 else "none",
                                texttemplate="<b>%{label}</b><br>%{percent:.0%}",
                                textposition="inside",
                                insidetextorientation="horizontal",
                                textfont=dict(family="Inter, sans-serif", size=13, color="#060D1A"),
                                hovertemplate="<b>%{label}</b><br>Weight: %{value:.1f}%<extra></extra>",
                            )
                        ]
                    )
                    apply_chart_theme(fig_donut, height=295, hovermode="closest")
                    fig_donut.update_layout(
                        showlegend=False,
                        paper_bgcolor=BG_SUB,
                        plot_bgcolor=BG_SUB,
                        margin=dict(l=12, r=12, t=12, b=12),
                        uniformtext=dict(minsize=11, mode="show"),
                    )
                    if len(pos_tickers) == 1:
                        fig_donut.add_annotation(
                            text=f"<b>{html.escape(pos_tickers[0])}</b><br>{pos_weights[0]:.0f}%",
                            x=0.5,
                            y=0.5,
                            showarrow=False,
                            font=dict(family="JetBrains Mono, monospace", size=16, color="#F8FAFC"),
                        )
                    st.plotly_chart(fig_donut, use_container_width=True, theme=None)

                # Cleanly list active weights and any 0% tickers without white callout lines
                alloc_items_html = []
                for idx_t, t_sym in enumerate(tickers):
                    w_pct = float(weights[t_sym]) * 100.0
                    c_hex = part1_donut_colors[idx_t % len(part1_donut_colors)] if w_pct > 0.0001 else "#64748B"
                    alloc_items_html.append(
                        f"<div style='display:flex; justify-content:space-between; align-items:center; "
                        f"padding:0.24rem 0.45rem; border-bottom:1px solid #1E293B; font-size:0.78rem;'>"
                        f"<span style='display:inline-flex; align-items:center; gap:0.42rem; color:#93C5FD; font-weight:600;'>"
                        f"<span style='width:9px; height:9px; border-radius:2px; background:{c_hex}; display:inline-block;'></span>"
                        f"{html.escape(t_sym)}</span>"
                        f"<span style='font-family:JetBrains Mono,monospace; color:{c_hex}; font-weight:700;'>{w_pct:.0f}%</span>"
                        f"</div>"
                    )
                st.markdown(
                    f"<div style='background:#0D1B2E; border:1px solid #1E3A5F; border-radius:8px; padding:0.25rem 0.35rem;'>"
                    f"{''.join(alloc_items_html)}</div>",
                    unsafe_allow_html=True,
                )

        with v2:
            with st.container(border=True):
                panel_header("Holdings Return vs. Annualized Volatility", "RISK / RETURN")
                ind_ret_src = stock_rets_intra if using_port_intraday else stock_rets
                ind_ret = ((1 + ind_ret_src).prod() - 1) * 100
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
                        line=dict(color=ACCENT_VIOLET, width=2.0),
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

        # Exact Part 2 Summary Tables from presentation_project_2.py (with Dollar Return & Ending Value)
        t1, t2 = st.columns([1.08, 1.25], gap="medium")
        period_lbl = "1-Year" if portfolio_period.upper() == "1Y" else portfolio_period.upper()
        with t1:
            with st.container(border=True):
                panel_header("Portfolio Holdings Summary", "HOLDINGS")
                ind_period_ret = (1 + (stock_rets_intra if using_port_intraday else stock_rets)).prod() - 1
                ind_dollar_ret = ind_period_ret.values * weights.values * float(starting_capital)
                stock_summary_display = pd.DataFrame(
                    {
                        "Ticker": tickers,
                        "Weight": weights.values * 100,
                        f"{period_lbl} Return (%)": ind_period_ret.values * 100,
                        f"{period_lbl} Return ($)": ind_dollar_ret,
                        "Ann. Volatility": (stock_rets.std() * np.sqrt(252)).values * 100,
                    }
                )
                report_p2_holdings_df = pd.DataFrame(
                    {
                        "Ticker": tickers,
                        "Weight": weights.map("{:.0%}".format).values,
                        f"{period_lbl} Return (%)": ind_period_ret.map("{:.2%}".format).values,
                        f"{period_lbl} Return ($)": [format_signed_currency(v) for v in ind_dollar_ret],
                        "Annualized Volatility": (stock_rets.std() * np.sqrt(252)).map("{:.2%}".format).values,
                    }
                )
                render_blue_table(
                    stock_summary_display,
                    progress_cols={"Weight": "%.0f%%"},
                    formatters={
                        f"{period_lbl} Return (%)": "%+.2f%%",
                        f"{period_lbl} Return ($)": format_signed_currency,
                        "Ann. Volatility": "%.2f%%",
                    },
                    max_height=340,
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
                comp_rows = [
                    {
                        "Metric": f"Total {period_lbl} Return (%)",
                        f"{len(tickers)}-Stock Portfolio": f"{port['total_return']:.2%}",
                        f"Benchmark ({benchmark_ticker})": f"{bench['total_return']:.2%}",
                        "Diff (Port - Bench)": f"{(port['total_return'] - bench['total_return']):+.2%}",
                    },
                    {
                        "Metric": f"Total {period_lbl} Return ($)",
                        f"{len(tickers)}-Stock Portfolio": format_signed_currency(port_dollar_ret),
                        f"Benchmark ({benchmark_ticker})": format_signed_currency(bench_dollar_ret),
                        "Diff (Port - Bench)": format_signed_currency(diff_dollar_ret),
                    },
                    {
                        "Metric": f"Ending Value (${starting_capital:,.0f} Base)",
                        f"{len(tickers)}-Stock Portfolio": f"${port_end_val:,.2f}",
                        f"Benchmark ({benchmark_ticker})": f"${bench_end_val:,.2f}",
                        "Diff (Port - Bench)": format_signed_currency(diff_dollar_ret),
                    },
                    {
                        "Metric": "Annualized Return",
                        f"{len(tickers)}-Stock Portfolio": f"{port['ann_return']:.2%}",
                        f"Benchmark ({benchmark_ticker})": f"{bench['ann_return']:.2%}",
                        "Diff (Port - Bench)": f"{(port['ann_return'] - bench['ann_return']):+.2%}",
                    },
                    {
                        "Metric": "Annualized Volatility",
                        f"{len(tickers)}-Stock Portfolio": f"{port['ann_vol']:.2%}",
                        f"Benchmark ({benchmark_ticker})": f"{bench['ann_vol']:.2%}",
                        "Diff (Port - Bench)": f"{(port['ann_vol'] - bench['ann_vol']):+.2%}",
                    },
                    {
                        "Metric": f"Sharpe Ratio (Rf = {risk_free_rate:.1%})",
                        f"{len(tickers)}-Stock Portfolio": f"{port['sharpe']:.2f}",
                        f"Benchmark ({benchmark_ticker})": f"{bench['sharpe']:.2f}",
                        "Diff (Port - Bench)": f"{(port['sharpe'] - bench['sharpe']):+.2f}",
                    },
                ]
                comparison_df = pd.DataFrame(comp_rows)
                report_p2_comp_df = comparison_df
                render_blue_table(comparison_df, max_height=340)
                st.download_button(
                    "⬇️ Export Comparison (CSV)",
                    data=comparison_df.to_csv(index=False).encode("utf-8"),
                    file_name="portfolio_vs_benchmark.csv",
                    mime="text/csv",
                    use_container_width=True,
                )

        # ======================================================================
        # PART 2: CAPM / MARKET MODEL REGRESSION ANALYSIS
        # ======================================================================
        with st.container(border=True):
            reg_hdr_l, reg_hdr_r = st.columns([2.8, 1.5])
            with reg_hdr_l:
                panel_header(
                    f"OLS Regression Analysis — Return Sensitivity vs. {benchmark_ticker}",
                    "CAPM REGRESSION",
                )
            with reg_hdr_r:
                reg_target_options = [f"★ {len(tickers)}-Stock Portfolio"] + tickers
                reg_selected_lbl = st.selectbox(
                    "Regression Dependent Variable (Y):",
                    options=reg_target_options,
                    key=f"p2_reg_target_{benchmark_ticker}",
                    label_visibility="collapsed",
                )

            if reg_selected_lbl.startswith("★"):
                reg_y_series = portfolio_rets
                reg_y_name = f"{len(tickers)}-Stock Portfolio"
            else:
                reg_y_series = stock_rets[reg_selected_lbl]
                reg_y_name = reg_selected_lbl

            reg_res = compute_ols_regression(reg_y_series, benchmark_rets, rf_annual=risk_free_rate)

            if reg_res is None:
                st.info("Not enough overlapping daily return observations to run OLS regression on this timeframe.")
            else:
                # 5-Tile Regression Summary KPI Strip
                rk1, rk2, rk3, rk4, rk5 = st.columns(5)
                rk1.metric(
                    f"Beta (β vs {benchmark_ticker})",
                    f"{reg_res['beta']:.3f}",
                    delta=f"t = {reg_res['t_beta']:+.2f}" if np.isfinite(reg_res["t_beta"]) else None,
                    delta_color="off",
                )
                rk2.metric(
                    "Jensen's Alpha (Ann.)",
                    f"{reg_res['jensen_alpha_ann']:+.2%}",
                    delta=f"Daily {reg_res['jensen_alpha_daily'] * 100:+.3f}%",
                    delta_color="off",
                )
                rk3.metric(
                    "R-Squared (R²)",
                    f"{reg_res['r_squared']:.2%}",
                    delta=f"Adj. R² {reg_res['adj_r_squared']:.2%}",
                    delta_color="off",
                )
                rk4.metric(
                    f"Correlation (r)",
                    f"{reg_res['corr']:+.3f}",
                    delta=f"n = {reg_res['n']} days",
                    delta_color="off",
                )
                rk5.metric(
                    "Residual Std. Error",
                    f"{reg_res['std_err_reg'] * 100:.2f}%",
                    delta=f"Ann. Idio. Vol {reg_res['std_err_reg'] * np.sqrt(252):.1%}",
                    delta_color="off",
                )

                st.markdown("")

                reg_c1, reg_c2 = st.columns([1.25, 1.0], gap="medium")
                with reg_c1:
                    # Characteristic Line Scatter Plot + Fitted OLS Regression Line
                    x_pct = reg_res["x"] * 100.0
                    y_pct = reg_res["y"] * 100.0
                    date_strs = [d.strftime("%m/%d/%Y") for d in reg_res["dates"]]

                    x_min, x_max = float(np.min(x_pct)), float(np.max(x_pct))
                    x_pad = max((x_max - x_min) * 0.06, 0.15)
                    x_line = np.linspace(x_min - x_pad, x_max + x_pad, 80)
                    y_line = (reg_res["alpha_daily"] * 100.0) + reg_res["beta"] * x_line

                    fig_reg = go.Figure()
                    fig_reg.add_hline(y=0, line_color="#334155", line_width=1)
                    fig_reg.add_vline(x=0, line_color="#334155", line_width=1)
                    fig_reg.add_trace(
                        go.Scatter(
                            x=x_pct,
                            y=y_pct,
                            mode="markers",
                            name="Daily Returns",
                            customdata=date_strs,
                            marker=dict(
                                size=7.5,
                                color=ACCENT_SKY,
                                opacity=0.78,
                                line=dict(color="#0B1120", width=0.8),
                            ),
                            hovertemplate=(
                                "<b>%{customdata}</b><br>"
                                f"{benchmark_ticker} Return: %{{x:+.2f}}%<br>"
                                f"{reg_y_name} Return: %{{y:+.2f}}%<extra></extra>"
                            ),
                        )
                    )
                    eq_str = (
                        f"OLS Fit: y = {reg_res['alpha_daily'] * 100:+.3f}% + "
                        f"{reg_res['beta']:.2f}x (R² = {reg_res['r_squared']:.2f})"
                    )
                    fig_reg.add_trace(
                        go.Scatter(
                            x=x_line,
                            y=y_line,
                            mode="lines",
                            name=eq_str,
                            line=dict(color=ACCENT_AMBER, width=2.5),
                            hovertemplate="<b>OLS Fitted</b>: %{y:+.2f}%<extra></extra>",
                        )
                    )
                    apply_chart_theme(
                        fig_reg,
                        height=355,
                        xaxis_title=f"{benchmark_ticker} Daily Return (%)",
                        yaxis_title=f"{reg_y_name} Daily Return (%)",
                        hovermode="closest",
                    )
                    fig_reg.update_xaxes(ticksuffix="%")
                    fig_reg.update_yaxes(ticksuffix="%", side="right")
                    st.plotly_chart(fig_reg, use_container_width=True, theme=None)

                with reg_c2:
                    st.markdown(f"**OLS Regression Output ({reg_y_name} vs. {benchmark_ticker})**")
                    p_a_str = f"{reg_res['p_alpha']:.4f}" if np.isfinite(reg_res["p_alpha"]) else "—"
                    p_j_str = f"{reg_res['p_jensen']:.4f}" if np.isfinite(reg_res["p_jensen"]) else "—"
                    p_b_str = f"{reg_res['p_beta']:.4f}" if np.isfinite(reg_res["p_beta"]) else "—"

                    ols_stats_df = pd.DataFrame(
                        [
                            ("Intercept (Daily α)", f"{reg_res['alpha_daily'] * 100:+.4f}%", f"SE {reg_res['se_alpha'] * 100:.4f}%", f"t = {reg_res['t_alpha']:+.2f} (p={p_a_str})"),
                            ("Jensen's Alpha (Ann.)", f"{reg_res['jensen_alpha_ann']:+.2%}", f"Rf = {risk_free_rate:.1%}", f"t = {reg_res['t_jensen']:+.2f} (p={p_j_str})"),
                            (f"Market Slope (β)", f"{reg_res['beta']:.4f}", f"SE {reg_res['se_beta']:.4f}", f"t = {reg_res['t_beta']:+.2f} (p={p_b_str})"),
                            ("R-Squared / Adj. R²", f"{reg_res['r_squared']:.2%}", f"Adj: {reg_res['adj_r_squared']:.2%}", f"Corr r = {reg_res['corr']:+.3f}"),
                            ("Std. Error / Sample", f"{reg_res['std_err_reg'] * 100:.3f}%", f"Observations: {reg_res['n']}", f"Window: {period_lbl}"),
                        ],
                        columns=["Parameter", "Estimate", "Std. Error / Info", "Significance"],
                    )
                    render_blue_table(ols_stats_df, max_height=240)

                    # Cross-Holding CAPM Regression Scorecard across Portfolio + all 5 stocks
                    capm_rows = []
                    for lbl_item, s_item in [(f"★ Portfolio", portfolio_rets)] + [(t, stock_rets[t]) for t in tickers]:
                        r_item = compute_ols_regression(s_item, benchmark_rets, rf_annual=risk_free_rate)
                        if r_item is not None:
                            capm_rows.append(
                                {
                                    "Asset": lbl_item,
                                    "Beta": r_item["beta"],
                                    "Ann. Alpha": r_item["jensen_alpha_ann"] * 100.0,
                                    "R²": r_item["r_squared"] * 100.0,
                                    "t-Stat (β)": r_item["t_beta"],
                                }
                            )
                    if capm_rows:
                        capm_df = pd.DataFrame(capm_rows)
                        render_blue_table(
                            capm_df,
                            formatters={
                                "Beta": "%.2f",
                                "Ann. Alpha": "%+.2f%%",
                                "R²": "%.1f%%",
                                "t-Stat (β)": "%+.2f",
                            },
                            max_height=230,
                        )

                # Plain-English Regression Interpretation
                sys_pct = reg_res["r_squared"] * 100.0
                idio_pct = max(0.0, 100.0 - sys_pct)
                beta_desc = (
                    "more sensitive (aggressive) than"
                    if reg_res["beta"] > 1.05
                    else "less sensitive (defensive) than"
                    if reg_res["beta"] < 0.95
                    else "moving nearly 1-for-1 with"
                )
                sig_note = (
                    f"statistically significant (p = {reg_res['p_beta']:.4f})"
                    if (np.isfinite(reg_res["p_beta"]) and reg_res["p_beta"] < 0.05)
                    else f"t = {reg_res['t_beta']:+.2f}"
                )
                st.markdown(
                    f"""
                    <div class="analyst-box">
                        <strong>Regression Takeaway ({html.escape(reg_y_name)} vs. {html.escape(benchmark_ticker)}):</strong>
                        The estimated slope is <strong>β = {reg_res['beta']:.2f}</strong> ({sig_note}), indicating that
                        <strong>{html.escape(reg_y_name)}</strong> is <strong>{beta_desc}</strong> {html.escape(benchmark_ticker)}
                        (a +1.00% move in {html.escape(benchmark_ticker)} corresponds to an expected
                        <strong>{reg_res['beta']:+.2f}%</strong> move in {html.escape(reg_y_name)}).
                        <strong>R² = {sys_pct:.1f}%</strong> means <strong>{sys_pct:.1f}%</strong> of daily return variance is
                        explained by {html.escape(benchmark_ticker)} market movements, while <strong>{idio_pct:.1f}%</strong> is
                        stock-specific (idiosyncratic) risk. Annualized Jensen's alpha is
                        <strong>{reg_res['jensen_alpha_ann']:+.2%}</strong>.
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        # Exact Dynamic Portfolio Interpretation from presentation_project_2.py
        rel_perf = port["total_return"] - bench["total_return"]
        perf_label = "outperformed" if rel_perf > 0 else "underperformed"
        risk_label = "more volatile (riskier)" if port["ann_vol"] > bench["ann_vol"] else "less volatile (less risky)"
        eff_label = "higher" if port["sharpe"] > bench["sharpe"] else "lower"

        report_p2_text = (
            f"Over the selected {period_lbl} window, the {len(tickers)}-stock portfolio returned "
            f"{port['total_return']:.2%} ({format_signed_currency(port_dollar_ret)}, ending at ${port_end_val:,.2f} on ${starting_capital:,.0f}) "
            f"versus {bench['total_return']:.2%} ({format_signed_currency(bench_dollar_ret)}) for {benchmark_ticker} "
            f"({perf_label} by {abs(rel_perf) * 100:.2f} percentage points / {format_signed_currency(diff_dollar_ret)}). "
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
                    <strong>{port['total_return']:.2%} ({format_signed_currency(port_dollar_ret)})</strong>
                    (ending at <strong>${port_end_val:,.2f}</strong> on ${starting_capital:,.0f}) versus
                    <strong>{bench['total_return']:.2%} ({format_signed_currency(bench_dollar_ret)})</strong>
                    for <strong>{benchmark_ticker}</strong>
                    ({perf_label} by <strong>{abs(rel_perf) * 100:.2f} percentage points</strong> / <strong>{format_signed_currency(diff_dollar_ret)}</strong>).
                    The portfolio was <strong>{risk_label}</strong> than {benchmark_ticker}
                    (<strong>{port['ann_vol']:.2%}</strong> vs. <strong>{bench['ann_vol']:.2%}</strong> annualized volatility).
                    With a Sharpe ratio of <strong>{port['sharpe']:.2f}</strong> compared to
                    <strong>{bench['sharpe']:.2f}</strong> for {benchmark_ticker}, the portfolio achieved
                    <strong>{eff_label}</strong> risk-adjusted efficiency.
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.session_state.report_cache["p2_holdings_df"] = report_p2_holdings_df
        st.session_state.report_cache["p2_comp_df"] = report_p2_comp_df
        st.session_state.report_cache["p2_text"] = report_p2_text

        # Portfolio Holdings Most Recent Financial Statements & 10-K Hub inside Part 2
        render_portfolio_statements_hub(tickers, key_prefix="p2")

# ==============================================================================
# TAB 3: PORTFOLIO VS. DIFFERENT ASSET CLASSES
# ==============================================================================
elif active_nav == "assets":
    selected_classes = st.multiselect(
        "Asset Classes to Compare Against Your Portfolio",
        options=list(ASSET_CLASS_PROXIES.keys()),
        default=list(ASSET_CLASS_PROXIES.keys()),
    )

    if not portfolio_ready:
        st.warning("Configure valid portfolio holdings and a benchmark in the sidebar to compare against asset classes.")
    elif not selected_classes:
        st.info("Select at least one asset class above to run the cross-asset comparison.")
    else:
        ac_fetch_map = {"5D": "1y", "1M": "1y", "3M": "1y", "6M": "6mo", "YTD": "1y", "1Y": "1y", "2Y": "2y", "3Y": "3y"}
        ac_fetch_period = ac_fetch_map.get(active_ac_tf, "1y")
        ac_tickers = [ASSET_CLASS_PROXIES[name]["ticker"] for name in selected_classes]

        with st.spinner(f"Loading {active_ac_tf} cross-asset benchmarks..."):
            ac_prices_raw = load_asset_class_prices(ac_tickers, ac_fetch_period)
            ac_port_prices_full = (
                price_data_full
                if ac_fetch_period == portfolio_fetch_period
                else load_portfolio_prices(download_list, ac_fetch_period)
            )
            if ac_port_prices_full.empty or not all(t in ac_port_prices_full.columns for t in tickers):
                ac_port_prices_full = price_data_full

        # Use the equity trading calendar for the selected timeframe
        if active_ac_tf == "5D":
            ac_cutoff = ac_port_prices_full.index[-min(6, len(ac_port_prices_full))]
        elif active_ac_tf == "1M":
            ac_cutoff = ac_port_prices_full.index.max() - pd.DateOffset(months=1)
        elif active_ac_tf == "3M":
            ac_cutoff = ac_port_prices_full.index.max() - pd.DateOffset(months=3)
        elif active_ac_tf == "YTD":
            ac_cutoff = pd.Timestamp(year=ac_port_prices_full.index.max().year, month=1, day=1)
        else:
            ac_cutoff = ac_port_prices_full.index.min()

        port_slice_prices = ac_port_prices_full.loc[ac_port_prices_full.index >= ac_cutoff]
        if len(port_slice_prices) < 3:
            port_slice_prices = ac_port_prices_full

        port_slice_rets = port_slice_prices[tickers].pct_change().dropna().dot(weights)
        target_idx = port_slice_prices.index

        # Align every asset class onto the exact equity trading calendar (cleanly handles 7-day crypto like BTC-USD)
        if ac_prices_raw.empty:
            st.error("Could not retrieve asset class data from Yahoo Finance. Try refreshing.")
        else:
            ac_aligned_prices = ac_prices_raw.reindex(target_idx, method="ffill").bfill()
            ac_aligned_rets = ac_aligned_prices.pct_change().reindex(port_slice_rets.index).dropna(how="all")

            # Compute metrics for portfolio + each selected asset class
            port_ac_m = compute_metrics(port_slice_rets, rf=risk_free_rate)
            port_ac_wealth = (1 + port_slice_rets).cumprod()
            port_ac_dd = float((port_ac_wealth / port_ac_wealth.cummax() - 1.0).min())

            rows_ac = [
                {
                    "Asset / Portfolio": f"★ {len(tickers)}-Stock Portfolio",
                    "Ticker": ", ".join(tickers),
                    "Category": "My Portfolio",
                    "Total Return": port_ac_m["total_return"],
                    "Ann. Return": port_ac_m["ann_return"],
                    "Ann. Volatility": port_ac_m["ann_vol"],
                    "Sharpe Ratio": port_ac_m["sharpe"],
                    "Max Drawdown": port_ac_dd,
                    "Corr to Portfolio": 1.0,
                    "Port - Asset": 0.0,
                    "_is_port": True,
                    "_color": "#FFFFFF",
                }
            ]

            valid_ac_names = []
            for ac_name in selected_classes:
                t_sym = ASSET_CLASS_PROXIES[ac_name]["ticker"]
                if t_sym not in ac_aligned_rets.columns:
                    continue
                r_s = ac_aligned_rets[t_sym].dropna()
                if len(r_s) < 2:
                    continue
                valid_ac_names.append(ac_name)
                m_ac = compute_metrics(r_s, rf=risk_free_rate)
                w_ac = (1 + r_s).cumprod()
                dd_ac = float((w_ac / w_ac.cummax() - 1.0).min())
                corr_val = float(port_slice_rets.corr(r_s)) if len(r_s) >= 3 else np.nan
                rows_ac.append(
                    {
                        "Asset / Portfolio": ac_name,
                        "Ticker": t_sym,
                        "Category": ASSET_CLASS_PROXIES[ac_name]["category"],
                        "Total Return": m_ac["total_return"],
                        "Ann. Return": m_ac["ann_return"],
                        "Ann. Volatility": m_ac["ann_vol"],
                        "Sharpe Ratio": m_ac["sharpe"],
                        "Max Drawdown": dd_ac,
                        "Corr to Portfolio": corr_val,
                        "Port - Asset": port_ac_m["total_return"] - m_ac["total_return"],
                        "_is_port": False,
                        "_color": ASSET_CLASS_PROXIES[ac_name]["color"],
                    }
                )

            ac_df = pd.DataFrame(rows_ac).sort_values("Total Return", ascending=False).reset_index(drop=True)
            ac_df.insert(0, "Rank", range(1, len(ac_df) + 1))

            only_assets = ac_df[~ac_df["_is_port"]].copy()
            port_row = ac_df[ac_df["_is_port"]].iloc[0]
            port_rank = int(port_row["Rank"])
            total_entries = len(ac_df)
            beat_count = int((only_assets["Total Return"] < port_row["Total Return"]).sum())
            avg_asset_ret = float(only_assets["Total Return"].mean()) if not only_assets.empty else 0.0

            best_asset = only_assets.iloc[0] if not only_assets.empty else port_row
            best_sharpe_row = ac_df.loc[ac_df["Sharpe Ratio"].idxmax()] if ac_df["Sharpe Ratio"].notna().any() else port_row
            div_candidates = only_assets.dropna(subset=["Corr to Portfolio"])
            best_div_row = div_candidates.loc[div_candidates["Corr to Portfolio"].idxmin()] if not div_candidates.empty else None

            # Cross-Asset KPI Strip
            ak1, ak2, ak3, ak4, ak5 = st.columns(5)
            ak1.metric(
                f"Portfolio Rank ({active_ac_tf})",
                f"#{port_rank} of {total_entries}",
                delta=f"Beat {beat_count}/{len(only_assets)} Asset Classes",
                delta_color="off",
            )
            ak2.metric(
                "vs. Asset Class Avg",
                f"{port_row['Total Return']:.2%}",
                delta=f"{(port_row['Total Return'] - avg_asset_ret):+.2%} vs Avg ({avg_asset_ret:.2%})",
            )
            ak3.metric(
                "Top Asset Class",
                f"{best_asset['Ticker']}",
                delta=f"{best_asset['Total Return']:+.2%} ({best_asset['Asset / Portfolio'][:18]})",
                delta_color="off",
            )
            ak4.metric(
                "Best Sharpe Ratio",
                f"{best_sharpe_row['Sharpe Ratio']:.2f}",
                delta=f"{best_sharpe_row['Asset / Portfolio'][:20]}",
                delta_color="off",
            )
            if best_div_row is not None:
                ak5.metric(
                    "Best Diversifier",
                    f"{best_div_row['Ticker']}",
                    delta=f"Corr {best_div_row['Corr to Portfolio']:+.2f} ({best_div_row['Category']})",
                    delta_color="off",
                )
            else:
                ak5.metric("Best Diversifier", "N/A")

            st.markdown("")

            # Cumulative Dollar Growth: 5-Stock Portfolio vs. All Asset Classes
            with st.container(border=True):
                panel_header(
                    f"Growth of ${starting_capital:,.0f} — {len(tickers)}-Stock Portfolio vs. Major Asset Classes ({active_ac_tf})",
                    "CROSS-ASSET",
                )
                fig_ac = go.Figure()

                # Plot Asset Classes first
                for ac_name in valid_ac_names:
                    t_sym = ASSET_CLASS_PROXIES[ac_name]["ticker"]
                    curve = (1 + ac_aligned_rets[t_sym].dropna()).cumprod() * starting_capital
                    fig_ac.add_trace(
                        go.Scatter(
                            x=curve.index,
                            y=curve,
                            mode="lines",
                            name=f"{ac_name} ({t_sym})",
                            opacity=0.82,
                            line=dict(color=ASSET_CLASS_PROXIES[ac_name]["color"], width=1.8),
                            hovertemplate=f"<b>{ac_name} ({t_sym})</b>: $%{{y:,.0f}}<extra></extra>",
                        )
                    )

                # Plot 5-Stock Portfolio prominently on top
                port_ac_curve = (1 + port_slice_rets).cumprod() * starting_capital
                fig_ac.add_trace(
                    go.Scatter(
                        x=port_ac_curve.index,
                        y=port_ac_curve,
                        mode="lines",
                        name=f"★ {len(tickers)}-Stock Portfolio",
                        line=dict(color="#38BDF8", width=3.4),
                        hovertemplate="<b>★ 5-Stock Portfolio</b>: $%{y:,.0f}<extra></extra>",
                    )
                )

                apply_chart_theme(fig_ac, height=450, yaxis_title="Portfolio Value ($)")
                fig_ac.update_yaxes(tickprefix="$", tickformat=",.0f", side="right")
                st.plotly_chart(fig_ac, use_container_width=True, theme=None)
                render_under_graph_timeframe_bar(
                    ASSET_CLASS_TIMEFRAMES,
                    active_ac_tf,
                    set_asset_class_timeframe,
                    key_prefix="rh_ac",
                    caption_text=f"Showing {active_ac_tf} cross-asset growth — click any range above to switch timeframes.",
                )

            # Side-by-Side: Return Ranking Bar Chart & Risk-Return Scatter Map
            ac_c1, ac_c2 = st.columns([1.05, 1.15], gap="medium")
            with ac_c1:
                with st.container(border=True):
                    panel_header(f"{active_ac_tf} Total Return Leaderboard", "RANKING")
                    bar_df = ac_df.sort_values("Total Return", ascending=True)
                    bar_cols = [
                        "#38BDF8" if is_p else (ACCENT_EMERALD if r >= 0 else ACCENT_ROSE)
                        for is_p, r in zip(bar_df["_is_port"], bar_df["Total Return"])
                    ]
                    fig_rank = go.Figure(
                        data=[
                            go.Bar(
                                y=bar_df["Asset / Portfolio"],
                                x=bar_df["Total Return"] * 100.0,
                                orientation="h",
                                marker_color=bar_cols,
                                text=[f"{v * 100:+.1f}%" for v in bar_df["Total Return"]],
                                textposition="outside",
                                textfont=dict(color="#F8FAFC", size=11),
                                hovertemplate="<b>%{y}</b><br>Return: %{x:+.2f}%<extra></extra>",
                            )
                        ]
                    )
                    apply_chart_theme(fig_rank, height=390, xaxis_title="Total Return (%)", hovermode="closest")
                    fig_rank.update_xaxes(ticksuffix="%")
                    fig_rank.update_yaxes(side="left", showgrid=False)
                    fig_rank.update_layout(margin=dict(l=12, r=42, t=24, b=24), showlegend=False)
                    st.plotly_chart(fig_rank, use_container_width=True, theme=None)

            with ac_c2:
                with st.container(border=True):
                    panel_header("Risk vs. Return Efficiency Map (Annualized)", "RISK / RETURN")
                    fig_scat = go.Figure()

                    for _, row in only_assets.iterrows():
                        fig_scat.add_trace(
                            go.Scatter(
                                x=[row["Ann. Volatility"] * 100.0],
                                y=[row["Ann. Return"] * 100.0],
                                mode="markers+text",
                                text=[row["Ticker"]],
                                textposition="top center",
                                textfont=dict(color="#CBD5E1", size=10.5),
                                name=row["Asset / Portfolio"],
                                marker=dict(size=12, color=row["_color"], line=dict(color="#0B1120", width=1.5)),
                                hovertemplate=(
                                    f"<b>{row['Asset / Portfolio']} ({row['Ticker']})</b><br>"
                                    f"Ann. Return: {row['Ann. Return']:.2%}<br>"
                                    f"Ann. Volatility: {row['Ann. Volatility']:.2%}<br>"
                                    f"Sharpe: {row['Sharpe Ratio']:.2f}<extra></extra>"
                                ),
                            )
                        )

                    fig_scat.add_trace(
                        go.Scatter(
                            x=[port_row["Ann. Volatility"] * 100.0],
                            y=[port_row["Ann. Return"] * 100.0],
                            mode="markers+text",
                            text=["★ PORTFOLIO"],
                            textposition="top center",
                            textfont=dict(color="#38BDF8", size=11.5),
                            name=f"★ {len(tickers)}-Stock Portfolio",
                            marker=dict(
                                size=20,
                                symbol="star",
                                color="#38BDF8",
                                line=dict(color="#38BDF8", width=2),
                            ),
                            hovertemplate=(
                                f"<b>★ {len(tickers)}-Stock Portfolio</b><br>"
                                f"Ann. Return: {port_row['Ann. Return']:.2%}<br>"
                                f"Ann. Volatility: {port_row['Ann. Volatility']:.2%}<br>"
                                f"Sharpe: {port_row['Sharpe Ratio']:.2f}<extra></extra>"
                            ),
                        )
                    )
                    apply_chart_theme(
                        fig_scat,
                        height=390,
                        xaxis_title="Annualized Volatility (%)",
                        yaxis_title="Annualized Return (%)",
                        hovermode="closest",
                    )
                    fig_scat.update_xaxes(ticksuffix="%")
                    fig_scat.update_yaxes(ticksuffix="%", side="right")
                    fig_scat.update_layout(showlegend=False)
                    st.plotly_chart(fig_scat, use_container_width=True, theme=None)

            # Full Cross-Asset Scorecard Table & CSV Export
            with st.container(border=True):
                panel_header(f"Cross-Asset Comparison Scorecard ({active_ac_tf})", "SCORECARD")
                ac_display = pd.DataFrame(
                    {
                        "Rank": ac_df["Rank"],
                        "Asset / Portfolio": ac_df["Asset / Portfolio"],
                        "Ticker": ac_df["Ticker"],
                        "Category": ac_df["Category"],
                        f"{active_ac_tf} Return": ac_df["Total Return"] * 100.0,
                        "Ann. Return": ac_df["Ann. Return"] * 100.0,
                        "Ann. Volatility": ac_df["Ann. Volatility"] * 100.0,
                        "Sharpe Ratio": ac_df["Sharpe Ratio"],
                        "Max Drawdown": ac_df["Max Drawdown"] * 100.0,
                        "Corr to Port": ac_df["Corr to Portfolio"],
                        "Port - Asset": ac_df["Port - Asset"] * 100.0,
                    }
                )
                report_ac_df = pd.DataFrame(
                    {
                        "Rank": ac_df["Rank"],
                        "Asset / Portfolio": ac_df["Asset / Portfolio"],
                        "Ticker": ac_df["Ticker"],
                        "Category": ac_df["Category"],
                        f"{active_ac_tf} Return": ac_df["Total Return"].map("{:.2%}".format),
                        "Ann. Volatility": ac_df["Ann. Volatility"].map("{:.2%}".format),
                        "Sharpe Ratio": ac_df["Sharpe Ratio"].map("{:.2f}".format),
                        "Max Drawdown": ac_df["Max Drawdown"].map("{:.2%}".format),
                        "Corr to Port": ac_df["Corr to Portfolio"].map("{:+.2f}".format),
                        "Port - Asset": ac_df["Port - Asset"].map("{:+.2%}".format),
                    }
                )
                render_blue_table(
                    ac_display,
                    col_renames={"Rank": "#"},
                    formatters={
                        "Rank": "%d",
                        f"{active_ac_tf} Return": "%+.2f%%",
                        "Ann. Return": "%+.2f%%",
                        "Ann. Volatility": "%.2f%%",
                        "Sharpe Ratio": "%.2f",
                        "Max Drawdown": "%.2f%%",
                        "Corr to Port": "%+.2f",
                        "Port - Asset": "%+.2f%%",
                    },
                    max_height=420,
                )
                st.download_button(
                    "⬇️ Export Asset Class Comparison (CSV)",
                    data=report_ac_df.to_csv(index=False).encode("utf-8"),
                    file_name="portfolio_vs_asset_classes.csv",
                    mime="text/csv",
                )

            # Dynamic Cross-Asset Analyst Brief
            div_sentence = ""
            if best_div_row is not None:
                div_sentence = (
                    f" For portfolio diversification, {best_div_row['Asset / Portfolio']} ({best_div_row['Ticker']}) "
                    f"showed the lowest correlation with your holdings at {best_div_row['Corr to Portfolio']:+.2f}."
                )
            report_ac_text = (
                f"Over the {active_ac_tf} window, your {len(tickers)}-stock portfolio ranked #{port_rank} out of "
                f"{total_entries} benchmarks with a {port_row['Total Return']:.2%} total return, outperforming "
                f"{beat_count} of {len(only_assets)} major asset classes (average asset class return: {avg_asset_ret:.2%}). "
                f"The top-performing external asset class was {best_asset['Asset / Portfolio']} ({best_asset['Ticker']}) "
                f"at {best_asset['Total Return']:.2%}.{div_sentence}"
            )
            with st.container(border=True):
                panel_header("Cross-Asset Takeaways", "ANALYST BRIEF")
                st.markdown(
                    f"""
                    <div class="analyst-box">
                        Over the <strong>{active_ac_tf}</strong> window, your <strong>{len(tickers)}-stock portfolio</strong>
                        ranked <strong>#{port_rank} of {total_entries}</strong> with a
                        <strong>{port_row['Total Return']:.2%}</strong> return, beating
                        <strong>{beat_count} of {len(only_assets)}</strong> asset classes (asset class average:
                        <strong>{avg_asset_ret:.2%}</strong>). The strongest external asset class was
                        <strong>{best_asset['Asset / Portfolio']} ({best_asset['Ticker']})</strong> at
                        <strong>{best_asset['Total Return']:.2%}</strong>.{div_sentence}
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

            st.session_state.report_cache["ac_df"] = report_ac_df
            st.session_state.report_cache["ac_text"] = report_ac_text

            # Cross-Asset Fund Profiles & Holdings Statements / 10-K Reference inside Asset Classes tab
            with st.expander("📑 View Portfolio Holdings Latest Financial Statements & 10-K Filings", expanded=False):
                render_portfolio_statements_hub(tickers, key_prefix="ac")

# ==============================================================================
# TAB 4: PORTFOLIO-WIDE SIGNAL SCREENER & MARKET SHOCK SIMULATOR
# ==============================================================================
elif active_nav == "screener":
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
                s_close = price_data_full[sym].dropna()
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
                render_blue_table(
                    scr_df,
                    col_renames={"1D Change": "1D Chg", "20D Ann. Vol": "20D Vol"},
                    progress_cols={"Weight": "%.1f%%"},
                    formatters={
                        "Price": "$%.2f",
                        "1D Change": "%+.2f%%",
                        "14D RSI": "%.2f",
                        "20D Ann. Vol": "%.2f%%",
                    },
                    max_height=340,
                )

                # Quick-Inspect Buttons
                st.caption("Click any holding below to jump straight to its Summary Overview, Income Statement & 10-K:")
                jump_cols = st.columns(len(tickers))
                for i, sym in enumerate(tickers):
                    jump_cols[i].button(
                        f"📋 Overview {sym}",
                        key=f"scr_inspect_{sym}",
                        on_click=select_ticker,
                        args=(sym, False, "overview"),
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

            bench_var = float(benchmark_rets_full.var())
            stock_betas = {
                t: float(stock_rets_full[t].cov(benchmark_rets_full) / bench_var) if bench_var > 0 else 1.0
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
                render_blue_table(
                    shock_df,
                    formatters={
                        "Weight (%)": "%.1f%%",
                        "Historical Beta": "%.2f",
                        "Est. Stock Move (%)": "%+.2f%%",
                        "Est. Dollar P&L ($)": lambda v: f"${v:+,.0f}",
                    },
                    max_height=320,
                )

        # Persist formatted Screener & Stress tables for Full Workstation Executive Report
        if screener_rows:
            st.session_state.report_cache["scr_df"] = pd.DataFrame(
                [
                    {
                        "Ticker": r["Ticker"],
                        "Weight": f"{r['Weight']:.1f}%",
                        "Price": f"${r['Price']:,.2f}",
                        "1D Chg": f"{r['1D Change']:+.2f}%",
                        "Trend": r["Trend"],
                        "14D RSI": f"{r['14D RSI']:.2f} ({r['RSI State']})",
                        "20D Vol": f"{r['20D Ann. Vol']:.2f}% ({r['Vol State']})",
                        "Signal": r["Signal"],
                    }
                    for r in screener_rows
                ]
            )
        st.session_state.report_cache["stress_df"] = pd.DataFrame(
            [
                {
                    "Ticker": r["Ticker"],
                    "Weight": f"{r['Weight (%)']:.1f}%",
                    "Historical Beta": f"{r['Historical Beta']:.2f}",
                    "Est. Stock Move": f"{r['Est. Stock Move (%)']:+.2f}%",
                    "Est. Dollar P&L": f"${r['Est. Dollar P&L ($)']:+,.0f}",
                }
                for r in shock_rows
            ]
        )
        st.session_state.report_cache["stress_summary"] = (
            f"Simulated {benchmark_ticker} shock of {shock_pct:+.1f}% implies a portfolio move of "
            f"{total_port_pct:+.2f}% (${total_dollar_pnl:+,.0f}), bringing a ${starting_capital:,.0f} "
            f"portfolio to ${stressed_value:,.0f} (Portfolio Beta: {ext_risk['beta']:.2f})."
        )

        # Portfolio Holdings Latest Financial Statements & 10-K Hub inside Screener tab
        render_portfolio_statements_hub(tickers, key_prefix="scr")


# ==============================================================================
# TAB 5: PULSE AI — INTERACTIVE FINANCIAL & PORTFOLIO COPILOT
# ==============================================================================
elif active_nav == "pulse_ai":
    active_provider = st.session_state.get("pulse_ai_provider", "Built-in PULSE Quant Engine (No API Key)")
    has_live_llm = ("Built-in" not in active_provider) and bool(st.session_state.get("pulse_ai_api_key", "").strip())
    mode_badge = f"● LIVE LLM · {active_provider.split(' ')[0].upper()}" if has_live_llm else "● LIVE QUANT ENGINE · NO KEY NEEDED"

    st.markdown(
        f"""
        <div class="pulse-ai-banner">
            <div>
                <div class="pulse-ai-title">🤖 <span>PULSE AI</span> · Live Equity &amp; Portfolio Copilot</div>
                <div class="pulse-ai-sub">
                    Connected live to <strong>{html.escape(stock_ticker or 'NVDA')}</strong>, your active portfolio,
                    benchmark <strong>{html.escape(benchmark_ticker or 'SPY')}</strong>, Yahoo Finance, and SEC EDGAR.
                </div>
            </div>
            <div>
                <span class="pulse-ai-pill">{html.escape(mode_badge)}</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Top controls: Quick Settings (optional Gemini / OpenAI key) + Clear Chat
    ai_cfg_col, ai_clr_col = st.columns([4.4, 1.0])
    with ai_cfg_col:
        with st.expander("⚙️ PULSE AI Engine Settings (Optional: Connect Gemini or OpenAI API Key)", expanded=False):
            st.caption(
                "PULSE AI works immediately out-of-the-box using live BisonPulse market, portfolio, regression, and SEC EDGAR data. "
                "Optionally connect a Google Gemini or OpenAI API key for open-ended LLM reasoning grounded in your live workstation data."
            )
            p_opts = [
                "Built-in PULSE Quant Engine (No API Key)",
                "Google Gemini API (Live LLM + BisonPulse Data)",
                "OpenAI API (Live LLM + BisonPulse Data)",
            ]
            cur_idx = p_opts.index(active_provider) if active_provider in p_opts else 0
            c_eng, c_mod, c_key = st.columns([1.6, 1.1, 1.5])
            sel_prov = c_eng.selectbox("AI Engine Mode", p_opts, index=cur_idx, key="pulse_ai_prov_sel")
            st.session_state.pulse_ai_provider = sel_prov
            if "Gemini" in sel_prov:
                default_m = "gemini-3.8-flash"
                m_choices = ["gemini-3.8-flash", "gemini-4-neon", "gemini-4-carbon", "gemini-2.5-flash"]
                sel_model = c_mod.selectbox("Model", m_choices, index=0, key="pulse_ai_gem_model")
            elif "OpenAI" in sel_prov:
                default_m = "gpt-4o-mini"
                m_choices = ["gpt-4o-mini", "gpt-4.1-mini", "gpt-4o"]
                sel_model = c_mod.selectbox("Model", m_choices, index=0, key="pulse_ai_oai_model")
            else:
                sel_model = "pulse-quant-v1"
                c_mod.text_input("Engine", value="Live Quant v1", disabled=True, key="pulse_ai_builtin_lbl")
            st.session_state.pulse_ai_model = sel_model

            if "Built-in" not in sel_prov:
                entered_key = c_key.text_input(
                    "API Key (session only)",
                    value=st.session_state.get("pulse_ai_api_key", ""),
                    type="password",
                    placeholder="Paste API key...",
                    key="pulse_ai_key_input",
                )
                st.session_state.pulse_ai_api_key = entered_key.strip()
            else:
                c_key.markdown("<div style='padding-top:1.75rem; font-size:0.78rem; color:#34D399;'>✓ Ready — zero API key required</div>", unsafe_allow_html=True)

    with ai_clr_col:
        if st.button("🗑️ Clear Chat", key="pulse_ai_clear_btn", use_container_width=True):
            st.session_state.pulse_ai_messages = [st.session_state.pulse_ai_messages[0]]
            st.session_state.pulse_ai_pending_prompt = None
            st.rerun()

    # Clickable Starter Prompt Chips tailored to active focus ticker & portfolio
    _ai_sym = stock_ticker or "NVDA"
    _ai_bench = benchmark_ticker or "SPY"
    quick_prompts = [
        (f"📈 Analyze {_ai_sym} Signal", f"Analyze {_ai_sym} technicals, RSI, moving averages, and Buy/Hold/Sell signal"),
        (f"💼 Portfolio vs {_ai_bench}", f"How is my portfolio performing vs {_ai_bench} and what is its Beta and Alpha?"),
        (f"⚖️ Optimize Weights", "Show my Max Sharpe and Lowest Variance optimal portfolio weights"),
        (f"⚡ Crash Stress Test", f"What happens to my portfolio if {_ai_bench} drops 15%?"),
        (f"📑 {_ai_sym} Financials & 10-K", f"Summarize {_ai_sym} financials, valuation, and latest 10-K filing"),
        (f"🔍 Compare {_ai_sym} vs AAPL", f"Compare {_ai_sym} vs AAPL vs MSFT"),
    ]
    st.caption("Quick questions — click any prompt or type your own below:")
    qp_cols = st.columns(3)
    for idx_q, (lbl_q, prompt_q) in enumerate(quick_prompts):
        if qp_cols[idx_q % 3].button(lbl_q, key=f"pulse_ai_qp_{idx_q}", use_container_width=True):
            st.session_state.pulse_ai_pending_prompt = prompt_q
            st.rerun()

    st.markdown("<div style='height:0.35rem;'></div>", unsafe_allow_html=True)

    # Render conversation history
    for msg in st.session_state.pulse_ai_messages:
        role = msg.get("role", "assistant")
        avatar_icon = "🤖" if role == "assistant" else "🧑‍💻"
        with st.chat_message(role, avatar=avatar_icon):
            if role == "assistant" and msg.get("badge"):
                st.markdown(
                    f"<span class='pulse-ai-msg-tag'>{html.escape(str(msg['badge']))}</span>",
                    unsafe_allow_html=True,
                )
            st.markdown(msg.get("content", ""))

    # Chat Input Box
    typed_prompt = st.chat_input(f"Ask PULSE AI about {_ai_sym}, your portfolio, any ticker, 10-K filings, or stress tests...")
    incoming_prompt = typed_prompt or st.session_state.pop("pulse_ai_pending_prompt", None)

    if incoming_prompt:
        st.session_state.pulse_ai_messages.append({"role": "user", "content": incoming_prompt})
        with st.chat_message("user", avatar="🧑‍💻"):
            st.markdown(incoming_prompt)

        # Build live portfolio context dictionary for PULSE AI
        p_ctx = {"ready": bool(portfolio_ready)}
        if portfolio_ready:
            p_ctx.update(
                {
                    "tickers": tickers,
                    "weights": weights,
                    "period": portfolio_period,
                    "port": port,
                    "bench": bench,
                    "ext_risk": ext_risk,
                    "portfolio_rets": portfolio_rets,
                    "benchmark_rets": benchmark_rets,
                    "stock_rets_full": stock_rets_full,
                    "benchmark_rets_full": benchmark_rets_full,
                }
            )

        with st.chat_message("assistant", avatar="🤖"):
            with st.spinner("PULSE AI is analyzing live BisonPulse data..."):
                prov_now = st.session_state.get("pulse_ai_provider", "Built-in PULSE Quant Engine (No API Key)")
                api_k_now = st.session_state.get("pulse_ai_api_key", "").strip()
                mod_now = st.session_state.get("pulse_ai_model", "gemini-3.8-flash")

                reply_md = None
                reply_badge = "PULSE AI QUANT ENGINE"

                if "Built-in" not in prov_now and api_k_now:
                    known_tks = ([stock_ticker] if stock_ticker else []) + (tickers if portfolio_ready else [])
                    mentioned_tks = _extract_tickers_from_prompt(incoming_prompt, known_tks, stock_ticker or "NVDA")
                    live_ctx = _build_live_pulse_ai_context(
                        focus_ticker=stock_ticker or "NVDA",
                        benchmark_ticker=benchmark_ticker or DEFAULT_BENCHMARK,
                        risk_free_rate=risk_free_rate,
                        starting_capital=starting_capital,
                        portfolio_ctx=p_ctx,
                        mentioned_tickers=mentioned_tks,
                    )
                    llm_text, llm_err = _call_optional_llm_api(
                        provider=prov_now,
                        api_key=api_k_now,
                        model_name=mod_now,
                        prompt=incoming_prompt,
                        context_text=live_ctx,
                        history=st.session_state.pulse_ai_messages[:-1],
                    )
                    if llm_text:
                        reply_md = llm_text
                        reply_badge = f"PULSE AI · {mod_now.upper()}"
                    else:
                        fb_md, fb_badge = answer_with_pulse_ai_quant_engine(
                            prompt=incoming_prompt,
                            focus_ticker=stock_ticker or "NVDA",
                            benchmark_ticker=benchmark_ticker or DEFAULT_BENCHMARK,
                            risk_free_rate=risk_free_rate,
                            starting_capital=starting_capital,
                            portfolio_ctx=p_ctx,
                        )
                        reply_md = f"> *Live API unavailable ({llm_err}); answered via built-in PULSE Quant Engine.*\n\n{fb_md}"
                        reply_badge = f"{fb_badge} (FALLBACK)"

                if reply_md is None:
                    reply_md, reply_badge = answer_with_pulse_ai_quant_engine(
                        prompt=incoming_prompt,
                        focus_ticker=stock_ticker or "NVDA",
                        benchmark_ticker=benchmark_ticker or DEFAULT_BENCHMARK,
                        risk_free_rate=risk_free_rate,
                        starting_capital=starting_capital,
                        portfolio_ctx=p_ctx,
                    )

                st.markdown(
                    f"<span class='pulse-ai-msg-tag'>{html.escape(reply_badge)}</span>",
                    unsafe_allow_html=True,
                )
                st.markdown(reply_md)

        st.session_state.pulse_ai_messages.append(
            {"role": "assistant", "content": reply_md, "badge": reply_badge}
        )
        st.rerun()

# --- Sidebar One-Click Executive HTML Report Export ---
with st.sidebar:
    with st.expander("📄 Export Executive Report", expanded=True):
        _sb_sym = (stock_ticker or "NVDA").strip().upper()
        company_html_report = build_company_executive_html_report(
            ticker=_sb_sym,
            benchmark_ticker=benchmark_ticker or DEFAULT_BENCHMARK,
            risk_free_rate=risk_free_rate,
            starting_capital=starting_capital,
            generated_at=st.session_state.last_refresh,
        )
        st.download_button(
            f"⬇️ {_sb_sym} Company Report (HTML)",
            data=company_html_report.encode("utf-8"),
            file_name=f"bisonpulse_{_sb_sym.lower()}_executive_report.html",
            mime="text/html",
            key=f"sb_dl_company_report_{_sb_sym}",
            type="primary",
            use_container_width=True,
            help=f"Expanded individual company report for {_sb_sym}: Key Takeaways, Risk Summary, Technical Screener, Stress Test, Fundamentals, Statements & SEC Filings. Open in browser → Ctrl+P to save as PDF.",
        )
        html_report = build_html_report(
            stock_ticker=_sb_sym,
            p1_summary_df=report_p1_df,
            p1_interpretation=report_p1_text or "No single-stock summary available.",
            p2_holdings_df=report_p2_holdings_df,
            p2_comp_df=report_p2_comp_df,
            p2_interpretation=report_p2_text or "No portfolio summary available.",
            generated_at=st.session_state.last_refresh,
            asset_class_df=report_ac_df,
            asset_class_text=report_ac_text,
            screener_df=st.session_state.report_cache.get("scr_df"),
            stress_df=st.session_state.report_cache.get("stress_df"),
            stress_summary=st.session_state.report_cache.get("stress_summary", ""),
        )
        st.download_button(
            "⬇️ Full Workstation Report (HTML)",
            data=html_report.encode("utf-8"),
            file_name=f"bisonpulse_workstation_report_{_sb_sym.lower()}.html",
            mime="text/html",
            key="sb_dl_workstation_report",
            use_container_width=True,
            help="Combined Part 1, Portfolio, Asset Classes & Screener/Stress report. Open in browser → Ctrl+P to save as PDF.",
        )

st.markdown("</div>", unsafe_allow_html=True)

# --- End of app.py ---

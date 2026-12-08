import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
import yfinance as yf
from scipy.optimize import minimize

# --- Page Configuration ---
st.set_page_config(
    page_title="Atlas Quant | Portfolio Analytics & Risk",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

TRADING_DAYS = 252
PALETTE = ["#2563EB", "#0D9488", "#F59E0B", "#7C3AED", "#EF4444", "#0EA5E9", "#10B981", "#EC4899"]
STRATEGY_COLORS = {
    "Equal Weight": "#64748B",
    "Minimum Volatility": "#0D9488",
    "Maximum Sharpe": "#2563EB",
    "Custom Portfolio": "#F59E0B",
}

# --- Custom App CSS ---
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1400px;
        }
        section[data-testid="stSidebar"] {
            border-right: 1px solid #E2E8F0;
        }
        .hero-card {
            background: linear-gradient(135deg, #0F172A 0%, #1E293B 55%, #1E3A8A 100%);
            color: #F8FAFC;
            padding: 1.5rem 1.85rem;
            border-radius: 16px;
            border: 1px solid rgba(148, 163, 184, 0.22);
            box-shadow: 0 10px 25px -10px rgba(15, 23, 42, 0.35);
            margin-bottom: 1.1rem;
        }
        .hero-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 0.75rem;
            margin-bottom: 0.5rem;
        }
        .hero-badge {
            display: inline-flex;
            align-items: center;
            gap: 0.4rem;
            background: rgba(59, 130, 246, 0.2);
            color: #93C5FD;
            border: 1px solid rgba(147, 197, 253, 0.35);
            padding: 0.22rem 0.7rem;
            border-radius: 999px;
            font-size: 0.72rem;
            font-weight: 600;
            letter-spacing: 0.06em;
        }
        .hero-meta {
            font-size: 0.8rem;
            color: #CBD5E1;
            background: rgba(15, 23, 42, 0.45);
            border: 1px solid rgba(148, 163, 184, 0.2);
            padding: 0.28rem 0.75rem;
            border-radius: 999px;
        }
        .hero-card h1 {
            color: #FFFFFF;
            font-size: 1.8rem;
            font-weight: 700;
            margin: 0.1rem 0 0.3rem 0;
            letter-spacing: -0.025em;
        }
        .hero-card p {
            color: #CBD5E1;
            font-size: 0.94rem;
            margin: 0;
            line-height: 1.45;
        }
        div[data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            padding: 0.9rem 1.05rem;
            border-radius: 14px;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        div[data-testid="stMetric"] label {
            color: #475569;
            font-weight: 600;
            font-size: 0.82rem;
        }
        div[data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border-radius: 14px !important;
            border-color: #E2E8F0 !important;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.45rem;
            background-color: #E2E8F0;
            padding: 0.3rem;
            border-radius: 12px;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 9px;
            padding: 0.5rem 1rem;
            font-weight: 600;
            color: #475569;
            border: none;
        }
        .stTabs [aria-selected="true"] {
            background-color: #FFFFFF !important;
            color: #0F172A !important;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.08);
        }
    </style>
    """,
    unsafe_allow_html=True,
)


def apply_plotly_theme(fig, height=420, yaxis_title="", xaxis_title="", hovermode="x unified"):
    fig.update_layout(
        height=height,
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=12, color="#1E293B"),
        margin=dict(l=16, r=16, t=34, b=16),
        hovermode=hovermode,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(255,255,255,0.75)",
        ),
        xaxis=dict(
            title=xaxis_title,
            showgrid=False,
            linecolor="#CBD5E1",
            zeroline=False,
        ),
        yaxis=dict(
            title=yaxis_title,
            gridcolor="#F1F5F9",
            linecolor="#CBD5E1",
            zeroline=False,
        ),
    )
    return fig


def add_range_buttons(fig):
    fig.update_xaxes(
        rangeselector=dict(
            buttons=[
                dict(count=6, label="6M", step="month", stepmode="backward"),
                dict(count=1, label="1Y", step="year", stepmode="backward"),
                dict(count=3, label="3Y", step="year", stepmode="backward"),
                dict(step="year", stepmode="todate", label="YTD"),
                dict(step="all", label="ALL"),
            ],
            bgcolor="#F1F5F9",
            activecolor="#DBEAFE",
            font=dict(size=11, color="#1E293B"),
        )
    )
    return fig


# --- Sidebar Controls ---
PRESETS = {
    "Core Multi-Asset ETFs": "SPY, QQQ, IWM, TLT, GLD",
    "All-Weather Classic": "VTI, TLT, IEF, GLD, DBC",
    "Tech & Quality Growth": "QQQ, VUG, MSFT, NVDA, TLT, GLD",
    "Global Diversified": "VTI, VXUS, BND, VNQ, GLD",
    "Custom Tickers": None,
}

with st.sidebar:
    st.markdown("### ⚡ Atlas Quant")
    st.caption("Configure your asset universe, risk parameters, and optimizer constraints.")

    preset_choice = st.selectbox("Universe Preset", list(PRESETS.keys()))
    default_tickers = PRESETS[preset_choice] if PRESETS[preset_choice] else "SPY, QQQ, IWM, TLT, GLD"

    tickers_input = st.text_input(
        "Asset Tickers (comma-separated)",
        value=default_tickers,
        help="Enter 2 or more Yahoo Finance ticker symbols.",
    )
    tickers = list(dict.fromkeys(t.strip().upper() for t in tickers_input.split(",") if t.strip()))

    st.divider()
    st.markdown("#### 📅 Sample & Backtest Window")
    col_d1, col_d2 = st.columns(2)
    start_date = col_d1.date_input("Start", value=pd.to_datetime("2020-01-01"))
    end_date = col_d2.date_input("End", value=pd.to_datetime("2026-01-01"))
    split_date = st.date_input(
        "Out-of-Sample Split Date",
        value=pd.to_datetime("2024-01-01"),
        min_value=start_date,
        max_value=end_date,
    )

    st.divider()
    st.markdown("#### 🎛️ Portfolio & Optimizer Settings")
    initial_value = st.number_input(
        "Portfolio Capital ($)",
        min_value=1_000,
        max_value=50_000_000,
        value=100_000,
        step=10_000,
    )
    risk_free_rate = (
        st.slider("Annual Risk-Free Rate (%)", min_value=0.0, max_value=10.0, value=4.0, step=0.25)
        / 100.0
    )

    min_cap_pct = int(np.ceil(100.0 / max(len(tickers), 2)))
    max_weight_pct = st.slider(
        "Max Weight per Asset (%)",
        min_value=min_cap_pct,
        max_value=100,
        value=100,
        step=5,
        help="Cap single-asset concentration in optimized portfolios.",
    )
    max_weight = max_weight_pct / 100.0

    with st.expander("Advanced Simulation Settings"):
        n_random = st.slider("Monte Carlo Portfolios", min_value=500, max_value=6000, value=2500, step=500)
        rolling_window = st.slider("Rolling Risk Window (Days)", min_value=21, max_value=252, value=63, step=21)

# --- Input Validation ---
if len(tickers) < 2:
    st.error("Please enter at least **2** unique ticker symbols in the sidebar.")
    st.stop()

if pd.to_datetime(start_date) >= pd.to_datetime(end_date):
    st.error("Start date must be earlier than end date.")
    st.stop()


# --- Data Loading ---
@st.cache_data(ttl=3600, show_spinner=False)
def load_prices(ticker_list, start, end):
    raw = yf.download(
        ticker_list,
        start=str(start),
        end=str(end),
        auto_adjust=True,
        progress=False,
        threads=False,
        multi_level_index=True,
    )
    if raw is None or raw.empty:
        return pd.DataFrame()

    if isinstance(raw.columns, pd.MultiIndex):
        prices_df = raw["Close"].copy()
    else:
        prices_df = raw[["Close"]].copy()
        prices_df.columns = ticker_list[:1]

    prices_df = prices_df.reindex(columns=ticker_list).dropna(how="any")
    return prices_df


with st.spinner("Loading adjusted market data from Yahoo Finance..."):
    prices = load_prices(tickers, start_date, end_date)

if prices.empty:
    st.error("No price data returned for these tickers and date range. Check symbols and retry.")
    st.stop()

# --- Core Quantitative Calculations ---
returns = prices.pct_change().dropna()
mu = returns.mean() * TRADING_DAYS
cov = returns.cov() * TRADING_DAYS
vol = returns.std() * np.sqrt(TRADING_DAYS)

n = len(tickers)
w_equal = np.repeat(1.0 / n, n)
bounds = [(0.0, max_weight)] * n
budget = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}


def portfolio_stats(weights, expected_returns=mu, covariance=cov, rf=risk_free_rate):
    weights = np.asarray(weights, dtype=float)
    expected = float(weights @ np.asarray(expected_returns))
    volatility = float(np.sqrt(weights @ np.asarray(covariance) @ weights))
    sharpe = (expected - rf) / volatility if volatility > 0 else np.nan
    return expected, volatility, sharpe


def risk_contributions(weights, covariance=cov):
    w = np.asarray(weights, dtype=float)
    cov_arr = np.asarray(covariance, dtype=float)
    port_var = float(w @ cov_arr @ w)
    if port_var <= 0:
        return np.zeros_like(w)
    marginal = cov_arr @ w
    return (w * marginal) / port_var


def optimize_portfolios(exp_ret, cov_mat, rf, weight_bounds):
    n_assets = len(exp_ret)
    w0 = np.repeat(1.0 / n_assets, n_assets)
    cons = [{"type": "eq", "fun": lambda w: np.sum(w) - 1.0}]

    res_min = minimize(
        lambda w: portfolio_stats(w, exp_ret, cov_mat, rf)[1],
        w0,
        method="SLSQP",
        bounds=weight_bounds,
        constraints=cons,
        options={"ftol": 1e-11, "maxiter": 2000},
    )
    res_sharpe = minimize(
        lambda w: -portfolio_stats(w, exp_ret, cov_mat, rf)[2],
        w0,
        method="SLSQP",
        bounds=weight_bounds,
        constraints=cons,
        options={"ftol": 1e-11, "maxiter": 2000},
    )
    res_max_ret = minimize(
        lambda w: -float(w @ np.asarray(exp_ret)),
        w0,
        method="SLSQP",
        bounds=weight_bounds,
        constraints=cons,
        options={"ftol": 1e-11, "maxiter": 2000},
    )
    return res_min, res_sharpe, res_max_ret


min_vol_res, max_sharpe_res, max_ret_res = optimize_portfolios(mu, cov, risk_free_rate, bounds)

if not (min_vol_res.success and max_sharpe_res.success):
    st.error("Optimization did not converge. Try relaxing the max weight cap or adjusting the ticker universe.")
    st.stop()

w_min = min_vol_res.x
w_sharpe = max_sharpe_res.x
max_feasible_ret = float(max_ret_res.x @ mu) if max_ret_res.success else float(mu.max())


def realized_metrics(daily_returns, port_value=initial_value, rf=risk_free_rate):
    r = pd.Series(daily_returns).dropna()
    daily_target = (1.0 + rf) ** (1.0 / TRADING_DAYS) - 1.0
    mean_ann = float(r.mean() * TRADING_DAYS)
    cagr = float((1.0 + r).prod() ** (TRADING_DAYS / len(r)) - 1.0) if len(r) > 0 else np.nan
    volatility = float(r.std(ddof=1) * np.sqrt(TRADING_DAYS))
    sharpe = (mean_ann - rf) / volatility if volatility > 0 else np.nan

    downside_dev = float(np.sqrt(np.mean(np.minimum(r - daily_target, 0.0) ** 2)) * np.sqrt(TRADING_DAYS))
    sortino = (mean_ann - rf) / downside_dev if downside_dev > 0 else np.nan

    q05 = float(np.quantile(r, 0.05))
    var_95 = -q05
    tail = r[r <= q05]
    es_95 = float(-tail.mean()) if len(tail) > 0 else var_95

    wealth_series = (1.0 + r).cumprod()
    wealth_series = pd.concat([pd.Series([1.0]), wealth_series.reset_index(drop=True)], ignore_index=True)
    max_dd = float((wealth_series / wealth_series.cummax() - 1.0).min())
    calmar = cagr / abs(max_dd) if max_dd < 0 else np.nan

    return pd.Series(
        {
            "CAGR": cagr,
            "Annual Mean Return": mean_ann,
            "Annual Volatility": volatility,
            "Sharpe Ratio": sharpe,
            "Sortino Ratio": sortino,
            "Calmar Ratio": calmar,
            "Daily VaR 95%": var_95,
            "Daily ES 95%": es_95,
            "Daily VaR 95% ($)": var_95 * port_value,
            "Max Drawdown": max_dd,
        }
    )


portfolios = {
    "Equal Weight": w_equal,
    "Minimum Volatility": w_min,
    "Maximum Sharpe": w_sharpe,
}
all_daily = pd.DataFrame({name: returns @ w for name, w in portfolios.items()})
metrics_df = pd.DataFrame({name: realized_metrics(all_daily[name]) for name in portfolios}).T

# --- Hero Banner ---
st.markdown(
    f"""
    <div class="hero-card">
        <div class="hero-top">
            <span class="hero-badge">● LIVE QUANTITATIVE ENGINE</span>
            <span class="hero-meta">{prices.index.min().date()} → {prices.index.max().date()} &nbsp;|&nbsp; {len(prices):,} Trading Days &nbsp;|&nbsp; Max Cap: {max_weight_pct}%</span>
        </div>
        <h1>Portfolio Analytics &amp; Risk Studio</h1>
        <p>
            Interactive Markowitz optimization, risk-contribution diagnostics, tail-risk analytics (VaR &amp; CVaR),
            and out-of-sample walk-forward evaluation across <strong>{", ".join(tickers)}</strong>.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

if len(prices) < TRADING_DAYS:
    st.warning(f"Only **{len(prices)}** overlapping trading days found (fewer than 252). Metrics may be noisy.")

# --- Interactive KPI Bar ---
ctrl_col1, ctrl_col2 = st.columns([1.4, 2.6])
with ctrl_col1:
    spotlight = st.segmented_control(
        "Spotlight Strategy (KPI deltas vs. Equal Weight)",
        options=["Maximum Sharpe", "Minimum Volatility", "Equal Weight"],
        default="Maximum Sharpe",
    ) or "Maximum Sharpe"

spot_m = metrics_df.loc[spotlight]
eq_m = metrics_df.loc["Equal Weight"]
show_delta = spotlight != "Equal Weight"

k1, k2, k3, k4, k5 = st.columns(5)
k1.metric(
    "CAGR",
    f"{spot_m['CAGR']:.2%}",
    delta=f"{(spot_m['CAGR'] - eq_m['CAGR']):+.2%}" if show_delta else None,
)
k2.metric(
    "Annual Volatility",
    f"{spot_m['Annual Volatility']:.2%}",
    delta=f"{(spot_m['Annual Volatility'] - eq_m['Annual Volatility']):+.2%}" if show_delta else None,
    delta_color="inverse",
)
k3.metric(
    "Sharpe Ratio",
    f"{spot_m['Sharpe Ratio']:.2f}",
    delta=f"{(spot_m['Sharpe Ratio'] - eq_m['Sharpe Ratio']):+.2f}" if show_delta else None,
)
k4.metric(
    "Max Drawdown",
    f"{spot_m['Max Drawdown']:.2%}",
    delta=f"{(spot_m['Max Drawdown'] - eq_m['Max Drawdown']):+.2%}" if show_delta else None,
)
k5.metric(
    "1-Day 95% VaR",
    f"${spot_m['Daily VaR 95% ($)']:,.0f}",
    delta=f"${(spot_m['Daily VaR 95% ($)'] - eq_m['Daily VaR 95% ($)']):+,.0f}" if show_delta else None,
    delta_color="inverse",
)

st.markdown("")

# --- Main Navigation Tabs ---
tab1, tab2, tab3, tab4, tab5 = st.tabs(
    [
        "📈 Market & Correlations",
        "🎯 Efficient Frontier",
        "🛡️ Risk & Drawdowns",
        "🧪 Out-of-Sample Test",
        "🎛️ Custom Sandbox",
    ]
)

# ==============================================================================
# TAB 1: MARKET & CORRELATIONS
# ==============================================================================
with tab1:
    with st.container(border=True):
        st.markdown("#### Indexed Asset Performance (Base = 100)")
        indexed_prices = prices / prices.iloc[0] * 100.0
        fig_idx = go.Figure()
        for i, col in enumerate(indexed_prices.columns):
            fig_idx.add_trace(
                go.Scatter(
                    x=indexed_prices.index,
                    y=indexed_prices[col],
                    mode="lines",
                    name=col,
                    line=dict(width=2.2, color=PALETTE[i % len(PALETTE)]),
                    hovertemplate=f"<b>{col}</b>: %{{y:.1f}}<extra></extra>",
                )
            )
        apply_plotly_theme(fig_idx, height=400, yaxis_title="Indexed Value (Start = 100)")
        add_range_buttons(fig_idx)
        st.plotly_chart(fig_idx, use_container_width=True)

    c1, c2 = st.columns([1.05, 1.15], gap="medium")
    with c1:
        with st.container(border=True):
            st.markdown("#### Asset Risk / Return Scorecard")
            asset_cagr = (prices.iloc[-1] / prices.iloc[0]) ** (TRADING_DAYS / len(returns)) - 1.0
            asset_sharpe = (mu - risk_free_rate) / vol.replace(0, np.nan)
            scorecard = pd.DataFrame(
                {
                    "Ticker": tickers,
                    "CAGR": asset_cagr.values * 100,
                    "Ann. Mean": mu.values * 100,
                    "Volatility": vol.values * 100,
                    "Sharpe": asset_sharpe.values,
                }
            )
            st.dataframe(
                scorecard,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Ticker": st.column_config.TextColumn("Asset"),
                    "CAGR": st.column_config.NumberColumn("CAGR", format="%.2f%%"),
                    "Ann. Mean": st.column_config.NumberColumn("Ann. Mean", format="%.2f%%"),
                    "Volatility": st.column_config.NumberColumn("Volatility", format="%.2f%%"),
                    "Sharpe": st.column_config.NumberColumn("Sharpe", format="%.2f"),
                },
            )

            st.markdown("#### Two-Asset Diversification Curve")
            st.caption("50/50 portfolio volatility when both assets have 20% standalone volatility.")
            rho = np.linspace(-1, 1, 150)
            port_sigma = np.sqrt(0.5**2 * 0.2**2 + 0.5**2 * 0.2**2 + 2 * 0.5 * 0.5 * 0.2 * 0.2 * rho) * 100
            fig_div = go.Figure()
            fig_div.add_trace(
                go.Scatter(
                    x=rho,
                    y=port_sigma,
                    mode="lines",
                    name="50/50 Portfolio Vol",
                    line=dict(color="#2563EB", width=2.6),
                    fill="tonexty",
                    hovertemplate="Correlation: %{x:.2f}<br>Portfolio Vol: %{y:.2f}%<extra></extra>",
                )
            )
            fig_div.add_hline(
                y=20.0,
                line_dash="dot",
                line_color="#64748B",
                annotation_text="Undiversified (20%)",
                annotation_position="bottom right",
            )
            apply_plotly_theme(
                fig_div,
                height=250,
                xaxis_title="Pairwise Correlation (ρ)",
                yaxis_title="Annual Volatility (%)",
                hovermode="closest",
            )
            fig_div.update_layout(showlegend=False)
            st.plotly_chart(fig_div, use_container_width=True)

    with c2:
        with st.container(border=True):
            st.markdown("#### Historical Daily Return Correlation Matrix")
            corr = returns.corr()
            fig_corr = px.imshow(
                corr,
                text_auto=".2f",
                color_continuous_scale="RdBu_r",
                zmin=-1,
                zmax=1,
                aspect="auto",
            )
            apply_plotly_theme(fig_corr, height=540, hovermode="closest")
            fig_corr.update_traces(
                hovertemplate="<b>%{x} vs %{y}</b><br>Correlation: %{z:.2f}<extra></extra>"
            )
            fig_corr.update_coloraxes(colorbar_title="Corr")
            st.plotly_chart(fig_corr, use_container_width=True)

# ==============================================================================
# TAB 2: EFFICIENT FRONTIER
# ==============================================================================
with tab2:
    # Generate feasible Monte Carlo portfolios respecting max_weight
    rng = np.random.default_rng(42)
    feasible_draws = []
    collected = 0
    for _ in range(8):
        batch = rng.dirichlet(np.ones(n), size=max(n_random, 2000))
        valid = batch[batch.max(axis=1) <= max_weight + 1e-9]
        if len(valid) > 0:
            feasible_draws.append(valid)
            collected += len(valid)
        if collected >= n_random:
            break

    w_rand = np.vstack(feasible_draws)[:n_random] if feasible_draws else np.array([w_equal, w_min, w_sharpe])
    rand_stats = np.array([portfolio_stats(w) for w in w_rand])

    # Compute constrained Efficient Frontier
    min_r = portfolio_stats(w_min)[0]
    frontier_pts = []
    if max_feasible_ret > min_r + 1e-6:
        for target in np.linspace(min_r, max_feasible_ret, 55):
            cons = [budget, {"type": "ineq", "fun": lambda w, t=target: float(w @ mu) - t}]
            res = minimize(
                lambda w: float(w @ cov @ w),
                w_min,
                method="SLSQP",
                bounds=bounds,
                constraints=cons,
                options={"ftol": 1e-11, "maxiter": 2000},
            )
            if res.success and float(res.x @ mu) >= target - 1e-5:
                r_f, v_f, s_f = portfolio_stats(res.x)
                frontier_pts.append((r_f, v_f, s_f))

    with st.container(border=True):
        st.markdown("#### Interactive Mean-Variance Efficient Frontier")
        fig_ef = go.Figure()

        fig_ef.add_trace(
            go.Scatter(
                x=rand_stats[:, 1] * 100,
                y=rand_stats[:, 0] * 100,
                mode="markers",
                name="Feasible Portfolios",
                marker=dict(
                    size=6,
                    color=rand_stats[:, 2],
                    colorscale="Viridis",
                    opacity=0.45,
                    colorbar=dict(title="Sharpe", thickness=14),
                ),
                customdata=rand_stats[:, 2],
                hovertemplate="Volatility: %{x:.2f}%<br>Return: %{y:.2f}%<br>Sharpe: %{customdata:.2f}<extra></extra>",
            )
        )

        if frontier_pts:
            f_arr = np.array(frontier_pts)
            fig_ef.add_trace(
                go.Scatter(
                    x=f_arr[:, 1] * 100,
                    y=f_arr[:, 0] * 100,
                    mode="lines",
                    name="Efficient Frontier",
                    line=dict(color="#0F172A", width=3),
                    customdata=f_arr[:, 2],
                    hovertemplate="<b>Efficient Frontier</b><br>Vol: %{x:.2f}%<br>Ret: %{y:.2f}%<br>Sharpe: %{customdata:.2f}<extra></extra>",
                )
            )

        # Individual assets
        fig_ef.add_trace(
            go.Scatter(
                x=vol.values * 100,
                y=mu.values * 100,
                mode="markers+text",
                text=tickers,
                textposition="top center",
                name="Individual Assets",
                marker=dict(size=9, color="#94A3B8", symbol="x", line=dict(width=1.5, color="#334155")),
                hovertemplate="<b>%{text}</b><br>Vol: %{x:.2f}%<br>Ret: %{y:.2f}%<extra></extra>",
            )
        )

        # Key portfolios with exact weights in tooltip
        for label, w, sym in [
            ("Equal Weight", w_equal, "circle"),
            ("Minimum Volatility", w_min, "square"),
            ("Maximum Sharpe", w_sharpe, "diamond"),
        ]:
            r_p, v_p, s_p = portfolio_stats(w)
            w_desc = "<br>".join([f"{t}: {wt:.1%}" for t, wt in zip(tickers, w) if wt >= 0.005])
            fig_ef.add_trace(
                go.Scatter(
                    x=[v_p * 100],
                    y=[r_p * 100],
                    mode="markers",
                    name=label,
                    marker=dict(
                        size=15,
                        color=STRATEGY_COLORS[label],
                        symbol=sym,
                        line=dict(color="#FFFFFF", width=2),
                    ),
                    hovertemplate=(
                        f"<b>{label}</b><br>Return: {r_p:.2%}<br>Volatility: {v_p:.2%}<br>"
                        f"Sharpe: {s_p:.2f}<br>---<br>{w_desc}<extra></extra>"
                    ),
                )
            )

        apply_plotly_theme(
            fig_ef,
            height=480,
            xaxis_title="Estimated Annual Volatility (%)",
            yaxis_title="Estimated Annual Mean Return (%)",
            hovermode="closest",
        )
        st.plotly_chart(fig_ef, use_container_width=True)

    col_a1, col_a2 = st.columns([1.05, 1.15], gap="medium")
    with col_a1:
        with st.container(border=True):
            st.markdown("#### Optimal Portfolio Allocations")
            alloc_df = pd.DataFrame(
                {
                    "Asset": tickers,
                    "Equal Weight": w_equal * 100,
                    "Minimum Volatility": w_min * 100,
                    "Maximum Sharpe": w_sharpe * 100,
                }
            )
            st.dataframe(
                alloc_df,
                hide_index=True,
                use_container_width=True,
                column_config={
                    "Asset": st.column_config.TextColumn("Asset"),
                    "Equal Weight": st.column_config.ProgressColumn("Equal Weight", format="%.1f%%", min_value=0, max_value=100),
                    "Minimum Volatility": st.column_config.ProgressColumn("Min Volatility", format="%.1f%%", min_value=0, max_value=100),
                    "Maximum Sharpe": st.column_config.ProgressColumn("Max Sharpe", format="%.1f%%", min_value=0, max_value=100),
                },
            )
            export_alloc = pd.DataFrame(
                {"Equal Weight": w_equal, "Minimum Volatility": w_min, "Maximum Sharpe": w_sharpe},
                index=tickers,
            )
            st.download_button(
                "⬇️ Export Weights (CSV)",
                data=export_alloc.to_csv().encode("utf-8"),
                file_name="optimal_weights.csv",
                mime="text/csv",
                use_container_width=True,
            )

    with col_a2:
        with st.container(border=True):
            st.markdown("#### Capital Weight vs. Risk Contribution")
            rc_strat = st.selectbox(
                "Inspect Risk Decomposition For:",
                ["Maximum Sharpe", "Minimum Volatility", "Equal Weight"],
                key="rc_select",
            )
            w_sel = portfolios[rc_strat]
            rc_sel = risk_contributions(w_sel)

            fig_rc = go.Figure()
            fig_rc.add_trace(
                go.Bar(
                    x=tickers,
                    y=w_sel * 100,
                    name="Capital Weight (%)",
                    marker_color="#2563EB",
                    hovertemplate="<b>%{x}</b><br>Capital Weight: %{y:.1f}%<extra></extra>",
                )
            )
            fig_rc.add_trace(
                go.Bar(
                    x=tickers,
                    y=rc_sel * 100,
                    name="Share of Portfolio Risk (%)",
                    marker_color="#0D9488",
                    hovertemplate="<b>%{x}</b><br>Risk Contribution: %{y:.1f}%<extra></extra>",
                )
            )
            apply_plotly_theme(fig_rc, height=310, yaxis_title="Share (%)", hovermode="x unified")
            fig_rc.update_layout(barmode="group")
            st.plotly_chart(fig_rc, use_container_width=True)

# ==============================================================================
# TAB 3: RISK & DRAWDOWNS
# ==============================================================================
with tab3:
    with st.container(border=True):
        st.markdown(f"#### Realized Strategy Risk & Return Table (Capital: ${initial_value:,.0f})")
        display_metrics = metrics_df.reset_index().rename(columns={"index": "Strategy"})
        st.dataframe(
            display_metrics,
            hide_index=True,
            use_container_width=True,
            column_config={
                "CAGR": st.column_config.NumberColumn("CAGR", format="%.2f%%") if False else None,
            },
        )
        # Styled percentage dataframe for crisp precision
        styled_tbl = metrics_df.style.format(
            {
                "CAGR": "{:.2%}",
                "Annual Mean Return": "{:.2%}",
                "Annual Volatility": "{:.2%}",
                "Sharpe Ratio": "{:.2f}",
                "Sortino Ratio": "{:.2f}",
                "Calmar Ratio": "{:.2f}",
                "Daily VaR 95%": "{:.2%}",
                "Daily ES 95%": "{:.2%}",
                "Daily VaR 95% ($)": "${:,.0f}",
                "Max Drawdown": "{:.2%}",
            }
        )
        # Replace raw dataframe cleanly with styled version
    # Clean single table render (let's avoid duplicate rendering):

# Re-render Tab 3 cleanly without duplicate table

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st
import yfinance as yf

# --- Page Configuration ---
st.set_page_config(
    page_title="Equity & Portfolio Analytics Studio",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded",
)

PALETTE = ["#2563EB", "#0D9488", "#F59E0B", "#7C3AED", "#EF4444", "#0EA5E9", "#10B981"]

# --- Custom App CSS ---
st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        .block-container {
            padding-top: 1.4rem;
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
            margin-bottom: 1.2rem;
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
        .signal-pill {
            display: inline-block;
            padding: 0.35rem 0.9rem;
            border-radius: 999px;
            font-weight: 700;
            font-size: 0.85rem;
            letter-spacing: 0.04em;
        }
        .signal-buy {
            background: #DCFCE7;
            color: #166534;
            border: 1px solid #86EFAC;
        }
        .signal-sell {
            background: #FEE2E2;
            color: #991B1B;
            border: 1px solid #FCA5A5;
        }
        .signal-hold {
            background: #FEF3C7;
            color: #92400E;
            border: 1px solid #FCD34D;
        }
        .stTabs [data-baseweb="tab-list"] {
            gap: 0.45rem;
            background-color: #E2E8F0;
            padding: 0.3rem;
            border-radius: 12px;
        }
        .stTabs [data-baseweb="tab"] {
            border-radius: 9px;
            padding: 0.5rem 1.15rem;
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


def apply_plotly_theme(fig, height=400, yaxis_title="", xaxis_title="", hovermode="x unified"):
    fig.update_layout(
        height=height,
        template="plotly_white",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family="Inter, sans-serif", size=12, color="#1E293B"),
        margin=dict(l=16, r=28, t=36, b=16),
        hovermode=hovermode,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0,
            bgcolor="rgba(255,255,255,0.8)",
        ),
        xaxis=dict(title=xaxis_title, showgrid=False, linecolor="#CBD5E1", zeroline=False),
        yaxis=dict(title=yaxis_title, gridcolor="#F1F5F9", linecolor="#CBD5E1", zeroline=False),
    )
    return fig


@st.cache_data(ttl=1800, show_spinner=False)
def load_single_stock(ticker, period):
    raw = yf.download(ticker, period=period, interval="1d", auto_adjust=True, progress=False)
    if raw is None or raw.empty:
        return pd.Series(dtype=float)
    close_data = raw["Close"]
    if isinstance(close_data, pd.DataFrame):
        close_data = close_data.iloc[:, 0]
    return close_data.squeeze().dropna()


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
    st.markdown("### ⚡ Analytics Controls")
    st.caption("Customize the single-stock screener and multi-stock portfolio parameters.")

    st.markdown("#### 🔍 Part 1: Single Stock")
    stock_ticker = st.text_input("Stock Ticker", value="NVDA").strip().upper()
    stock_period = st.selectbox("Technical Lookback Period", ["3mo", "6mo", "1y", "2y"], index=1)

    st.divider()
    st.markdown("#### 💼 Part 2: Portfolio & Benchmark")
    benchmark_ticker = st.text_input("Benchmark Ticker", value="SPY").strip().upper()
    portfolio_period = st.selectbox("Portfolio Period", ["6mo", "1y", "2y", "3y"], index=1)
    risk_free_rate = (
        st.slider("Risk-Free Rate (%)", min_value=0.0, max_value=10.0, value=4.0, step=0.25) / 100.0
    )
    starting_capital = st.number_input(
        "Hypothetical Investment ($)",
        min_value=1_000,
        max_value=10_000_000,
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

# --- Hero Header ---
st.markdown(
    f"""
    <div class="hero-card">
        <div class="hero-top">
            <span class="hero-badge">● EQUITY &amp; PORTFOLIO ANALYTICS</span>
            <span class="hero-meta">Focus Stock: {stock_ticker or 'N/A'} ({stock_period}) &nbsp;|&nbsp; Benchmark: {benchmark_ticker or 'SPY'} ({portfolio_period}) &nbsp;|&nbsp; Rf: {risk_free_rate:.1%}</span>
        </div>
        <h1>Stock Technicals &amp; Portfolio Performance Studio</h1>
        <p>
            Interactive single-stock trend, momentum (RSI), volatility, and Buy/Hold/Sell signal analysis alongside
            a custom portfolio performance dashboard benchmarked against <strong>{benchmark_ticker or 'SPY'}</strong>.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Main Navigation Tabs ---
tab1, tab2 = st.tabs(
    [
        "📈 Part 1: Single-Stock Technicals & Signal",
        "💼 Part 2: Portfolio vs. Benchmark Dashboard",
    ]
)

# ==============================================================================
# TAB 1: SINGLE-STOCK TECHNICAL ANALYSIS
# ==============================================================================
with tab1:
    if not stock_ticker:
        st.error("Enter a valid stock ticker in the sidebar.")
    else:
        with st.spinner(f"Loading {stock_period} daily prices for {stock_ticker}..."):
            close = load_single_stock(stock_ticker, stock_period)

        if close.empty or len(close) < 51:
            st.error(
                f"Could not load enough price history for **{stock_ticker}** over `{stock_period}` "
                "(at least 51 trading days are needed for the 50-day moving average)."
            )
        else:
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
                pill_cls = "signal-buy"
            elif trend == "Strong Downtrend" and rsi_status != "Oversold":
                recommendation = "Sell"
                rationale = "Price is trending downward below both moving averages and has not reached oversold territory."
                pill_cls = "signal-sell"
            else:
                recommendation = "Hold"
                rationale = "Signals are mixed, overextended, or carry elevated volatility; wait for a clearer setup."
                pill_cls = "signal-hold"

            # KPI Strip
            k1, k2, k3, k4, k5 = st.columns(5)
            k1.metric(f"{stock_ticker} Price", f"${current_price:,.2f}", delta=f"{day_change_pct:+.2f}% 1D")
            k2.metric("20-Day MA", f"${latest_ma20:,.2f}", delta=f"{((current_price / latest_ma20) - 1):+.1%} vs Price")
            k3.metric("50-Day MA", f"${latest_ma50:,.2f}", delta=trend, delta_color="off")
            k4.metric("14-Day RSI", f"{latest_rsi:.2f}", delta=rsi_status, delta_color="off")
            k5.metric("20D Ann. Volatility", f"{vol_20d_annualized * 100:.2f}%", delta=f"{vol_status} Vol", delta_color="off")

            st.markdown("")

            # Stacked Interactive Price/MA + RSI Chart
            with st.container(border=True):
                hdr_l, hdr_r = st.columns([3.5, 1])
                hdr_l.markdown(f"#### {stock_ticker} — Price, Moving Averages & 14-Day RSI ({trend})")
                hdr_r.markdown(
                    f"<div style='text-align:right;'><span class='signal-pill {pill_cls}'>SIGNAL: {recommendation.upper()}</span></div>",
                    unsafe_allow_html=True,
                )

                fig = make_subplots(
                    rows=2,
                    cols=1,
                    shared_xaxes=True,
                    vertical_spacing=0.07,
                    row_heights=[0.68, 0.32],
                )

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
                        x=close.index,
                        y=ma_bull_top,
                        mode="lines",
                        line=dict(width=0),
                        fill="tonexty",
                        fillcolor="rgba(16, 185, 129, 0.14)",
                        showlegend=False,
                        hoverinfo="skip",
                    ),
                    row=1, col=1,
                )
                fig.add_trace(
                    go.Scatter(x=close.index, y=ma50_valid, mode="lines", line=dict(width=0), showlegend=False, hoverinfo="skip"),
                    row=1, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=close.index,
                        y=ma_bear_bot,
                        mode="lines",
                        line=dict(width=0),
                        fill="tonexty",
                        fillcolor="rgba(239, 68, 68, 0.14)",
                        showlegend=False,
                        hoverinfo="skip",
                    ),
                    row=1, col=1,
                )

                fig.add_trace(
                    go.Scatter(
                        x=close.index,
                        y=close,
                        mode="lines",
                        name="Closing Price",
                        line=dict(color="#1E3A8A", width=2.4),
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
                        line=dict(color="#F59E0B", width=1.9, dash="dash"),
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
                        line=dict(color="#10B981", width=1.9, dash="dashdot"),
                        hovertemplate="<b>50-Day MA</b>: $%{y:,.2f}<extra></extra>",
                    ),
                    row=1, col=1,
                )

                fig.add_trace(
                    go.Scatter(
                        x=[close.index[-1]],
                        y=[current_price],
                        mode="markers+text",
                        text=[f"  ${current_price:,.2f}"],
                        textposition="middle right",
                        textfont=dict(color="#1E3A8A", size=12, family="Inter, sans-serif"),
                        marker=dict(color="#1E3A8A", size=8, line=dict(color="#FFFFFF", width=1.5)),
                        showlegend=False,
                        hoverinfo="skip",
                    ),
                    row=1, col=1,
                )

                fig.add_hrect(y0=70, y1=100, fillcolor="rgba(239, 68, 68, 0.08)", line_width=0, row=2, col=1)
                fig.add_hrect(y0=0, y1=30, fillcolor="rgba(16, 185, 129, 0.08)", line_width=0, row=2, col=1)
                fig.add_hline(y=70, line_dash="dash", line_color="#DC2626", line_width=1.2, row=2, col=1)
                fig.add_hline(y=30, line_dash="dash", line_color="#16A34A", line_width=1.2, row=2, col=1)

                fig.add_trace(
                    go.Scatter(
                        x=rsi_14.index,
                        y=rsi_14,
                        mode="lines",
                        name="14-Day RSI",
                        line=dict(color="#7C3AED", width=2.1),
                        hovertemplate="<b>14-Day RSI</b>: %{y:.2f}<extra></extra>",
                    ),
                    row=2, col=1,
                )
                fig.add_trace(
                    go.Scatter(
                        x=[rsi_14.index[-1]],
                        y=[latest_rsi],
                        mode="markers+text",
                        text=[f"  {latest_rsi:.1f}"],
                        textposition="middle right",
                        textfont=dict(color="#7C3AED", size=12, family="Inter, sans-serif"),
                        marker=dict(color="#7C3AED", size=8, line=dict(color="#FFFFFF", width=1.5)),
                        showlegend=False,
                        hoverinfo="skip",
                    ),
                    row=2, col=1,
                )

                apply_plotly_theme(fig, height=580)
                fig.update_yaxes(title_text="Price ($)", tickprefix="$", tickformat=",.0f", row=1, col=1)
                fig.update_yaxes(
                    title_text="RSI (14)",
                    range=[0, 100],
                    tickvals=[0, 30, 50, 70, 100],
                    gridcolor="#F1F5F9",
                    linecolor="#CBD5E1",
                    zeroline=False,
                    row=2, col=1,
                )
                fig.update_xaxes(showgrid=False, row=1, col=1)
                fig.update_xaxes(showgrid=False, linecolor="#CBD5E1", title_text="Date", row=2, col=1)
                st.plotly_chart(fig, use_container_width=True)

            # Summary Table & Interpretation Card
            c1, c2 = st.columns([1.05, 1.15], gap="medium")
            with c1:
                with st.container(border=True):
                    st.markdown("#### Technical Summary Metrics")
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
                    st.markdown(f"#### Automated Analyst Interpretation — {stock_ticker}")
                    st.markdown(
                        f"<span class='signal-pill {pill_cls}'>RECOMMENDATION: {recommendation.upper()}</span>",
                        unsafe_allow_html=True,
                    )
                    st.markdown("")
                    st.write(
                        f"**{stock_ticker}** is currently in a **{trend}** at **${current_price:,.2f}** "
                        f"(20-day MA: **${latest_ma20:,.2f}**, 50-day MA: **${latest_ma50:,.2f}**). "
                        f"The 14-day RSI is **{latest_rsi:.2f}** (**{rsi_status}**), and 20-day annualized volatility is "
                        f"**{vol_20d_annualized * 100:.2f}%** (**{vol_status}**)."
                    )
                    st.info(f"**Signal Rationale:** {rationale}")

                    st.markdown("##### Signal Rule Framework")
                    st.markdown(
                        """
                        - **Buy:** Strong Uptrend (`Price > 20D MA > 50D MA`), RSI not Overbought (`<= 70`), and Volatility not High (`<= 40%`).
                        - **Sell:** Strong Downtrend (`Price < 20D MA < 50D MA`) and RSI not Oversold (`>= 30`).
                        - **Hold:** Mixed trend alignment, overextended RSI, or elevated volatility.
                        """
                    )

# ==============================================================================
# TAB 2: PORTFOLIO VS. BENCHMARK DASHBOARD
# ==============================================================================
with tab2:
    clean_df = edited_holdings.dropna(subset=["Ticker", "Weight"]).copy()
    clean_df["Ticker"] = clean_df["Ticker"].astype(str).str.strip().str.upper()
    clean_df = clean_df[(clean_df["Ticker"] != "") & (clean_df["Weight"] > 0)]
    clean_df = clean_df.groupby("Ticker", as_index=False, sort=False)["Weight"].sum()

    if clean_df.empty or not benchmark_ticker:
        st.error("Add at least one valid holding with a positive weight and a valid benchmark ticker in the sidebar.")
    else:
        raw_sum = float(clean_df["Weight"].sum())
        if not np.isclose(raw_sum, 1.0, atol=1e-3):
            if auto_normalize:
                clean_df["Weight"] = clean_df["Weight"] / raw_sum
                st.caption(f"Weights summed to {raw_sum:.2f} and were automatically normalized to 100%.")
            else:
                st.error(
                    f"Portfolio weights currently sum to **{raw_sum:.2f}** (must equal **1.00**). "
                    "Adjust weights or enable auto-normalize."
                )
                st.stop()

        weights = pd.Series(clean_df["Weight"].values, index=clean_df["Ticker"].values)
        tickers = list(weights.index)
        download_list = list(dict.fromkeys(tickers + [benchmark_ticker]))

        with st.spinner(f"Loading {portfolio_period} daily prices for portfolio & {benchmark_ticker}..."):
            price_data = load_portfolio_prices(download_list, portfolio_period)

        missing = [t for t in download_list if t not in price_data.columns]
        if price_data.empty or missing:
            st.error(
                f"Could not download complete price history for: "
                f"{', '.join(missing) if missing else 'selected tickers'}."
            )
        else:
            daily_rets = price_data.pct_change().dropna()
            stock_rets = daily_rets[tickers]
            benchmark_rets = daily_rets[benchmark_ticker]
            portfolio_rets = stock_rets.dot(weights)

            port = compute_metrics(portfolio_rets, rf=risk_free_rate)
            bench = compute_metrics(benchmark_rets, rf=risk_free_rate)

            # Top KPI Strip with Deltas vs Benchmark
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
                f"Sharpe Ratio (Rf={risk_free_rate:.1%})",
                f"{port['sharpe']:.2f}",
                delta=f"{(port['sharpe'] - bench['sharpe']):+.2f} vs {benchmark_ticker}",
            )

            st.markdown("")

            # Cumulative Performance Chart: Portfolio vs Benchmark
            with st.container(border=True):
                hdr_l, hdr_r = st.columns([3, 1.3])
                hdr_l.markdown(f"#### Cumulative Growth of ${starting_capital:,.0f} — Portfolio vs. {benchmark_ticker}")
                show_constituents = hdr_r.toggle("Overlay Individual Stocks", value=False)

                port_curve = (1 + portfolio_rets).cumprod() * starting_capital
                bench_curve = (1 + benchmark_rets).cumprod() * starting_capital

                fig_perf = go.Figure()
                fig_perf.add_trace(
                    go.Scatter(
                        x=port_curve.index,
                        y=port_curve,
                        mode="lines",
                        name=f"{len(tickers)}-Stock Portfolio",
                        line=dict(color="#2563EB", width=2.8),
                        hovertemplate="<b>Portfolio</b>: $%{y:,.0f}<extra></extra>",
                    )
                )
                fig_perf.add_trace(
                    go.Scatter(
                        x=bench_curve.index,
                        y=bench_curve,
                        mode="lines",
                        name=f"Benchmark ({benchmark_ticker})",
                        line=dict(color="#64748B", width=2.2, dash="dash"),
                        hovertemplate=f"<b>{benchmark_ticker}</b>: $%{{y:,.0f}}<extra></extra>",
                    )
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
                                opacity=0.55,
                                line=dict(width=1.4, color=PALETTE[(idx + 2) % len(PALETTE)]),
                                hovertemplate=f"<b>{t}</b>: $%{{y:,.0f}}<extra></extra>",
                            )
                        )

                apply_plotly_theme(fig_perf, height=400, yaxis_title="Portfolio Value ($)")
                fig_perf.update_yaxes(tickprefix="$", tickformat=",.0f")
                st.plotly_chart(fig_perf, use_container_width=True)

            # Allocation Donut & Constituent Risk/Return Chart
            v1, v2 = st.columns([1.0, 1.3], gap="medium")
            with v1:
                with st.container(border=True):
                    st.markdown("#### Target Allocation Breakdown")
                    fig_donut = go.Figure(
                        data=[
                            go.Pie(
                                labels=tickers,
                                values=weights.values * 100,
                                hole=0.55,
                                marker=dict(colors=PALETTE[: len(tickers)]),
                                textinfo="label+percent",
                                hovertemplate="<b>%{label}</b><br>Weight: %{value:.1f}%<extra></extra>",
                            )
                        ]
                    )
                    apply_plotly_theme(fig_donut, height=340, hovermode="closest")
                    fig_donut.update_layout(showlegend=False)
                    st.plotly_chart(fig_donut, use_container_width=True)

            with v2:
                with st.container(border=True):
                    st.markdown("#### Holdings Return vs. Annualized Volatility")
                    ind_ret = ((1 + stock_rets).prod() - 1) * 100
                    ind_vol = (stock_rets.std() * np.sqrt(252)) * 100

                    fig_bar = go.Figure()
                    fig_bar.add_trace(
                        go.Bar(
                            x=tickers,
                            y=ind_ret.values,
                            name=f"{portfolio_period.upper()} Return (%)",
                            marker_color="#2563EB",
                            hovertemplate="<b>%{x}</b><br>Return: %{y:.2f}%<extra></extra>",
                        )
                    )
                    fig_bar.add_trace(
                        go.Bar(
                            x=tickers,
                            y=ind_vol.values,
                            name="Ann. Volatility (%)",
                            marker_color="#0D9488",
                            hovertemplate="<b>%{x}</b><br>Volatility: %{y:.2f}%<extra></extra>",
                        )
                    )
                    apply_plotly_theme(fig_bar, height=340, yaxis_title="Percentage (%)")
                    fig_bar.update_layout(barmode="group")
                    fig_bar.update_yaxes(ticksuffix="%")
                    st.plotly_chart(fig_bar, use_container_width=True)

            # Summary Tables
            t1, t2 = st.columns([1.05, 1.25], gap="medium")
            with t1:
                with st.container(border=True):
                    st.markdown("#### Portfolio Holdings Summary")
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
                    st.markdown("#### Portfolio vs. Benchmark Performance")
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

            # Dynamic Interpretation Card
            rel_perf = port["total_return"] - bench["total_return"]
            perf_label = "outperformed" if rel_perf > 0 else "underperformed"
            risk_label = "more volatile (riskier)" if port["ann_vol"] > bench["ann_vol"] else "less volatile (less risky)"
            eff_label = "higher" if port["sharpe"] > bench["sharpe"] else "lower"

            with st.container(border=True):
                st.markdown("#### Portfolio Interpretation")
                st.write(
                    f"Over the selected **{portfolio_period}** period, the **{len(tickers)}-stock portfolio** returned "
                    f"**{port['total_return']:.2%}** versus **{bench['total_return']:.2%}** for **{benchmark_ticker}** "
                    f"({perf_label} by **{abs(rel_perf) * 100:.2f} percentage points**). "
                    f"The portfolio was **{risk_label}** than {benchmark_ticker} "
                    f"(**{port['ann_vol']:.2%}** vs. **{bench['ann_vol']:.2%}** annualized volatility). "
                    f"With a Sharpe ratio of **{port['sharpe']:.2f}** compared to **{bench['sharpe']:.2f}** for {benchmark_ticker}, "
                    f"the portfolio achieved **{eff_label}** risk-adjusted efficiency."
                )

# --- End of app.py ---

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
import numpy as np
import pandas as pd
import streamlit as st
import yfinance as yf

st.set_page_config(
    page_title="Stock & Portfolio Analytics Dashboard",
    page_icon="📈",
    layout="wide",
)

plt.style.use("seaborn-v0_8-whitegrid")


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_single_stock(ticker: str, period: str = "6mo") -> pd.Series:
    raw_data = yf.download(
        ticker, period=period, interval="1d", auto_adjust=True, progress=False
    )
    if raw_data.empty or "Close" not in raw_data:
        return pd.Series(dtype=float)
    close = raw_data["Close"]
    if isinstance(close, pd.DataFrame):
        close = close.iloc[:, 0]
    return close.squeeze().dropna()


@st.cache_data(ttl=3600, show_spinner=False)
def fetch_portfolio_prices(tickers: list[str], period: str = "1y") -> pd.DataFrame:
    raw_data = yf.download(
        tickers, period=period, interval="1d", auto_adjust=True, progress=False
    )
    if raw_data.empty or "Close" not in raw_data:
        return pd.DataFrame()
    close = raw_data["Close"]
    if isinstance(close, pd.Series):
        close = close.to_frame(name=tickers[0])
    return close.dropna()


def compute_metrics(returns: pd.Series, rf: float) -> dict:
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


st.title("📈 Stock Technical Analysis & Portfolio Dashboard")
st.caption("Interactive financial analytics powered by Yahoo Finance and Streamlit")

tab1, tab2 = st.tabs(
    ["Part 1: Single-Stock Technical Analysis", "Part 2: 5-Stock Portfolio vs. Benchmark"]
)

# ==============================================================================
# TAB 1: Single-Stock Technical Analysis
# ==============================================================================
with tab1:
    st.subheader("Single-Stock Technical Indicators & Signal")

    col_in1, col_in2 = st.columns([1, 2])
    with col_in1:
        ticker = st.text_input("Stock Ticker", value="NVDA").strip().upper()
    with col_in2:
        period = st.selectbox(
            "Analysis Period",
            options=["6mo", "1y", "2y"],
            index=0,
            help="6mo matches the default assignment window (requires at least 50 trading days for the 50-day MA).",
        )

    if not ticker:
        st.warning("Please enter a valid stock ticker.")
    else:
        with st.spinner(f"Downloading {ticker} market data..."):
            close = fetch_single_stock(ticker, period=period)

        if close.empty or len(close) < 50:
            st.error(
                f"Not enough historical data returned for '{ticker}'. "
                "Verify the ticker symbol or select a longer period."
            )
        else:
            ma_20 = close.rolling(20).mean()
            ma_50 = close.rolling(50).mean()

            current_price = float(close.iloc[-1])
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
            rsi_status = (
                "Overbought"
                if latest_rsi > 70
                else "Oversold"
                if latest_rsi < 30
                else "Neutral"
            )

            daily_returns = close.pct_change().dropna()
            vol_20d_annualized = float(
                daily_returns.rolling(20).std().iloc[-1] * np.sqrt(252)
            )
            vol_status = (
                "High"
                if vol_20d_annualized > 0.40
                else "Medium"
                if vol_20d_annualized > 0.25
                else "Low"
            )

            if (
                trend == "Strong Uptrend"
                and rsi_status != "Overbought"
                and vol_status != "High"
            ):
                recommendation = "Buy"
                rationale = "Price momentum is firmly upward without overbought RSI or extreme volatility."
            elif trend == "Strong Downtrend" and rsi_status != "Oversold":
                recommendation = "Sell"
                rationale = "Price is trending downward below both moving averages and has not reached oversold territory."
            else:
                recommendation = "Hold"
                rationale = "Signals are mixed, overextended, or carry elevated volatility; wait for a clearer setup."

            # KPI Metrics Row
            m1, m2, m3, m4, m5 = st.columns(5)
            m1.metric("Current Price", f"${current_price:,.2f}")
            m2.metric("20-Day MA", f"${latest_ma20:,.2f}")
            m3.metric("50-Day MA", f"${latest_ma50:,.2f}")
            m4.metric("14-Day RSI", f"{latest_rsi:.2f}", rsi_status)
            m5.metric("20-Day Ann. Vol", f"{vol_20d_annualized * 100:.2f}%", vol_status)

            if recommendation == "Buy":
                st.success(f"**Recommendation: {recommendation}** — {rationale}")
            elif recommendation == "Sell":
                st.error(f"**Recommendation: {recommendation}** — {rationale}")
            else:
                st.info(f"**Recommendation: {recommendation}** — {rationale}")

            left_col, right_col = st.columns([1, 2])

            with left_col:
                st.markdown("#### Summary Metrics")
                metrics = [
                    ("Ticker", ticker),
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
                summary_p1 = pd.DataFrame(metrics, columns=["Metric", "Value"])
                st.dataframe(summary_p1, use_container_width=True, hide_index=True)

            with right_col:
                st.markdown("#### Price, Moving Averages & 14-Day RSI")
                fig, (ax1, ax2) = plt.subplots(
                    2,
                    1,
                    figsize=(11, 7),
                    sharex=True,
                    gridspec_kw={"height_ratios": [2.4, 1]},
                )

                # Top chart: Closing Price & Moving Averages
                ax1.plot(
                    close.index,
                    close,
                    label="Closing Price",
                    color="#1b4f72",
                    linewidth=2.4,
                    zorder=3,
                )
                ax1.plot(
                    ma_20.index,
                    ma_20,
                    label="20-Day MA",
                    color="#e67e22",
                    linewidth=1.8,
                    linestyle="--",
                    zorder=2,
                )
                ax1.plot(
                    ma_50.index,
                    ma_50,
                    label="50-Day MA",
                    color="#27ae60",
                    linewidth=1.8,
                    linestyle="-.",
                    zorder=2,
                )

                ax1.fill_between(
                    close.index,
                    ma_20,
                    ma_50,
                    where=(ma_20 >= ma_50),
                    color="#27ae60",
                    alpha=0.12,
                    interpolate=True,
                )
                ax1.fill_between(
                    close.index,
                    ma_20,
                    ma_50,
                    where=(ma_20 < ma_50),
                    color="#c0392b",
                    alpha=0.12,
                    interpolate=True,
                )

                ax1.scatter(close.index[-1], current_price, color="#1b4f72", s=45, zorder=4)
                ax1.annotate(
                    f" ${current_price:,.2f}",
                    xy=(close.index[-1], current_price),
                    va="center",
                    fontsize=9.5,
                    fontweight="bold",
                    color="#1b4f72",
                )

                ax1.set_title(
                    f"{ticker} — Price & Moving Averages ({trend})",
                    fontsize=12.5,
                    fontweight="bold",
                    pad=10,
                )
                ax1.set_ylabel("Price ($)", fontsize=10)
                ax1.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
                ax1.legend(
                    loc="upper left", frameon=True, facecolor="white", framealpha=0.9
                )

                # Bottom chart: 14-Day RSI
                ax2.plot(
                    rsi_14.index,
                    rsi_14,
                    label="14-Day RSI",
                    color="#6c3483",
                    linewidth=2.0,
                    zorder=3,
                )
                ax2.axhline(70, color="#c0392b", linestyle="--", linewidth=1.2)
                ax2.axhline(30, color="#27ae60", linestyle="--", linewidth=1.2)

                ax2.axhspan(70, 100, color="#c0392b", alpha=0.08, label="Overbought (>70)")
                ax2.axhspan(0, 30, color="#27ae60", alpha=0.08, label="Oversold (<30)")
                ax2.fill_between(
                    rsi_14.index,
                    rsi_14,
                    70,
                    where=(rsi_14 > 70),
                    color="#c0392b",
                    alpha=0.25,
                    interpolate=True,
                )
                ax2.fill_between(
                    rsi_14.index,
                    rsi_14,
                    30,
                    where=(rsi_14 < 30),
                    color="#27ae60",
                    alpha=0.25,
                    interpolate=True,
                )

                ax2.scatter(rsi_14.index[-1], latest_rsi, color="#6c3483", s=40, zorder=4)
                ax2.annotate(
                    f" {latest_rsi:.1f}",
                    xy=(rsi_14.index[-1], latest_rsi),
                    va="center",
                    fontsize=9.5,
                    fontweight="bold",
                    color="#6c3483",
                )

                ax2.set_ylim(0, 100)
                ax2.set_yticks([0, 30, 50, 70, 100])
                ax2.set_ylabel("RSI", fontsize=10)
                ax2.set_xlabel("Date", fontsize=10)
                ax2.legend(
                    loc="upper left",
                    ncol=3,
                    frameon=True,
                    facecolor="white",
                    framealpha=0.9,
                    fontsize=8.5,
                )

                for ax in (ax1, ax2):
                    ax.spines["top"].set_visible(False)
                    ax.spines["right"].set_visible(False)
                    ax.grid(True, linestyle=":", alpha=0.5)
                    ax.margins(x=0.06)

                ax2.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
                fig.autofmt_xdate()
                plt.tight_layout()
                st.pyplot(fig)
                plt.close(fig)

            st.markdown("#### Interpretation")
            st.write(
                f"{ticker} is currently in a **{trend}** at **${current_price:,.2f}** "
                f"(20-day MA: ${latest_ma20:,.2f}, 50-day MA: ${latest_ma50:,.2f}). "
                f"The 14-day RSI is **{latest_rsi:.2f}** ({rsi_status}), and 20-day annualized volatility is "
                f"**{vol_20d_annualized * 100:.2f}%** ({vol_status}). "
                f"Overall recommendation: **{recommendation}**. {rationale}"
            )


# ==============================================================================
# TAB 2: 5-Stock Portfolio vs. Benchmark
# ==============================================================================
with tab2:
    st.subheader("5-Stock Portfolio Performance vs. Benchmark")

    default_portfolio = pd.DataFrame(
        {
            "Ticker": ["AAPL", "ZETA", "MRNA", "JPM", "APLD"],
            "Weight": [0.25, 0.25, 0.20, 0.15, 0.15],
        }
    )

    cfg_col1, cfg_col2 = st.columns([2, 1])
    with cfg_col1:
        st.markdown("**Edit Portfolio Tickers & Weights (must sum to 1.00)**")
        edited_df = st.data_editor(
            default_portfolio,
            num_rows="fixed",
            use_container_width=True,
            hide_index=True,
            column_config={
                "Ticker": st.column_config.TextColumn("Ticker", required=True),
                "Weight": st.column_config.NumberColumn(
                    "Weight", min_value=0.0, max_value=1.0, step=0.05, format="%.2f"
                ),
            },
        )
    with cfg_col2:
        benchmark = st.text_input("Benchmark Ticker", value="SPY").strip().upper()
        risk_free_pct = st.number_input(
            "Annual Risk-Free Rate (%)", min_value=0.0, max_value=20.0, value=4.0, step=0.25
        )
        risk_free_rate = risk_free_pct / 100.0

    edited_df["Ticker"] = edited_df["Ticker"].astype(str).str.strip().str.upper()
    weights_sum = float(edited_df["Weight"].sum())

    if not np.isclose(weights_sum, 1.0, atol=1e-3):
        st.error(
            f"Portfolio weights currently sum to **{weights_sum:.2f}**. "
            "Please adjust the weights so they equal **1.00**."
        )
    elif (edited_df["Ticker"] == "").any() or not benchmark:
        st.warning("Please make sure all stock tickers and the benchmark ticker are filled in.")
    elif edited_df["Ticker"].nunique() != len(edited_df):
        st.error("Duplicate tickers detected in portfolio. Please use 5 distinct tickers.")
    else:
        tickers = edited_df["Ticker"].tolist()
        weights = pd.Series(edited_df["Weight"].values, index=tickers)

        with st.spinner("Downloading 1-year daily prices for portfolio and benchmark..."):
            price_data = fetch_portfolio_prices(tickers + [benchmark], period="1y")

        missing_cols = [t for t in tickers + [benchmark] if t not in price_data.columns]
        if price_data.empty or missing_cols:
            st.error(
                f"Could not retrieve complete price data for: {', '.join(missing_cols) if missing_cols else 'selected tickers'}."
            )
        else:
            daily_rets = price_data.pct_change().dropna()
            stock_rets = daily_rets[tickers]
            benchmark_rets = daily_rets[benchmark]
            portfolio_rets = stock_rets.dot(weights)

            port = compute_metrics(portfolio_rets, rf=risk_free_rate)
            bench = compute_metrics(benchmark_rets, rf=risk_free_rate)

            # Top KPIs
            pm1, pm2, pm3, pm4 = st.columns(4)
            pm1.metric(
                "Portfolio 1-Yr Return",
                f"{port['total_return']:.2%}",
                f"{(port['total_return'] - bench['total_return']):+.2%} vs {benchmark}",
            )
            pm2.metric(
                "Annualized Return",
                f"{port['ann_return']:.2%}",
                f"{(port['ann_return'] - bench['ann_return']):+.2%} vs {benchmark}",
            )
            pm3.metric(
                "Annualized Volatility",
                f"{port['ann_vol']:.2%}",
                f"{(port['ann_vol'] - bench['ann_vol']):+.2%} vs {benchmark}",
                delta_color="inverse",
            )
            pm4.metric(
                f"Sharpe Ratio (Rf={risk_free_rate:.1%})",
                f"{port['sharpe']:.2f}",
                f"{(port['sharpe'] - bench['sharpe']):+.2f} vs {benchmark}",
            )

            tbl_col1, tbl_col2 = st.columns(2)

            with tbl_col1:
                st.markdown("#### Portfolio Holdings Summary")
                stock_summary = pd.DataFrame(
                    {
                        "Ticker": tickers,
                        "Weight": weights.map("{:.0%}".format).values,
                        "1-Year Return": ((1 + stock_rets).prod() - 1)
                        .map("{:.2%}".format)
                        .values,
                        "Annualized Volatility": (stock_rets.std() * np.sqrt(252))
                        .map("{:.2%}".format)
                        .values,
                    }
                )
                st.dataframe(stock_summary, use_container_width=True, hide_index=True)

            with tbl_col2:
                st.markdown("#### Portfolio vs. Benchmark Performance")
                metric_rows = [
                    ("Total 1-Year Return", "total_return", "{:.2%}", "{:+.2%}"),
                    ("Annualized Return", "ann_return", "{:.2%}", "{:+.2%}"),
                    ("Annualized Volatility", "ann_vol", "{:.2%}", "{:+.2%}"),
                    (
                        f"Sharpe Ratio (Rf = {risk_free_rate:.1%})",
                        "sharpe",
                        "{:.2f}",
                        "{:+.2f}",
                    ),
                ]
                comparison_df = pd.DataFrame(
                    [
                        {
                            "Metric": label,
                            "5-Stock Portfolio": fmt.format(port[key]),
                            f"Benchmark ({benchmark})": fmt.format(bench[key]),
                            "Difference (Port - Bench)": diff_fmt.format(
                                port[key] - bench[key]
                            ),
                        }
                        for label, key, fmt, diff_fmt in metric_rows
                    ]
                )
                st.dataframe(comparison_df, use_container_width=True, hide_index=True)

            # Cumulative Return Comparison Chart
            st.markdown("#### Cumulative Growth of $1 (1-Year)")
            cum_port = (1 + portfolio_rets).cumprod()
            cum_bench = (1 + benchmark_rets).cumprod()

            fig2, ax = plt.subplots(figsize=(11, 4.2))
            ax.plot(
                cum_port.index,
                cum_port,
                label="5-Stock Portfolio",
                color="#1b4f72",
                linewidth=2.3,
            )
            ax.plot(
                cum_bench.index,
                cum_bench,
                label=f"Benchmark ({benchmark})",
                color="#e67e22",
                linewidth=2.0,
                linestyle="--",
            )
            ax.axhline(1.0, color="#7f8c8d", linestyle=":", linewidth=1.0)
            ax.set_ylabel("Growth of $1 ($)", fontsize=10)
            ax.set_xlabel("Date", fontsize=10)
            ax.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.2f}"))
            ax.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.9)
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            ax.grid(True, linestyle=":", alpha=0.5)
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
            fig2.autofmt_xdate()
            plt.tight_layout()
            st.pyplot(fig2)
            plt.close(fig2)

            # Dynamic Interpretation
            rel_perf = port["total_return"] - bench["total_return"]
            perf_label = "outperformed" if rel_perf > 0 else "underperformed"
            risk_label = (
                "more volatile (riskier)"
                if port["ann_vol"] > bench["ann_vol"]
                else "less volatile (less risky)"
            )
            eff_label = "higher" if port["sharpe"] > bench["sharpe"] else "lower"

            st.markdown("#### Portfolio Interpretation")
            st.write(
                f"Over the past year, the 5-stock portfolio returned **{port['total_return']:.2%}** versus "
                f"**{bench['total_return']:.2%}** for {benchmark} ({perf_label} by **{abs(rel_perf) * 100:.2f} percentage points**). "
                f"The portfolio was **{risk_label}** than {benchmark} "
                f"({port['ann_vol']:.2%} vs. {bench['ann_vol']:.2%} annualized volatility). "
                f"With a Sharpe ratio of **{port['sharpe']:.2f}** compared to **{bench['sharpe']:.2f}** for {benchmark}, "
                f"the portfolio achieved **{eff_label}** risk-adjusted efficiency."
            )
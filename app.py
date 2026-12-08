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

pd.set_option("display.float_format", "{:.4f}".format)
plt.style.use("seaborn-v0_8-whitegrid")


@st.cache_data(ttl=3600, show_spinner=False)
def download_close_series(ticker: str, period: str = "6mo") -> pd.Series:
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
def download_close_df(tickers: list[str], period: str = "1y") -> pd.DataFrame:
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


st.title("📈 Stock & Portfolio Analytics Dashboard")
st.caption("Single-stock technical analysis and 5-stock portfolio vs. benchmark comparison")

# ==============================================================================
# PART 1: Single-Stock Technical Analysis
# ==============================================================================
st.header("Part 1: Single-Stock Technical Analysis")

p1_col1, p1_col2 = st.columns([1, 2])
with p1_col1:
    TICKER = st.text_input("Ticker", value="NVDA").strip().upper()
with p1_col2:
    period_p1 = st.selectbox(
        "Lookback Period",
        options=["6mo", "1y", "2y"],
        index=0,
        help="Defaults to 6mo daily data.",
    )

if not TICKER:
    st.warning("Enter a stock ticker to run Part 1.")
else:
    with st.spinner(f"Fetching {TICKER} price history..."):
        close = download_close_series(TICKER, period=period_p1)

    if close.empty or len(close) < 50:
        st.error(f"Insufficient price history returned for '{TICKER}'.")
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

        metrics = [
            ("Ticker", TICKER),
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

        left_p1, right_p1 = st.columns([1, 1.5])
        with left_p1:
            st.dataframe(summary_p1, use_container_width=True, hide_index=True)

        with right_p1:
            fig, (ax1, ax2) = plt.subplots(
                2,
                1,
                figsize=(12, 7.5),
                sharex=True,
                gridspec_kw={"height_ratios": [2.4, 1]},
            )

            # --- Top chart: Closing Price & Moving Averages ---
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

            # Highlight trend momentum between moving averages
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

            # Mark latest closing price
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
                f"{TICKER} — 6-Month Price & Moving Averages ({trend})",
                fontsize=13,
                fontweight="bold",
                pad=12,
            )
            ax1.set_ylabel("Price ($)", fontsize=10.5)
            ax1.yaxis.set_major_formatter(mticker.StrMethodFormatter("${x:,.0f}"))
            ax1.legend(loc="upper left", frameon=True, facecolor="white", framealpha=0.9)

            # --- Bottom chart: 14-Day RSI ---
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

            # Shade overbought, oversold, and crossover zones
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

            # Mark latest RSI value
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
            ax2.set_ylabel("RSI", fontsize=10.5)
            ax2.set_xlabel("Date", fontsize=10.5)
            ax2.legend(
                loc="upper left",
                ncol=3,
                frameon=True,
                facecolor="white",
                framealpha=0.9,
                fontsize=9,
            )

            # --- Shared visual polish ---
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

        st.markdown(f"**Interpretation for {TICKER}:**")
        st.write(
            f"{TICKER} is currently in a {trend} at ${current_price:,.2f} "
            f"(20-day MA: ${latest_ma20:,.2f}, 50-day MA: ${latest_ma50:,.2f}). "
            f"The 14-day RSI is {latest_rsi:.2f} ({rsi_status}), and 20-day annualized volatility is "
            f"{vol_20d_annualized * 100:.2f}% ({vol_status}). "
            f"Overall recommendation: {recommendation}. {rationale}"
        )

st.divider()

# ==============================================================================
# PART 2: 5-Stock Portfolio vs. Benchmark
# ==============================================================================
st.header("Part 2: 5-Stock Portfolio vs. Benchmark")

default_weights_df = pd.DataFrame(
    {
        "Ticker": ["AAPL", "ZETA", "MRNA", "JPM", "APLD"],
        "Weight": [0.25, 0.25, 0.20, 0.15, 0.15],
    }
)

p2_in1, p2_in2 = st.columns([2, 1])
with p2_in1:
    edited_weights = st.data_editor(
        default_weights_df,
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
with p2_in2:
    BENCHMARK = st.text_input("Benchmark", value="SPY").strip().upper()
    rf_pct = st.number_input(
        "Annual Risk-Free Rate (%)", min_value=0.0, max_value=25.0, value=4.0, step=0.25
    )
    RISK_FREE_RATE = rf_pct / 100.0

edited_weights["Ticker"] = edited_weights["Ticker"].astype(str).str.strip().str.upper()
weights = pd.Series(
    edited_weights["Weight"].values, index=edited_weights["Ticker"].values
)

if not np.isclose(weights.sum(), 1.0):
    st.error(f"Portfolio weights currently sum to {weights.sum():.2f}; they must sum to 1.00.")
elif (weights.index == "").any() or not BENCHMARK:
    st.warning("Ensure all 5 tickers and the benchmark ticker are provided.")
else:
    tickers = list(weights.index)
    with st.spinner("Downloading 1-year daily closing prices..."):
        price_data = download_close_df(tickers + [BENCHMARK], period="1y")

    missing = [t for t in tickers + [BENCHMARK] if t not in price_data.columns]
    if price_data.empty or missing:
        st.error(f"Could not download price data for: {', '.join(missing) if missing else 'tickers'}.")
    else:
        daily_rets = price_data.pct_change().dropna()
        stock_rets = daily_rets[tickers]
        benchmark_rets = daily_rets[BENCHMARK]
        portfolio_rets = stock_rets.dot(weights)

        port = compute_metrics(portfolio_rets, rf=RISK_FREE_RATE)
        bench = compute_metrics(benchmark_rets, rf=RISK_FREE_RATE)

        stock_summary = pd.DataFrame(
            {
                "Ticker": tickers,
                "Weight": weights.map("{:.0%}".format).values,
                "1-Year Return": ((1 + stock_rets).prod() - 1).map("{:.2%}".format).values,
                "Annualized Volatility": (stock_rets.std() * np.sqrt(252))
                .map("{:.2%}".format)
                .values,
            }
        )

        metric_rows = [
            ("Total 1-Year Return", "total_return", "{:.2%}", "{:+.2%}"),
            ("Annualized Return", "ann_return", "{:.2%}", "{:+.2%}"),
            ("Annualized Volatility", "ann_vol", "{:.2%}", "{:+.2%}"),
            (f"Sharpe Ratio (Rf = {RISK_FREE_RATE:.1%})", "sharpe", "{:.2f}", "{:+.2f}"),
        ]

        comparison_df = pd.DataFrame(
            [
                {
                    "Metric": label,
                    "5-Stock Portfolio": fmt.format(port[key]),
                    f"Benchmark ({BENCHMARK})": fmt.format(bench[key]),
                    "Difference (Port - Bench)": diff_fmt.format(port[key] - bench[key]),
                }
                for label, key, fmt, diff_fmt in metric_rows
            ]
        )

        st.markdown("### Portfolio Holdings Summary")
        st.dataframe(stock_summary, use_container_width=True, hide_index=True)

        st.markdown("### Portfolio vs. Benchmark Performance")
        st.dataframe(comparison_df, use_container_width=True, hide_index=True)

        rel_perf = port["total_return"] - bench["total_return"]
        perf_label = "outperformed" if rel_perf > 0 else "underperformed"
        risk_label = (
            "more volatile (riskier)"
            if port["ann_vol"] > bench["ann_vol"]
            else "less volatile (less risky)"
        )
        eff_label = "higher" if port["sharpe"] > bench["sharpe"] else "lower"

        st.markdown("### Portfolio Interpretation")
        st.write(
            f"Over the past year, the 5-stock portfolio returned {port['total_return']:.2%} versus "
            f"{bench['total_return']:.2%} for {BENCHMARK} ({perf_label} by {abs(rel_perf) * 100:.2f} percentage points). "
            f"The portfolio was {risk_label} than {BENCHMARK} "
            f"({port['ann_vol']:.2%} vs. {bench['ann_vol']:.2%} annualized volatility). "
            f"With a Sharpe ratio of {port['sharpe']:.2f} compared to {bench['sharpe']:.2f} for {BENCHMARK}, "
            f"the portfolio achieved {eff_label} risk-adjusted efficiency."
        )

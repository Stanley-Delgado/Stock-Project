import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import yfinance as yf
from scipy.optimize import minimize
import streamlit as st

st.set_page_config(page_title="Portfolio Analytics & Risk", layout="wide")
sns.set_theme(style="whitegrid")

TRADING_DAYS = 252

st.title("Portfolio Analytics & Risk Dashboard")
st.markdown(
    "Interactive mean-variance optimization, diversification, tail risk metrics "
    "(VaR, Expected Shortfall, Max Drawdown), and out-of-sample evaluation."
)

# --- Sidebar Controls ---
st.sidebar.header("Portfolio & Market Inputs")
tickers_input = st.sidebar.text_input(
    "Tickers (comma-separated)", value="SPY, QQQ, IWM, TLT, GLD"
)
tickers = [t.strip().upper() for t in tickers_input.split(",") if t.strip()]

col_d1, col_d2 = st.sidebar.columns(2)
start_date = col_d1.date_input("Start Date", value=pd.to_datetime("2020-01-01"))
end_date = col_d2.date_input("End Date", value=pd.to_datetime("2026-01-01"))

risk_free_rate = st.sidebar.slider(
    "Annual Risk-Free / Target Rate (%)", min_value=0.0, max_value=10.0, value=4.0, step=0.25
) / 100.0

initial_value = st.sidebar.number_input(
    "Assumed Portfolio Value ($)", min_value=1000, max_value=10_000_000, value=100_000, step=5000
)

split_date_str = st.sidebar.text_input("Out-of-Sample Split Date (YYYY-MM-DD)", value="2024-01-01")
n_random = st.sidebar.slider("Random Feasible Portfolios", min_value=500, max_value=8000, value=3000, step=500)

if len(tickers) < 2:
    st.error("Please enter at least 2 tickers.")
    st.stop()

if pd.to_datetime(start_date) >= pd.to_datetime(end_date):
    st.error("Start date must be before end date.")
    st.stop()


@st.cache_data(ttl=3600)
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


with st.spinner("Downloading adjusted historical prices from Yahoo Finance..."):
    prices = load_prices(tickers, start_date, end_date)

if prices.empty:
    st.error("Yahoo Finance returned no data. Check ticker symbols or date range and retry.")
    st.stop()

if len(prices) < 252:
    st.warning(f"Only {len(prices)} common trading days found (fewer than 252). Results may be limited.")

st.caption(
    f"Sample range: **{prices.index.min().date()}** to **{prices.index.max().date()}** "
    f"({len(prices)} price observations)"
)

# --- Returns & Annualized Moments ---
returns = prices.pct_change().dropna()
mu = returns.mean() * TRADING_DAYS
cov = returns.cov() * TRADING_DAYS
vol = returns.std() * np.sqrt(TRADING_DAYS)

n = len(tickers)
w_equal = np.repeat(1.0 / n, n)
bounds = [(0.0, 1.0)] * n
budget = {"type": "eq", "fun": lambda w: np.sum(w) - 1.0}


def portfolio_stats(weights, expected_returns=mu, covariance=cov, rf=risk_free_rate):
    weights = np.asarray(weights, dtype=float)
    expected = float(weights @ np.asarray(expected_returns))
    volatility = float(np.sqrt(weights @ np.asarray(covariance) @ weights))
    sharpe = (expected - rf) / volatility if volatility > 0 else np.nan
    return expected, volatility, sharpe


min_vol_res = minimize(
    lambda w: portfolio_stats(w)[1],
    w_equal,
    method="SLSQP",
    bounds=bounds,
    constraints=[budget],
    options={"ftol": 1e-11, "maxiter": 2000},
)
max_sharpe_res = minimize(
    lambda w: -portfolio_stats(w)[2],
    w_equal,
    method="SLSQP",
    bounds=bounds,
    constraints=[budget],
    options={"ftol": 1e-11, "maxiter": 2000},
)

if not (min_vol_res.success and max_sharpe_res.success):
    st.error("Portfolio optimization did not converge. Try adjusting tickers or dates.")
    st.stop()

w_min = min_vol_res.x
w_sharpe = max_sharpe_res.x


def realized_metrics(daily_returns, port_value=initial_value, rf=risk_free_rate):
    r = pd.Series(daily_returns).dropna()
    daily_target = (1.0 + rf) ** (1.0 / TRADING_DAYS) - 1.0
    mean_ann = float(r.mean() * TRADING_DAYS)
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

    return pd.Series(
        {
            "Annual Mean Return": mean_ann,
            "Annual Volatility": volatility,
            "Sharpe Ratio": sharpe,
            "Sortino Ratio": sortino,
            "Daily VaR 95%": var_95,
            "Daily ES 95%": es_95,
            "Daily VaR 95% ($)": var_95 * port_value,
            "Max Drawdown": max_dd,
        }
    )


# --- Tabs ---
tab1, tab2, tab3, tab4 = st.tabs(
    ["1. Prices & Correlations", "2. Efficient Frontier", "3. Risk & Drawdowns", "4. Out-of-Sample Test"]
)

with tab1:
    st.subheader("Indexed Price Growth (Initial = 100)")
    fig, ax = plt.subplots(figsize=(11, 4.5))
    (prices / prices.iloc[0] * 100.0).plot(ax=ax)
    ax.set_ylabel("Indexed Value (Initial = 100)")
    ax.set_title("Growth of 100 Invested in Each Asset (Adjusted Prices)")
    st.pyplot(fig)
    plt.close(fig)

    c1, c2 = st.columns([1, 1.2])
    with c1:
        st.subheader("Annualized Return & Volatility")
        summary_df = pd.DataFrame({"Annual Mean Return": mu, "Annual Volatility": vol})
        st.dataframe(summary_df.style.format("{:.2%}"), use_container_width=True)

    with c2:
        st.subheader("Daily Return Correlation Matrix")
        corr = returns.corr()
        fig, ax = plt.subplots(figsize=(7, 5))
        sns.heatmap(corr, annot=True, fmt=".2f", cmap="coolwarm", center=0, vmin=-1, vmax=1, ax=ax)
        ax.set_title("Historical Daily Return Correlations")
        st.pyplot(fig)
        plt.close(fig)

    st.subheader("Two-Asset Diversification Curve (50/50 Weights, 20% Volatility Each)")
    rho = np.linspace(-1, 1, 101)
    s1 = s2 = 0.20
    w1 = w2 = 0.50
    port_sigma = np.sqrt(w1**2 * s1**2 + w2**2 * s2**2 + 2 * w1 * w2 * s1 * s2 * rho)
    fig, ax = plt.subplots(figsize=(9, 3.5))
    ax.plot(rho, port_sigma * 100)
    ax.set_xlabel("Correlation Between Assets")
    ax.set_ylabel("Portfolio Annual Volatility (%)")
    ax.set_title("Diversification: Identical Individual Volatility, Changing Correlation")
    st.pyplot(fig)
    plt.close(fig)

with tab2:
    st.subheader("Optimal Portfolio Weights")
    alloc_df = pd.DataFrame(
        {
            "Equal Weight": w_equal,
            "Minimum Volatility": w_min,
            "Maximum Sharpe": w_sharpe,
        },
        index=tickers,
    )
    st.dataframe(alloc_df.style.format("{:.1%}"), use_container_width=True)

    rng = np.random.default_rng(42)
    w_rand = rng.dirichlet(np.ones(n), size=n_random)
    rand_stats = np.array([portfolio_stats(w) for w in w_rand])

    min_r = portfolio_stats(w_min)[0]
    max_r = float(mu.max())
    frontier = []
    if max_r > min_r:
        for target in np.linspace(min_r, max_r, 50):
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
                frontier.append(portfolio_stats(res.x)[:2])
    frontier = np.array(frontier)

    fig, ax = plt.subplots(figsize=(10, 5.5))
    sc = ax.scatter(
        rand_stats[:, 1] * 100,
        rand_stats[:, 0] * 100,
        c=rand_stats[:, 2],
        s=8,
        alpha=0.35,
        cmap="viridis",
        label="Random Feasible Portfolios",
    )
    plt.colorbar(sc, ax=ax, label="Estimated Sharpe Ratio")
    if len(frontier) > 0:
        ax.plot(frontier[:, 1] * 100, frontier[:, 0] * 100, color="black", lw=2.5, label="Efficient Frontier")

    for label, w, color in [
        ("Equal Weight", w_equal, "tab:blue"),
        ("Minimum Volatility", w_min, "tab:green"),
        ("Maximum Sharpe", w_sharpe, "tab:red"),
    ]:
        r_est, v_est, _ = portfolio_stats(w)
        ax.scatter(v_est * 100, r_est * 100, s=110, color=color, zorder=5, label=label)

    ax.set_xlabel("Estimated Annual Volatility (%)")
    ax.set_ylabel("Estimated Annual Mean Return (%)")
    ax.set_title("Efficient Frontier from Historical Estimates")
    ax.legend()
    st.pyplot(fig)
    plt.close(fig)

with tab3:
    portfolios = {
        "Equal Weight": w_equal,
        "Minimum Volatility": w_min,
        "Maximum Sharpe": w_sharpe,
    }
    all_daily = pd.DataFrame({name: returns @ w for name, w in portfolios.items()})
    metrics_df = pd.DataFrame({name: realized_metrics(all_daily[name]) for name in portfolios}).T

    st.subheader(f"Realized Risk Metrics (Assumed Value: ${initial_value:,.0f})")
    styled_metrics = metrics_df.style.format(
        {
            "Annual Mean Return": "{:.2%}",
            "Annual Volatility": "{:.2%}",
            "Sharpe Ratio": "{:.3f}",
            "Sortino Ratio": "{:.3f}",
            "Daily VaR 95%": "{:.2%}",
            "Daily ES 95%": "{:.2%}",
            "Daily VaR 95% ($)": "${:,.0f}",
            "Max Drawdown": "{:.2%}",
        }
    )
    st.dataframe(styled_metrics, use_container_width=True)

    wealth = (1.0 + all_daily).cumprod()
    fig, ax = plt.subplots(figsize=(11, 4.5))
    wealth.plot(ax=ax)
    ax.set_ylabel("Cumulative Portfolio Value")
    ax.set_title("Growth of $1: Daily Rebalanced Strategies")
    st.pyplot(fig)
    plt.close(fig)

    drawdowns = wealth / wealth.cummax() - 1.0
    fig, ax = plt.subplots(figsize=(11, 3.8))
    drawdowns.plot(ax=ax)
    ax.set_ylabel("Drawdown")
    ax.set_title("Drawdowns from Prior Peaks")
    st.pyplot(fig)
    plt.close(fig)

    st.subheader("Daily Return Distribution & 95% Historical VaR")
    selected_port = st.selectbox("Select Portfolio for VaR Histogram", list(portfolios.keys()))
    r_sel = all_daily[selected_port]
    cutoff = float(np.quantile(r_sel, 0.05))

    fig, ax = plt.subplots(figsize=(10, 4))
    ax.hist(r_sel, bins=55, edgecolor="white", alpha=0.85)
    ax.axvline(cutoff, color="red", linestyle="--", lw=2, label=f"5th Percentile = {cutoff:.2%}")
    ax.set_xlabel("Daily Portfolio Return")
    ax.set_ylabel("Trading Days")
    ax.set_title(f"{selected_port} — Daily Returns & 95% VaR Threshold")
    ax.legend()
    st.pyplot(fig)
    plt.close(fig)
    st.info(f"1-Day Historical VaR (95%) on ${initial_value:,.0f}: **${-cutoff * initial_value:,.0f}**")

with tab4:
    st.subheader("Out-of-Sample Evaluation")
    try:
        split_ts = pd.to_datetime(split_date_str)
    except Exception:
        st.error("Invalid split date format. Use YYYY-MM-DD.")
        st.stop()

    train = returns.loc[returns.index < split_ts]
    test = returns.loc[returns.index >= split_ts]

    if len(train) <= 252 or len(test) <= 50:
        st.warning(
            f"Not enough train ({len(train)} days) or test ({len(test)} days) observations for split date {split_date_str}. "
            "Adjust the split date or sample window."
        )
    else:
        train_mu = train.mean() * TRADING_DAYS
        train_cov = train.cov() * TRADING_DAYS

        def train_stats(w):
            return portfolio_stats(w, train_mu, train_cov, rf=risk_free_rate)

        t_min = minimize(
            lambda w: train_stats(w)[1],
            w_equal,
            method="SLSQP",
            bounds=bounds,
            constraints=[budget],
            options={"ftol": 1e-11, "maxiter": 2000},
        )
        t_sharpe = minimize(
            lambda w: -train_stats(w)[2],
            w_equal,
            method="SLSQP",
            bounds=bounds,
            constraints=[budget],
            options={"ftol": 1e-11, "maxiter": 2000},
        )

        if not (t_min.success and t_sharpe.success):
            st.error("Out-of-sample training optimization failed to converge.")
        else:
            trained_weights = {
                "Equal Weight": w_equal,
                "Minimum Volatility": t_min.x,
                "Maximum Sharpe": t_sharpe.x,
            }
            st.caption(
                f"Weights estimated on **{train.index.min().date()}** to **{train.index.max().date()}** | "
                f"Evaluated out-of-sample on **{test.index.min().date()}** to **{test.index.max().date()}**"
            )

            st.markdown("**Weights Estimated in Training Period**")
            st.dataframe(pd.DataFrame(trained_weights, index=tickers).style.format("{:.1%}"), use_container_width=True)

            test_returns = pd.DataFrame({name: test @ w for name, w in trained_weights.items()})
            test_metrics = pd.DataFrame({name: realized_metrics(test_returns[name]) for name in trained_weights}).T

            st.markdown("**Out-of-Sample Risk & Return Metrics**")
            st.dataframe(
                test_metrics.style.format(
                    {
                        "Annual Mean Return": "{:.2%}",
                        "Annual Volatility": "{:.2%}",
                        "Sharpe Ratio": "{:.3f}",
                        "Sortino Ratio": "{:.3f}",
                        "Daily VaR 95%": "{:.2%}",
                        "Daily ES 95%": "{:.2%}",
                        "Daily VaR 95% ($)": "${:,.0f}",
                        "Max Drawdown": "{:.2%}",
                    }
                ),
                use_container_width=True,
            )

            fig, ax = plt.subplots(figsize=(10, 4.2))
            (1.0 + test_returns).cumprod().plot(ax=ax)
            ax.set_ylabel("Growth of $1")
            ax.set_title("Out-of-Sample Portfolio Growth")
            st.pyplot(fig)
            plt.close(fig)

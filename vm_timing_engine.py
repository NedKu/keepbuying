"""
vm_timing_engine.py
===================
Steps 2–5: Feature Engineering, Signal Construction, Portfolio Simulation,
and Factor Attribution for VM (Value + Momentum) Timing Strategy.

Based on:
  Asness, C. S., Ilmanen, A., Israel, R., & Moskowitz, T. J.
  "Value and Momentum Everywhere" & "Factor Premia and Factor Timing"
"""

import pandas as pd
import numpy as np
from dataclasses import dataclass, field
from typing import Optional, Tuple
import statsmodels.api as sm


# ─────────────────────────────────────────────────────────
# Configuration
# ─────────────────────────────────────────────────────────
@dataclass
class VMTimingConfig:
    """Configuration for VM Timing strategy."""

    # Signal weights
    value_weight: float = 0.5
    momentum_weight: float = 0.5
    # Scale applied to combined VM signal (e.g. 0.5 = 50%)
    signal_scale: float = 0.5

    # Momentum lookback (months)
    momentum_lookback: int = 12  # 12-month momentum (default)
    short_momentum_lookback: int = 3  # 3-month short-term momentum

    # Position limits
    min_weight: float = 0.50  # Minimum equity allocation (50%)
    max_weight: float = 1.50  # Maximum equity allocation (150%)

    # Neutral position
    neutral_weight: float = 1.00  # 100% = fully invested

    # Minimum expanding window size before generating signals
    min_window: int = 24  # At least 2 years of history (reduced from 60 for TW data coverage)

    # Use short momentum instead of 12-month
    use_short_momentum: bool = False

    # Transaction cost (one-way, in decimal)
    transaction_cost: float = 0.001  # 10bps


# ─────────────────────────────────────────────────────────
# Step 2: Feature Engineering — Expanding Window Signals
# ─────────────────────────────────────────────────────────
def compute_expanding_percentile_signal(
    series: pd.Series, min_window: int = 60
) -> pd.Series:
    """
    Compute the expanding-window standardized signal:

        Signal_t = (X_t - Median(X_{1:t})) / (P95(X_{1:t}) - P5(X_{1:t}))

    This avoids look-ahead bias by only using data available at time t.
    """
    signal = pd.Series(index=series.index, dtype=float)

    for i in range(len(series)):
        if i < min_window - 1:
            signal.iloc[i] = np.nan
            continue

        window_data = series.iloc[: i + 1]
        median_val = window_data.median()
        p95 = window_data.quantile(0.95)
        p5 = window_data.quantile(0.05)

        denom = p95 - p5
        if denom == 0 or np.isnan(denom):
            signal.iloc[i] = 0.0
        else:
            signal.iloc[i] = (series.iloc[i] - median_val) / denom

    # Log diagnostic info for first non-NaN signal
    first_valid_idx = signal.first_valid_index()
    if first_valid_idx is not None:
        print(f"[DEBUG] Signal computation: min_window={min_window}, first valid signal at {first_valid_idx}, value={signal.loc[first_valid_idx]:.6f}")

    return signal


def compute_expanding_percentile_signal_fast(
    series: pd.Series, min_window: int = 60
) -> pd.Series:
    """
    Vectorized (faster) version using expanding window operations.
    Slight approximation but much faster for large datasets.
    """
    expanding = series.expanding(min_periods=min_window)

    median_vals = expanding.median()
    p95_vals = expanding.quantile(0.95)
    p5_vals = expanding.quantile(0.05)

    denom = p95_vals - p5_vals
    denom = denom.replace(0, np.nan)

    signal = (series - median_vals) / denom
    signal = signal.fillna(0)

    return signal


def compute_value_signal(
    ep_series: pd.Series,
    min_window: int = 60,
    fast: bool = True,
) -> pd.Series:
    """
    Step 2a: Value Timing Signal

    Signal_V,t = (EP_t - Median(EP_{1:t})) / (P95(EP_{1:t}) - P5(EP_{1:t}))

    EP_t = 1 / CAPE_t (Earnings Yield)
    Positive signal → market is cheap → overweight stocks
    """
    func = compute_expanding_percentile_signal_fast if fast else compute_expanding_percentile_signal
    return func(ep_series, min_window)

def compute_cape_value_signal(
    price_series: pd.Series,
    pe_series: pd.Series,
    min_window: int = 120,  # Shiller CAPE 通常使用 10 年 (120 個月)
) -> pd.Series:
    """
    計算 Shiller CAPE 並轉換為價值訊號 (Value Signal)
    Signal_V = - Z-score(CAPE)
    """
    # 確保資料對齊且為 Series
    df = pd.DataFrame({'price': price_series, 'pe': pe_series}).dropna()
    
    # 1. 還原 EPS (Price / PE)
    eps = df['price'] / df['pe']
    
    # 2. 計算 10年平均 Earnings (CAPE 分母)
    avg_eps_10y = eps.rolling(window=min_window).mean()
    
    # 3. 計算 CAPE
    cape = df['price'] / avg_eps_10y
    
    # 4. 計算價值訊號 (使用 Z-Score 進行均值回歸)
    # 使用滾動窗口計算 CAPE 的平均與標準差
    mean_cape = cape.rolling(window=600).mean() # 參考 50 年均值
    std_cape = cape.rolling(window=600).std()
    
    # 公式：CAPE 高於均值時，Signal 為負 (昂貴)；低於均值時，Signal 為正 (便宜)
    signal = -(cape - mean_cape) / std_cape
    
    # 填補初始 NaN
    return signal.fillna(0).reindex(price_series.index).fillna(0)

def compute_momentum_signal(
    total_returns: pd.Series,
    rf_series: pd.Series,
    lookback: int = 12,
    min_window: int = 60,
    fast: bool = True,
) -> pd.Series:
    """
    Step 2b: Momentum Timing Signal

    Mom_t = cumulative excess return over past `lookback` months (lagged 1 month)
    Signal_M,t = (Mom_t - Median(Mom_{1:t})) / (P95(Mom_{1:t}) - P5(Mom_{1:t}))
    """
    # Calculate excess returns
    excess_returns = total_returns - rf_series

    # Rolling cumulative excess return over lookback period
    # Use t-1 to t-lookback (skip the most recent month to match standard momentum)
    cum_excess = excess_returns.rolling(window=lookback).sum().shift(1)

    func = compute_expanding_percentile_signal_fast if fast else compute_expanding_percentile_signal
    return func(cum_excess.dropna(), min_window).reindex(total_returns.index)


# ─────────────────────────────────────────────────────────
# Step 3: Combined Signal & Position Sizing
# ─────────────────────────────────────────────────────────
def compute_vm_signal(
    value_signal: pd.Series,
    momentum_signal: pd.Series,
    config: VMTimingConfig = None,
) -> pd.Series:
    """
    Step 3: VM Timing Signal (combined)

    Signal_VM,t = w_v × Signal_V,t + w_m × Signal_M,t
    """
    if config is None:
        config = VMTimingConfig()

    vm_signal = (
        config.value_weight * value_signal.fillna(0)
        + config.momentum_weight * momentum_signal.fillna(0)
    )
    return vm_signal


def compute_target_weights(
    vm_signal: pd.Series,
    config: VMTimingConfig = None,
) -> pd.Series:
    """
    Target Weight_t = neutral_weight + signal_scale * Signal_VM,t
    Clipped to [min_weight, max_weight]
    """
    if config is None:
        config = VMTimingConfig()

    raw_weight = config.neutral_weight + config.signal_scale * vm_signal
    clipped_weight = raw_weight.clip(lower=config.min_weight, upper=config.max_weight)

    return clipped_weight


# ─────────────────────────────────────────────────────────
# Step 4: Portfolio Return Calculation
# ─────────────────────────────────────────────────────────
def compute_portfolio_returns(
    weights: pd.Series,
    stock_returns: pd.Series,
    rf_returns: pd.Series,
    config: VMTimingConfig = None,
) -> pd.DataFrame:
    """
    Step 4: Portfolio Return

    R_port,t+1 = Weight_t × R_stock,t+1 + (1 - Weight_t) × R_cash,t+1

    T+1 execution: signal at month-end t → position for month t+1
    """
    if config is None:
        config = VMTimingConfig()

    # Shift weights by 1 month (T+1 execution)
    lagged_weights = weights.shift(1)

    # Align all series
    common_idx = lagged_weights.dropna().index.intersection(
        stock_returns.dropna().index
    ).intersection(rf_returns.dropna().index)

    w = lagged_weights.loc[common_idx]
    r_stock = stock_returns.loc[common_idx]
    r_cash = rf_returns.loc[common_idx]

    # Portfolio return
    r_port = w * r_stock + (1 - w) * r_cash

    # Transaction costs (proportional to weight change)
    weight_change = w.diff().abs().fillna(0)
    tc = weight_change * config.transaction_cost

    r_port_net = r_port - tc

    # Buy & Hold return (100% stock)
    r_bh = r_stock

    result = pd.DataFrame(
        {
            "Weight": w,
            "Stock_Return": r_stock,
            "Cash_Return": r_cash,
            "Portfolio_Return": r_port,
            "Portfolio_Return_Net": r_port_net,
            "BuyHold_Return": r_bh,
            "Transaction_Cost": tc,
        },
        index=common_idx,
    )

    return result


# ─────────────────────────────────────────────────────────
# Step 5: Factor Attribution (OLS Regression)
# ─────────────────────────────────────────────────────────
@dataclass
class RegressionResult:
    """Container for factor attribution regression results."""
    alpha: float = 0.0
    alpha_tstat: float = 0.0
    alpha_pvalue: float = 0.0
    betas: dict = field(default_factory=dict)
    r_squared: float = 0.0
    adj_r_squared: float = 0.0
    n_obs: int = 0
    residual_std: float = 0.0
    summary_text: str = ""

    def __repr__(self):
        beta_str = ", ".join(f"{k}={v:.4f}" for k, v in self.betas.items())
        return (
            f"Alpha={self.alpha:.6f} (t={self.alpha_tstat:.2f}, p={self.alpha_pvalue:.4f}), "
            f"Betas: [{beta_str}], R2={self.r_squared:.4f}, N={self.n_obs}"
        )


def run_factor_attribution(
    strategy_returns: pd.Series,
    buyhold_returns: pd.Series,
    factor_df: pd.DataFrame,
    factor_columns: list = None,
) -> RegressionResult:
    """
    Step 5: Factor Attribution via OLS

    Y = Strategy Return - Buy&Hold Return (Active Return)
    X = [Market Factor, Momentum Factor, ...]

    Tests whether timing alpha exists after controlling for
    market and momentum factor exposures.
    """
    if factor_columns is None:
        factor_columns = ["Mkt-RF", "Mom"]

    # Active return
    active_return = strategy_returns - buyhold_returns

    # Align indices
    common_idx = (
        active_return.dropna().index
        .intersection(factor_df.dropna(subset=factor_columns).index)
    )

    if len(common_idx) < 30:
        return RegressionResult(
            summary_text="Insufficient overlapping observations for regression"
        )

    y = active_return.loc[common_idx]
    X = factor_df.loc[common_idx, factor_columns]

    # Add constant for alpha
    X_with_const = sm.add_constant(X)

    # Run OLS
    model = sm.OLS(y, X_with_const, missing="drop")
    results = model.fit()

    # Extract results
    reg_result = RegressionResult(
        alpha=results.params.get("const", 0.0),
        alpha_tstat=results.tvalues.get("const", 0.0),
        alpha_pvalue=results.pvalues.get("const", 0.0),
        betas={col: results.params.get(col, 0.0) for col in factor_columns},
        r_squared=results.rsquared,
        adj_r_squared=results.rsquared_adj,
        n_obs=int(results.nobs),
        residual_std=np.sqrt(results.mse_resid),
        summary_text=str(results.summary()),
    )

    return reg_result


# ─────────────────────────────────────────────────────────
# Step 6: Performance Metrics
# ─────────────────────────────────────────────────────────
@dataclass
class PerformanceMetrics:
    """Container for strategy performance statistics."""
    annualized_return: float = 0.0
    annualized_volatility: float = 0.0
    sharpe_ratio: float = 0.0
    max_drawdown: float = 0.0
    total_return: float = 0.0
    avg_monthly_return: float = 0.0
    win_rate: float = 0.0
    avg_weight: float = 0.0
    n_months: int = 0

    def to_dict(self) -> dict:
        return {
            "年化報酬率": f"{self.annualized_return:.2%}",
            "年化波動度": f"{self.annualized_volatility:.2%}",
            "夏普比率": f"{self.sharpe_ratio:.3f}",
            "最大回撤": f"{self.max_drawdown:.2%}",
            "累積總報酬": f"{self.total_return:.2%}",
            "月均報酬": f"{self.avg_monthly_return:.4%}",
            "勝率": f"{self.win_rate:.1%}",
            "平均持倉": f"{self.avg_weight:.1%}",
            "月數": self.n_months,
        }


def compute_performance_metrics(
    returns: pd.Series,
    rf: pd.Series = None,
    weights: pd.Series = None,
) -> PerformanceMetrics:
    """Calculate comprehensive performance statistics."""
    returns = returns.dropna()
    n = len(returns)

    if n == 0:
        return PerformanceMetrics()

    # Cumulative return
    cum_return = (1 + returns).prod() - 1

    # Annualized return
    years = n / 12
    ann_return = (1 + cum_return) ** (1 / years) - 1 if years > 0 else 0

    # Annualized volatility
    ann_vol = returns.std() * np.sqrt(12)

    # Sharpe ratio
    if rf is not None:
        rf_aligned = rf.reindex(returns.index).fillna(0)
        excess = returns - rf_aligned
        ann_excess = excess.mean() * 12
        sharpe = ann_excess / ann_vol if ann_vol > 0 else 0
    else:
        sharpe = ann_return / ann_vol if ann_vol > 0 else 0

    # Max drawdown
    cum_wealth = (1 + returns).cumprod()
    running_max = cum_wealth.cummax()
    drawdown = (cum_wealth - running_max) / running_max
    max_dd = drawdown.min()

    metrics = PerformanceMetrics(
        annualized_return=ann_return,
        annualized_volatility=ann_vol,
        sharpe_ratio=sharpe,
        max_drawdown=max_dd,
        total_return=cum_return,
        avg_monthly_return=returns.mean(),
        win_rate=(returns > 0).mean(),
        avg_weight=weights.mean() if weights is not None else 1.0,
        n_months=n,
    )

    return metrics


# ─────────────────────────────────────────────────────────
# Master Backtest Runner
# ─────────────────────────────────────────────────────────
@dataclass
class BacktestResult:
    """Complete backtest output container."""
    portfolio_df: pd.DataFrame = None
    value_signal: pd.Series = None
    momentum_signal: pd.Series = None
    vm_signal: pd.Series = None
    weights: pd.Series = None
    metrics_vm: PerformanceMetrics = None
    metrics_value_only: PerformanceMetrics = None
    metrics_buyhold: PerformanceMetrics = None
    regression_result: RegressionResult = None
    config: VMTimingConfig = None
    market_name: str = ""
    date_range: str = ""


def run_backtest(
    stock_returns: pd.Series,
    ep_series: pd.Series,
    rf_series: pd.Series,
    ff_factors: pd.DataFrame = None,
    config: VMTimingConfig = None,
    market_name: str = "US Market",
    start_date: str = None,
    end_date: str = None,
) -> BacktestResult:
    """
    Master function to run the complete VM Timing backtest.
    """
    if config is None:
        config = VMTimingConfig()

    result = BacktestResult(config=config, market_name=market_name)

    # ── Ensure unique indices ──
    stock_returns = stock_returns[~stock_returns.index.duplicated(keep='last')]
    ep_series = ep_series[~ep_series.index.duplicated(keep='last')]
    rf_series = rf_series[~rf_series.index.duplicated(keep='last')]

    # ── Filter date range ──
    if start_date:
        mask = stock_returns.index >= pd.Timestamp(start_date)
        stock_returns = stock_returns[mask]
        ep_series = ep_series.reindex(stock_returns.index)
        rf_series = rf_series.reindex(stock_returns.index)

    if end_date:
        mask = stock_returns.index <= pd.Timestamp(end_date)
        stock_returns = stock_returns[mask]
        ep_series = ep_series.reindex(stock_returns.index)
        rf_series = rf_series.reindex(stock_returns.index)

    result.date_range = f"{stock_returns.index.min():%Y-%m} ~ {stock_returns.index.max():%Y-%m}"

    # ── Step 2: Compute signals ──
    print(f"[{market_name}] Computing Value signal ...")
    # Use compute_value_signal which works with EP (Earnings Yield) series
    # This is the correct approach for both US (CAPE) and Taiwan (Trailing P/E) markets
    result.value_signal = compute_value_signal(
        ep_series,
        min_window=config.min_window,
    )

    lookback = config.short_momentum_lookback if config.use_short_momentum else config.momentum_lookback
    print(f"[{market_name}] Computing Momentum signal (lookback={lookback}m) ...")
    result.momentum_signal = compute_momentum_signal(
        stock_returns, rf_series.fillna(0),
        lookback=lookback,
        min_window=config.min_window,
    )

    # ── Step 3: Combined signal & weights ──
    print(f"[{market_name}] Computing VM signal & target weights ...")
    result.vm_signal = compute_vm_signal(
        result.value_signal, result.momentum_signal, config
    )
    result.weights = compute_target_weights(result.vm_signal, config)

    # ── Also compute Value-only weights for comparison ──
    value_only_signal = config.value_weight * result.value_signal.fillna(0) + config.momentum_weight * 0
    # Actually just use value signal directly for value-only strategy
    value_only_weights = compute_target_weights(result.value_signal.fillna(0), config)

    # ── Step 4: Portfolio returns ──
    print(f"[{market_name}] Computing portfolio returns ...")
    result.portfolio_df = compute_portfolio_returns(
        result.weights, stock_returns, rf_series.fillna(0), config
    )

    # Value-only portfolio
    value_only_df = compute_portfolio_returns(
        value_only_weights, stock_returns, rf_series.fillna(0), config
    )

    # ── Step 5: Factor attribution ──
    if ff_factors is not None and len(ff_factors) > 0:
        print(f"[{market_name}] Running factor attribution ...")
        result.regression_result = run_factor_attribution(
            result.portfolio_df["Portfolio_Return"],
            result.portfolio_df["BuyHold_Return"],
            ff_factors,
        )
        print(f"  {result.regression_result}")

    # ── Step 6: Performance metrics ──
    print(f"[{market_name}] Computing performance metrics ...")
    rf_aligned = rf_series.reindex(result.portfolio_df.index).fillna(0)

    result.metrics_vm = compute_performance_metrics(
        result.portfolio_df["Portfolio_Return_Net"],
        rf_aligned,
        result.portfolio_df["Weight"],
    )

    result.metrics_value_only = compute_performance_metrics(
        value_only_df["Portfolio_Return_Net"] if "Portfolio_Return_Net" in value_only_df.columns else value_only_df["Portfolio_Return"],
        rf_aligned.reindex(value_only_df.index).fillna(0),
        value_only_df["Weight"] if "Weight" in value_only_df.columns else None,
    )

    result.metrics_buyhold = compute_performance_metrics(
        result.portfolio_df["BuyHold_Return"],
        rf_aligned,
    )

    print(f"[{market_name}] Backtest complete!")
    print(f"  VM Timing: {result.metrics_vm.annualized_return:.2%} return, "
          f"{result.metrics_vm.sharpe_ratio:.3f} Sharpe")
    print(f"  Buy & Hold: {result.metrics_buyhold.annualized_return:.2%} return, "
          f"{result.metrics_buyhold.sharpe_ratio:.3f} Sharpe")

    return result

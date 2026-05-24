from data_fetcher import fetch_shiller_data, fetch_ff_factors, fetch_sp500_returns
from vm_timing_engine import VMTimingConfig, run_backtest

s = fetch_shiller_data()
f = fetch_ff_factors()
r = fetch_sp500_returns(s)
config = VMTimingConfig()
res = run_backtest(r["Total_Return"], r["EP"], f["RF"].reindex(r.index).fillna(0), f, config, "US S&P 500")

print(res.portfolio_df.tail(5))

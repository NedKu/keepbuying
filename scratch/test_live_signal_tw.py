import pandas as pd
import yfinance as yf
from data_fetcher import fetch_tw0050_data, fetch_tw_pe_data
from vm_timing_engine import (
    VMTimingConfig, compute_value_signal, compute_momentum_signal,
    compute_vm_signal, compute_target_weights
)

# 1. Fetch history
tw_df = fetch_tw0050_data()
tw_pe = fetch_tw_pe_data()

stock_ret = tw_df["Total_Return"].dropna()
ep = tw_pe["EP"].reindex(stock_ret.index).interpolate()
rf = tw_df["RF_Monthly"].reindex(stock_ret.index).fillna(0.015 / 12)

# 2. Get last hist row
last_idx = stock_ret.index[-1]
last_price = tw_df["Price"].iloc[-1]
last_ep = ep.iloc[-1]
print("Last Hist Date:", last_idx, "Price:", last_price, "EP:", last_ep)

# 3. Get live price
ticker = yf.Ticker("0050.TW")
hist = ticker.history(period="1d")
live_price = hist["Close"].iloc[0]
live_date = pd.Timestamp.now().normalize()
print("Live Date:", live_date, "Price:", live_price)

# 4. Create extended series
prices = pd.concat([tw_df["Price"], pd.Series([live_price], index=[live_date])])
# Scale EP using inverse price change (EP = 1 / P/E, so EP is inversely proportional to price)
live_ep = last_ep * (last_price / live_price)
eps = pd.concat([ep, pd.Series([live_ep], index=[live_date])])

total_returns = pd.concat([stock_ret, pd.Series([live_price / last_price - 1.0], index=[live_date])])
rf_series = pd.concat([rf, pd.Series([0.015 / 12], index=[live_date])])

# 5. Compute signals
config = VMTimingConfig()
val_sig = compute_value_signal(eps, min_window=config.min_window)
mom_sig = compute_momentum_signal(total_returns, rf_series, lookback=config.momentum_lookback, min_window=config.min_window)
vm_sig = compute_vm_signal(val_sig, mom_sig, config)
weights = compute_target_weights(vm_sig, config)

print("\n--- Live Signal Outputs for Taiwan ---")
print("Live Value Signal:", val_sig.iloc[-1])
print("Live Momentum Signal:", mom_sig.iloc[-1])
print("Live VM Signal:", vm_sig.iloc[-1])
print("Live Target Weight (Stock %):", weights.iloc[-1])

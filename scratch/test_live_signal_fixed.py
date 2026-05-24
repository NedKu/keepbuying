import pandas as pd
import yfinance as yf
from data_fetcher import fetch_shiller_data, fetch_sp500_returns, fetch_ff_factors
from vm_timing_engine import (
    VMTimingConfig, compute_value_signal, compute_momentum_signal,
    compute_vm_signal, compute_target_weights
)

# 1. Fetch history
s = fetch_shiller_data()
f = fetch_ff_factors()
r = fetch_sp500_returns(s)

# 2. Get last hist row
last_idx = r.index[-1]
last_price = r["Price"].iloc[-1]
last_cape = r["CAPE"].iloc[-1]
print("Last Hist Date:", last_idx, "Price:", last_price, "CAPE:", last_cape)

# 3. Get live price
ticker = yf.Ticker("^GSPC")
hist = ticker.history(period="1d")
live_price = hist["Close"].iloc[0]
live_date = pd.Timestamp.now().normalize()
print("Live Date:", live_date, "Price:", live_price)

# 4. Create extended DataFrames
prices = pd.concat([r["Price"], pd.Series([live_price], index=[live_date])])
# Calculate live CAPE
live_cape = last_cape * (live_price / last_price)
capes = pd.concat([r["CAPE"], pd.Series([live_cape], index=[live_date])])
eps = 1.0 / capes

# Calculate returns
total_returns = pd.concat([r["Total_Return"], pd.Series([live_price / last_price - 1.0], index=[live_date])])
rf_series = pd.concat([f["RF"].reindex(r.index).fillna(0), pd.Series([0.0], index=[live_date])])

# 5. Compute signals
config = VMTimingConfig()
val_sig = compute_value_signal(eps, min_window=config.min_window)
mom_sig = compute_momentum_signal(total_returns, rf_series, lookback=config.momentum_lookback, min_window=config.min_window)
vm_sig = compute_vm_signal(val_sig, mom_sig, config)
weights = compute_target_weights(vm_sig, config)

print("\n--- Live Signal Outputs ---")
print("Live Value Signal:", val_sig.iloc[-1])
print("Live Momentum Signal:", mom_sig.iloc[-1])
print("Live VM Signal:", vm_sig.iloc[-1])
print("Live Target Weight (Stock %):", weights.iloc[-1])

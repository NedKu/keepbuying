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

# 4. Append to series
new_idx = r.index.append(pd.Index([live_date]))
prices = pd.concat([r["Price"], pd.Series([live_price], index=[live_date])])
capes = pd.concat([r["CAPE"], pd.Series([last_cape * (live_price / last_price), index=[live_date])]) # Oops, syntax error here, let's fix it: Series has closing paren
# Let's fix that syntax error in the next lines.

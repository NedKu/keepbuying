import yfinance as yf

for symbol in ["^GSPC", "0050.TW"]:
    try:
        ticker = yf.Ticker(symbol)
        hist = ticker.history(period="1d")
        if not hist.empty:
            print(f"Symbol: {symbol}, Date: {hist.index[0]}, Close: {hist['Close'].iloc[0]}")
        else:
            # Try getting fast info
            print(f"Symbol: {symbol}, history empty, trying fast_info...")
            print(f"Price: {ticker.fast_info['lastPrice']}")
    except Exception as e:
        print(f"Error fetching {symbol}: {e}")

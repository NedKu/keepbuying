"""
Test multiple approaches to get real Taiwan TAIEX P/E data:
1. Yahoo Finance ^TWII trailingPE
2. FinMind free API for TaiwanStockPER on 0050.TW
3. TWSE new OpenAPI endpoint
"""
import requests
import json

print("=" * 60)
print("Test 1: Yahoo Finance ^TWII trailingPE")
print("=" * 60)
try:
    import yfinance as yf
    twii = yf.Ticker("^TWII")
    info = twii.info
    print("trailingPE:", info.get("trailingPE"))
    print("forwardPE:", info.get("forwardPE"))
    print("trailingEps:", info.get("trailingEps"))
    # Try 0050
    print("\n--- 0050.TW ---")
    tw50 = yf.Ticker("0050.TW")
    info50 = tw50.info
    print("trailingPE:", info50.get("trailingPE"))
    print("forwardPE:", info50.get("forwardPE"))
except Exception as e:
    print("YFinance error:", e)

print("\n" + "=" * 60)
print("Test 2: FinMind free API - TaiwanStockPER for 0050")
print("=" * 60)
try:
    url = "https://api.finmindtrade.com/api/v4/data"
    params = {
        "dataset": "TaiwanStockPER",
        "data_id": "0050",
        "start_date": "2020-01-01",
        "token": ""  # free tier, no token needed for basic access
    }
    resp = requests.get(url, params=params, timeout=15)
    print("Status:", resp.status_code)
    data = resp.json()
    print("Keys:", data.keys())
    if "data" in data and len(data["data"]) > 0:
        print("Fields:", data["data"][0].keys())
        print("Latest 5 rows:")
        for row in data["data"][-5:]:
            print(row)
    else:
        print("data:", str(data)[:300])
except Exception as e:
    print("FinMind error:", e)

print("\n" + "=" * 60)
print("Test 3: TWSE OpenAPI v1")
print("=" * 60)
try:
    # Check swagger to find index PE endpoint
    resp = requests.get("https://openapi.twse.com.tw/v1/swagger.json", timeout=10)
    print("Status:", resp.status_code)
    swagger = resp.json()
    paths = list(swagger.get("paths", {}).keys())
    # Filter for PE-related paths
    pe_paths = [p for p in paths if any(k in p.lower() for k in ["pe", "bwib", "yield", "mi_index"])]
    print("PE-related paths:", pe_paths[:20])
except Exception as e:
    print("OpenAPI error:", e)

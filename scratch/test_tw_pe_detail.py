"""
Test TWSE OpenAPI t187ap46_L paths for PE data,
and also test fetching 0050.TW historical PE via yfinance quarterly earnings.
"""
import requests
import json

print("=" * 60)
print("Test TWSE OpenAPI t187ap46_L (PE/Yield/PB data)")
print("=" * 60)
try:
    # This path appears to be for listed company PE, yield, PB
    url = "https://openapi.twse.com.tw/v1/opendata/t187ap46_L"
    headers = {"User-Agent": "Mozilla/5.0"}
    resp = requests.get(url, headers=headers, timeout=15)
    print("Status:", resp.status_code)
    data = resp.json()
    print("Type:", type(data))
    if isinstance(data, list) and len(data) > 0:
        print("First row keys:", data[0].keys())
        print("First row:", data[0])
        print("Total rows:", len(data))
        # Find 加權指數 or market-wide entry
        for row in data[:10]:
            print(row)
    elif isinstance(data, dict):
        print("Dict keys:", data.keys())
        print(str(data)[:500])
except Exception as e:
    print("Error:", e)

print("\n" + "=" * 60)
print("Test TWSE t187ap46_L_21 (latest quarter)")
print("=" * 60)
try:
    url = "https://openapi.twse.com.tw/v1/opendata/t187ap46_L_21"
    resp = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
    print("Status:", resp.status_code)
    data = resp.json()
    if isinstance(data, list) and len(data) > 0:
        print("First row:", data[0])
        print("Total rows:", len(data))
    else:
        print(str(data)[:300])
except Exception as e:
    print("Error:", e)

print("\n" + "=" * 60)
print("Test yfinance 0050.TW quarterly financials for historical PE")
print("=" * 60)
try:
    import yfinance as yf
    tw50 = yf.Ticker("0050.TW")
    # Get quarterly earnings
    qe = tw50.quarterly_earnings
    print("Quarterly earnings:", qe)
    # Get income statement
    fin = tw50.quarterly_income_stmt
    print("Income stmt columns:", fin.columns.tolist() if fin is not None else "None")
    # Get fast_info
    fi = tw50.fast_info
    print("last_price:", fi.last_price)
    # Try info PE directly
    info = tw50.info
    print("trailingPE:", info.get("trailingPE"))
    print("trailingEps:", info.get("trailingEps"))
    print("earningsQuarterlyGrowth:", info.get("earningsQuarterlyGrowth"))
except Exception as e:
    print("Error:", e)

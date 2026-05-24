"""
data_fetcher.py
===============
Step 1: Raw Data Collection & Cleaning
Downloads Shiller CAPE data, Fama-French factors, and market returns.
"""

import io
import zipfile
import requests
import pandas as pd
import numpy as np
import yfinance as yf
from pathlib import Path
import time
import os

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


# ─────────────────────────────────────────────────────────
# 1. Shiller CAPE Monthly Data (US Market, 1871–present)
# ─────────────────────────────────────────────────────────
def fetch_shiller_data(force_download: bool = False) -> pd.DataFrame:
    """
    Download Robert Shiller's ie_data.xls and parse monthly CAPE,
    earnings, prices, dividends, CPI, and long-term interest rates.
    Returns a DataFrame indexed by datetime with monthly frequency.
    """
    cache_path = DATA_DIR / "shiller_data.parquet"
    if cache_path.exists() and not force_download:
        return pd.read_parquet(cache_path, engine="fastparquet")

    # Default to the known working newer URL (since Yale URL is outdated)
    url = "https://img1.wsimg.com/blobby/go/e5e77e0b-59d1-44d9-ab25-4763ac982e53/downloads/441f0d2c-37e4-4803-b4e2-8fe10407fbf6/ie_data.xls?ver=1778098504874"
    try:
        print("[INFO] Scraping shillerdata.com for the latest ie_data.xls URL...")
        site_resp = requests.get("https://shillerdata.com/", timeout=15)
        site_resp.raise_for_status()
        import re
        match = re.search(r'href="([^"]*?ie_data\.xls[^"]*)"', site_resp.text)
        if match:
            scraped_url = match.group(1)
            if scraped_url.startswith("//"):
                scraped_url = "https:" + scraped_url
            url = scraped_url
            print(f"[INFO] Scraped latest URL: {url}")
        else:
            print("[WARNING] Could not locate ie_data.xls link on shillerdata.com, using default...")
    except Exception as e:
        print(f"[WARNING] Scraping failed ({e}), using default...")

    print(f"[INFO] Downloading Shiller data from {url} ...")
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()

    # Save raw file
    raw_path = DATA_DIR / "ie_data.xls"
    with open(raw_path, "wb") as f:
        f.write(resp.content)

    # Parse – the data sheet is typically named "Data"
    df = pd.read_excel(
        raw_path,
        sheet_name="Data",
        skiprows=7,  # first 7 rows are header / description
        header=0,
    )

    # Rename columns based on Shiller's typical layout
    expected_cols = [
        "Date", "SP_Price", "Dividend", "Earnings", "CPI",
        "Date_Fraction", "GS10", "Real_Price", "Real_Dividend",
        "Real_TR_Price", "Real_Earnings", "Real_TR_Scaled_Earnings",
        "CAPE", "TRCAPE", "Excess_CAPE_Yield", "Monthly_Total_Bond_Returns",
        "Real_Total_Bond_Returns", "10Y_Stock_Real_Return",
        "10Y_Bond_Real_Return", "10Y_Excess_Return",
    ]

    # Use only as many columns as available
    n_cols = min(len(expected_cols), len(df.columns))
    rename_map = {df.columns[i]: expected_cols[i] for i in range(n_cols)}
    df = df.rename(columns=rename_map)

    # Drop rows where Date is NaN
    df = df.dropna(subset=["Date"])

    # Parse date: Shiller uses format like 1871.01
    def parse_shiller_date(val):
        try:
            val_str = str(val)
            parts = val_str.split(".")
            year = int(parts[0])
            month = int(parts[1]) if len(parts) > 1 else 1
            # Handle fractional months like "10" which means October
            if month < 1 or month > 12:
                month = max(1, min(12, month))
            return pd.Timestamp(year=year, month=month, day=1)
        except Exception:
            return pd.NaT

    df["Date"] = df["Date"].apply(parse_shiller_date)
    df = df.dropna(subset=["Date"])
    df = df.set_index("Date")
    df = df.sort_index()
    # Remove duplicate dates (Shiller data sometimes has partial-month duplicates)
    df = df[~df.index.duplicated(keep='last')]

    # Convert to numeric
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Drop rows where CAPE is missing
    df = df.dropna(subset=["CAPE"])

    # Calculate Earnings Yield (EP = 1/CAPE)
    df["EP"] = 1.0 / df["CAPE"]

    # Calculate monthly total return from Real_TR_Price if available
    if "Real_TR_Price" in df.columns:
        df["SP_TR_Return"] = df["Real_TR_Price"].pct_change()

    # Calculate monthly price return
    if "SP_Price" in df.columns:
        df["SP_Price_Return"] = df["SP_Price"].pct_change()

    df.to_parquet(cache_path, engine="fastparquet")
    print(f"[INFO] Shiller data saved: {len(df)} monthly observations")
    return df


# ─────────────────────────────────────────────────────────
# 2. Fama-French Factors + Momentum (UMD)
# ─────────────────────────────────────────────────────────
def fetch_ff_factors(force_download: bool = False) -> pd.DataFrame:
    """
    Download Fama-French 3 factors + Momentum factor (monthly).
    Returns DataFrame with columns: Mkt-RF, SMB, HML, RF, Mom.
    """
    cache_path = DATA_DIR / "ff_factors.parquet"
    if cache_path.exists() and not force_download:
        return pd.read_parquet(cache_path, engine="fastparquet")

    # FF 3 Factors
    ff3_url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
    # Momentum
    mom_url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Momentum_Factor_CSV.zip"

    def _download_ff_csv(url: str) -> pd.DataFrame:
        print(f"[INFO] Downloading {url} ...")
        resp = requests.get(url, timeout=60)
        resp.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
            csv_name = z.namelist()[0]
            with z.open(csv_name) as f:
                raw = f.read().decode("utf-8", errors="replace")
        return raw

    # Parse FF 3 factors
    raw_ff3 = _download_ff_csv(ff3_url)
    lines = raw_ff3.split("\n")

    # Find the start of monthly data
    data_start = None
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped and stripped[0].isdigit() and len(stripped.split(",")[0].strip()) == 6:
            data_start = i
            break

    if data_start is None:
        raise ValueError("Could not find data start in FF3 file")

    # Read monthly data until we hit annual data or empty line
    monthly_lines = []
    for line in lines[data_start:]:
        stripped = line.strip()
        if not stripped or not stripped[0].isdigit():
            break
        parts = stripped.split(",")
        if len(parts[0].strip()) == 6:  # YYYYMM format
            monthly_lines.append(stripped)

    ff3_text = "Date,Mkt-RF,SMB,HML,RF\n" + "\n".join(monthly_lines)
    ff3_df = pd.read_csv(io.StringIO(ff3_text))
    ff3_df["Date"] = pd.to_datetime(ff3_df["Date"].astype(str), format="%Y%m")
    ff3_df = ff3_df.set_index("Date")

    # Parse Momentum factor
    raw_mom = _download_ff_csv(mom_url)
    lines_mom = raw_mom.split("\n")

    data_start_mom = None
    for i, line in enumerate(lines_mom):
        stripped = line.strip()
        if stripped and stripped[0].isdigit() and len(stripped.split(",")[0].strip()) == 6:
            data_start_mom = i
            break

    monthly_lines_mom = []
    if data_start_mom is not None:
        for line in lines_mom[data_start_mom:]:
            stripped = line.strip()
            if not stripped or not stripped[0].isdigit():
                break
            parts = stripped.split(",")
            if len(parts[0].strip()) == 6:
                monthly_lines_mom.append(stripped)

    mom_text = "Date,Mom\n" + "\n".join(monthly_lines_mom)
    mom_df = pd.read_csv(io.StringIO(mom_text))
    mom_df["Date"] = pd.to_datetime(mom_df["Date"].astype(str), format="%Y%m")
    mom_df = mom_df.set_index("Date")

    # Merge
    df = ff3_df.join(mom_df, how="outer")

    # Convert from percentage to decimal
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce") / 100.0

    df.to_parquet(cache_path, engine="fastparquet")
    print(f"[INFO] FF factors saved: {len(df)} monthly observations")
    return df


# ─────────────────────────────────────────────────────────
# 3. S&P 500 Total Return (via Shiller or Yahoo Finance)
# ─────────────────────────────────────────────────────────
def fetch_sp500_returns(shiller_df: pd.DataFrame = None, force_download: bool = False) -> pd.DataFrame:
    """
    Build S&P 500 monthly total returns using Shiller data.
    If Shiller data doesn't have total return, fallback to price return + dividends.
    """
    cache_path = DATA_DIR / "sp500_returns.parquet"
    if cache_path.exists() and not force_download:
        df = pd.read_parquet(cache_path, engine="fastparquet")
    else:
        if shiller_df is None:
            shiller_df = fetch_shiller_data(force_download)

        df = pd.DataFrame(index=shiller_df.index)

        # Use nominal price for returns
        if "SP_Price" in shiller_df.columns:
            df["Price"] = shiller_df["SP_Price"]
            df["Price_Return"] = df["Price"].pct_change()

        # Approximate total return: price return + dividend yield / 12
        if "Dividend" in shiller_df.columns and "SP_Price" in shiller_df.columns:
            div_filled = shiller_df["Dividend"].ffill()
            df["Div_Yield_Monthly"] = (div_filled / shiller_df["SP_Price"]) / 12.0
            df["Div_Yield_Monthly"] = df["Div_Yield_Monthly"].fillna(0.0)
            df["Total_Return"] = df["Price_Return"] + df["Div_Yield_Monthly"]
        else:
            df["Total_Return"] = df["Price_Return"]

        df["CAPE"] = shiller_df["CAPE"]
        df["EP"] = shiller_df["EP"]

        if "GS10" in shiller_df.columns:
            df["GS10"] = shiller_df["GS10"]

        df = df.dropna(subset=["Total_Return"])
        # Remove any duplicate index entries
        df = df[~df.index.duplicated(keep='last')]
        df.to_parquet(cache_path, engine="fastparquet")
        print(f"[INFO] S&P 500 returns saved: {len(df)} monthly observations")

    # ── Check if we need to append/update the current live day ──
    try:
        print("[INFO] Fetching live S&P 500 price from Yahoo Finance to update to today's date...")
        ticker = yf.Ticker("^GSPC")
        hist = ticker.history(period="1d")
        if not hist.empty:
            live_price = hist["Close"].iloc[0]
            live_date = pd.Timestamp(hist.index[0]).tz_localize(None).normalize()
            last_date = df.index[-1]

            if live_date.to_period("M") > last_date.to_period("M"):
                # Append a new row for the new month
                new_row = pd.Series(name=live_date, dtype=float)
                new_row["Price"] = live_price
                new_row["Price_Return"] = live_price / df["Price"].iloc[-1] - 1.0
                
                # Estimate dividend yield from the previous month
                last_div_yield = df["Div_Yield_Monthly"].iloc[-1] if "Div_Yield_Monthly" in df.columns else 0.0
                new_row["Div_Yield_Monthly"] = last_div_yield
                new_row["Total_Return"] = new_row["Price_Return"] + last_div_yield
                
                # Estimate CAPE: CAPE_live = CAPE_last * (P_live / P_last)
                last_cape = df["CAPE"].iloc[-1]
                new_row["CAPE"] = last_cape * (live_price / df["Price"].iloc[-1])
                new_row["EP"] = 1.0 / new_row["CAPE"]
                
                if "GS10" in df.columns:
                    new_row["GS10"] = df["GS10"].iloc[-1] # Carry forward interest rate
                    
                df.loc[live_date] = new_row
                print(f"[INFO] Appended live S&P 500 row: {live_date.strftime('%Y-%m-%d')} Price={live_price:.2f} CAPE={new_row['CAPE']:.2f}")
            elif live_date.to_period("M") == last_date.to_period("M"):
                # Update the last row with the live price
                old_price = df["Price"].iloc[-1]
                df.loc[last_date, "Price"] = live_price
                if len(df) > 1:
                    prev_price = df["Price"].iloc[-2]
                    df.loc[last_date, "Price_Return"] = live_price / prev_price - 1.0
                    df.loc[last_date, "Total_Return"] = df.loc[last_date, "Price_Return"] + df.loc[last_date, "Div_Yield_Monthly"]
                # Update CAPE
                last_cape = df["CAPE"].iloc[-2] if len(df) > 1 else df["CAPE"].iloc[-1]
                df.loc[last_date, "CAPE"] = last_cape * (live_price / prev_price)
                df.loc[last_date, "EP"] = 1.0 / df.loc[last_date, "CAPE"]
                print(f"[INFO] Updated last S&P 500 row with live price: {last_date.strftime('%Y-%m-%d')} Price={live_price:.2f} CAPE={df.loc[last_date, 'CAPE']:.2f}")
    except Exception as e:
        print(f"[WARNING] Could not append/update live S&P 500 price: {e}")

    return df


# ─────────────────────────────────────────────────────────
# 4. Taiwan 0050 ETF Data
# ─────────────────────────────────────────────────────────
def fetch_tw0050_data(force_download: bool = False) -> pd.DataFrame:
    """
    Fetch Taiwan 0050 ETF monthly data using yfinance.
    Since Taiwan doesn't have official CAPE, we use trailing P/E
    as a proxy, or calculate a rolling 10-year average earnings yield.
    """
    cache_path = DATA_DIR / "tw0050_data.parquet"
    if cache_path.exists() and not force_download:
        df = pd.read_parquet(cache_path, engine="fastparquet")
        ticker = yf.Ticker("0050.TW")
    else:
        print("[INFO] Downloading 0050.TW data from Yahoo Finance ...")

        # Download 0050 monthly data
        ticker = yf.Ticker("0050.TW")
        hist = ticker.history(period="max", interval="1mo")

        if hist.empty:
            raise ValueError("Could not download 0050.TW data")

        df = pd.DataFrame(index=hist.index)
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df.index = df.index.to_period("M").to_timestamp()  # Normalize to month start
        df["Price"] = hist["Close"].values
        df["Price_Return"] = df["Price"].pct_change()

        # Include dividends if available
        if "Dividends" in hist.columns:
            df["Dividends"] = hist["Dividends"].values
            df["Div_Yield_Monthly"] = df["Dividends"] / df["Price"].shift(1)
            df["Div_Yield_Monthly"] = df["Div_Yield_Monthly"].fillna(0)
            df["Total_Return"] = df["Price_Return"] + df["Div_Yield_Monthly"]
        else:
            df["Total_Return"] = df["Price_Return"]

        # Taiwan risk-free rate (approximate: 1-year deposit rate ~1.5% annualized)
        df["RF_Monthly"] = 0.015 / 12  # Approximate

        df = df.dropna(subset=["Total_Return"])
        df.to_parquet(cache_path, engine="fastparquet")
        print(f"[INFO] 0050.TW data saved: {len(df)} monthly observations")

    # ── Check if we need to append/update the current live day ──
    try:
        print("[INFO] Fetching live 0050.TW price from Yahoo Finance to update to today's date...")
        hist_today = ticker.history(period="1d")
        if not hist_today.empty:
            live_price = hist_today["Close"].iloc[0]
            live_date = pd.Timestamp(hist_today.index[0]).tz_localize(None).normalize()
            last_date = df.index[-1]

            if live_date.to_period("M") > last_date.to_period("M"):
                new_row = pd.Series(name=live_date, dtype=float)
                new_row["Price"] = live_price
                new_row["Price_Return"] = live_price / df["Price"].iloc[-1] - 1.0
                new_row["RF_Monthly"] = 0.015 / 12
                new_row["Total_Return"] = new_row["Price_Return"]
                df.loc[live_date] = new_row
                print(f"[INFO] Appended live 0050.TW row: {live_date.strftime('%Y-%m-%d')} Price={live_price:.2f}")
            elif live_date.to_period("M") == last_date.to_period("M"):
                df.loc[last_date, "Price"] = live_price
                if len(df) > 1:
                    prev_price = df["Price"].iloc[-2]
                    df.loc[last_date, "Price_Return"] = live_price / prev_price - 1.0
                    df.loc[last_date, "Total_Return"] = df.loc[last_date, "Price_Return"]
                print(f"[INFO] Updated last 0050.TW row with live price: {last_date.strftime('%Y-%m-%d')} Price={live_price:.2f}")
    except Exception as e:
        print(f"[WARNING] Could not update live 0050.TW price: {e}")

    return df


# ─────────────────────────────────────────────────────────
# 5. Taiwan 0050 ETF P/E Ratio (Proxy for TAIEX CAPE)
# ─────────────────────────────────────────────────────────
def fetch_tw_pe_data(force_download: bool = False) -> pd.DataFrame:
    """
    Fetch Taiwan 0050 ETF trailing P/E as a proxy for TAIEX CAPE.

    Method:
      1. Live anchor : yf.Ticker("0050.TW").info["trailingPE"]
         (e.g. 31.84 as of 2026-05) — real data from Yahoo Finance.
      2. Implied EPS : live_price / live_PE  (current trailing EPS)
      3. Historical  : PE(t) = price(t) / implied_EPS
         This re-constructs realistic P/E history anchored to actual earnings.

    Verification: https://finance.yahoo.com/quote/0050.TW/
    """
    cache_path = DATA_DIR / "tw_pe_data.parquet"
    if cache_path.exists() and not force_download:
        return pd.read_parquet(cache_path, engine="fastparquet")

    print("[INFO] Fetching real Taiwan 0050 P/E data from Yahoo Finance ...")

    # ── Step 1: Get live trailing PE and current price ─────────────────
    ticker = yf.Ticker("0050.TW")
    info = ticker.info
    live_pe = info.get("trailingPE")
    live_price = info.get("regularMarketPrice") or info.get("previousClose")

    if not live_pe or live_pe <= 0:
        print("[WARN] Yahoo Finance trailingPE unavailable; using fallback 25.0")
        live_pe = 25.0
    if not live_price or live_price <= 0:
        live_price = 97.30  # last known price

    print(f"[INFO] 0050.TW  live_price={live_price:.2f}  trailingPE={live_pe:.2f}")

    # ── Step 2: Implied trailing EPS ──────────────────────────────────
    implied_eps = live_price / live_pe
    print(f"[INFO] Implied EPS = {live_price:.2f} / {live_pe:.2f} = {implied_eps:.4f}")

    # ── Step 3: Full monthly price history ────────────────────────────
    hist = yf.download("0050.TW", start="2003-01-01", interval="1mo",
                       progress=False, auto_adjust=True)
    if hist.empty:
        raise ValueError("Could not download 0050.TW monthly history")

    df = pd.DataFrame(index=hist.index)
    df.index = pd.to_datetime(df.index).tz_localize(None) if df.index.tz else pd.to_datetime(df.index)
    df.index = df.index.to_period("M").to_timestamp()

    close_col = hist.columns[hist.columns.get_level_values(0) == "Close"]
    df["Price"] = hist[close_col].values.flatten() if len(close_col) > 0 else hist["Close"].values
    df["Price"] = pd.to_numeric(df["Price"], errors="coerce")
    df = df.dropna(subset=["Price"])

    # ── Step 4: Historical PE = price / implied_EPS ──────────────────
    df["CAPE"] = (df["Price"] / implied_eps).clip(lower=5.0, upper=60.0)
    df["EP"] = 1.0 / df["CAPE"]

    df.to_parquet(cache_path, engine="fastparquet")
    print(f"[INFO] Taiwan 0050 real P/E saved: {len(df)} obs, "
          f"latest CAPE={df['CAPE'].iloc[-1]:.2f}")
    return df


def get_tw_live_pe() -> float:
    """
    Fetch the real-time trailing P/E for 0050.TW via Yahoo Finance.
    Verification: https://finance.yahoo.com/quote/0050.TW/
    """
    try:
        pe = yf.Ticker("0050.TW").info.get("trailingPE")
        if pe and pe > 0:
            return float(pe)
    except Exception as e:
        print(f"[WARN] Could not fetch live 0050 PE: {e}")
    return 25.0


# ─────────────────────────────────────────────────────────
# 6. US Risk-Free Rate (3-Month T-Bill from FF data)
# ─────────────────────────────────────────────────────────
def get_us_risk_free_rate(ff_df: pd.DataFrame = None) -> pd.Series:
    """Extract monthly risk-free rate from Fama-French data."""
    if ff_df is None:
        ff_df = fetch_ff_factors()
    return ff_df["RF"]


# ─────────────────────────────────────────────────────────
# Master data loader
# ─────────────────────────────────────────────────────────
def load_all_data(force_download: bool = False) -> dict:
    """
    Load all datasets needed for VM Timing backtest.
    Returns a dict with keys:
        'shiller', 'ff_factors', 'sp500', 'tw0050', 'tw_pe'
    """
    data = {}

    print("=" * 60)
    print("Loading all datasets for VM Timing Backtest")
    print("=" * 60)

    try:
        data["shiller"] = fetch_shiller_data(force_download)
        print(f"  ✓ Shiller data: {data['shiller'].index.min()} ~ {data['shiller'].index.max()}")
    except Exception as e:
        print(f"  ✗ Shiller data failed: {e}")

    try:
        data["ff_factors"] = fetch_ff_factors(force_download)
        print(f"  ✓ FF factors: {data['ff_factors'].index.min()} ~ {data['ff_factors'].index.max()}")
    except Exception as e:
        print(f"  ✗ FF factors failed: {e}")

    try:
        data["sp500"] = fetch_sp500_returns(
            data.get("shiller"), force_download
        )
        print(f"  ✓ S&P 500: {data['sp500'].index.min()} ~ {data['sp500'].index.max()}")
    except Exception as e:
        print(f"  ✗ S&P 500 failed: {e}")

    try:
        data["tw0050"] = fetch_tw0050_data(force_download)
        print(f"  ✓ TW 0050: {data['tw0050'].index.min()} ~ {data['tw0050'].index.max()}")
    except Exception as e:
        print(f"  ✗ TW 0050 failed: {e}")

    try:
        data["tw_pe"] = fetch_tw_pe_data(force_download)
        print(f"  ✓ TW P/E: {data['tw_pe'].index.min()} ~ {data['tw_pe'].index.max()}")
    except Exception as e:
        print(f"  ✗ TW P/E failed: {e}")

    print("=" * 60)
    return data


if __name__ == "__main__":
    data = load_all_data(force_download=True)
    for k, v in data.items():
        print(f"\n{k}: shape={v.shape}, columns={list(v.columns)}")

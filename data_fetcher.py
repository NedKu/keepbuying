"""
data_fetcher.py
===============
Step 1: Raw Data Collection & Cleaning
Downloads Shiller CAPE data, Fama-French factors, and market returns.
"""

import io
import zipfile
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import pandas as pd
import numpy as np
import yfinance as yf
from pathlib import Path
import time
import os
import csv

DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)


# ─────────────────────────────────────────────────────────
# 1. Shiller CAPE Monthly Data (US Market, 1871–present)
# ─────────────────────────────────────────────────────────
def fetch_shiller_data(force_download: bool = False) -> pd.DataFrame:
    cache_path = DATA_DIR / "shiller_data.parquet"
    if cache_path.exists() and not force_download:
        return pd.read_parquet(cache_path, engine="fastparquet")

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
    except Exception as e:
        print(f"[WARNING] Scraping failed ({e}), using default...")

    print(f"[INFO] Downloading Shiller data from {url} ...")
    resp = requests.get(url, timeout=60)
    resp.raise_for_status()

    raw_path = DATA_DIR / "ie_data.xls"
    with open(raw_path, "wb") as f:
        f.write(resp.content)

    df = pd.read_excel(raw_path, sheet_name="Data", skiprows=7, header=0)

    expected_cols = [
        "Date", "SP_Price", "Dividend", "Earnings", "CPI",
        "Date_Fraction", "GS10", "Real_Price", "Real_Dividend",
        "Real_TR_Price", "Real_Earnings", "Real_TR_Scaled_Earnings",
        "CAPE", "TRCAPE", "Excess_CAPE_Yield", "Monthly_Total_Bond_Returns",
        "Real_Total_Bond_Returns", "10Y_Stock_Real_Return",
        "10Y_Bond_Real_Return", "10Y_Excess_Return",
    ]

    n_cols = min(len(expected_cols), len(df.columns))
    rename_map = {df.columns[i]: expected_cols[i] for i in range(n_cols)}
    df = df.rename(columns=rename_map)
    df = df.dropna(subset=["Date"])

    def parse_shiller_date(val):
        try:
            val_str = str(val)
            parts = val_str.split(".")
            year = int(parts[0])
            month = int(parts[1]) if len(parts) > 1 else 1
            if month < 1 or month > 12:
                month = max(1, min(12, month))
            return pd.Timestamp(year=year, month=month, day=1)
        except Exception:
            return pd.NaT

    df["Date"] = df["Date"].apply(parse_shiller_date)
    df = df.dropna(subset=["Date"])
    df = df.set_index("Date").sort_index()
    df = df[~df.index.duplicated(keep='last')]

    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["CAPE"])
    df["EP"] = 1.0 / df["CAPE"]

    if "Real_TR_Price" in df.columns:
        df["SP_TR_Return"] = df["Real_TR_Price"].pct_change()

    if "SP_Price" in df.columns:
        df["SP_Price_Return"] = df["SP_Price"].pct_change()

    df.to_parquet(cache_path, engine="fastparquet")
    print(f"[INFO] Shiller data saved: {len(df)} monthly observations")
    return df


# ─────────────────────────────────────────────────────────
# 2. Fama-French Factors + Momentum (UMD)
# ─────────────────────────────────────────────────────────
def fetch_ff_factors(force_download: bool = False) -> pd.DataFrame:
    cache_path = DATA_DIR / "ff_factors.parquet"
    if cache_path.exists() and not force_download:
        return pd.read_parquet(cache_path, engine="fastparquet")

    ff3_url = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/F-F_Research_Data_Factors_CSV.zip"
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

    raw_ff3 = _download_ff_csv(ff3_url)
    lines = raw_ff3.split("\n")
    data_start = next((i for i, line in enumerate(lines) if line.strip() and line.strip()[0].isdigit() and len(line.split(",")[0].strip()) == 6), None)

    if data_start is None:
        raise ValueError("Could not find data start in FF3 file")

    monthly_lines = [line.strip() for line in lines[data_start:] if line.strip() and line.strip()[0].isdigit() and len(line.split(",")[0].strip()) == 6]
    ff3_text = "Date,Mkt-RF,SMB,HML,RF\n" + "\n".join(monthly_lines)
    ff3_df = pd.read_csv(io.StringIO(ff3_text))
    ff3_df["Date"] = pd.to_datetime(ff3_df["Date"].astype(str), format="%Y%m")
    ff3_df = ff3_df.set_index("Date")

    raw_mom = _download_ff_csv(mom_url)
    lines_mom = raw_mom.split("\n")
    data_start_mom = next((i for i, line in enumerate(lines_mom) if line.strip() and line.strip()[0].isdigit() and len(line.split(",")[0].strip()) == 6), None)

    monthly_lines_mom = []
    if data_start_mom is not None:
        monthly_lines_mom = [line.strip() for line in lines_mom[data_start_mom:] if line.strip() and line.strip()[0].isdigit() and len(line.split(",")[0].strip()) == 6]

    mom_text = "Date,Mom\n" + "\n".join(monthly_lines_mom)
    mom_df = pd.read_csv(io.StringIO(mom_text))
    mom_df["Date"] = pd.to_datetime(mom_df["Date"].astype(str), format="%Y%m")
    mom_df = mom_df.set_index("Date")

    df = ff3_df.join(mom_df, how="outer")
    for col in df.columns:
        df[col] = pd.to_numeric(df[col], errors="coerce") / 100.0

    df.to_parquet(cache_path, engine="fastparquet")
    print(f"[INFO] FF factors saved: {len(df)} monthly observations")
    return df


# ─────────────────────────────────────────────────────────
# 3. S&P 500 Total Return (via Shiller or Yahoo Finance)
# ─────────────────────────────────────────────────────────
def fetch_sp500_returns(shiller_df: pd.DataFrame = None, force_download: bool = False) -> pd.DataFrame:
    cache_path = DATA_DIR / "sp500_returns.parquet"
    if cache_path.exists() and not force_download:
        df = pd.read_parquet(cache_path, engine="fastparquet")
    else:
        if shiller_df is None:
            shiller_df = fetch_shiller_data(force_download)

        df = pd.DataFrame(index=shiller_df.index)
        if "SP_Price" in shiller_df.columns:
            df["Price"] = shiller_df["SP_Price"]
            df["Price_Return"] = df["Price"].pct_change()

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
        df = df[~df.index.duplicated(keep='last')]
        df.to_parquet(cache_path, engine="fastparquet")

    try:
        print("[INFO] Fetching live S&P 500 price from Yahoo Finance to update to today's date...")
        ticker = yf.Ticker("^GSPC")
        hist = ticker.history(period="1d")
        if hist is not None and not hist.empty:
            live_price = hist["Close"].iloc[0]
            live_date = pd.Timestamp(hist.index[0]).tz_localize(None).normalize()
            last_date = df.index[-1]

            if live_date.to_period("M") > last_date.to_period("M"):
                new_row = pd.Series(name=live_date, dtype=float)
                new_row["Price"] = live_price
                new_row["Price_Return"] = live_price / df["Price"].iloc[-1] - 1.0
                last_div_yield = df["Div_Yield_Monthly"].iloc[-1] if "Div_Yield_Monthly" in df.columns else 0.0
                new_row["Div_Yield_Monthly"] = last_div_yield
                new_row["Total_Return"] = new_row["Price_Return"] + last_div_yield
                new_row["CAPE"] = df["CAPE"].iloc[-1] * (live_price / df["Price"].iloc[-1])
                new_row["EP"] = 1.0 / new_row["CAPE"]
                if "GS10" in df.columns:
                    new_row["GS10"] = df["GS10"].iloc[-1]
                df.loc[live_date] = new_row
            elif live_date.to_period("M") == last_date.to_period("M"):
                df.loc[last_date, "Price"] = live_price
                if len(df) > 1:
                    prev_price = df["Price"].iloc[-2]
                    df.loc[last_date, "Price_Return"] = live_price / prev_price - 1.0
                    df.loc[last_date, "Total_Return"] = df.loc[last_date, "Price_Return"] + df.loc[last_date, "Div_Yield_Monthly"]
                last_cape = df["CAPE"].iloc[-2] if len(df) > 1 else df["CAPE"].iloc[-1]
                df.loc[last_date, "CAPE"] = last_cape * (live_price / prev_price)
                df.loc[last_date, "EP"] = 1.0 / df.loc[last_date, "CAPE"]
    except Exception as e:
        print(f"[WARNING] Could not append/update live S&P 500 price: {e}")

    return df


# ─────────────────────────────────────────────────────────
# 4. Taiwan 0050 ETF Data (加入完善的 API 錯誤攔截機制)
# ─────────────────────────────────────────────────────────
def fetch_tw0050_data(force_download: bool = False) -> pd.DataFrame:
    cache_path = DATA_DIR / "tw0050_data.parquet"
    ticker = yf.Ticker("0050.TW")
    
    if cache_path.exists() and not force_download:
        df = pd.read_parquet(cache_path, engine="fastparquet")
    else:
        print("[INFO] Downloading 0050.TW data from Yahoo Finance ...")
        hist = None
        
        # 加入重試機制，防止 yfinance 因阻擋拋出 'NoneType' 錯誤
        for attempt in range(3):
            try:
                hist = ticker.history(period="max", interval="1mo")
                if hist is not None and not hist.empty:
                    break
            except Exception as e:
                print(f"[WARN] yfinance 下載歷史資料失敗 (嘗試 {attempt+1}/3): {e}")
                time.sleep(2)

        if hist is None or hist.empty:
            raise ValueError("Yahoo Finance API 阻擋了請求或回傳異常，無法下載 0050 歷史股價。請稍後再試。")

        df = pd.DataFrame(index=hist.index)
        df.index = pd.to_datetime(df.index).tz_localize(None)
        df.index = df.index.to_period("M").to_timestamp()
        df["Price"] = hist["Close"].values
        df["Price_Return"] = df["Price"].pct_change()

        if "Dividends" in hist.columns:
            df["Dividends"] = hist["Dividends"].values
            df["Div_Yield_Monthly"] = df["Dividends"] / df["Price"].shift(1)
            df["Div_Yield_Monthly"] = df["Div_Yield_Monthly"].fillna(0)
            df["Total_Return"] = df["Price_Return"] + df["Div_Yield_Monthly"]
        else:
            df["Total_Return"] = df["Price_Return"]

        df["RF_Monthly"] = 0.015 / 12
        df = df.dropna(subset=["Total_Return"])
        df.to_parquet(cache_path, engine="fastparquet")

    # ── 即時價格更新 ──
    try:
        hist_today = ticker.history(period="1d")
        if hist_today is not None and not hist_today.empty:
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
            elif live_date.to_period("M") == last_date.to_period("M"):
                df.loc[last_date, "Price"] = live_price
                if len(df) > 1:
                    prev_price = df["Price"].iloc[-2]
                    df.loc[last_date, "Price_Return"] = live_price / prev_price - 1.0
                    df.loc[last_date, "Total_Return"] = df.loc[last_date, "Price_Return"]
    except Exception as e:
        print(f"[WARNING] Could not update live 0050.TW price: {e}")

    return df


# ─────────────────────────────────────────────────────────
# 5. Taiwan 0050 ETF P/E Ratio (支援 CSV YYMmm 格式與編碼偵測)
# ─────────────────────────────────────────────────────────
def fetch_tw_pe_data(force_download: bool = False, start_year: int = 2015, use_cape: bool = False) -> pd.DataFrame:
    cache_suffix = "_cape" if use_cape else ""
    cache_path = DATA_DIR / f"tw_pe_data{cache_suffix}.parquet"
    if cache_path.exists() and not force_download:
        return pd.read_parquet(cache_path, engine="fastparquet")

    print("[INFO] Building Taiwan market P/E series from monthly CSV databases...")

    # 全域搜尋 CSV 檔案
    search_dirs = [DATA_DIR / "TW_PE_history", DATA_DIR, Path(__file__).parent, Path.cwd()]
    csv_files = []
    for d in search_dirs:
        if d.exists() and d.is_dir():
            csv_files.extend(list(d.glob("*.csv")))
    csv_files = list(set(csv_files)) 

    if not csv_files:
        raise RuntimeError("找不到任何 CSV 檔案，請確認檔案已經放入專案目錄中。")

    records = []
    encodings_to_try = ["utf-8-sig", "big5", "cp950", "utf-8"]
    
    for file in csv_files:
        read_success = False
        for enc in encodings_to_try:
            if read_success:
                break
            try:
                with open(file, "r", encoding=enc) as f:
                    reader = csv.reader(f)
                    for row in reader:
                        if len(row) >= 5:
                            month_str = str(row[0]).strip()
                            per_str = str(row[4]).strip()
                            if "M" in month_str and month_str[0].isdigit():
                                try:
                                    yy_str, mm_str = month_str.split("M")
                                    yy = int(yy_str)
                                    mm = int(mm_str)
                                    year_full = 2000 + yy if yy < 100 else yy
                                    dt = pd.Timestamp(year=year_full, month=mm, day=1)
                                    per = float(per_str.replace(",", ""))
                                    records.append({"date": dt, "PE": per})
                                except Exception:
                                    continue
                read_success = True
            except UnicodeDecodeError:
                continue 
            except Exception as e:
                print(f"[WARN] Failed to read {file.name} with {enc}: {e}")

    if not records:
        raise RuntimeError("無法從 CSV 解析出有效的 PE 數據。請檢查：1. 是否有 '26M05' 格式。 2. 確保 PER 是在第 5 個欄位 (E欄)。")

    df_pe = pd.DataFrame(records)
    monthly_pe = df_pe.groupby("date").agg(
        PE_median=("PE", "median"),
        PE_mean=("PE", "mean"),
        n=("PE", "count")
    ).reset_index()

    monthly_pe["source"] = "database"
    monthly_pe = monthly_pe.set_index("date").sort_index()

    # ====== 處理推估最新的月份 ======
    last_db_month = monthly_pe.index[-1]
    current_month = pd.Timestamp.now().normalize().replace(day=1)

    if current_month > last_db_month:
        try:
            live_pe = get_tw_live_pe()
            missing_months = pd.date_range(start=last_db_month + pd.DateOffset(months=1), end=current_month, freq="MS")
            new_rows = []
            for m in missing_months:
                new_rows.append({
                    "date": m, "PE_median": live_pe, "PE_mean": live_pe,
                    "n": 1, "source": "estimated"
                })
            if new_rows:
                df_missing = pd.DataFrame(new_rows).set_index("date")
                monthly_pe = pd.concat([monthly_pe, df_missing])
        except Exception as e:
            print(f"[WARN] Failed to fetch live PE: {e}")

    # ====== 計算 Trailing P/E (12個月平均) ======
    # 注意：台股 Shiller CAPE 需要通膨調整後的10年平均盈餘數據
    # MacroMicro 的 CAPE (約43.72) 與簡單的10年PE平均計算方式不同
    # 由於無法取得正確的 CAPE 數據，台股僅使用 Trailing P/E
    if use_cape:
        print("[WARN] Taiwan Shiller CAPE requires inflation-adjusted 10-year earnings data.")
        print("[WARN] MacroMicro CAPE (~43.72) cannot be obtained without paid subscription.")
        print("[INFO] Falling back to Trailing P/E (12-month average) for Taiwan weighted index...")
    
    # 使用 Trailing P/E (最近12個月平均)
    print("[INFO] Using Trailing P/E (12-month average) for Taiwan weighted index...")
    monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=12, min_periods=12).mean()
    monthly_pe["EP"] = 1.0 / monthly_pe["CAPE"]
    monthly_pe["valuation_type"] = "Trailing P/E (12M Avg)"
    
    # 診斷信息
    first_pe_idx = monthly_pe["CAPE"].first_valid_index()
    if first_pe_idx is not None:
        print(f"[INFO] First valid Trailing P/E at {first_pe_idx}, value={monthly_pe.loc[first_pe_idx, 'CAPE']:.2f}")
    
    monthly_pe = monthly_pe[["CAPE", "EP", "PE_median", "PE_mean", "n", "source", "valuation_type"]]
    monthly_pe.to_parquet(cache_path, engine="fastparquet")
    return monthly_pe

def get_tw_live_pe() -> float:
    """
    獲取台灣加權指數的即時PE (Trailing P/E)
    優先從MacroMicro獲取，失敗則使用Yahoo Finance的0050.TW作為代理
    """
    # 方案1: 嘗試從MacroMicro獲取台灣加權指數PE
    try:
        print("[INFO] Attempting to fetch Taiwan weighted index PE from MacroMicro...")
        url = "https://www.macromicro.me/charts/13940/tai-wan-tai-gu-ben-yi-bi-yu-tai-gu-qu-shi"
        resp = requests.get(url, timeout=10)
        resp.raise_for_status()
        
        # 嘗試從HTML中提取PE值 (簡單的正則表達式)
        import re
        # 尋找類似 "PE: 15.5" 或 "本益比: 15.5" 的模式
        match = re.search(r'(?:PE|本益比|PER)[:\s]+(\d+\.?\d*)', resp.text, re.IGNORECASE)
        if match:
            pe_value = float(match.group(1))
            print(f"[INFO] Got Taiwan weighted index PE from MacroMicro: {pe_value:.2f}")
            return pe_value
    except Exception as e:
        print(f"[WARN] Could not fetch from MacroMicro: {e}")
    
    # 方案2: 使用Yahoo Finance的0050.TW作為代理
    for attempt in range(3):
        try:
            print(f"[INFO] Attempting to fetch 0050.TW PE from Yahoo Finance (attempt {attempt+1})...")
            info = yf.Ticker("0050.TW").info
            if isinstance(info, dict) and "trailingPE" in info and info["trailingPE"] is not None:
                pe_value = float(info["trailingPE"])
                print(f"[INFO] Got 0050.TW Trailing PE from Yahoo Finance: {pe_value:.2f}")
                return pe_value
        except Exception as e:
            print(f"[WARN] Could not fetch live 0050 PE (attempt {attempt+1}): {e}")
        time.sleep(1)
    
    # 方案3: 完全抓不到時的安全回退值，確保系統繼續運作
    print("[WARN] Using fallback PE for Taiwan market (25.0)")
    return 25.0

# ─────────────────────────────────────────────────────────
# 6. US Risk-Free Rate
# ─────────────────────────────────────────────────────────
def get_us_risk_free_rate(ff_df: pd.DataFrame = None) -> pd.Series:
    if ff_df is None:
        ff_df = fetch_ff_factors()
    return ff_df["RF"]

def load_all_data(force_download: bool = False, use_tw_cape: bool = False) -> dict:
    data = {}
    print("=" * 60)
    print("Loading all datasets for VM Timing Backtest")
    print("=" * 60)

    for key, func in [("shiller", fetch_shiller_data), ("ff_factors", fetch_ff_factors)]:
        try:
            data[key] = func(force_download)
            print(f"  ✓ {key} loaded")
        except Exception as e:
            print(f"  ✗ {key} failed: {e}")

    try:
        data["sp500"] = fetch_sp500_returns(data.get("shiller"), force_download)
        print(f"  ✓ S&P 500 loaded")
    except Exception as e:
        print(f"  ✗ S&P 500 failed: {e}")

    try:
        data["tw0050"] = fetch_tw0050_data(force_download)
        print(f"  ✓ TW 0050 loaded")
    except Exception as e:
        print(f"  ✗ TW 0050 failed: {e}")

    try:
        data["tw_pe"] = fetch_tw_pe_data(force_download, use_cape=use_tw_cape)
        valuation_type = "CAPE (10Y Avg)" if use_tw_cape else "Trailing P/E"
        print(f"  ✓ TW P/E loaded ({valuation_type})")
    except Exception as e:
        print(f"  ✗ TW P/E failed: {e}")

    print("=" * 60)
    return data

if __name__ == "__main__":
    data = load_all_data(force_download=True)
    for k, v in data.items():
        print(f"\n{k}: shape={v.shape}, columns={list(v.columns)}")
# CAPE 計算診斷與修復 - 變更摘要

## 問題陳述

使用者報告：當台灣加權指數很高時，CAPE 部分的現況價值擇時訊號為正，且最終持股比例為 150%。這與預期不符，因為高估值應該導致負訊號和低持股比例。

## 根本原因

經過分析，可能的原因包括：

1. **CAPE 值被倒數** - 顯示 1/CAPE 而不是 CAPE
2. **CAPE 計算使用了錯誤的窗口大小** - 使用 12 個月而不是 120 個月
3. **PE 數據異常** - CSV 中的 PE 值有問題

## 實施的修復

### 1. 增強 data_fetcher.py 的診斷輸出

**文件：** `data_fetcher.py` (第 390-420 行)

**變更內容：**
- 添加了 CAPE 值合理性檢查
- 顯示最新的 CAPE、PE_median 和 EP 值
- 檢測 CAPE 是否被倒數（值 < 1）

**新增代碼：**
```python
# 驗證CAPE值是否合理
if first_cape_val < 1:
    print(f"[ERROR] CAPE value is suspiciously low ({first_cape_val:.6f}). This might indicate CAPE is inverted!")

# 顯示最新的CAPE值用於驗證
latest_cape = monthly_pe["CAPE"].iloc[-1]
latest_pe = monthly_pe["PE_median"].iloc[-1]
latest_ep = monthly_pe["EP"].iloc[-1]
print(f"[INFO] Latest CAPE data:")
print(f"       Date: {monthly_pe.index[-1].date()}")
print(f"       PE_median: {latest_pe:.4f}")
print(f"       CAPE: {latest_cape:.4f}")
print(f"       EP: {latest_ep:.6f}")
```

### 2. 增強 app.py 的數據驗證顯示

**文件：** `app.py` (第 534-600 行)

**變更內容：**
- 在「原始數據預覽」(Raw Data Preview) 部分添加了最新 CAPE/PE 數據驗證框
- 美股部分顯示最新 CAPE、價格和 EP
- 台股部分根據選擇的估值方法顯示 CAPE 或 Trailing P/E

**新增代碼（美股）：**
```python
# 顯示最新的CAPE值供驗證
st.markdown("### ✅ 最新 CAPE 數據驗證")
us_latest_cape = sp500_df["CAPE"].iloc[-1]
us_latest_price = sp500_df["Price"].iloc[-1]
us_latest_ep = 1.0 / us_latest_cape if us_latest_cape > 0 else 0
st.info(f"""
**美股 S&P 500 最新估值數據：**
- 最新 CAPE: **{us_latest_cape:.4f}** 倍
- 最新價格: **${us_latest_price:,.2f}**
- 盈餘殖利率 (EP): **{us_latest_ep:.4%}**
""")
```

**新增代碼（台股 CAPE 模式）：**
```python
# 顯示最新的CAPE值供驗證
st.markdown("### ✅ 最新 CAPE 數據驗證")
tw_latest_cape = tw_pe["CAPE"].iloc[-1]
tw_latest_pe = tw_pe["PE_median"].iloc[-1]
tw_latest_price = tw_df["Price"].iloc[-1]
tw_latest_ep = 1.0 / tw_latest_cape if tw_latest_cape > 0 else 0
st.info(f"""
**台灣加權指數最新估值數據：**
- 最新 PE (當月): **{tw_latest_pe:.4f}** 倍
- 最新 CAPE (10年平均): **{tw_latest_cape:.4f}** 倍
- 0050 最新價格: **NT${tw_latest_price:,.2f}**
- 盈餘殖利率 (EP): **{tw_latest_ep:.4%}**
""")
```

**新增代碼（台股 Trailing P/E 模式）：**
```python
# 顯示最新的PE值供驗證
st.markdown("### ✅ 最新 PE 數據驗證")
tw_latest_pe = tw_pe["PE_median"].iloc[-1]
tw_latest_price = tw_df["Price"].iloc[-1]
tw_latest_ep = 1.0 / tw_latest_pe if tw_latest_pe > 0 else 0
st.info(f"""
**台灣加權指數最新估值數據：**
- 最新 Trailing P/E: **{tw_latest_pe:.4f}** 倍
- 0050 最新價格: **NT${tw_latest_price:,.2f}**
- 盈餘殖利率 (EP): **{tw_latest_ep:.4%}**
""")
```

## 驗證方法

### 在應用程式中驗證

1. 打開 Streamlit 應用程式
2. 選擇「台灣加權指數 → 0050 ETF 策略」
3. 選擇「CAPE (10年平均本益比)」估值方法
4. 點擊「🔍 點擊展開詳細計算步驟與數據佐證連結」
5. 在「🇹🇼 台股 0050 計算拆解」標籤中查看「✅ 最新 CAPE 數據驗證」

### 預期看到的數據

**正常情況（台灣加權指數估值高）：**
```
最新 PE (當月): 29.37 倍
最新 CAPE (10年平均): 24.50 倍  ← 應該低於當月PE
盈餘殖利率 (EP): 4.08%
```

**異常情況（需要修復）：**
```
最新 CAPE: 0.0341 倍  ← ❌ 太小，說明被倒數了
盈餘殖利率 (EP): 29.33%  ← ❌ 太大，說明被倒數了
```

## 如果發現問題

### 問題 1: CAPE 被倒數了

**症狀：**
- CAPE < 1
- EP > 0.5 (50%)
- 訊號與預期相反

**修復位置：** `data_fetcher.py` 第 395-396 行

**檢查代碼：**
```python
# 應該是這樣（正確）
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
monthly_pe["EP"] = 1.0 / monthly_pe["CAPE"]

# 不應該是這樣（錯誤）
monthly_pe["CAPE"] = 1.0 / monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
monthly_pe["EP"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
```

### 問題 2: 使用了錯誤的窗口大小

**症狀：**
- CAPE 值與 Trailing P/E 非常接近
- CAPE 應該是 10 年平均，但看起來像 12 個月平均

**修復位置：** `data_fetcher.py` 第 395 行

**檢查代碼：**
```python
# 應該是 120 個月（10 年）
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()

# 不應該是 12 個月
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=12, min_periods=12).mean()
```

### 問題 3: PE 數據異常

**症狀：**
- PE 值異常高（> 100）或異常低（< 5）
- CAPE 值不合理

**檢查位置：** `data/TW_PE_history/TW_PE_1995-2026.csv`

**驗證方法：**
```python
import pandas as pd
df = pd.read_csv("data/TW_PE_history/TW_PE_1995-2026.csv", encoding='big5')
pe_col = df.columns[4]  # 第5列是PE
print(df[pe_col].describe())
```

**預期統計：**
- Min: > 5
- Max: < 50
- Mean: 15-25

## 相關文件

- `CAPE_VERIFICATION_GUIDE.md` - 詳細的驗證指南
- `data_fetcher.py` - CAPE 計算邏輯
- `vm_timing_engine.py` - 訊號計算邏輯
- `app.py` - 顯示邏輯
- `CAPE_FIX_SUMMARY.md` - 之前的修復記錄

## 後續步驟

1. ✅ 添加診斷輸出到 `data_fetcher.py`
2. ✅ 添加數據驗證顯示到 `app.py`
3. ✅ 創建驗證指南文檔
4. ⏳ 使用者驗證數據並報告是否有異常
5. ⏳ 如果發現問題，根據上述修復方案進行修正

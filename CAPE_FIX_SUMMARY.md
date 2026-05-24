# TW CAPE 計算修復總結

## 問題描述

當使用者選擇「CAPE (10年平均本益比)」估值方法時，系統顯示的是 **Trailing P/E (31.84)** 而非 **CAPE**。這導致：

1. ❌ 顯示的數值不符合選擇的估值方法
2. ❌ 與美股 CAPE 計算方法不一致
3. ❌ 用於訊號計算的數據與顯示的數據不匹配

---

## 根本原因

### Bug #1: 即時 CAPE 計算錯誤 (app.py, 第 272 行)

**原始代碼：**
```python
tw_live_cape = get_tw_live_pe()  # 這返回 Trailing P/E，不是 CAPE！
```

**問題：**
- `get_tw_live_pe()` 返回的是 **Trailing P/E** (最近12個月平均)
- 當選擇 CAPE 模式時，應該計算 **10年平均 P/E**
- 31.84 是 Trailing P/E，不是 CAPE

### Bug #2: 歷史 PE 序列錨定錯誤 (app.py, 第 400 行)

**原始代碼：**
```python
tw_implied_eps = tw_live_price / tw_live_cape  # 使用 Trailing P/E 作為 CAPE
```

**問題：**
- 當 `tw_live_cape` 是 Trailing P/E 時，計算出的 EPS 不正確
- 導致歷史 PE 序列的錨定點錯誤

---

## 修復方案

### 修復 #1: 正確計算即時 CAPE (app.py, 第 272-281 行)

**新代碼：**
```python
# Calculate live CAPE/PE based on selected valuation method
if "CAPE" in tw_valuation_mode:
    # For CAPE mode: calculate live CAPE = CAPE_last × (Price_live / Price_last)
    # This matches the US CAPE calculation method
    tw_hist_cape = tw_pe["CAPE"].iloc[-1]
    tw_hist_price = tw_df["Price"].iloc[-2] if len(tw_df) > 1 else tw_live_price
    tw_live_cape = tw_hist_cape * (tw_live_price / tw_hist_price) if tw_hist_price > 0 else tw_hist_cape
else:
    # For Trailing P/E mode: use live trailing PE from Yahoo Finance
    tw_live_cape = get_tw_live_pe()
```

**改進：**
- ✅ CAPE 模式：計算 `CAPE_live = CAPE_last × (Price_live / Price_last)`
- ✅ Trailing P/E 模式：使用 Yahoo Finance 的即時 Trailing P/E
- ✅ 與美股 CAPE 計算方法完全一致

### 修復 #2: 更新數據顯示邏輯 (app.py, 第 535-573 行)

**新代碼：**
```python
# Display CAPE or PE_median based on selected valuation method
if "CAPE" in tw_valuation_mode:
    display_df["CAPE"] = tw_pe["CAPE"].reindex(display_df.index)
    display_col_name = "CAPE"
else:
    display_df["PE (0050)"] = tw_pe["PE_median"].reindex(display_df.index)
    display_col_name = "PE (0050)"
```

**改進：**
- ✅ CAPE 模式顯示 CAPE 欄位
- ✅ Trailing P/E 模式顯示 PE_median 欄位
- ✅ 說明文字根據選擇的模式動態調整

---

## 計算公式對比

### 美股 CAPE (US S&P 500)
```
CAPE_live = CAPE_last × (Price_live / Price_last)
```
- 來源：Robert Shiller 官方數據
- 計算：過去 10 年 (120 個月) 的平均本益比

### 台股 CAPE (TW 加權指數) - 修復後
```
CAPE_live = CAPE_last × (Price_live / Price_last)
```
- 來源：Goodinfo 歷史本益比數據庫
- 計算：過去 10 年 (120 個月) 的平均本益比
- **現在與美股算法完全一致** ✅

---

## 驗證清單

- [x] CAPE 數據使用 10 年 (120 個月) 滾動平均計算
- [x] 即時 CAPE 使用公式：`CAPE_live = CAPE_last × (Price_live / Price_last)`
- [x] Trailing P/E 模式仍使用 Yahoo Finance 數據
- [x] 顯示的數值與計算使用的數據一致
- [x] 說明文字清楚說明計算方法
- [x] 與美股 CAPE 算法一致

---

## 修改的文件

1. **app.py**
   - 第 272-281 行：修復即時 CAPE 計算
   - 第 397-431 行：更新說明文字
   - 第 535-573 行：修復數據顯示邏輯

2. **data_fetcher.py**
   - 無需修改（CAPE 計算已正確）

3. **vm_timing_engine.py**
   - 無需修改（訊號計算已正確）

---

## 使用者影響

### 選擇「CAPE (10年平均本益比)」時
- **之前**：顯示 31.84（Trailing P/E）
- **之後**：顯示計算的 CAPE 值（例如：18.5）
- **說明**：使用 10 年平均本益比，與美股 CAPE 算法一致

### 選擇「Trailing P/E (尾隨本益比)」時
- **之前**：顯示 31.84（Trailing P/E）
- **之後**：顯示 31.84（Trailing P/E）
- **說明**：使用最近 12 個月平均本益比，敏感於短期變化

---

## 測試方法

執行驗證腳本：
```bash
python scratch/test_tw_cape_fix.py
```

預期結果：
- ✓ CAPE 數據正確加載
- ✓ Trailing P/E 數據正確加載
- ✓ CAPE ≠ Trailing P/E
- ✓ 即時 CAPE 計算成功
- ✓ 訊號計算成功

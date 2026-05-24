# CAPE 計算驗證指南

## 問題描述

使用者反映：當台灣加權指數很高時，CAPE 部分的現況價值擇時訊號為正，且最終持股比例為 150%。這看起來不合理，因為高估值應該導致負訊號和低持股比例。

## 根本原因分析

### 可能的問題

1. **CAPE 值被倒數了** - 顯示 1/CAPE 而不是 CAPE
   - 如果 CAPE 應該是 24，但顯示為 0.0417 (1/24)
   - 這會導致 EP 非常小，訊號為正（便宜），權重為 150%

2. **CAPE 計算邏輯錯誤** - 使用了錯誤的滾動窗口
   - 應該是 10 年 (120 個月) 的平均
   - 如果用了 12 個月，就變成 Trailing P/E

3. **PE 數據本身有問題** - CSV 中的 PE 值異常高或異常低

## 驗證步驟

### Step 1: 檢查最新的 PE 值

在應用程式的「原始數據預覽」(Raw Data Preview) 部分，查看：

```
台灣加權指數最新估值數據：
- 最新 PE (當月): 29.37 倍
- 最新 CAPE (10年平均): ??? 倍
- 盈餘殖利率 (EP): ??? %
```

**預期值：**
- 最新 PE: 應該在 20-35 之間（合理範圍）
- 最新 CAPE: 應該在 15-30 之間（10年平均，通常低於當月PE）
- EP: 應該在 3-7% 之間

**異常情況：**
- 如果 CAPE < 1，說明 CAPE 被倒數了 ❌
- 如果 CAPE > 100，說明計算有誤 ❌

### Step 2: 驗證 CAPE 計算公式

CAPE 應該按以下方式計算：

```python
# 正確的 CAPE 計算
CAPE = PE_median.rolling(window=120, min_periods=120).mean()
```

這表示：
- 取過去 120 個月的 PE 值
- 計算它們的平均值
- 結果應該是一個 PE 倍數（例如 24.5）

**不正確的計算：**
```python
# ❌ 錯誤：倒數了
CAPE = 1.0 / PE_median.rolling(window=120, min_periods=120).mean()

# ❌ 錯誤：用了 12 個月而不是 120 個月
CAPE = PE_median.rolling(window=12, min_periods=12).mean()
```

### Step 3: 檢查 EP 值

EP (Earnings Yield) 應該是 CAPE 的倒數：

```
EP = 1 / CAPE
```

**驗證：**
- 如果 CAPE = 24，則 EP = 1/24 = 0.0417 = 4.17%
- 如果 CAPE = 20，則 EP = 1/20 = 0.05 = 5%

**異常情況：**
- 如果 EP > 0.5 (50%)，說明 CAPE 被倒數了 ❌
- 如果 EP < 0.01 (1%)，說明 CAPE 異常高 ⚠️

### Step 4: 檢查訊號計算

價值訊號應該根據 EP 的百分位數計算：

```
Value Signal = (EP - Median(EP)) / (P95(EP) - P5(EP))
```

**邏輯：**
- 當 EP 高於中位數時，訊號為正（便宜，應該買）
- 當 EP 低於中位數時，訊號為負（昂貴，應該賣）

**驗證：**
- 如果最新 EP 很低（< 3%），訊號應該為負 ❌ 如果為正，說明有問題
- 如果最新 EP 很高（> 6%），訊號應該為正 ✓

### Step 5: 檢查持股比例

持股比例應該根據訊號計算：

```
Weight = 100% + signal_scale × (value_weight × value_signal + momentum_weight × momentum_signal)
Weight = Clip(Weight, min=50%, max=150%)
```

**邏輯：**
- 訊號為正（便宜）→ 權重增加 → 最多 150%
- 訊號為負（昂貴）→ 權重減少 → 最少 50%

**驗證：**
- 如果 CAPE 很高（昂貴），訊號應該為負，權重應該 < 100% ❌ 如果為 150%，說明訊號計算有誤

## 修復方案

### 如果 CAPE 被倒數了

**位置：** `data_fetcher.py` 第 395-396 行

**錯誤代碼：**
```python
monthly_pe["CAPE"] = 1.0 / monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
monthly_pe["EP"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
```

**正確代碼：**
```python
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
monthly_pe["EP"] = 1.0 / monthly_pe["CAPE"]
```

### 如果使用了錯誤的窗口大小

**位置：** `data_fetcher.py` 第 395 行

**錯誤代碼：**
```python
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=12, min_periods=12).mean()  # ❌ 12 個月
```

**正確代碼：**
```python
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()  # ✓ 120 個月
```

## 預期結果

修復後，應該看到：

### 台灣加權指數估值很高時（PE > 28）

```
最新 PE (當月): 29.37 倍
最新 CAPE (10年平均): 24.50 倍  ← 應該低於當月PE
盈餘殖利率 (EP): 4.08%  ← 應該在 3-5% 之間

價值訊號: -0.5234  ← 應該為負（昂貴）
動能訊號: +0.1234
VM 訊號: -0.2000  ← 應該為負或接近零

建議持股比例: 80%  ← 應該 < 100%（減碼）
```

### 台灣加權指數估值很低時（PE < 15）

```
最新 PE (當月): 14.50 倍
最新 CAPE (10年平均): 18.20 倍  ← 應該高於當月PE
盈餘殖利率 (EP): 5.49%  ← 應該在 5-7% 之間

價值訊號: +0.6234  ← 應該為正（便宜）
動能訊號: +0.2345
VM 訊號: +0.4290  ← 應該為正

建議持股比例: 130%  ← 應該 > 100%（加碼）
```

## 檢查清單

- [ ] 最新 CAPE 值在 15-30 之間
- [ ] 最新 EP 值在 3-7% 之間
- [ ] CAPE > 1（不是倒數）
- [ ] 當 PE 高時，訊號為負
- [ ] 當 PE 低時，訊號為正
- [ ] 當訊號為負時，權重 < 100%
- [ ] 當訊號為正時，權重 > 100%

## 相關文件

- `data_fetcher.py` - CAPE 計算邏輯
- `vm_timing_engine.py` - 訊號計算邏輯
- `app.py` - 顯示邏輯
- `CAPE_FIX_SUMMARY.md` - 之前的修復記錄

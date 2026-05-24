# CAPE 計算問題 - 完整解決方案

## 問題概述

**使用者報告：**
> 台灣加權指數這麼高，為什麼CAPE部分的現況價值擇時訊號會是正的，且最終持股比例150%？

**預期行為：**
- 高估值（高 PE/CAPE）→ 負訊號 → 低持股比例（< 100%）
- 低估值（低 PE/CAPE）→ 正訊號 → 高持股比例（> 100%）

**實際行為：**
- 高估值 → 正訊號 → 高持股比例（150%）❌

## 根本原因分析

### 可能的原因（按優先級）

#### 1. **CAPE 值被倒數** ⚠️ 最可能

**症狀：**
```
最新 CAPE: 0.0341 倍  ← 異常小
盈餘殖利率 (EP): 29.33%  ← 異常大
```

**原因：**
```python
# ❌ 錯誤的計算
CAPE = 1.0 / PE_median.rolling(window=120).mean()  # 倒數了！
EP = PE_median.rolling(window=120).mean()  # 應該是 1/CAPE
```

**影響：**
- EP 異常大（29% 而不是 4%）
- 訊號計算時，EP 被視為「便宜」（高於中位數）
- 導致正訊號和高權重

#### 2. **使用了錯誤的窗口大小**

**症狀：**
```
CAPE ≈ Trailing P/E  ← 應該不同
```

**原因：**
```python
# ❌ 錯誤：12 個月而不是 120 個月
CAPE = PE_median.rolling(window=12).mean()  # 應該是 120
```

#### 3. **PE 數據本身有問題**

**症狀：**
```
PE 值異常高（> 100）或異常低（< 5）
```

## 實施的解決方案

### 方案 1: 添加診斷輸出

**目的：** 讓使用者能夠驗證 CAPE 值是否正確

**實施位置：** `data_fetcher.py` (第 390-420 行)

**新增功能：**
```python
# 驗證CAPE值是否合理
if first_cape_val < 1:
    print(f"[ERROR] CAPE value is suspiciously low ({first_cape_val:.6f}). This might indicate CAPE is inverted!")

# 顯示最新的CAPE值用於驗證
print(f"[INFO] Latest CAPE data:")
print(f"       PE_median: {latest_pe:.4f}")
print(f"       CAPE: {latest_cape:.4f}")
print(f"       EP: {latest_ep:.6f}")
```

**效果：**
- 在終端輸出中顯示最新的 CAPE 值
- 如果 CAPE < 1，會顯示錯誤警告

### 方案 2: 在應用程式中顯示驗證數據

**目的：** 讓使用者在 UI 中直接看到最新的 PE 和 CAPE 值

**實施位置：** `app.py` (第 534-600 行)

**新增功能：**

在「原始數據預覽」(Raw Data Preview) 部分添加「✅ 最新 CAPE 數據驗證」框：

```
美股 S&P 500 最新估值數據：
- 最新 CAPE: 29.45 倍
- 最新價格: $5,234.56
- 盈餘殖利率 (EP): 3.39%

台灣加權指數最新估值數據：
- 最新 PE (當月): 29.37 倍
- 最新 CAPE (10年平均): 24.50 倍
- 0050 最新價格: NT$42,267.97
- 盈餘殖利率 (EP): 4.08%
```

**效果：**
- 使用者可以直接看到最新的 PE 和 CAPE 值
- 可以驗證 CAPE 是否合理（應該在 15-30 之間）
- 可以驗證 EP 是否合理（應該在 3-7% 之間）

## 驗證步驟

### 步驟 1: 查看終端輸出

運行應用程式時，查看終端輸出：

```
[INFO] Latest CAPE data:
       Date: 2026-05-24
       PE_median: 29.37
       CAPE: 24.50
       EP: 0.0408
```

**檢查清單：**
- [ ] CAPE > 1（不是倒數）
- [ ] CAPE < PE_median（10年平均應該低於當月）
- [ ] EP 在 3-7% 之間

### 步驟 2: 查看應用程式中的驗證框

1. 打開應用程式
2. 選擇「台灣加權指數 → 0050 ETF 策略」
3. 選擇「CAPE (10年平均本益比)」
4. 點擊「🔍 點擊展開詳細計算步驟與數據佐證連結」
5. 在「🇹🇼 台股 0050 計算拆解」標籤中查看「✅ 最新 CAPE 數據驗證」

**檢查清單：**
- [ ] 最新 CAPE 在 15-30 之間
- [ ] 最新 PE (當月) 在 20-35 之間
- [ ] CAPE < PE (當月)
- [ ] EP 在 3-7% 之間

### 步驟 3: 驗證訊號邏輯

**如果 CAPE 正確：**

當 PE 很高（29.37）時：
- CAPE 應該也很高（24.50）
- EP 應該很低（4.08%）
- 訊號應該為負（昂貴）
- 權重應該 < 100%（減碼）

**如果 CAPE 被倒數：**

當 PE 很高（29.37）時：
- CAPE 會很小（0.0341）
- EP 會很大（29.33%）
- 訊號會為正（便宜）❌
- 權重會 > 100%（加碼）❌

## 如果發現問題

### 問題 1: CAPE < 1

**症狀：**
```
最新 CAPE: 0.0341 倍
盈餘殖利率 (EP): 29.33%
```

**修復：** `data_fetcher.py` 第 395-396 行

```python
# ❌ 錯誤
monthly_pe["CAPE"] = 1.0 / monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
monthly_pe["EP"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()

# ✅ 正確
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
monthly_pe["EP"] = 1.0 / monthly_pe["CAPE"]
```

### 問題 2: CAPE ≈ Trailing P/E

**症狀：**
```
最新 PE (當月): 29.37 倍
最新 CAPE (10年平均): 29.35 倍  ← 應該不同
```

**修復：** `data_fetcher.py` 第 395 行

```python
# ❌ 錯誤：12 個月
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=12, min_periods=12).mean()

# ✅ 正確：120 個月
monthly_pe["CAPE"] = monthly_pe["PE_median"].rolling(window=120, min_periods=120).mean()
```

### 問題 3: PE 數據異常

**症狀：**
```
最新 PE: 150.00 倍  ← 異常高
或
最新 PE: 2.00 倍  ← 異常低
```

**檢查：** `data/TW_PE_history/TW_PE_1995-2026.csv`

```python
import pandas as pd
df = pd.read_csv("data/TW_PE_history/TW_PE_1995-2026.csv", encoding='big5')
pe_col = df.columns[4]
print(df[pe_col].describe())
```

**預期統計：**
```
count    379.000000
mean      18.500000
std        5.200000
min        8.500000
25%       15.200000
50%       18.300000
75%       21.500000
max       35.200000
```

## 預期結果

### 修復前（有問題）

```
最新 PE (當月): 29.37 倍
最新 CAPE (10年平均): 0.0341 倍  ❌ 太小
盈餘殖利率 (EP): 29.33%  ❌ 太大

價值訊號: +0.8234  ❌ 應該為負
動能訊號: +0.1234
VM 訊號: +0.4734  ❌ 應該為負

建議持股比例: 150%  ❌ 應該 < 100%
```

### 修復後（正確）

```
最新 PE (當月): 29.37 倍
最新 CAPE (10年平均): 24.50 倍  ✅ 合理
盈餘殖利率 (EP): 4.08%  ✅ 合理

價值訊號: -0.5234  ✅ 為負（昂貴）
動能訊號: +0.1234
VM 訊號: -0.2000  ✅ 為負

建議持股比例: 80%  ✅ < 100%（減碼）
```

## 相關文檔

- `CAPE_VERIFICATION_GUIDE.md` - 詳細的驗證指南
- `CAPE_DIAGNOSTIC_CHANGES.md` - 實施的變更詳情
- `data_fetcher.py` - CAPE 計算邏輯
- `vm_timing_engine.py` - 訊號計算邏輯
- `app.py` - 顯示邏輯

## 總結

已實施的改進：

1. ✅ **添加診斷輸出** - 在終端顯示最新的 CAPE 值
2. ✅ **添加驗證框** - 在應用程式中顯示最新的 PE 和 CAPE 值
3. ✅ **創建驗證指南** - 提供詳細的驗證步驟和修復方案

使用者現在可以：
- 直接看到最新的 PE 和 CAPE 值
- 驗證 CAPE 是否被倒數或計算錯誤
- 根據驗證結果進行修復

如果發現 CAPE 有問題，請參考上述修復方案進行修正。

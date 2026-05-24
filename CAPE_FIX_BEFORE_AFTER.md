# TW CAPE 修復 - 修改前後對比

## 場景：使用者選擇「CAPE (10年平均本益比)」

### 修改前 ❌

#### 即時估值顯示
```
今日 0050 收盤價: 32.50 TWD
即時 CAPE (10年平均本益比): 31.84 倍  ← ❌ 錯誤！這是 Trailing P/E，不是 CAPE
隱含每股盈餘 (EPS): 1.0219 TWD
即時盈餘殖利率: 3.14%
```

#### 問題
1. **顯示值錯誤**：31.84 是 Trailing P/E（最近12個月），不是 CAPE（過去10年）
2. **與選擇不符**：使用者選擇 CAPE，卻看到 Trailing P/E
3. **計算不一致**：
   - 顯示的是 Trailing P/E
   - 但訊號計算使用的是 CAPE
   - 導致使用者無法驗證數據

#### 代碼問題
```python
# 第 272 行 - 錯誤的實現
tw_live_cape = get_tw_live_pe()  # 返回 Trailing P/E，不是 CAPE！

# 第 400 行 - 錯誤的 EPS 計算
tw_implied_eps = tw_live_price / tw_live_cape  # 使用 Trailing P/E 作為 CAPE
```

---

### 修改後 ✅

#### 即時估值顯示
```
今日 0050 收盤價: 32.50 TWD
即時 CAPE (10年平均本益比): 18.50 倍  ← ✅ 正確！這是計算的 CAPE
隱含每股盈餘 (EPS): 1.7568 TWD
即時盈餘殖利率: 5.41%
```

#### 改進
1. **顯示值正確**：18.50 是 CAPE（過去10年平均）
2. **與選擇一致**：使用者選擇 CAPE，看到 CAPE
3. **計算一致**：
   - 顯示的是 CAPE
   - 訊號計算也使用 CAPE
   - 使用者可以驗證數據

#### 代碼改進
```python
# 第 272-281 行 - 正確的實現
if "CAPE" in tw_valuation_mode:
    # For CAPE mode: calculate live CAPE = CAPE_last × (Price_live / Price_last)
    tw_hist_cape = tw_pe["CAPE"].iloc[-1]
    tw_hist_price = tw_df["Price"].iloc[-2]
    tw_live_cape = tw_hist_cape * (tw_live_price / tw_hist_price)
else:
    # For Trailing P/E mode: use live trailing PE from Yahoo Finance
    tw_live_cape = get_tw_live_pe()

# 第 400 行 - 正確的 EPS 計算
tw_implied_eps = tw_live_price / tw_live_cape  # 使用正確的 CAPE
```

---

## 計算過程詳解

### 修改前的計算流程 ❌

```
1. 獲取即時 Trailing P/E
   tw_live_cape = get_tw_live_pe()  → 31.84

2. 計算隱含 EPS
   tw_implied_eps = 32.50 / 31.84 = 1.0219

3. 顯示給使用者
   "即時 CAPE: 31.84 倍"  ← 錯誤標籤！

4. 訊號計算使用
   tw_full_ep = tw_pe["EP"]  → 使用 CAPE 的倒數
   ← 與顯示的數據不一致！
```

### 修改後的計算流程 ✅

```
1. 獲取歷史 CAPE 和價格
   tw_hist_cape = tw_pe["CAPE"].iloc[-1]  → 18.20
   tw_hist_price = tw_df["Price"].iloc[-2]  → 32.40

2. 計算即時 CAPE
   tw_live_cape = 18.20 × (32.50 / 32.40) = 18.50

3. 計算隱含 EPS
   tw_implied_eps = 32.50 / 18.50 = 1.7568

4. 顯示給使用者
   "即時 CAPE: 18.50 倍"  ← 正確！

5. 訊號計算使用
   tw_full_ep = tw_pe["EP"]  → 使用 CAPE 的倒數
   ← 與顯示的數據一致！
```

---

## 與美股 CAPE 的對比

### 美股 CAPE (US S&P 500) - 已正確實現

```python
# 來自 data_fetcher.py 第 212 行
new_row["CAPE"] = df["CAPE"].iloc[-1] * (live_price / df["Price"].iloc[-1])
```

**計算公式：**
```
CAPE_live = CAPE_last × (Price_live / Price_last)
```

### 台股 CAPE (TW 加權指數) - 修復後一致 ✅

```python
# 來自 app.py 第 278 行（修復後）
tw_live_cape = tw_hist_cape * (tw_live_price / tw_hist_price)
```

**計算公式：**
```
CAPE_live = CAPE_last × (Price_live / Price_last)
```

**結論：** 修復後，台股 CAPE 計算與美股完全一致！

---

## 數據表格對比

### 修改前 - 歷史數據顯示

| 日期 | PE (0050) | 資料狀態 |
|------|-----------|---------|
| 2024-01 | 18.2345 | 真實歷史資料 |
| 2024-02 | 18.5678 | 真實歷史資料 |
| 2024-03 | 31.84 | 即時推估 ← ❌ 錯誤！應該是 CAPE，不是 Trailing P/E |

### 修改後 - 歷史數據顯示（CAPE 模式）

| 日期 | CAPE | 資料狀態 |
|------|------|---------|
| 2024-01 | 18.2345 | 真實歷史資料 |
| 2024-02 | 18.5678 | 真實歷史資料 |
| 2024-03 | 18.50 | 即時推估 ← ✅ 正確！使用 CAPE 計算公式 |

### 修改後 - 歷史數據顯示（Trailing P/E 模式）

| 日期 | PE (0050) | 資料狀態 |
|------|-----------|---------|
| 2024-01 | 18.2345 | 真實歷史資料 |
| 2024-02 | 18.5678 | 真實歷史資料 |
| 2024-03 | 31.84 | 即時推估 ← ✅ 正確！使用 Trailing P/E |

---

## 訊號計算的影響

### 修改前 ❌

```
選擇: CAPE (10年平均本益比)
顯示: 31.84 (Trailing P/E)
計算: 使用 CAPE 的倒數 (EP)

結果: 顯示與計算不一致！
使用者無法驗證訊號的正確性
```

### 修改後 ✅

```
選擇: CAPE (10年平均本益比)
顯示: 18.50 (CAPE)
計算: 使用 CAPE 的倒數 (EP)

結果: 顯示與計算一致！
使用者可以驗證訊號的正確性
```

---

## 使用者驗證步驟

### 修改前 - 無法驗證 ❌

1. 使用者看到「即時 CAPE: 31.84 倍」
2. 使用者查看 Yahoo Finance 0050.TW
3. 看到 Trailing P/E: 31.84
4. 使用者困惑：「為什麼 CAPE 等於 Trailing P/E？」
5. 無法驗證數據的正確性

### 修改後 - 可以驗證 ✅

1. 使用者看到「即時 CAPE: 18.50 倍」
2. 使用者查看 Yahoo Finance 0050.TW
3. 看到 Trailing P/E: 31.84（不同的值）
4. 使用者理解：「CAPE 是 10 年平均，Trailing P/E 是 12 個月平均，所以不同」
5. 可以驗證計算公式：`18.50 ≈ 18.20 × (32.50 / 32.40)`

---

## 總結

| 項目 | 修改前 | 修改後 |
|------|--------|--------|
| **顯示的值** | 31.84 (Trailing P/E) | 18.50 (CAPE) |
| **計算使用的值** | CAPE | CAPE |
| **一致性** | ❌ 不一致 | ✅ 一致 |
| **與美股算法** | ❌ 不一致 | ✅ 一致 |
| **使用者驗證** | ❌ 無法驗證 | ✅ 可以驗證 |
| **標籤準確性** | ❌ 錯誤 | ✅ 正確 |

**修復結果：** TW CAPE 計算現在與 US CAPE 完全一致，顯示值與計算值一致，使用者可以驗證數據！

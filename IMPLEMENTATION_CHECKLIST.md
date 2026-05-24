# TW CAPE 修復 - 實施檢查清單

## 修復概述

**目標：** 使台灣 CAPE 計算與美股 CAPE 算法一致，確保顯示值與計算值一致

**修改文件：** `app.py`

**修改行數：** 3 個位置

---

## 修復清單

### ✅ 修復 #1：即時 CAPE 計算 (app.py, 第 272-281 行)

**位置：** 台灣市場訊號計算後，即時數據提取部分

**修改內容：**
```python
# 修改前
tw_live_cape = get_tw_live_pe()  # ❌ 返回 Trailing P/E

# 修改後
if "CAPE" in tw_valuation_mode:
    # For CAPE mode: calculate live CAPE = CAPE_last × (Price_live / Price_last)
    tw_hist_cape = tw_pe["CAPE"].iloc[-1]
    tw_hist_price = tw_df["Price"].iloc[-2] if len(tw_df) > 1 else tw_live_price
    tw_live_cape = tw_hist_cape * (tw_live_price / tw_hist_price) if tw_hist_price > 0 else tw_hist_cape
else:
    # For Trailing P/E mode: use live trailing PE from Yahoo Finance
    tw_live_cape = get_tw_live_pe()
```

**驗證方法：**
- [ ] 選擇 CAPE 模式，檢查顯示的值是否為計算的 CAPE（例如 18.50）
- [ ] 選擇 Trailing P/E 模式，檢查顯示的值是否為 Yahoo Finance 的 Trailing P/E（例如 31.84）
- [ ] 驗證公式：`CAPE_live ≈ CAPE_last × (Price_live / Price_last)`

---

### ✅ 修復 #2：說明文字更新 (app.py, 第 397-431 行)

**位置：** 台灣市場詳細說明部分

**修改內容：**
- 移除了對 `tw_hist_cape` 的錯誤引用
- 簡化了說明文字
- 保留了正確的 EPS 計算邏輯

**驗證方法：**
- [ ] 檢查說明文字是否清楚說明 CAPE 計算方法
- [ ] 檢查說明文字是否清楚說明 Trailing P/E 計算方法
- [ ] 驗證公式顯示是否正確

---

### ✅ 修復 #3：數據表格顯示 (app.py, 第 535-573 行)

**位置：** 歷史數據表格顯示部分

**修改內容：**
```python
# 修改前
display_df["PE (0050)"] = tw_pe["PE_median"].reindex(display_df.index)

# 修改後
if "CAPE" in tw_valuation_mode:
    display_df["CAPE"] = tw_pe["CAPE"].reindex(display_df.index)
    display_col_name = "CAPE"
else:
    display_df["PE (0050)"] = tw_pe["PE_median"].reindex(display_df.index)
    display_col_name = "PE (0050)"
```

**驗證方法：**
- [ ] 選擇 CAPE 模式，檢查表格是否顯示 CAPE 欄位
- [ ] 選擇 Trailing P/E 模式，檢查表格是否顯示 PE (0050) 欄位
- [ ] 驗證說明文字是否根據模式動態調整

---

## 功能驗證清單

### 基本功能
- [ ] 應用程式正常啟動（無語法錯誤）
- [ ] 可以選擇「CAPE (10年平均本益比)」模式
- [ ] 可以選擇「Trailing P/E (尾隨本益比)」模式

### CAPE 模式驗證
- [ ] 即時估值顯示 CAPE 值（不是 Trailing P/E）
- [ ] CAPE 值合理（通常在 15-25 之間）
- [ ] 隱含 EPS 計算正確：`EPS = Price / CAPE`
- [ ] 盈餘殖利率計算正確：`EP = 1 / CAPE`
- [ ] 歷史數據表格顯示 CAPE 欄位
- [ ] 說明文字提及「10 年平均」和「與美股算法一致」

### Trailing P/E 模式驗證
- [ ] 即時估值顯示 Trailing P/E 值（例如 31.84）
- [ ] Trailing P/E 值與 Yahoo Finance 一致
- [ ] 隱含 EPS 計算正確：`EPS = Price / Trailing P/E`
- [ ] 盈餘殖利率計算正確：`EP = 1 / Trailing P/E`
- [ ] 歷史數據表格顯示 PE (0050) 欄位
- [ ] 說明文字提及「12 個月平均」

### 訊號計算驗證
- [ ] 價值訊號正常計算（非全 0）
- [ ] 動能訊號正常計算（非全 0）
- [ ] VM 訊號正常計算（非全 0）
- [ ] 建議持股比例合理（在 min_weight 和 max_weight 之間）

### 數據一致性驗證
- [ ] 顯示的估值值與計算使用的值一致
- [ ] CAPE 模式下，訊號計算使用 CAPE 的倒數
- [ ] Trailing P/E 模式下，訊號計算使用 Trailing P/E 的倒數

---

## 邊界情況測試

### 數據不足情況
- [ ] 當 CAPE 數據不足時，系統是否正確處理
- [ ] 當價格數據不足時，系統是否使用備用值

### 極端值情況
- [ ] 當 CAPE 為 0 時，系統是否正確處理
- [ ] 當價格為 0 時，系統是否正確處理
- [ ] 當價格下跌時，CAPE 計算是否正確

### 模式切換
- [ ] 從 CAPE 切換到 Trailing P/E，數據是否正確更新
- [ ] 從 Trailing P/E 切換到 CAPE，數據是否正確更新
- [ ] 多次切換模式，系統是否穩定

---

## 性能驗證

- [ ] 應用程式載入時間正常（< 10 秒）
- [ ] 模式切換響應時間正常（< 2 秒）
- [ ] 沒有明顯的記憶體洩漏
- [ ] 沒有多餘的 API 呼叫

---

## 文檔驗證

- [ ] `CAPE_FIX_SUMMARY.md` 清楚說明修復內容
- [ ] `CAPE_FIX_BEFORE_AFTER.md` 清楚展示修改前後對比
- [ ] 代碼註解清楚說明修復邏輯
- [ ] 說明文字準確反映計算方法

---

## 回歸測試

### 美股功能
- [ ] 美股 CAPE 計算仍然正確
- [ ] 美股訊號計算仍然正確
- [ ] 美股數據顯示仍然正確

### 台股 Trailing P/E 模式
- [ ] Trailing P/E 計算仍然正確
- [ ] Trailing P/E 訊號計算仍然正確
- [ ] Trailing P/E 數據顯示仍然正確

### 其他功能
- [ ] 回測功能正常
- [ ] 績效指標計算正常
- [ ] 圖表顯示正常

---

## 部署檢查清單

### 代碼審查
- [ ] 所有修改都已審查
- [ ] 沒有引入新的 bug
- [ ] 代碼風格一致
- [ ] 註解清楚

### 測試覆蓋
- [ ] 所有修改的代碼都已測試
- [ ] 邊界情況都已測試
- [ ] 回歸測試都已通過

### 文檔完整
- [ ] 修復說明文檔完整
- [ ] 使用者指南已更新
- [ ] 代碼註解已更新

### 部署準備
- [ ] 備份原始代碼
- [ ] 準備回滾計劃
- [ ] 通知相關人員

---

## 部署後驗證

### 即時監控
- [ ] 應用程式正常運行
- [ ] 沒有錯誤日誌
- [ ] 使用者反饋正面

### 數據驗證
- [ ] CAPE 值合理
- [ ] Trailing P/E 值合理
- [ ] 訊號值合理

### 使用者反饋
- [ ] 使用者確認修復有效
- [ ] 使用者可以驗證數據
- [ ] 使用者理解計算方法

---

## 簽核

| 項目 | 負責人 | 日期 | 簽名 |
|------|--------|------|------|
| 代碼修改 | | | |
| 功能驗證 | | | |
| 文檔完成 | | | |
| 部署批准 | | | |
| 部署完成 | | | |

---

## 附錄：快速驗證命令

### 啟動應用程式
```bash
python -m streamlit run app.py
```

### 運行驗證腳本
```bash
python scratch/test_tw_cape_fix.py
```

### 檢查修改的文件
```bash
git diff app.py
```

### 查看修改摘要
```bash
git log --oneline -1
```

---

## 常見問題

### Q: 為什麼 CAPE 和 Trailing P/E 不同？
**A:** CAPE 是 10 年平均本益比，Trailing P/E 是 12 個月平均本益比。在景氣循環中，它們通常不同。

### Q: 如何驗證 CAPE 計算是否正確？
**A:** 使用公式 `CAPE_live = CAPE_last × (Price_live / Price_last)` 手動計算，與顯示值比較。

### Q: 修復是否影響回測結果？
**A:** 不影響。回測使用的是歷史 CAPE 數據，修復只影響即時 CAPE 計算。

### Q: 為什麼要與美股算法一致？
**A:** 確保計算方法標準化，便於使用者理解和驗證。

---

## 相關文檔

- [`CAPE_FIX_SUMMARY.md`](CAPE_FIX_SUMMARY.md) - 修復總結
- [`CAPE_FIX_BEFORE_AFTER.md`](CAPE_FIX_BEFORE_AFTER.md) - 修改前後對比
- [`app.py`](app.py) - 修改的源代碼
- [`scratch/test_tw_cape_fix.py`](scratch/test_tw_cape_fix.py) - 驗證腳本

# 📈 VM Timing 擇時策略回測系統

## 概述

**VM Timing 回測系統**是一個基於 AQR 研究論文的量化投資工具，實現了 **Value（價值）+ Momentum（動能）** 因子擇時策略。該系統可對美股 S&P 500（百年回測）和台股 0050 ETF 進行回測，幫助投資者評估動態資產配置策略的表現。

### 核心研究基礎
- **Asness, Ilmanen, Israel & Moskowitz** — "Value and Momentum Everywhere"
- **Asness, Ilmanen, Israel & Moskowitz** — "Factor Premia and Factor Timing"
- 參考自清流君的直播分析

---

## 系統架構

該系統分為 **5 個主要步驟**：

```
Step 1: 數據收集 (data_fetcher.py)
   ↓
Step 2: 特徵工程 (vm_timing_engine.py)
   ↓
Step 3: 訊號構建 (vm_timing_engine.py)
   ↓
Step 4: 投資組合模擬 (vm_timing_engine.py)
   ↓
Step 5: 因子歸因分析 (vm_timing_engine.py)
   ↓
可視化展示 (charts.py + app.py)
```

---

## 核心模組說明

### 1️⃣ **data_fetcher.py** — 數據收集與清理

負責從多個來源下載和處理市場數據。

#### 主要功能：

| 函數 | 數據來源 | 覆蓋期間 | 用途 |
|------|--------|--------|------|
| `fetch_shiller_data()` | Shiller Data (shillerdata.com) | 1871–現在 | CAPE 比率、股票收益率 |
| `fetch_ff_factors()` | Kenneth French Data Library | 1926–現在 | Fama-French 因子（Mkt-RF, SMB, HML, RMW, CMA） |
| `fetch_sp500_returns()` | Yahoo Finance (yfinance) | 1950–現在 | S&P 500 月度收益率 |
| `fetch_tw0050_data()` | Yahoo Finance | 2003–現在 | 台股 0050 ETF 月度收益率 |
| `fetch_tw_pe_data()` | 台灣本地數據 | 1995–現在 | 台股本益比歷史數據 |
| `get_tw_live_pe()` | 實時數據源 | 當日 | 台股當前本益比 |

#### 數據快取機制：
- 所有數據存儲在 `data/` 目錄（Parquet 格式）
- 支持強制重新下載（`force_download=True`）
- 自動重試機制（HTTP 連接失敗時）

---

### 2️⃣ **vm_timing_engine.py** — 策略核心引擎

實現 Value + Momentum 擇時策略的完整邏輯。

#### 配置類：`VMTimingConfig`

```python
@dataclass
class VMTimingConfig:
    value_weight: float = 0.5          # 價值訊號權重
    momentum_weight: float = 0.5       # 動能訊號權重
    signal_scale: float = 0.5          # 訊號放大係數（0.5 = 50%）
    momentum_lookback: int = 12        # 動能回看期（月）
    min_weight: float = 0.50           # 最低持倉（50%）
    max_weight: float = 1.50           # 最高持倉（150%）
    neutral_weight: float = 1.00       # 中性持倉（100% = 滿倉）
    min_window: int = 60               # 最小擴展窗口（月）
    transaction_cost: float = 0.001    # 交易成本（10 bps）
```

#### 核心演算法：

##### **Step 2: 特徵工程 — 擴展窗口訊號**

使用**擴展窗口百分位法**避免前瞻偏差：

```
Signal_t = (X_t - Median(X_{1:t})) / (P95(X_{1:t}) - P5(X_{1:t}))
```

- 只使用時刻 t 之前的數據
- 使用中位數和百分位數進行標準化
- 避免參數過度擬合

##### **Step 3: 訊號構建**

**價值訊號（Value Signal）：**
- 基於 **CAPE 比率**（Cyclically Adjusted P/E）
- 低 CAPE = 高價值訊號（買入信號）
- 高 CAPE = 低價值訊號（賣出信號）

**動能訊號（Momentum Signal）：**
- 基於過去 N 個月的累積收益率
- 正動能 = 買入信號
- 負動能 = 賣出信號

**組合訊號（VM Signal）：**
```
VM_Signal = value_weight × Value_Signal + momentum_weight × Momentum_Signal
```

##### **Step 4: 投資組合模擬**

根據組合訊號動態調整股票持倉：

```
Target_Weight = neutral_weight + signal_scale × VM_Signal
Target_Weight = clip(Target_Weight, min_weight, max_weight)
```

計算月度收益率：
```
Portfolio_Return = Target_Weight × Equity_Return + (1 - Target_Weight) × Cash_Return
```

扣除交易成本：
```
Net_Return = Portfolio_Return - transaction_cost × |Weight_Change|
```

##### **Step 5: 因子歸因分析**

使用 **Fama-French 多因子模型** 分解超額收益：

```
Excess_Return = α + β_Mkt × Mkt_RF + β_SMB × SMB + β_HML × HML + β_RMW × RMW + β_CMA × CMA + ε
```

使用 OLS 迴歸估計因子載荷和 Alpha。

#### 主要函數：

| 函數 | 功能 |
|------|------|
| `compute_value_signal()` | 計算價值訊號 |
| `compute_momentum_signal()` | 計算動能訊號 |
| `compute_vm_signal()` | 組合 Value + Momentum 訊號 |
| `compute_target_weights()` | 根據訊號計算目標持倉 |
| `compute_portfolio_returns()` | 計算投資組合月度收益 |
| `run_backtest()` | 執行完整回測 |
| `compute_performance_metrics()` | 計算績效指標 |
| `run_factor_attribution()` | 執行因子歸因分析 |

---

### 3️⃣ **charts.py** — 可視化模組

使用 Plotly 生成互動式圖表。

#### 主要圖表：

| 圖表 | 說明 |
|------|------|
| `plot_cumulative_wealth()` | 累積淨值走勢（對數尺度） |
| `plot_drawdown()` | 回撤分析（最大回撤） |
| `plot_weights()` | 持倉權重變化 |
| `plot_signals()` | 價值/動能訊號時間序列 |
| `plot_rolling_sharpe()` | 滾動夏普比率 |
| `create_metrics_table()` | 績效指標表格 |

#### 配色方案：
- 🔵 **藍色** — Buy & Hold（買入持有）
- 🟠 **橘色** — Value Timing（價值擇時）
- 🟡 **黃色** — VM Timing（價值+動能擇時）

---

### 4️⃣ **app.py** — Streamlit 互動式儀表板

提供用戶友好的 Web 界面進行回測參數設定和結果展示。

#### 側邊欄參數設定：

```
⚙️ 策略參數設定
├── 📊 市場選擇
│   ├── 🇺🇸 美股 S&P 500（百年回測）
│   └── 🇹🇼 台股 0050 ETF
├── 📐 訊號權重
│   ├── 價值訊號權重（0.0–1.0）
│   └── 動能訊號權重（自動計算）
├── 🔢 訊號放大係數（0–200%）
├── 📏 持倉限制
│   ├── 最低持倉（0.0–1.0）
│   └── 最高持倉（1.0–2.0）
├── 🔄 動能參數
│   ├── 動能回看期（1, 3, 6, 12 個月）
│   └── 最小擴展窗口（24–120 個月）
├── 💰 交易成本（0–100 bps）
├── 📅 回測期間
│   ├── 起始年份
│   └── 結束年份
└── 🚀 執行回測按鈕
```

#### 主要展示區域：

1. **績效概覽** — 關鍵指標卡片
   - 累積收益率
   - 年化收益率
   - 夏普比率
   - 最大回撤
   - 勝率

2. **圖表分析**
   - 累積淨值走勢
   - 回撤分析
   - 持倉權重變化
   - 訊號時間序列
   - 滾動夏普比率

3. **詳細統計**
   - 月度收益分佈
   - 因子歸因結果
   - 績效指標表格

---

## 使用流程

### 安裝依賴

```bash
pip install -r requirements.txt
```

### 運行應用

```bash
streamlit run app.py
```

應用將在 `http://localhost:8501` 啟動。

### 使用步驟

1. **選擇市場**
   - 美股 S&P 500（1900–現在）
   - 台股 0050 ETF（2003–現在）

2. **設定策略參數**
   - 調整價值/動能權重
   - 設定訊號放大係數
   - 配置持倉限制
   - 選擇動能回看期

3. **設定回測期間**
   - 選擇起始和結束年份

4. **執行回測**
   - 點擊「🚀 執行回測」按鈕
   - 系統自動下載數據（如需要）
   - 計算回測結果

5. **分析結果**
   - 查看績效指標
   - 分析圖表
   - 對比 Buy & Hold 策略

---

## 關鍵概念

### CAPE 比率（Cyclically Adjusted P/E）

```
CAPE = 股價 / 過去10年平均實質盈利
```

- **低 CAPE** → 股票便宜 → 價值訊號為正
- **高 CAPE** → 股票昂貴 → 價值訊號為負

### 動能（Momentum）

```
Momentum = 過去N個月的累積收益率
```

- **正動能** → 上升趨勢 → 買入訊號
- **負動能** → 下降趨勢 → 賣出信號

### 擴展窗口（Expanding Window）

避免前瞻偏差的關鍵：
- 每個時刻只使用該時刻之前的數據
- 隨著時間推移，窗口逐漸擴大
- 確保回測結果可實現

### 交易成本（Transaction Cost）

```
成本 = 單邊交易成本 × |權重變化|
```

例如：10 bps（0.1%）的交易成本，權重從 100% 變為 120%，成本 = 0.1% × 20% = 0.02%

---

## 績效指標

| 指標 | 計算方法 | 解釋 |
|------|--------|------|
| **累積收益率** | (最終淨值 - 1) × 100% | 整個回測期間的總收益 |
| **年化收益率** | (最終淨值)^(1/年數) - 1 | 平均每年的收益率 |
| **夏普比率** | 年化收益率 / 年化波動率 | 風險調整後的收益（越高越好） |
| **最大回撤** | (最低淨值 - 最高淨值) / 最高淨值 | 最大虧損幅度（越小越好） |
| **勝率** | 正收益月份 / 總月份 | 盈利月份的比例 |
| **Calmar 比率** | 年化收益率 / 最大回撤 | 回撤調整後的收益 |

---

## 數據結構

### 輸入數據

```
data/
├── shiller_data.parquet      # CAPE、股票收益率（1871–現在）
├── ff_factors.parquet         # Fama-French 因子（1926–現在）
├── sp500_returns.parquet      # S&P 500 月度收益率
├── tw0050_data.parquet        # 台股 0050 月度收益率
├── tw_pe_data.parquet         # 台股本益比
└── TW_PE_history/
    └── TW_PE_1995-2026.csv    # 台股本益比歷史
```

### 回測輸出

```python
portfolio_df = pd.DataFrame({
    'Date': [...],
    'Value_Signal': [...],           # 價值訊號
    'Momentum_Signal': [...],        # 動能訊號
    'VM_Signal': [...],              # 組合訊號
    'Target_Weight': [...],          # 目標持倉
    'Actual_Weight': [...],          # 實際持倉
    'Equity_Return': [...],          # 股票月度收益
    'Portfolio_Return': [...],       # 投資組合月度收益（稅前）
    'Portfolio_Return_Net': [...],   # 投資組合月度收益（稅後）
    'BuyHold_Return': [...],         # Buy & Hold 月度收益
    'Cumulative_Wealth': [...],      # 累積淨值
})
```

---

## 進階功能

### 因子歸因分析

使用 Fama-French 5 因子模型分解超額收益：

```
Excess_Return = α + β_Mkt × Mkt_RF + β_SMB × SMB + β_HML × HML + β_RMW × RMW + β_CMA × CMA + ε
```

**因子解釋：**
- **Mkt-RF** — 市場風險溢酬（股票超過無風險資產的收益）
- **SMB** — 小市值溢酬（小公司相對大公司的超額收益）
- **HML** — 價值溢酬（高帳面市值比相對低帳面市值比的超額收益）
- **RMW** — 獲利能力溢酬（高獲利相對低獲利的超額收益）
- **CMA** — 投資風格溢酬（低投資相對高投資的超額收益）

### 滾動績效分析

計算滾動窗口（如 12 個月、36 個月）的夏普比率，觀察策略在不同市場環境下的表現。

---

## 常見問題

### Q1: 為什麼要使用擴展窗口？
**A:** 避免前瞻偏差。在實際交易中，我們只能使用過去的數據做決策，不能使用未來的數據。擴展窗口確保回測結果是可實現的。

### Q2: 如何選擇價值/動能權重？
**A:** 根據市場環境和風險偏好：
- **價值傾向**（70% 價值 + 30% 動能）— 適合看好低估值股票
- **均衡**（50% 價值 + 50% 動能）— 平衡兩種因子
- **動能傾向**（30% 價值 + 70% 動能）— 適合趨勢市場

### Q3: 交易成本如何影響結果？
**A:** 交易成本會直接減少淨收益。設置過高的交易成本會抑制策略的頻繁調倉，可能降低收益但也降低交易風險。

### Q4: 為什麼美股和台股的默認參數不同？
**A:** 因為市場特性不同：
- **美股** — 歷史數據長（百年），使用 12 個月動能
- **台股** — 歷史數據短（20+ 年），使用 3 個月動能（更敏感）

---

## 技術棧

| 組件 | 用途 |
|------|------|
| **Streamlit** | Web 應用框架 |
| **Pandas** | 數據處理 |
| **NumPy** | 數值計算 |
| **Plotly** | 互動式圖表 |
| **yfinance** | 股票數據下載 |
| **statsmodels** | 統計分析（OLS 迴歸） |
| **Parquet** | 高效數據存儲 |

---

## 文件結構

```
keepbuying/
├── app.py                      # Streamlit 主應用
├── vm_timing_engine.py         # 策略核心引擎
├── data_fetcher.py             # 數據收集模組
├── charts.py                   # 可視化模組
├── requirements.txt            # 依賴列表
├── README.md                   # 本文件
├── data/                       # 數據目錄
│   ├── shiller_data.parquet
│   ├── ff_factors.parquet
│   ├── sp500_returns.parquet
│   ├── tw0050_data.parquet
│   ├── tw_pe_data.parquet
│   └── TW_PE_history/
└── scratch/                    # 測試和調試腳本
```

---

## 參考資料

1. **Asness, C. S., Ilmanen, A., Israel, R., & Moskowitz, T. J. (2017)**
   - "Value and Momentum Everywhere"
   - *The Journal of Portfolio Management*, 43(2), 234-249

2. **Asness, C. S., Ilmanen, A., Israel, R., & Moskowitz, T. J. (2017)**
   - "Factor Premia and Factor Timing"
   - *Research Affiliates Publications*

3. **Shiller, R. J. (2015)**
   - "Irrational Exuberance" (3rd Edition)
   - *Princeton University Press*

4. **Fama, E. F., & French, K. R. (2015)**
   - "A five-factor asset pricing model"
   - *Journal of Financial Economics*, 116(1), 1-22

---

## 免責聲明

本系統僅供教育和研究之用。過去的績效不代表未來結果。投資涉及風險，包括本金損失的可能性。使用本系統進行投資決策前，請諮詢專業財務顧問。

---

**最後更新：2026 年 5 月**

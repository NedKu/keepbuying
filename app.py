"""
app.py — VM Timing Backtest Streamlit Dashboard
Based on AQR's "Value and Momentum Everywhere" & "Factor Premia and Factor Timing"
Referenced by 清流君's livestream analysis.
"""
import streamlit as st
import pandas as pd
import numpy as np
import sys, os

sys.path.insert(0, os.path.dirname(__file__))

from data_fetcher import (
    fetch_shiller_data, fetch_ff_factors, fetch_sp500_returns,
    fetch_tw0050_data, fetch_tw_pe_data, get_tw_live_pe, load_all_data,
)
from vm_timing_engine import (
    VMTimingConfig, run_backtest, compute_portfolio_returns,
    compute_target_weights, compute_value_signal, compute_momentum_signal,
    compute_vm_signal, compute_performance_metrics, run_factor_attribution,
)
from charts import (
    plot_cumulative_wealth, plot_drawdown, plot_weights,
    plot_signals, plot_rolling_sharpe, create_metrics_table,
)

# ── Page Config ──
st.set_page_config(page_title="VM Timing 回測系統", page_icon="📈", layout="wide", initial_sidebar_state="expanded")

# ── Custom CSS ──
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');
:root { --bg-primary: #0F172A; --bg-card: #1E293B; --text-primary: #E2E8F0; --accent-blue: #3B82F6; --accent-orange: #F97316; --accent-yellow: #EAB308; --accent-green: #22C55E; --accent-red: #EF4444; --accent-purple: #8B5CF6; }
.stApp { font-family: 'Inter', sans-serif; }
div[data-testid="stMetricValue"] { font-size: 1.8rem; font-weight: 700; }
div[data-testid="stMetricDelta"] { font-size: 0.95rem; }
.hero-title { font-size: 2.2rem; font-weight: 700; background: linear-gradient(135deg, #3B82F6, #8B5CF6, #EAB308); -webkit-background-clip: text; -webkit-text-fill-color: transparent; margin-bottom: 0.2rem; }
.hero-sub { font-size: 1rem; color: #94A3B8; margin-bottom: 1.5rem; }
.card { background: linear-gradient(145deg, #1E293B 0%, #0F172A 100%); border: 1px solid #334155; border-radius: 12px; padding: 1.2rem; margin-bottom: 1rem; }
.metric-card { text-align: center; padding: 1rem; background: linear-gradient(145deg, #1E293B, #162032); border: 1px solid #334155; border-radius: 10px; }
.metric-label { font-size: 0.8rem; color: #94A3B8; text-transform: uppercase; letter-spacing: 0.05em; }
.metric-value { font-size: 1.6rem; font-weight: 700; color: #E2E8F0; }
.metric-value.positive { color: #22C55E; }
.metric-value.negative { color: #EF4444; }
.section-header { font-size: 1.3rem; font-weight: 600; color: #E2E8F0; border-left: 4px solid #3B82F6; padding-left: 0.8rem; margin: 1.5rem 0 0.8rem 0; }
.formula-box { background: #162032; border: 1px solid #334155; border-radius: 8px; padding: 1rem; font-family: 'Courier New', monospace; font-size: 0.9rem; color: #A5B4FC; }
.info-badge { display: inline-block; background: rgba(59,130,246,0.15); color: #60A5FA; border: 1px solid rgba(59,130,246,0.3); border-radius: 20px; padding: 0.2rem 0.8rem; font-size: 0.8rem; margin-right: 0.5rem; }
</style>
""", unsafe_allow_html=True)

import datetime as _dt
_CURRENT_YEAR = _dt.datetime.now().year

# ── Header ──
st.markdown('<div class="hero-title">📈 VM Timing 擇時策略回測系統</div>', unsafe_allow_html=True)
st.markdown('<div class="hero-sub">基於 AQR — Asness, Ilmanen, Israel & Moskowitz 的 Value & Momentum 因子擇時研究</div>', unsafe_allow_html=True)

# ── Sidebar ──
with st.sidebar:
    st.markdown("## ⚙️ 策略參數設定")
    market = st.selectbox("📊 選擇市場", ["🇺🇸 美股 S&P 500 (百年回測)", "🇹🇼 台股 0050 ETF"], index=0)

    # 台股估值方法 - 僅使用 Trailing P/E
    # 注意：台股 Shiller CAPE 需要通膨調整後的10年平均盈餘數據，
    # MacroMicro 的 CAPE (43.72) 與簡單的10年PE平均 (23.18) 計算方式不同，
    # 由於無法取得正確的 CAPE 數據，台股僅使用 Trailing P/E
    tw_valuation_mode = "Trailing P/E"
    if "台股" in market:
        st.info("📈 **台股估值方法**: Trailing P/E (尾隨本益比)\n\n"
                "⚠️ 注意：台股 Shiller CAPE 需要通膨調整後的10年平均盈餘數據，"
                "目前無法從公開來源取得，因此僅使用 Trailing P/E。")

    st.markdown("---")
    st.markdown("### 📐 訊號權重")
    v_weight = st.slider("價值訊號權重", 0.0, 1.0, 0.5, 0.05)
    m_weight = 1.0 - v_weight
    st.info(f"動能訊號權重: **{m_weight:.0%}**")

    st.markdown("### 🔢 訊號放大係數")
    signal_scale_pct = st.slider("訊號放大（%）", 0, 200, 100, 5, help="例如 50 表示 50%")
    signal_scale = float(signal_scale_pct) / 100.0
    st.info(f"訊號放大係數: **{signal_scale_pct:.0f}%**")

    st.markdown("### 📏 持倉限制")
    col_a, col_b = st.columns(2)
    min_w = col_a.number_input("最低持倉", 0.0, 1.0, 0.50, 0.05, format="%.2f")
    max_w = col_b.number_input("最高持倉", 1.0, 2.0, 1.50, 0.05, format="%.2f")

    st.markdown("### 🔄 動能參數")
    default_lookback_index = 0 if "美股" in market else 2  # 12個月 (index 0) for US, 3個月 (index 2) for TW
    mom_lookback = st.selectbox("動能回看期", [12, 6, 3, 1], index=default_lookback_index, format_func=lambda x: f"{x} 個月")
    min_window = st.slider("最小擴展窗口 (月)", 12, 120, 24, 6)

    st.markdown("### 💰 交易成本")
    tc = st.number_input("單邊交易成本 (bps)", 0, 100, 10, 5)

    st.markdown("### 📅 回測期間")
    if "美股" in market:
        start_year = st.slider("起始年份", 1900, _CURRENT_YEAR - 1, 1995)
        end_year = st.slider("結束年份", 1950, _CURRENT_YEAR, _CURRENT_YEAR)
    else:
        start_year = st.slider("起始年份", 1995, _CURRENT_YEAR - 1, 1995)
        end_year = st.slider("結束年份", 2010, _CURRENT_YEAR, _CURRENT_YEAR)

    force_dl = st.checkbox("🔄 強制重新下載數據", value=False)
    run_btn = st.button("🚀 執行回測", type="primary", use_container_width=True)

# ── Info Badges ──
col1, col2, col3, col4 = st.columns(4)
col1.markdown('<span class="info-badge">📑 AQR Factor Timing</span>', unsafe_allow_html=True)
col2.markdown(f'<span class="info-badge">📅 {start_year}–{end_year}</span>', unsafe_allow_html=True)
col3.markdown(f'<span class="info-badge">⚖️ V:{v_weight:.0%} M:{m_weight:.0%} S:{signal_scale_pct:.0f}%</span>', unsafe_allow_html=True)
col4.markdown(f'<span class="info-badge">📏 [{min_w:.0%}, {max_w:.0%}]</span>', unsafe_allow_html=True)

# ── Data Source Info Panel ──
def _get_last_date(parquet_path):
    try:
        df = pd.read_parquet(parquet_path, engine="fastparquet")
        return df.index[-1].strftime("%Y-%m-%d")
    except Exception:
        return "尚未下載"

from pathlib import Path as _Path
_data_dir = _Path(__file__).parent / "data"
_us_latest = _get_last_date(_data_dir / "sp500_returns.parquet")
_tw_latest = _get_last_date(_data_dir / "tw0050_data.parquet")

with st.expander("🔗 資料來源與最新日期驗證", expanded=True):
    dc1, dc2 = st.columns(2)
    with dc1:
        st.markdown(f"""
        **🇺🇸 美股 S&P 500 / CAPE 資料**
        - 資料庫最新日期：**`{_us_latest}`**
        - 來源：[Robert Shiller — shillerdata.com](https://shillerdata.com/)
        - 直接下載 Excel：[ie_data.xls](https://img1.wsimg.com/blobby/go/e5e77e0b-59d1-44d9-ab25-4763ac982e53/downloads/441f0d2c-37e4-4803-b4e2-8fe10407fbf6/ie_data.xls)
        - 即時股價：[Yahoo Finance ^GSPC](https://finance.yahoo.com/quote/%5EGSPC/)
        - Fama-French 因子：[Ken French Data Library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html)
        """)
    with dc2:
        st.markdown(f"""
        **🇹🇼 台股 0050 ETF 資料**
        - 資料庫最新日期：**`{_tw_latest}`**
        - 即時股價：[Yahoo Finance 0050.TW](https://finance.yahoo.com/quote/0050.TW/)
        - 0050 基金資訊：[元大官網](https://www.yuantaetfs.com/#/RtNav/Ts0050)
        - 大盤 P/E 趨勢：[MacroMicro 財經M平方](https://www.macromicro.me/charts/13940/tai-wan-tai-gu-ben-yi-bi-yu-tai-gu-qu-shi)
        - 歷史本益比河流圖：[Goodinfo! 台灣股市資訊網](https://goodinfo.tw/tw/ShowK_ChartFlow.asp?RPT_CAT=PER&STOCK_ID=%E5%8A%A0%E6%AC%8A%E6%8C%87%E6%95%B8&CHT_CAT=WEEK)
        """)

# ── Methodology ──
with st.expander("📖 方法論：VM Timing 公式說明", expanded=False):
    st.markdown(r"""
### 核心公式

**1. 估值擇時訊號 (Value Timing Signal)**
$$\text{Signal}_{V,t} = \frac{EP_t - \text{Median}(EP_{1:t})}{\text{P95}(EP_{1:t}) - \text{P5}(EP_{1:t})}$$

**2. 動能擇時訊號 (Momentum Timing Signal)**
$$\text{Signal}_{M,t} = \frac{\text{Mom}_t - \text{Median}(\text{Mom}_{1:t})}{\text{P95}(\text{Mom}_{1:t}) - \text{P5}(\text{Mom}_{1:t})}$$

**3. 混合訊號與倉位**
$$\text{Target Weight}_t = 100\% + s \times \big(w_v \cdot \text{Signal}_{V,t} + w_m \cdot \text{Signal}_{M,t}\big)$$
其中 $s$ 為「訊號放大係數」（signal scale），例如 $s=0.5$ 表示 50\%。

Clip to **[50%, 150%]**, with T+1 execution.

**4. 投資組合報酬**
$$R_{port, t+1} = w_t \times R_{stock, t+1} + (1 - w_t) \times R_{cash, t+1}$$
""")

# ── Main Logic ──
if run_btn:
    config = VMTimingConfig(
        value_weight=v_weight, momentum_weight=m_weight,
        momentum_lookback=mom_lookback, min_weight=min_w, max_weight=max_w,
        min_window=min_window, transaction_cost=tc / 10000.0,
        signal_scale=signal_scale,
        use_short_momentum=(mom_lookback < 12),
        short_momentum_lookback=mom_lookback,
    )

    with st.spinner("📥 正在下載並處理美股與台股數據 ..."):
        try:
            # 為了讓使用者能同時看到美股與台股的最新即時值，我們在此一併下載/讀取兩方數據
            shiller_df = fetch_shiller_data(force_dl)
            ff_df = fetch_ff_factors(force_dl)
            sp500_df = fetch_sp500_returns(shiller_df, force_dl)
            tw_df = fetch_tw0050_data(force_dl)
            # 根據選擇的估值方法決定是否使用 CAPE
            use_tw_cape = "CAPE" in tw_valuation_mode if "台股" in market else False
            tw_pe = fetch_tw_pe_data(force_dl, use_cape=use_tw_cape)

            if "美股" in market:
                stock_ret = sp500_df["Total_Return"].dropna()
                ep = sp500_df["EP"].dropna()
                rf = ff_df["RF"].reindex(stock_ret.index).ffill().fillna(0)
                mkt_name = "US S&P 500"
            else:
                stock_ret = tw_df["Total_Return"].dropna()
                ep = tw_pe["EP"].reindex(stock_ret.index).interpolate().ffill().bfill()
                rf = tw_df["RF_Monthly"].reindex(stock_ret.index).ffill().fillna(0.015 / 12)
                mkt_name = "TW 0050 ETF"

            st.success("✅ 全球數據載入完成")
        except Exception as e:
            st.error(f"數據下載失敗: {e}")
            st.stop()

    with st.spinner("🔬 正在執行回測 ..."):
        result = run_backtest(
            stock_returns=stock_ret, ep_series=ep, rf_series=rf,
            ff_factors=ff_df if "美股" in market else None,
            config=config, market_name=mkt_name,
            start_date=f"{start_year}-01-01", end_date=f"{end_year}-12-31",
        )

        # Also compute value-only for the orange line
        from vm_timing_engine import compute_target_weights as ctw
        v_only_weights = ctw(result.value_signal.fillna(0), config)
        v_only_df = compute_portfolio_returns(v_only_weights, stock_ret, rf.fillna(0), config)
        v_only_df = v_only_df.loc[v_only_df.index.intersection(result.portfolio_df.index)]

        # ─── 計算【美股】當前即時訊號與配置 ───
        us_full_ep = sp500_df["EP"].dropna()
        us_full_ret = sp500_df["Total_Return"].dropna()
        us_full_rf = ff_df["RF"].reindex(us_full_ret.index).ffill().fillna(0)
        us_val_sig = compute_value_signal(us_full_ep, min_window=config.min_window)
        us_mom_sig = compute_momentum_signal(us_full_ret, us_full_rf, lookback=config.momentum_lookback, min_window=config.min_window)
        us_vm_sig = compute_vm_signal(us_val_sig, us_mom_sig, config)
        us_weights = compute_target_weights(us_vm_sig, config)

        us_live_date = us_weights.index[-1]
        us_live_price = sp500_df["Price"].iloc[-1]
        us_live_cape = sp500_df["CAPE"].iloc[-1]
        us_live_val = us_val_sig.iloc[-1]
        us_live_mom = us_mom_sig.iloc[-1]
        us_live_vm = us_vm_sig.iloc[-1]
        us_live_weight = us_weights.iloc[-1]

        # ─── 計算【台灣加權指數】當前即時訊號與配置 ───
        # 注意: 使用台灣加權指數的PE數據來計算訊號，用於指引0050.TW的買賣策略
        tw_full_ret = tw_df["Total_Return"].dropna()
        tw_full_ep = tw_pe["EP"].reindex(tw_full_ret.index).interpolate().ffill().bfill()
        tw_full_rf = tw_df["RF_Monthly"].reindex(tw_full_ret.index).ffill().fillna(0.015 / 12)
        
        # Diagnostic logging for TW signal calculation
        valuation_type = tw_pe["valuation_type"].iloc[0] if "valuation_type" in tw_pe.columns else "Unknown"
        print(f"\n[TW SIGNAL] 台灣加權指數 VM 訊號計算")
        print(f"[TW SIGNAL] 估值方法: {valuation_type}")
        print(f"[TW SIGNAL] 數據範圍: {tw_full_ret.index[0].date()} 到 {tw_full_ret.index[-1].date()}")
        print(f"[TW SIGNAL] PE數據範圍: {tw_full_ep.index[0].date()} 到 {tw_full_ep.index[-1].date()}")
        print(f"[TW SIGNAL] 參數: min_window={config.min_window}, momentum_lookback={config.momentum_lookback}個月")
        
        tw_val_sig = compute_value_signal(tw_full_ep, min_window=config.min_window)
        tw_mom_sig = compute_momentum_signal(tw_full_ret, tw_full_rf, lookback=config.momentum_lookback, min_window=config.min_window)
        
        # Log signal statistics
        tw_val_nonzero = (tw_val_sig != 0).sum()
        tw_mom_nonzero = (tw_mom_sig != 0).sum()
        tw_val_first = tw_val_sig[tw_val_sig != 0].index[0] if tw_val_nonzero > 0 else None
        tw_mom_first = tw_mom_sig[tw_mom_sig != 0].index[0] if tw_mom_nonzero > 0 else None
        print(f"[TW SIGNAL] 價值訊號: {tw_val_nonzero}個非零值, 首個非零於 {tw_val_first.date() if tw_val_first else 'None'}")
        print(f"[TW SIGNAL] 動能訊號: {tw_mom_nonzero}個非零值, 首個非零於 {tw_mom_first.date() if tw_mom_first else 'None'}")
        
        tw_vm_sig = compute_vm_signal(tw_val_sig, tw_mom_sig, config)
        tw_weights = compute_target_weights(tw_vm_sig, config)
        print(f"[TW SIGNAL] 當前持股權重: {tw_weights.iloc[-1]:.1%}")

        tw_live_date = tw_weights.index[-1]
        tw_live_price = tw_df["Price"].iloc[-1]
        
        # 台股使用 Trailing P/E (即時本益比) from Yahoo Finance
        # 注意：真正的 Shiller CAPE 需要通膨調整後的10年平均盈餘，無法從公開來源取得
        tw_live_cape = get_tw_live_pe()
        
        tw_live_val = tw_val_sig.iloc[-1]
        tw_live_mom = tw_mom_sig.iloc[-1]
        tw_live_vm = tw_vm_sig.iloc[-1]
        tw_live_weight = tw_weights.iloc[-1]

    # ── Live Recommendation Card ──
    st.markdown('<div class="section-header">🎯 當前全球即時建議配置 (Live Recommendation)</div>', unsafe_allow_html=True)
    
    col_us, col_tw = st.columns(2)
    
    with col_us:
        st.markdown(f"""
        <div class="card" style="border-top: 4px solid #3B82F6;">
            <div style="font-size: 1.2rem; font-weight: 700; color: #3B82F6; margin-bottom: 0.5rem;">🇺🇸 美股 S&P 500</div>
            <div style="font-size: 0.85rem; color: #94A3B8; margin-bottom: 1rem;">數據更新時間：{us_live_date.strftime('%Y-%m-%d')}</div>
            <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.8rem; margin-bottom: 1rem;">
                <div class="metric-card">
                    <div class="metric-label">即時價格</div>
                    <div class="metric-value" style="font-size: 1.3rem;">{us_live_price:,.2f}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">即時 CAPE 估值</div>
                    <div class="metric-value" style="font-size: 1.3rem; color: #EAB308;">{us_live_cape:.2f}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">價值訊號 (Value)</div>
                    <div class="metric-value {'positive' if us_live_val >= 0 else 'negative'}" style="font-size: 1.2rem;">{us_live_val:+.4f}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">動能訊號 (Mom)</div>
                    <div class="metric-value {'positive' if us_live_mom >= 0 else 'negative'}" style="font-size: 1.2rem;">{us_live_mom:+.4f}</div>
                </div>
            </div>
            <div class="metric-card" style="border: 2px solid #EAB308; background: rgba(234, 179, 8, 0.05);">
                <div class="metric-label" style="color: #EAB308; font-weight: 600;">建議持股比例 (Weight)</div>
                <div class="metric-value" style="color: #EAB308; font-size: 2rem;">{us_live_weight:.1%}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    with col_tw:
        st.markdown(f"""
        <div class="card" style="border-top: 4px solid #8B5CF6;">
            <div style="font-size: 1.2rem; font-weight: 700; color: #8B5CF6; margin-bottom: 0.5rem;">🇹🇼 台灣加權指數 → 0050 ETF 策略</div>
            <div style="font-size: 0.75rem; color: #94A3B8; margin-bottom: 0.5rem;">基於台灣加權指數的VM訊號指引0050.TW買賣</div>
            <div style="font-size: 0.85rem; color: #94A3B8; margin-bottom: 1rem;">數據更新時間：{tw_live_date.strftime('%Y-%m-%d')}</div>
            <div style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 0.8rem; margin-bottom: 1rem;">
                <div class="metric-card">
                    <div class="metric-label">0050 即時價格</div>
                    <div class="metric-value" style="font-size: 1.3rem;">{tw_live_price:,.2f}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">加權指數 P/E</div>
                    <div class="metric-value" style="font-size: 1.3rem; color: #EAB308;">{tw_live_cape:.2f}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">價值訊號 (Value)</div>
                    <div class="metric-value {'positive' if tw_live_val >= 0 else 'negative'}" style="font-size: 1.2rem;">{tw_live_val:+.4f}</div>
                </div>
                <div class="metric-card">
                    <div class="metric-label">動能訊號 (Mom)</div>
                    <div class="metric-value {'positive' if tw_live_mom >= 0 else 'negative'}" style="font-size: 1.2rem;">{tw_live_mom:+.4f}</div>
                </div>
            </div>
            <div class="metric-card" style="border: 2px solid #EAB308; background: rgba(234, 179, 8, 0.05);">
                <div class="metric-label" style="color: #EAB308; font-weight: 600;">0050 建議持股比例 (Weight)</div>
                <div class="metric-value" style="color: #EAB308; font-size: 2rem;">{tw_live_weight:.1%}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)

    # ─── 點擊彈出詳細計算步驟與數據驗證 ───
    with st.popover("🔍 點擊展開詳細計算步驟與數據佐證連結 (Detailed Verification Box)", use_container_width=True):
        st.markdown("### 📊 最新即時數據與佐證連結")
        st.markdown("""
        為了讓您能百分之百驗證數值的正確性，下方列出當前系統所使用的最新價格、CAPE/PE、以及計算公式：
        """)
        
        tab_us, tab_tw = st.tabs(["🇺🇸 美股 S&P 500 計算拆解", "🇹🇼 台股 0050 計算拆解"])
        
        with tab_us:
            # 取得前一個月的數據，用以解釋 live CAPE 估算
            us_prev_price = sp500_df["Price"].iloc[-2] if len(sp500_df) > 1 else us_live_price
            us_prev_cape = sp500_df["CAPE"].iloc[-2] if len(sp500_df) > 1 else us_live_cape
            
            st.markdown(f"""
            #### 1. 即時 CAPE 估值計算
            Shiller 官方最新的完整月度資料截止於 **前一個月**：
            - **前一月價格 ($P_{{last}}$)**: `{us_prev_price:,.2f}`
            - **前一月 CAPE ($\text{{CAPE}}_{{last}}$)**: `{us_prev_cape:.2f}`
            
            今日 Yahoo Finance 最新即時收盤價：
            - **今日價格 ($P_{{live}}$)**: `{us_live_price:,.2f}` ([佐證連結：Yahoo Finance ^GSPC](https://finance.yahoo.com/quote/%5EGSPC/))
            
            **估算今日即時 CAPE 算式**：
            $$\\text{{CAPE}}_{{live}} = \\text{{CAPE}}_{{last}} \\times \\frac{{P_{{live}}}}{{P_{{last}}}} = {us_prev_cape:.2f} \\times \\frac{{{us_live_price:.2f}}}{{{us_prev_price:.2f}}} = {us_live_cape:.2f}$$
            
            - **即時盈餘殖利率 ($EP_{{live}}$)**: $1 / {us_live_cape:.2f} = {1/us_live_cape:.4%}$
            - [佐證連結：Shiller CAPE 官方數據庫網站](https://shillerdata.com/)
            
            #### 2. 擇時訊號計算結果
            - 滾動估值百分位數分佈 (Expanding Percentile):
              - 滾動中位數 (Median): `{us_full_ep.expanding(config.min_window).median().iloc[-1]:.4%}`
              - P95 / P5 區間: `{us_full_ep.expanding(config.min_window).quantile(0.95).iloc[-1]:.4%}` / `{us_full_ep.expanding(config.min_window).quantile(0.05).iloc[-1]:.4%}`
              - **價值擇時訊號 (Value Signal)**: `{us_live_val:+.4f}`
            - **動能擇時訊號 (Momentum Signal)**: `{us_live_mom:+.4f}`
              - *計算依據：過去 {config.momentum_lookback} 個月之超額回報相較歷史中位數之標準化分佈*
            
            #### 3. 建議持股比例決策
            - **未限制混合訊號**: $100\% + {signal_scale_pct:.0f}\% \\times ({v_weight:.1f} \\times {us_live_val:+.4f} + {m_weight:.1f} \\times {us_live_mom:+.4f}) = {(1.0 + signal_scale * us_live_vm)*100:.1f}\\%$
            - **Clip 限制區間**: `[{config.min_weight:.0%}, {config.max_weight:.0%}]`
            - **最終建議持股比例**: **`{us_live_weight:.1%}`**
            """)
            
        with tab_tw:
            # 台股使用 Trailing P/E (尾隨本益比)
            valuation_label = "Trailing P/E (尾隨本益比)"
            valuation_desc = "最近12個月本益比"
            
            # Calculate implied EPS based on the live valuation metric
            tw_implied_eps = tw_live_price / tw_live_cape if tw_live_cape > 0 else 0

            st.markdown(f"""
            #### 1. 即時 P/E 估值 — 直接來源

            > ⚠️ **估值方法**：{valuation_label}
            > **說明**：{valuation_desc}
            >
            > 📌 **注意**：台股 Shiller CAPE (席勒本益比) 需要通膨調整後的10年平均盈餘數據，
            > MacroMicro 顯示約 43.72，但需付費訂閱。本系統使用 Trailing P/E 作為替代。

            | 欄位 | 數值 |
            |---|---|
            | 今日 0050 收盤價 ($P_{{live}}$) | `{tw_live_price:,.2f}` TWD |
            | **即時 {valuation_label}** | **`{tw_live_cape:.2f}`** 倍 |
            | 隱含每股盈餘 (EPS) | `{tw_implied_eps:.4f}` TWD |
            | 即時盈餘殖利率 ($EP_{{live}}$) | `{1/tw_live_cape:.4%}` |

            **計算公式**：$EP_{{live}} = 1 / {valuation_label} = 1 / {tw_live_cape:.2f} = {1/tw_live_cape:.4%}$

            **佐證連結（驗證數值）：**
            - [Yahoo Finance 0050.TW（即時 Trailing P/E）](https://finance.yahoo.com/quote/0050.TW/)
            - [MacroMicro 財經M平方 — 台股本益比趨勢圖](https://www.macromicro.me/charts/13940/tai-wan-tai-gu-ben-yi-bi-yu-tai-gu-qu-shi)
            - [Goodinfo! 台灣股市資訊網 — 加權指數本益比河流圖](https://goodinfo.tw/tw/ShowK_ChartFlow.asp?RPT_CAT=PER&STOCK_ID=%E5%8A%A0%E6%AC%8A%E6%8C%87%E6%95%B8&CHT_CAT=WEEK)

            #### 2. 歷史 PE 序列建構方式
            **Trailing P/E 計算方式**：使用最近 12 個月的本益比，更敏感於短期變化。
            
            歷史月度 PE 的建構方式：
            $$PE(t) = \\frac{{Price(t)}}{{EPS_{{implied}}}} = \\frac{{Price(t)}}{{{tw_implied_eps:.4f}}}$$
            其中 $EPS_{{implied}}$ = 當前收盤價 / 當前 {valuation_label}，用以錨定歷史序列。

            #### 3. 擇時訊號計算結果
            - 滾動估值百分位數 (Expanding Window):
              - 滾動中位數: `{tw_full_ep.expanding(config.min_window).median().iloc[-1]:.4%}`
              - P95 / P5: `{tw_full_ep.expanding(config.min_window).quantile(0.95).iloc[-1]:.4%}` / `{tw_full_ep.expanding(config.min_window).quantile(0.05).iloc[-1]:.4%}`
              - **價值擇時訊號 (Value Signal)**: `{tw_live_val:+.4f}`
            - **動能擇時訊號 (Momentum Signal)**: `{tw_live_mom:+.4f}`
              - 動能回看期: **{config.momentum_lookback} 個月**

            #### 4. 建議持股比例決策
            - **未限制混合訊號**: $100\% + {signal_scale_pct:.0f}\% \\times ({v_weight:.1f} \\times {tw_live_val:+.4f} + {m_weight:.1f} \\times {tw_live_mom:+.4f}) = {(1.0 + signal_scale * tw_live_vm)*100:.1f}\\%$
            - **Clip 限制區間**: `[{config.min_weight:.0%}, {config.max_weight:.0%}]`
            - **最終建議持股比例**: **`{tw_live_weight:.1%}`**
            """)

    # ── KPI Cards ──
    st.markdown('<div class="section-header">📊 策略績效總覽</div>', unsafe_allow_html=True)
    k1, k2, k3, k4 = st.columns(4)

    def _delta(a, b):
        d = a - b
        return f"{d:+.2%}" if abs(d) > 0.0001 else "—"

    m_vm = result.metrics_vm
    m_bh = result.metrics_buyhold

    k1.metric("VM Timing 年化報酬", f"{m_vm.annualized_return:.2%}", _delta(m_vm.annualized_return, m_bh.annualized_return))
    k2.metric("Buy & Hold 年化報酬", f"{m_bh.annualized_return:.2%}")
    k3.metric("VM Timing 夏普比率", f"{m_vm.sharpe_ratio:.3f}", _delta(m_vm.sharpe_ratio, m_bh.sharpe_ratio))
    k4.metric("VM Timing 最大回撤", f"{m_vm.max_drawdown:.1%}", _delta(m_vm.max_drawdown, m_bh.max_drawdown))

    # ── Metrics Table ──
    st.markdown('<div class="section-header">📋 詳細績效指標比較</div>', unsafe_allow_html=True)
    m_vo = result.metrics_value_only
    table_data = {
        "Buy & Hold 🔵": m_bh.to_dict(),
        "Value Timing 🟠": m_vo.to_dict(),
        "VM Timing 🟡": m_vm.to_dict(),
    }
    st.plotly_chart(create_metrics_table(table_data), use_container_width=True)

    # ── Charts ──
    st.markdown('<div class="section-header">📈 累積淨值走勢</div>', unsafe_allow_html=True)
    st.plotly_chart(plot_cumulative_wealth(result.portfolio_df, v_only_df, f"{mkt_name} — 累積淨值走勢 ({start_year}–{end_year})"), use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="section-header">📉 回撤分析</div>', unsafe_allow_html=True)
        st.plotly_chart(plot_drawdown(result.portfolio_df), use_container_width=True)
    with c2:
        st.markdown('<div class="section-header">⚖️ 策略持倉權重</div>', unsafe_allow_html=True)
        st.plotly_chart(plot_weights(result.portfolio_df["Weight"]), use_container_width=True)

    st.markdown('<div class="section-header">📡 擇時訊號分析</div>', unsafe_allow_html=True)
    st.plotly_chart(plot_signals(result.value_signal, result.momentum_signal, result.vm_signal), use_container_width=True)

    st.markdown('<div class="section-header">📊 滾動夏普比率</div>', unsafe_allow_html=True)
    st.plotly_chart(plot_rolling_sharpe(result.portfolio_df), use_container_width=True)

    # ── Factor Attribution ──
    if result.regression_result and result.regression_result.n_obs > 0:
        st.markdown('<div class="section-header">🔬 因子歸因分析 (OLS 回歸)</div>', unsafe_allow_html=True)
        reg = result.regression_result
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Alpha (月)", f"{reg.alpha:.6f}", f"t={reg.alpha_tstat:.2f}")
        r2.metric("Market Beta", f"{reg.betas.get('Mkt-RF', 0):.4f}")
        r3.metric("Momentum Beta", f"{reg.betas.get('Mom', 0):.4f}")
        r4.metric("R²", f"{reg.r_squared:.4f}")

        with st.expander("📄 完整回歸結果"):
            st.code(reg.summary_text, language="text")

        if reg.betas.get("Mom", 0) < -0.01:
            st.warning("⚠️ **負動能曝險**：VM Timing 策略展現顯著的負 Momentum Beta，"
                       "這與清流君所指出的「擇時策略本質上是逆動能操作」一致。")

# ── Raw Data Preview ──
    with st.expander("🗃️ 原始數據預覽"):
        # 複製回測結果準備顯示
        display_df = result.portfolio_df.copy()
        
        # 根據市場合併估值 (CAPE/PE) 與資料來源資訊
        if "美股" in market:
            display_df["CAPE"] = sp500_df["CAPE"].reindex(display_df.index)
            display_df["資料狀態"] = "Robert Shiller 官方數據"
            
            # 判斷美股推估月份 (通常是最後一個月，因 Shiller 數據會有延遲)
            current_month = pd.Timestamp.now().to_period("M")
            is_estimated = display_df.index.to_period("M") == current_month
            display_df.loc[is_estimated, "資料狀態"] = "即時推估 (Yahoo Finance)"
            
            # 調整欄位順序
            cols = ["CAPE", "資料狀態"] + [c for c in display_df.columns if c not in ["CAPE", "資料狀態"]]
            display_df = display_df[cols]
            
            st.markdown("### 📝 資料說明與計算方式")
            st.markdown("""
            - **真實歷史資料 (Robert Shiller 官方數據)**：來自 [Shiller Data](https://shillerdata.com/) 每月發布的 `ie_data.xls`，為真實的標準化數據。
            - **即時推估資料 (Yahoo Finance)**：由於 Shiller 數據通常落後一個月，為了產生當下最新的交易訊號，**本月（最新月）**的 CAPE 為推估值。
              - **推估來源**：[Yahoo Finance ^GSPC](https://finance.yahoo.com/quote/%5EGSPC/)
              - **推估公式**：`最新 CAPE = 前一個月 CAPE × (Yahoo Finance 即時股價 / 前一個月 Shiller 股價)`
            """)
            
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
            
        else:
            # 台股使用 Trailing P/E (尾隨本益比)
            display_df["PE (0050)"] = tw_pe["PE_median"].reindex(display_df.index)
            display_col_name = "PE (0050)"
            
            # 映射 data_fetcher.py 中標記的 source
            if "source" in tw_pe.columns:
                source_map = {
                    "database": "真實歷史資料 (Goodinfo)",
                    "estimated": "即時推估 (Yahoo Finance)"
                }
                display_df["資料狀態"] = tw_pe["source"].reindex(display_df.index).map(source_map).fillna("未知")
            else:
                display_df["資料狀態"] = "未知"
                
            # 調整欄位順序
            cols = [display_col_name, "資料狀態"] + [c for c in display_df.columns if c not in [display_col_name, "資料狀態"]]
            display_df = display_df[cols]
            
            st.markdown("### 📝 資料說明與計算方式")
            st.markdown("""
            - **真實歷史資料 (Goodinfo)**：來自Goodinfo下載的歷史大盤本益比 CSV 資料庫。將每週資料對齊至每月，取當月中位數作為歷史 PE 序列。
            - **即時推估資料 (Yahoo Finance)**：當前時間超過 CSV 資料庫涵蓋範圍時，系統會自動呼叫 API 補齊最新月份的缺口。
              - **推估來源**：[Yahoo Finance 0050.TW](https://finance.yahoo.com/quote/0050.TW/)
              - **推估參數**：直接抓取 API 回傳之 `trailingPE` (滾動本益比) 作為當前最新 P/E。
              - **計算邏輯**：`Trailing P/E = 最新 0050 收盤價 / 過去四季 EPS 總和`。使用者可隨時至 Yahoo Finance 確認此數值。
            
            ⚠️ **關於 Shiller CAPE**：台股的真正 Shiller CAPE (席勒本益比) 需要通膨調整後的10年平均盈餘數據。
            MacroMicro 顯示的台股 CAPE 約為 43.72，但該數據需要付費訂閱才能取得。
            本系統使用 Trailing P/E 作為替代指標。
            """)
            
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

        # 針對數值欄位設定小數點第四位格式，避開文字欄位 (如"資料狀態") 以免報錯
        float_cols = display_df.select_dtypes(include=['float64', 'float32']).columns
        format_dict = {c: "{:.4f}" for c in float_cols}
        
        # 顯示 Dataframe (預設顯示最後 24 個月)
        st.dataframe(display_df.tail(24).style.format(formatter=format_dict), use_container_width=True)

else:
    # ── Landing Page ──
    st.markdown("---")
    st.markdown("""
### 🎯 使用方式
1. **選擇市場** — 美股 S&P 500 百年回測 或 台股 0050 ETF
2. **調整參數** — 左側面板設定價值/動能權重、持倉限制、回測期間
3. **執行回測** — 點擊「🚀 執行回測」按鈕

### 📚 學術背景
本系統完整複製 AQR 團隊的 **Factor Timing** 研究方法論：
- **Asness, Ilmanen, Israel & Moskowitz** — *"Value and Momentum Everywhere"*
- **百年跨資產因子擇時** — 1900–2015 年數據實證
- **Expanding Window** 避免前視偏差 (Look-ahead Bias)
""")

    col_a, col_b, col_c = st.columns(3)
    col_a.markdown("""
#### 🔵 Buy & Hold
- 100% 持有股票
- 不做任何調整
- 基準比較線
""")
    col_b.markdown("""
#### 🟠 Value Timing
- 僅用 CAPE 估值訊號
- 便宜加碼、昂貴減碼
- 逆向操作策略
""")
    col_c.markdown("""
#### 🟡 VM Timing
- 結合估值 + 動能
- 混合雙因子擇時
- 論文核心策略
""")

import React, { useState, useEffect } from 'react';

// ==========================================
// 1. 向量圖示 (SVG) - 確保在 Iframe 中 100% 正常渲染
// ==========================================
const TrendingUpIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 7h8m0 0v8m0-8l-8 8-4-4-6 6" />
  </svg>
);

const SearchIcon = () => (
  <svg className="w-5 h-5 animate-pulse" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M21 21l-6-6m2-5a7 7 0 11-14 0 7 7 0 0114 0z" />
  </svg>
);

const UserIcon = () => (
  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z" />
  </svg>
);

const ChingLiuIcon = () => (
  <svg className="w-6 h-6 text-amber-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253" />
  </svg>
);

const InfoIcon = () => (
  <svg className="w-4 h-4 text-blue-400 inline mr-1" fill="none" stroke="currentColor" viewBox="0 0 24 24">
    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth="2" d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
  </svg>
);

export default function App() {
  // ==========================================
  // 2. 狀態設計 (State Management)
  // ==========================================
  const [age, setAge] = useState(30);
  const [financialGoal, setFinancialGoal] = useState('accumulation'); // 'accumulation' 累積期, 'retirement' 退休準備期
  
  // 市場數據狀態 (預設為 2026 年最新估算數值)
  const [marketData, setMarketData] = useState({
    shillerPE: 32.5,   // 美股 S&P 500 CAPE
    taiwanPE: 24.5,    // 台股大盤平均 PE
    us10yYield: 4.35,  // 美國10年期公債殖利率 (%)
  });

  // 新資金投入配置計算器狀態
  const [monthlySavings, setMonthlySavings] = useState(20000); // 新投入資金 (NTD)
  
  // 系統與 API 狀態
  const [isFetching, setIsFetching] = useState(false);
  const [apiStatus, setApiStatus] = useState({ type: 'info', message: '系統已就緒。可點擊按鈕自動抓取今日最新市場數據。' });

  // ==========================================
  // 3. API 串接與指數型退避 (Exponential Backoff)
  // ==========================================
  const fetchMarketDataWithRetry = async (retryCount = 0) => {
    const apiKey = ""; // 執行環境會自動注入 Key
    const url = `https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-09-2025:generateContent?key=${apiKey}`;
    
    // 構建精準搜尋指令與 Schema 格式
    const payload = {
      contents: [{
        parts: [{
          text: "Search the web for the latest S&P 500 Shiller PE (CAPE) ratio, the current Taiwan Stock Exchange (TWSE) average PE ratio, and the 10-Year US Treasury yield as of the latest available date in 2026. Return the values in a strict JSON format matching this schema: { \"shillerPE\": number, \"taiwanPE\": number, \"us10yYield\": number }."
        }]
      }],
      tools: [{ "google_search": {} }],
      generationConfig: {
        responseMimeType: "application/json",
        responseSchema: {
          type: "OBJECT",
          properties: {
            shillerPE: { type: "NUMBER" },
            taiwanPE: { type: "NUMBER" },
            us10yYield: { type: "NUMBER" }
          },
          required: ["shillerPE", "taiwanPE", "us10yYield"]
        }
      }
    };

    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!response.ok) throw new Error(`HTTP 錯誤碼: ${response.status}`);
      
      const result = await response.json();
      const rawText = result.candidates?.[0]?.content?.parts?.[0]?.text;
      
      if (!rawText) throw new Error("API 未回傳有效數據");
      
      const parsedData = JSON.parse(rawText);
      
      // 驗證回傳值是否在合理範圍內，若異常則報錯
      if (parsedData.shillerPE < 5 || parsedData.shillerPE > 60 || parsedData.taiwanPE < 5) {
        throw new Error("抓取的市場數值偏離合理歷史區間");
      }

      setMarketData(parsedData);
      setApiStatus({
        type: 'success',
        message: '【成功】已透過 Google 搜尋 Grounding 自動更新今日最新即時估值數據！'
      });
    } catch (error) {
      if (retryCount < 4) {
        const nextDelay = Math.pow(2, retryCount) * 1000;
        await new Promise(resolve => setTimeout(resolve, nextDelay));
        return fetchMarketDataWithRetry(retryCount + 1);
      } else {
        setApiStatus({
          type: 'error',
          message: `數據抓取失敗：${error.message}。已為您保留 2026 年最新預估基準值，您亦可手動進行微調。`
        });
      }
    }
  };

  const handleLiveFetch = async () => {
    setIsFetching(true);
    setApiStatus({ type: 'info', message: '正在調用 Gemini-2.5-Flash 網路搜尋模組，精準檢索今日最新美股 CAPE、台股 PE 與美債利率...' });
    await fetchMarketDataWithRetry();
    setIsFetching(false);
  };

  // ==========================================
  // 4. 量化資產配置模型計算 (AVDM Model)
  // ==========================================
  
  // A. 預期實質股票回報率公式（基於 CAPE 導數）: R = \alpha + \beta * (1/CAPE)
  const calculateExpectedReturn = (cape) => {
    const alpha = 0.005;
    const beta = 0.85;
    return alpha + beta * (1.0 / cape);
  };

  const expectedReturn10Y = calculateExpectedReturn(marketData.shillerPE);
  const historicalMedianReturn = 0.065; // 歷史實質中位數 6.5%
  const sigmaR = 0.025; // 預期報酬標準差 2.5%

  // B. 基準股債比例 (生命週期公式：110 - 0.008 * Age)
  const getBaselineEquityWeight = (userAge) => {
    const rawWeight = 1.10 - 0.008 * userAge;
    return Math.max(0.30, Math.min(1.0, rawWeight));
  };
  const baselineEquity = getBaselineEquityWeight(age);

  // C. 估值調整敏感度 (年輕時對高估值免疫，年長時防禦敏感度拉高)
  const lambdaParam = 0.4;
  const gammaAge = lambdaParam * (age / 100.0);

  // D. 動態調整後股票曝險權重 (AVDM Formula)
  const calculatedTilt = gammaAge * ((expectedReturn10Y - historicalMedianReturn) / sigmaR);
  const finalEquityWeight = Math.max(0.30, Math.min(1.00, baselineEquity * (1 + calculatedTilt)));

  // E. 股票內部分流配置 (根據台美股相對估值做 Target Tilting)
  // 台美估值偏離比
  const usOvervaluedFactor = marketData.shillerPE / 24.0; // 美股中位數約 24
  const twOvervaluedFactor = marketData.taiwanPE / 18.0;   // 台股中位數約 18
  
  // 基準配置: 0050 (台灣核心) 佔 40%, VT (全球分散) 佔 60%
  let twStockRatioOfEquity = 0.40;
  if (usOvervaluedFactor > twOvervaluedFactor) {
    // 美股更貴，資金往台股(0050)或全球非美(VT裡面的非美)傾斜
    twStockRatioOfEquity = Math.min(0.60, 0.40 + 0.01 * (marketData.shillerPE - marketData.taiwanPE));
  } else {
    // 台股更貴，降低台股比例，增加全球分散
    twStockRatioOfEquity = Math.max(0.20, 0.40 - 0.01 * (marketData.taiwanPE - marketData.shillerPE));
  }

  // 計算最終資產組合成分比重
  const totalEquityPct = Math.round(finalEquityWeight * 100);
  const totalBondCashPct = 100 - totalEquityPct;
  
  const twStockPct = Math.round(totalEquityPct * twStockRatioOfEquity);
  const globalStockPct = totalEquityPct - twStockPct;

  // ==========================================
  // 5. 新資金配置器 (Nick Maggiulli - Target Tilting)
  // ==========================================
  const twSavingsAllocation = Math.round(monthlySavings * (twStockPct / 100));
  const globalSavingsAllocation = Math.round(monthlySavings * (globalStockPct / 100));
  const cashSavingsAllocation = monthlySavings - twSavingsAllocation - globalSavingsAllocation;

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 p-4 md:p-8 font-sans">
      {/* 頁面標題 */}
      <header className="max-w-6xl mx-auto mb-8 border-b border-slate-800 pb-6">
        <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="px-3 py-1 text-xs font-bold bg-amber-500/10 text-amber-400 rounded-full border border-amber-500/20">
                學術實證 x 數據自動 Grounding
              </span>
            </div>
            <h1 className="text-2xl md:text-3xl font-extrabold tracking-tight mt-2 text-transparent bg-clip-text bg-gradient-to-r from-slate-100 via-amber-200 to-emerald-400">
              全球資產配置與動態估值觀測器
            </h1>
            <p className="text-slate-400 text-sm mt-1">
              融合「清流君」生命週期擇時優化與 Nick Maggiulli「持續買進」新資金分配演算法
            </p>
          </div>
          
          {/* 即時更新按鈕 */}
          <button
            onClick={handleLiveFetch}
            disabled={isFetching}
            className={`flex items-center gap-2 px-5 py-3 rounded-xl font-bold transition-all transform active:scale-95 ${
              isFetching
                ? 'bg-slate-800 text-slate-500 cursor-not-allowed'
                : 'bg-gradient-to-r from-amber-500 to-amber-600 text-slate-950 shadow-lg shadow-amber-500/20 hover:from-amber-400 hover:to-amber-500'
            }`}
          >
            {isFetching ? <SearchIcon /> : <TrendingUpIcon />}
            {isFetching ? '自動抓取網路最新估值中...' : '一鍵讀取今日最新市場數據'}
          </button>
        </div>

        {/* 系統日誌與通知框 */}
        <div className={`mt-4 p-4 rounded-xl text-xs flex items-start gap-2 border ${
          apiStatus.type === 'success' ? 'bg-emerald-950/30 border-emerald-500/20 text-emerald-300' :
          apiStatus.type === 'error' ? 'bg-rose-950/30 border-rose-500/20 text-rose-300' :
          'bg-slate-900/50 border-slate-800 text-slate-300'
        }`}>
          <div className="mt-0.5">ℹ️</div>
          <p className="leading-relaxed">{apiStatus.message}</p>
        </div>
      </header>

      {/* 主要內容區 */}
      <main className="max-w-6xl mx-auto grid grid-cols-1 lg:grid-cols-12 gap-8">
        
        {/* 左側：控制面板與即時市場數值 */}
        <section className="lg:col-span-5 space-y-6">
          
          {/* 使用者個人檔案卡片 */}
          <div className="bg-slate-900/50 border border-slate-800/80 p-6 rounded-2xl">
            <h2 className="text-sm font-bold text-slate-400 uppercase tracking-wider flex items-center gap-2 mb-4">
              <UserIcon /> 第一步：設定個人參數
            </h2>
            
            <div className="space-y-5">
              <div>
                <div className="flex justify-between text-sm mb-2">
                  <span className="text-slate-300 font-medium">當前投資年齡：</span>
                  <span className="text-amber-400 font-extrabold text-lg">{age} 歲</span>
                </div>
                <input
                  type="range"
                  min="18"
                  max="85"
                  value={age}
                  onChange={(e) => setAge(parseInt(e.target.value))}
                  className="w-full h-2 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-amber-500"
                />
                <div className="flex justify-between text-2xs text-slate-500 mt-1">
                  <span>18歲 (人力資本極大)</span>
                  <span>85歲 (全靠金融資本)</span>
                </div>
              </div>

              <div>
                <span className="block text-sm text-slate-300 font-medium mb-2">當前理財階段：</span>
                <div className="grid grid-cols-2 gap-3">
                  <button
                    onClick={() => setFinancialGoal('accumulation')}
                    className={`py-2.5 px-4 rounded-xl font-bold text-xs border transition-all ${
                      financialGoal === 'accumulation'
                        ? 'bg-amber-500/10 border-amber-500 text-amber-400 shadow-md shadow-amber-500/5'
                        : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    🚀 資產累積期 (專注成長)
                  </button>
                  <button
                    onClick={() => setFinancialGoal('retirement')}
                    className={`py-2.5 px-4 rounded-xl font-bold text-xs border transition-all ${
                      financialGoal === 'retirement'
                        ? 'bg-emerald-500/10 border-emerald-500 text-emerald-400 shadow-md shadow-emerald-500/5'
                        : 'bg-slate-950 border-slate-800 text-slate-400 hover:text-slate-200'
                    }`}
                  >
                    🛡️ 退休準備期 (規避順序風險)
                  </button>
                </div>
              </div>
            </div>
          </div>

          {/* 市場最新觀測數據卡片 */}
          <div className="bg-slate-900/50 border border-slate-800/80 p-6 rounded-2xl">
            <h2 className="text-sm font-bold text-slate-400 uppercase tracking-wider flex items-center gap-2 mb-4">
              📈 第二步：最新市場估值 (可手動調整)
            </h2>

            <div className="space-y-4">
              {/* 美股 CAPE */}
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-300">美股席勒本益比 (CAPE)</span>
                  <span className={`font-bold ${marketData.shillerPE > 30 ? 'text-amber-400' : 'text-emerald-400'}`}>
                    {marketData.shillerPE.toFixed(1)} 倍
                  </span>
                </div>
                <input
                  type="range"
                  min="10"
                  max="45"
                  step="0.5"
                  value={marketData.shillerPE}
                  onChange={(e) => setMarketData({ ...marketData, shillerPE: parseFloat(e.target.value) })}
                  className="w-full h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-amber-500"
                />
                <span className="text-3xs text-slate-500 block text-right mt-0.5">歷史中位數：約 24 倍</span>
              </div>

              {/* 台股 PE */}
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-300">台股大盤平均本益比 (PE)</span>
                  <span className={`font-bold ${marketData.taiwanPE > 22 ? 'text-amber-400' : 'text-emerald-400'}`}>
                    {marketData.taiwanPE.toFixed(1)} 倍
                  </span>
                </div>
                <input
                  type="range"
                  min="10"
                  max="35"
                  step="0.5"
                  value={marketData.taiwanPE}
                  onChange={(e) => setMarketData({ ...marketData, taiwanPE: parseFloat(e.target.value) })}
                  className="w-full h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-amber-500"
                />
                <span className="text-3xs text-slate-500 block text-right mt-0.5">歷史合理中位數：約 18 倍</span>
              </div>

              {/* 美國10年期公債殖利率 */}
              <div>
                <div className="flex justify-between text-xs mb-1">
                  <span className="text-slate-300">美債 10年期殖利率</span>
                  <span className="text-blue-400 font-bold">{marketData.us10yYield.toFixed(2)} %</span>
                </div>
                <input
                  type="range"
                  min="1.5"
                  max="6.0"
                  step="0.05"
                  value={marketData.us10yYield}
                  onChange={(e) => setMarketData({ ...marketData, us10yYield: parseFloat(e.target.value) })}
                  className="w-full h-1.5 bg-slate-800 rounded-lg appearance-none cursor-pointer accent-blue-500"
                />
                <span className="text-3xs text-slate-500 block text-right mt-0.5">歷史常態：3.5% ~ 4.5%</span>
              </div>
            </div>
          </div>

          {/* 量化理論公式背書 */}
          <div className="bg-slate-900/20 border border-slate-900 p-4 rounded-xl text-3xs text-slate-500 leading-relaxed">
            <p className="font-bold mb-1">📐 AVDM 量化配置數學模型：</p>
            <p className="mb-1">
              1. 預期 10Y 實質股票回報：
              <span className="italic font-serif">R</span><sub>equity</sub><sup>10Y</sup> = 0.005 + 0.85 × (1 / CAPE)
            </p>
            <p className="mb-1">
              2. 基準股票比例：
              <span className="italic font-serif">W</span><sub>base</sub> = 1.10 - 0.008 × Age
            </p>
            <p>
              3. 最終調節股票權重：
              <span className="italic font-serif">W</span><sub>final</sub> = <span className="italic font-serif">W</span><sub>base</sub> × [1 + γ<sub>age</sub> × ((<span className="italic font-serif">R</span><sub>equity</sub><sup>10Y</sup> - 6.5%) / 2.5%)]
            </p>
          </div>
        </section>

        {/* 右側：診斷儀表板與清流觀點 */}
        <section className="lg:col-span-7 space-y-6">
          
          {/* 配置診斷儀表板 */}
          <div className="bg-gradient-to-b from-slate-900 to-slate-900/60 border border-slate-800 p-6 rounded-2xl relative overflow-hidden">
            <div className="absolute top-0 right-0 w-32 h-32 bg-amber-500/5 rounded-full filter blur-2xl"></div>
            <div className="absolute bottom-0 left-0 w-32 h-32 bg-emerald-500/5 rounded-full filter blur-2xl"></div>

            <h2 className="text-base font-bold text-slate-200 mb-6 flex items-center justify-between">
              <span>🎯 AVDM 智慧動態資產配置建議</span>
              <span className="text-xs bg-slate-800 text-slate-400 py-1 px-2.5 rounded-full border border-slate-700/50">
                目標：{financialGoal === 'accumulation' ? '累積期優化' : '退休安全提領'}
              </span>
            </h2>

            {/* 大圓盤比例環 */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-8 items-center">
              
              {/* 圖形化比例 */}
              <div className="space-y-4">
                <div className="relative pt-1">
                  <div className="flex mb-2 items-center justify-between">
                    <div>
                      <span className="text-xs font-semibold inline-block py-1 px-2.5 uppercase rounded-full text-amber-400 bg-amber-500/10 border border-amber-500/20">
                        股票權重 (0050 + VT)
                      </span>
                    </div>
                    <div className="text-right">
                      <span className="text-2xl font-black text-amber-400">{totalEquityPct}%</span>
                    </div>
                  </div>
                  <div className="overflow-hidden h-4 text-xs flex rounded-full bg-slate-850">
                    <div style={{ width: `${twStockPct}%` }} className="shadow-none flex flex-col text-center whitespace-nowrap text-white justify-center bg-amber-500 transition-all duration-500"></div>
                    <div style={{ width: `${globalStockPct}%` }} className="shadow-none flex flex-col text-center whitespace-nowrap text-white justify-center bg-amber-300 transition-all duration-500"></div>
                    <div style={{ width: `${totalBondCashPct}%` }} className="shadow-none flex flex-col text-center whitespace-nowrap text-white justify-center bg-slate-700 transition-all duration-500"></div>
                  </div>
                  <div className="flex justify-between text-3xs text-slate-400 mt-2">
                    <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 bg-amber-500 rounded-sm"></span>台股大盤 (0050) {twStockPct}%</span>
                    <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 bg-amber-300 rounded-sm"></span>全球股票 (VT) {globalStockPct}%</span>
                    <span className="flex items-center gap-1"><span className="w-2.5 h-2.5 bg-slate-700 rounded-sm"></span>美債 / 緩衝現金 {totalBondCashPct}%</span>
                  </div>
                </div>

                <div className="bg-slate-950/60 rounded-xl p-4 border border-slate-850 space-y-2">
                  <div className="flex justify-between text-xs">
                    <span className="text-slate-400">當前年齡基準配置股票：</span>
                    <span className="text-slate-200 font-bold">{(baselineEquity * 100).toFixed(0)}%</span>
                  </div>
                  <div className="flex justify-between text-xs border-t border-slate-900 pt-2">
                    <span className="text-slate-400">估值與年齡戰術性修正：</span>
                    <span className={`font-bold ${calculatedTilt >= 0 ? 'text-emerald-400' : 'text-amber-500'}`}>
                      {calculatedTilt >= 0 ? '+' : ''}{(calculatedTilt * 100).toFixed(1)}%
                    </span>
                  </div>
                </div>
              </div>

              {/* 三大資產詳細配置明細 */}
              <div className="space-y-3.5">
                {/* 台股 core */}
                <div className="p-3 bg-amber-500/5 rounded-xl border border-amber-500/10 flex justify-between items-center">
                  <div>
                    <h4 className="text-sm font-bold text-amber-400">台股核心 (0050 / 富邦台50)</h4>
                    <p className="text-3xs text-slate-400 mt-0.5">承擔本土高成長與科技鏈曝險</p>
                  </div>
                  <div className="text-right">
                    <span className="text-xl font-extrabold text-amber-400">{twStockPct}%</span>
                  </div>
                </div>

                {/* 全球分散 VT */}
                <div className="p-3 bg-amber-300/5 rounded-xl border border-amber-300/10 flex justify-between items-center">
                  <div>
                    <h4 className="text-sm font-bold text-amber-300">全球股票 (VT / 富時全球)</h4>
                    <p className="text-3xs text-slate-400 mt-0.5">抗禦單一國家均值回歸風險</p>
                  </div>
                  <div className="text-right">
                    <span className="text-xl font-extrabold text-amber-300">{globalStockPct}%</span>
                  </div>
                </div>

                {/* 防禦性資產 */}
                <div className="p-3 bg-slate-800/10 rounded-xl border border-slate-800 flex justify-between items-center">
                  <div>
                    <h4 className="text-sm font-bold text-slate-300">安全防禦 (10年美債 / 活期現金)</h4>
                    <p className="text-3xs text-slate-400 mt-0.5">退休生活金緩衝與再平衡銀彈</p>
                  </div>
                  <div className="text-right">
                    <span className="text-xl font-extrabold text-slate-300">{totalBondCashPct}%</span>
                  </div>
                </div>
              </div>

            </div>
          </div>

          {/* 清流君專屬解析與說明板 */}
          <div className="bg-amber-500/5 border border-amber-500/10 rounded-2xl p-6 relative">
            <div className="flex items-center gap-2 mb-4">
              <ChingLiuIcon />
              <h3 className="text-base font-black text-amber-400">清流君 x 《持續買進》實戰講評說明</h3>
            </div>
            
            <div className="text-sm text-slate-300 leading-relaxed space-y-4">
              {/* 動態影音講評旁白生成 */}
              {age < 35 ? (
                <div>
                  <p className="mb-2">
                    🗣️ <strong className="text-amber-200">「各位清流軍晚安！你現在才 {age} 歲，絕對是黃金累積期！」</strong>
                  </p>
                  <p className="mb-2">
                    雖然現在美股 CAPE 飆到 <span className="text-amber-400 font-bold">{marketData.shillerPE.toFixed(1)} 倍</span>、台股 PE 高達 <span className="text-amber-400 font-bold">{marketData.taiwanPE.toFixed(1)} 倍</span>。但是根據《持續買進》作者 Nick Maggiulli 的實證研究，**年輕人千萬不要為了等待下跌而保留現金**，因為高估值在短期 3~5 年可能毫無反應，你空手很容易被大盤無情甩開。
                  </p>
                  <p>
                    所以模型為你算出的股票比例依然維持在 <span className="text-emerald-400 font-extrabold">{totalEquityPct}%</span> 的極高配置。你的人力資本就是你最強大的定存！你的戰術傾斜不是去減碼、買債券，而是**在股權內部進行分流**：多買一些全球分散的 <span className="text-amber-300 font-bold">VT ({globalStockPct}%)</span>，適度避開過熱的美股大盤。
                  </p>
                </div>
              ) : age >= 35 && age < 55 ? (
                <div>
                  <p className="mb-2">
                    🗣️ <strong className="text-amber-200">「中年資產穩定成長期，我們要把『動態估值防禦』加入核心配置！」</strong>
                  </p>
                  <p className="mb-2">
                    現在你 {age} 歲，金融資本已經累積到一定規模，人力資本正在遞減。目前市場的 CAPE 為 <span className="text-amber-400 font-bold">{marketData.shillerPE} 倍</span>，模型預估未來 10 年標普 500 的實質年化回報僅約 <span className="text-blue-300 font-bold">{(expectedReturn10Y * 100).toFixed(1)}%</span>。
                  </p>
                  <p>
                    因此，AVDM 戰術模型啟動，將你的股票曝險比重從原本單純依年齡計算的基準配置下調至 <span className="text-amber-400 font-bold">{totalEquityPct}%</span>，並保留 <span className="text-slate-300 font-bold">{totalBondCashPct}%</span> 做為安全現金緩衝。這不是投機短線逃跑，而是因應高估值提前布局退休安全邊際。
                  </p>
                </div>
              ) : (
                <div>
                  <p className="mb-2">
                    🗣️ <strong className="text-amber-200">「面臨即將退休的臨界點，最核心的敵人是『順序風險』！」</strong>
                  </p>
                  <p className="mb-2">
                    當前你 {age} 歲，退休準備期最怕在剛退休的前幾年遭遇均值回歸的大暴跌。現在美股 CAPE 偏高（{marketData.shillerPE} 倍），如果此時仍 100% 滿倉股票，一旦像 2000 年或 2008 年一樣大回撤，你的金融資本將蒙受不可逆的傷害。
                  </p>
                  <p>
                    清流君強烈建議：此時你的股票權重應克制在 <span className="text-amber-400 font-bold">{totalEquityPct}%</span>。空出來的 <span className="text-slate-300 font-bold">{totalBondCashPct}%</span> 資金，請鎖在美債中獲取 <span className="text-blue-400 font-bold">{marketData.us10yYield}%</span> 的穩定無風險利率，並準備 2~3 年的退休提領現金緩衝。
                  </p>
                </div>
              )}

              {/* 警語輔助說明 */}
              <div className="p-3 bg-slate-950/80 rounded-xl text-xs text-slate-400 border border-slate-800/80 flex items-start gap-1">
                <span>⚠️</span>
                <p>
                  <strong>清流君直播核心提醒：</strong> 估值（CAPE）代表未來十年的低回報壓力，<strong>但千萬不要把它當作明天或下個月要暴跌的「放空 / 停損」訊號</strong>。千萬不要在行情好時任意裸奔，保持分散與紀律才是王道！
                </p>
              </div>
            </div>
          </div>

          {/* 持續買進：新資金「標的傾斜（Target Tilting）」配置器 */}
          <div className="bg-slate-900/50 border border-slate-800 p-6 rounded-2xl">
            <h3 className="text-sm font-bold text-slate-300 uppercase tracking-wider mb-4 flex items-center justify-between">
              <span>💵 第三步：《持續買進》新進資金月度分配器</span>
              <span className="text-3xs text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 py-0.5 px-2 rounded-md">無現金閒置方案</span>
            </h3>

            <p className="text-xs text-slate-400 mb-4">
              <InfoIcon /> 依照 Nick Maggiulli 理論，本月產生的新收入**不應存成定存等待下跌**。我們利用
              <strong className="text-amber-200">「不售出舊資產、不產生交易稅務 drag」</strong>的方式，直接將本月新資金按比例進行加碼：
            </p>

            <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
              {/* 輸入欄 */}
              <div className="md:col-span-5">
                <label className="block text-xs text-slate-400 mb-1">本月預計投入新資金 (NTD)：</label>
                <div className="relative rounded-xl shadow-sm">
                  <input
                    type="number"
                    value={monthlySavings}
                    step="5000"
                    min="1000"
                    onChange={(e) => setMonthlySavings(Math.max(0, parseInt(e.target.value) || 0))}
                    className="block w-full bg-slate-950 border border-slate-800 rounded-xl px-4 py-3 text-amber-400 font-bold text-lg focus:outline-none focus:border-amber-500"
                  />
                  <div className="absolute inset-y-0 right-0 pr-3 flex items-center pointer-events-none text-slate-500 text-sm">
                    元 (TWD)
                  </div>
                </div>
              </div>

              {/* 輸出分配結果 */}
              <div className="md:col-span-7 space-y-2 text-xs bg-slate-950/60 p-4 rounded-xl border border-slate-850">
                <div className="flex justify-between">
                  <span className="text-slate-400">本月應加碼 【0050/富邦台50】：</span>
                  <span className="text-amber-400 font-extrabold text-sm">
                    {twSavingsAllocation.toLocaleString()} 元 ({twStockPct}%)
                  </span>
                </div>
                <div className="flex justify-between border-t border-slate-900 pt-2">
                  <span className="text-slate-400">本月應加碼 【全球 VT】：</span>
                  <span className="text-amber-300 font-extrabold text-sm">
                    {globalSavingsAllocation.toLocaleString()} 元 ({globalStockPct}%)
                  </span>
                </div>
                <div className="flex justify-between border-t border-slate-900 pt-2">
                  <span className="text-slate-400">本月存入 【美債 ETF / 活定存】：</span>
                  <span className="text-slate-300 font-extrabold text-sm">
                    {cashSavingsAllocation.toLocaleString()} 元 ({totalBondCashPct}%)
                  </span>
                </div>
              </div>
            </div>
          </div>

        </section>

      </main>

      {/* 底部免責與功能介紹 */}
      <footer className="max-w-6xl mx-auto mt-12 pt-6 border-t border-slate-900 text-center text-3xs text-slate-500 space-y-1">
        <p>本回測模型及動態配置建議僅供學術研究、自主投資思維訓練使用，非屬具體投資建議或邀約。</p>
        <p>
          API 網路自動抓取功能使用 Gemini-2.5-Flash Grounding 安全代理串接。
          100% Client-Side 運算，確保數據安全性。
        </p>
      </footer>
    </div>
  );
}
"""
charts.py — Plotly visualization for VM Timing backtest results.
"""
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import numpy as np


COLOR_BH = "#3B82F6"       # Blue - Buy & Hold
COLOR_VALUE = "#F97316"     # Orange - Value Timing
COLOR_VM = "#EAB308"        # Yellow - VM Timing
COLOR_BG = "#0F172A"        # Dark background
COLOR_CARD = "#1E293B"      # Card background
COLOR_TEXT = "#E2E8F0"      # Light text
COLOR_GRID = "#334155"      # Grid lines


def _base_layout(title: str, height: int = 600) -> dict:
    return dict(
        title=dict(text=title, font=dict(size=20, color=COLOR_TEXT)),
        plot_bgcolor=COLOR_BG, paper_bgcolor=COLOR_CARD,
        font=dict(color=COLOR_TEXT, family="Inter, sans-serif"),
        height=height,
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(size=13)),
        xaxis=dict(gridcolor=COLOR_GRID, showgrid=True),
        yaxis=dict(gridcolor=COLOR_GRID, showgrid=True),
        margin=dict(l=60, r=30, t=60, b=40),
    )


def plot_cumulative_wealth(portfolio_df: pd.DataFrame, value_only_df: pd.DataFrame = None, title: str = "累積淨值走勢") -> go.Figure:
    fig = go.Figure()
    bh = (1 + portfolio_df["BuyHold_Return"]).cumprod()
    vm = (1 + portfolio_df["Portfolio_Return_Net"]).cumprod()
    fig.add_trace(go.Scatter(x=bh.index, y=bh, name="Buy & Hold (藍)", line=dict(color=COLOR_BH, width=2.5)))
    if value_only_df is not None and "Portfolio_Return_Net" in value_only_df.columns:
        vo = (1 + value_only_df["Portfolio_Return_Net"]).cumprod()
        fig.add_trace(go.Scatter(x=vo.index, y=vo, name="Value Timing (橘)", line=dict(color=COLOR_VALUE, width=2)))
    fig.add_trace(go.Scatter(x=vm.index, y=vm, name="VM Timing (黃)", line=dict(color=COLOR_VM, width=2.5)))
    fig.update_layout(**_base_layout(title), yaxis_title="累積淨值 (起始=1)", yaxis_type="log")
    return fig


def plot_drawdown(portfolio_df: pd.DataFrame, title: str = "回撤分析") -> go.Figure:
    fig = go.Figure()
    for col, name, color in [("BuyHold_Return", "Buy & Hold", COLOR_BH), ("Portfolio_Return_Net", "VM Timing", COLOR_VM)]:
        cum = (1 + portfolio_df[col]).cumprod()
        dd = (cum - cum.cummax()) / cum.cummax()
        fig.add_trace(go.Scatter(x=dd.index, y=dd, name=name, fill="tozeroy", line=dict(color=color, width=1.5), fillcolor=color.replace(")", ",0.2)").replace("rgb", "rgba") if "rgb" in color else f"rgba(0,0,0,0.15)"))
    fig.update_layout(**_base_layout(title, 400), yaxis_title="回撤幅度", yaxis_tickformat=".0%")
    return fig


def plot_weights(weights: pd.Series, title: str = "策略持倉權重") -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=weights.index, y=weights, name="股票權重", line=dict(color=COLOR_VM, width=2), fill="tozeroy", fillcolor="rgba(234,179,8,0.15)"))
    fig.add_hline(y=1.0, line_dash="dash", line_color=COLOR_BH, annotation_text="100% 中性")
    fig.add_hline(y=0.5, line_dash="dot", line_color="#EF4444", annotation_text="下限 50%")
    fig.add_hline(y=1.5, line_dash="dot", line_color="#22C55E", annotation_text="上限 150%")
    fig.update_layout(**_base_layout(title, 350), yaxis_title="股票持倉比例", yaxis_tickformat=".0%")
    return fig


def plot_signals(value_sig: pd.Series, mom_sig: pd.Series, vm_sig: pd.Series, title: str = "擇時訊號") -> go.Figure:
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, subplot_titles=["Value Signal", "Momentum Signal", "VM Combined Signal"], vertical_spacing=0.08)
    for i, (s, name, color) in enumerate([(value_sig, "Value", COLOR_VALUE), (mom_sig, "Momentum", "#8B5CF6"), (vm_sig, "VM Combined", COLOR_VM)], 1):
        s_clean = s.dropna()
        fig.add_trace(go.Scatter(x=s_clean.index, y=s_clean, name=name, line=dict(color=color, width=1.5)), row=i, col=1)
        fig.add_hline(y=0, line_dash="dash", line_color=COLOR_GRID, row=i, col=1)
    fig.update_layout(**_base_layout(title, 700))
    return fig


def plot_rolling_sharpe(portfolio_df: pd.DataFrame, window: int = 36, title: str = "滾動夏普比率 (36M)") -> go.Figure:
    fig = go.Figure()
    for col, name, color in [("BuyHold_Return", "Buy & Hold", COLOR_BH), ("Portfolio_Return_Net", "VM Timing", COLOR_VM)]:
        r = portfolio_df[col]
        rolling_mean = r.rolling(window).mean() * 12
        rolling_std = r.rolling(window).std() * np.sqrt(12)
        rolling_sharpe = rolling_mean / rolling_std
        fig.add_trace(go.Scatter(x=rolling_sharpe.index, y=rolling_sharpe, name=name, line=dict(color=color, width=2)))
    fig.add_hline(y=0, line_dash="dash", line_color=COLOR_GRID)
    fig.update_layout(**_base_layout(title, 400), yaxis_title="Sharpe Ratio")
    return fig


def create_metrics_table(metrics_dict: dict) -> go.Figure:
    headers = list(metrics_dict.keys())
    rows_keys = list(list(metrics_dict.values())[0].keys()) if metrics_dict else []
    cells = [[metrics_dict[h].get(k, "") for h in headers] for k in rows_keys]
    fig = go.Figure(data=[go.Table(
        header=dict(values=["指標"] + headers, fill_color="#1E293B", font=dict(color="white", size=14), align="center"),
        cells=dict(values=[rows_keys] + [[c[i] for c in cells] for i in range(len(headers))], fill_color=[["#0F172A"] * len(rows_keys)] * (len(headers) + 1), font=dict(color="white", size=13), align="center", height=30),
    )])
    fig.update_layout(paper_bgcolor=COLOR_CARD, margin=dict(l=10, r=10, t=10, b=10), height=350)
    return fig

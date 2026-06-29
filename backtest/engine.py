import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from data.fetcher import Fetcher
from config import BACKTEST_DEFAULTS, DEFAULT_INDEX_MAP

class BacktestEngine:
    """
    组合回测引擎

    工作流：
    1. 接收选股逻辑(由外部策略函数提供)和调仓频率
    2. 在历史上每个调仓日：
       a. 调用策略函数选出当期持仓
       b. 等权重分配资金
       c. 记录每日净值
    3. 计算绩效指标

    为什么用向量化回测而不是事件驱动？
    - 对于日线级别的选股策略，向量化回测速度更快
    - 代码更简洁，适合学习和研究
    - 事件驱动适合更高频或更复杂的交易逻辑
    """

    def __init__(self):
        self.fetcher = Fetcher()

    def run(
        self,
        stock_pool,
        strategy_func,
        start_date=None,
        end_date=None,
        rebalance_freq="M",
        benchmark="000300",
        commission=BACKTEST_DEFAULTS["commission"],
    ):
        """
        执行回测

        参数:
        - stock_pool: 股票池(list)
        - strategy_func: 选股函数，签名为 func(date, price_data) -> list[symbol]
        - start_date / end_date: 回测起止日期
        - rebalance_freq: 调仓频率，'M'(月), 'W'(周), 'Q'(季)
        - benchmark: 基准指数代码
        - commission: 单边交易费率
        """
        if start_date is None:
            start_date = "2022-01-01"
        if end_date is None:
            end_date = "2024-12-31"

        prices = self.fetcher.batch_get_prices(stock_pool, start_date, end_date)
        if prices.empty:
            return {"error": "未获取到价格数据"}

        benchmark_df = self.fetcher.get_index_price(benchmark, start_date, end_date)
        if not benchmark_df.empty and "close" in benchmark_df.columns:
            bm_ret = benchmark_df["close"].pct_change().dropna()
        else:
            bm_ret = pd.Series(index=prices.index[1:], dtype=float)

        prices = prices.ffill()

        rebalance_dates = self._get_rebalance_dates(prices.index, rebalance_freq)
        rebalance_dates = [d for d in rebalance_dates if d in prices.index]

        if not rebalance_dates:
            return {"error": "调仓日期列表为空"}

        nav = pd.Series(1.0, index=prices.index, name="nav")
        holding_list = {}
        turnover = []

        for i, rb_date in enumerate(rebalance_dates):
            available_prices = prices.loc[:rb_date]
            available_symbols = [s for s in stock_pool if s in prices.columns and not prices[s].loc[:rb_date].dropna().empty]
            if len(available_symbols) < 1:
                continue

            try:
                selected = strategy_func(rb_date, available_prices, available_symbols)
            except Exception as e:
                continue

            if not selected:
                continue

            selected = [s for s in selected if s in prices.columns]

            if i == 0:
                prev_holdings = set()
            else:
                prev_holdings = holding_list.get(rebalance_dates[i - 1], set())

            new_holdings = set(selected[:10])
            holding_list[rb_date] = new_holdings

            buys = new_holdings - prev_holdings
            sells = prev_holdings - new_holdings
            turn = (len(buys) + len(sells)) / max(len(new_holdings), 1)
            turnover.append(turn)

        if not holding_list:
            return {"error": "策略未产生任何持仓"}

        nav = self._calculate_nav(prices, holding_list, rebalance_dates, commission)

        metrics = self._calculate_metrics(nav, bm_ret)

        nav_figure = self._create_nav_figure(nav, bm_ret, benchmark)

        return {
            "nav": nav.dropna(),
            "metrics": metrics,
            "nav_figure": nav_figure,
            "turnover": turnover,
        }

    def _get_rebalance_dates(self, date_index, freq):
        """生成调仓日期列表"""
        freq_map = {"M": "ME", "Q": "QE", "Y": "YE"}
        freq = freq_map.get(freq, freq)
        dates = pd.Series(index=date_index).resample(freq).first().index
        return sorted(dates)

    def _calculate_nav(self, prices, holding_list, rebalance_dates, commission):
        """计算每日净值(向量化)"""
        nav = pd.Series(1.0, index=prices.index, name="nav")
        current_positions = {}
        current_cash = 1.0

        for i, date in enumerate(prices.index):
            if date in holding_list:
                new_symbols = list(holding_list[date])
                if new_symbols:
                    valid_symbols = [s for s in new_symbols if s in prices.columns and pd.notna(prices[s].get(date))]
                    if valid_symbols:
                        prices_at_date = {s: prices[s].get(date) for s in valid_symbols}
                        current_total = current_cash + sum(
                            current_positions.get(s, 0) * prices[s].get(date, 0)
                            for s in current_positions
                            if s in prices.columns
                        )
                        target_total = current_total * (1 - commission)
                        weight_per = 1.0 / len(valid_symbols)
                        new_positions = {}
                        for s in valid_symbols:
                            shares = (target_total * weight_per) / prices_at_date[s]
                            new_positions[s] = shares
                        current_positions = new_positions
                        current_cash = 0

            equity = current_cash
            for s, shares in list(current_positions.items()):
                if s in prices.columns and pd.notna(prices[s].get(date)):
                    equity += shares * prices[s].get(date)
            nav[date] = equity

        nav = nav.ffill().replace(0, 1.0)
        return nav

    def _calculate_metrics(self, nav, benchmark_ret):
        """计算绩效指标"""
        ret = nav.pct_change().dropna()
        if len(ret) == 0:
            return {}

        annual_ret = (nav.iloc[-1] / nav.iloc[0]) ** (252 / len(ret)) - 1
        annual_vol = ret.std() * np.sqrt(252)
        sharpe = (annual_ret - BACKTEST_DEFAULTS["risk_free_rate"]) / annual_vol if annual_vol > 0 else 0

        cummax = nav.expanding().max()
        drawdown = (nav - cummax) / cummax
        max_dd = drawdown.min()

        calmar = annual_ret / abs(max_dd) if max_dd != 0 else 0

        win_rate = (ret > 0).sum() / len(ret) if len(ret) > 0 else 0

        excess_ret = ret - benchmark_ret.reindex(ret.index).fillna(0)
        info_ratio = (excess_ret.mean() / excess_ret.std() * np.sqrt(252)) if excess_ret.std() > 0 else 0

        return {
            "年化收益率": f"{annual_ret:.2%}",
            "年化波动率": f"{annual_vol:.2%}",
            "夏普比率": f"{sharpe:.2f}",
            "最大回撤": f"{max_dd:.2%}",
            "Calmar比率": f"{calmar:.2f}",
            "胜率": f"{win_rate:.2%}",
            "信息比率": f"{info_ratio:.2f}",
            "累计收益率": f"{nav.iloc[-1] / nav.iloc[0] - 1:.2%}",
        }

    def _create_nav_figure(self, nav, bm_ret, benchmark):
        """绘制净值曲线对比图"""
        bm_nav = (1 + bm_ret.reindex(nav.index).fillna(0)).cumprod()
        bm_nav = bm_nav.reindex(nav.index).ffill()

        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.08,
            row_heights=[0.7, 0.3],
            subplot_titles=("策略净值 vs 基准净值", "回撤"),
        )

        fig.add_trace(
            go.Scatter(x=nav.index, y=nav.values, mode="lines", name="策略净值",
                       line=dict(color="#1f77b4", width=2)), row=1, col=1
        )
        fig.add_trace(
            go.Scatter(x=bm_nav.index, y=bm_nav.values, mode="lines",
                       name=f"基准({benchmark})", line=dict(color="#9467bd", width=1.5, dash="dash")),
            row=1, col=1
        )

        cummax = nav.expanding().max()
        drawdown = (nav - cummax) / cummax
        fig.add_trace(
            go.Scatter(x=drawdown.index, y=drawdown.values, mode="lines", name="回撤",
                       fill="tozeroy", line=dict(color="#d62728"), fillcolor="rgba(214,39,40,0.2)"),
            row=2, col=1
        )

        fig.update_layout(
            title="回测净值曲线",
            height=600,
            template="plotly_white",
            hovermode="x unified",
        )
        fig.update_yaxes(title_text="净值", row=1, col=1)
        fig.update_yaxes(title_text="回撤", row=2, col=1)

        return fig

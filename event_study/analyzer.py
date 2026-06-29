import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy import stats

from data.fetcher import Fetcher
from config import DEFAULT_INDEX_MAP

class EventStudyAnalyzer:
    """
    事件研究分析器

    核心方法：
    1. 设定事件日、估计窗口、事件窗口
    2. 用估计窗口的数据回归市场模型: R_i = α + β * R_m + ε
    3. 在事件窗口内计算异常收益 AR = 实际收益 - 预期收益
    4. 累计异常收益 CAR = sum(AR)
    5. 对CAR做t检验，判断事件是否有显著影响

    为什么用市场模型而不是简单的超额收益？
    - 市场模型剔除了市场整体的波动(β效应)
    - 能更干净地识别事件本身的冲击
    """

    def __init__(self):
        self.fetcher = Fetcher()

    def analyze(
        self,
        symbol,
        event_date,
        market_index="000300",
        estimation_window=(-120, -21),
        event_window=(-5, 10),
    ):
        """
        执行事件研究

        参数:
        - symbol: 股票代码
        - event_date: 事件日期(如业绩公告日)，字符串 'YYYY-MM-DD'
        - market_index: 市场指数代码，默认沪深300
        - estimation_window: 估计窗口 (起始偏移, 结束偏移)，相对于事件日
          (-120, -21) 表示用事件前120~21个交易日的数据来估计市场模型
        - event_window: 事件窗口 (起始偏移, 结束偏移)
          (-5, 10) 表示研究事件日前后共16个交易日的异常收益
        """
        event_date = pd.Timestamp(event_date)
        data_start = (event_date + pd.DateOffset(days=estimation_window[0] * 2)).strftime("%Y-%m-%d")
        data_end = (event_date + pd.DateOffset(days=event_window[1] + 10)).strftime("%Y-%m-%d")

        stock_df = self.fetcher.get_stock_price(symbol, data_start, data_end)
        market_df = self.fetcher.get_index_price(market_index, data_start, data_end)

        if stock_df.empty:
            return {"error": f"未获取到 {symbol} 的行情数据"}
        if market_df.empty:
            return {"error": f"未获取到指数 {market_index} 的行情数据"}

        stock_ret = stock_df["close"].pct_change().dropna()
        market_ret = market_df["close"].pct_change().dropna() if "close" in market_df.columns else pd.Series(dtype=float)

        common_dates = stock_ret.index.intersection(market_ret.index)
        stock_ret = stock_ret[common_dates]
        market_ret = market_ret[common_dates]

        if len(common_dates) < 60:
            return {"error": "有效交易日不足60天，无法进行事件研究"}

        date_to_idx = {d: i for i, d in enumerate(common_dates)}
        if event_date not in common_dates:
            nearby = min(common_dates, key=lambda x: abs((x - event_date).days))
            event_date = nearby

        event_idx = date_to_idx.get(event_date)
        if event_idx is None:
            return {"error": "事件日不在交易日历中"}

        est_start = max(0, event_idx + estimation_window[0])
        est_end = max(0, event_idx + estimation_window[1])
        evt_start = max(0, event_idx + event_window[0])
        evt_end = min(len(common_dates) - 1, event_idx + event_window[1])

        if est_end - est_start < 20:
            return {"error": "估计窗口交易日不足20天"}

        X = market_ret.iloc[est_start:est_end + 1].values
        y = stock_ret.iloc[est_start:est_end + 1].values
        mask = (~np.isnan(X)) & (~np.isnan(y))
        X_clean = X[mask]
        y_clean = y[mask]

        if len(X_clean) < 20:
            return {"error": "估计窗口有效数据不足20天"}

        X_with_const = np.column_stack([np.ones(len(X_clean)), X_clean])
        try:
            beta_hat = np.linalg.lstsq(X_with_const, y_clean, rcond=None)[0]
            alpha, beta = beta_hat[0], beta_hat[1]
        except np.linalg.LinAlgError:
            return {"error": "回归失败"}

        event_market_ret = market_ret.iloc[evt_start:evt_end + 1].values
        event_stock_ret = stock_ret.iloc[evt_start:evt_end + 1].values
        event_expected = alpha + beta * event_market_ret
        event_ar = event_stock_ret - event_expected
        event_car = np.cumsum(event_ar)

        ar_std = np.std(y_clean - (alpha + beta * X_clean), ddof=2)
        ar_t_stats = event_ar / ar_std if ar_std > 0 else np.zeros_like(event_ar)
        car_t_stat = event_car[-1] / (ar_std * np.sqrt(len(event_ar))) if ar_std > 0 else 0
        car_p_value = 2 * (1 - stats.t.cdf(abs(car_t_stat), len(X_clean) - 2))

        n = len(event_ar)
        event_labels = list(range(event_window[0], event_window[0] + n))
        event_dates = common_dates[evt_start:evt_end + 1]

        result = {
            "symbol": symbol,
            "event_date": event_date.strftime("%Y-%m-%d"),
            "alpha": alpha,
            "beta": beta,
            "ar_series": pd.Series(event_ar, index=event_dates, name="AR"),
            "car_series": pd.Series(event_car, index=event_dates, name="CAR"),
            "ar_t_stats": ar_t_stats,
            "car": event_car[-1],
            "car_t_stat": car_t_stat,
            "car_p_value": car_p_value,
            "significant": car_p_value < 0.05,
            "event_window": (event_window[0], event_window[1]),
            "event_labels": event_labels,
            "event_dates": event_dates,
            "figure": self._create_figure(
                event_labels, event_ar, event_car, ar_t_stats,
                symbol, event_date, car_t_stat, car_p_value
            ),
        }
        return result

    def _create_figure(self, labels, ar, car, ar_t, symbol, event_date, car_t_stat, car_p_value):
        fig = make_subplots(
            rows=2, cols=1,
            shared_xaxes=True,
            vertical_spacing=0.1,
            subplot_titles=("异常收益 AR (柱状) 与累计异常收益 CAR (折线)", "AR的t统计量"),
        )

        colors_ar = ["#d62728" if v < 0 else "#2ca02c" for v in ar]
        sig_markers = ["*" if abs(t) > 1.96 else "" for t in ar_t]

        fig.add_trace(
            go.Bar(
                x=labels,
                y=ar,
                name="AR(异常收益)",
                marker_color=colors_ar,
                text=[f"{v:.4f}{m}" for v, m in zip(ar, sig_markers)],
                textposition="outside",
            ),
            row=1, col=1,
        )

        fig.add_trace(
            go.Scatter(
                x=labels,
                y=car,
                mode="lines+markers",
                name="CAR(累计异常收益)",
                line=dict(color="#1f77b4", width=2),
                marker=dict(size=6),
            ),
            row=1, col=1,
        )

        fig.add_trace(
            go.Bar(
                x=labels,
                y=ar_t,
                name="t统计量",
                marker_color=["#d62728" if abs(t) > 1.96 else "#7f7f7f" for t in ar_t],
            ),
            row=2, col=1,
        )

        fig.add_hline(y=0, line_dash="dash", line_color="gray", row=1, col=1)
        fig.add_hline(y=1.96, line_dash="dash", line_color="red", row=2, col=1,
                      annotation_text="95%置信临界值(1.96)")
        fig.add_hline(y=-1.96, line_dash="dash", line_color="red", row=2, col=1)

        sig_text = "显著" if car_p_value < 0.05 else "不显著"
        fig.update_layout(
            title=f"{symbol} - 事件研究 (事件日: {event_date.strftime('%Y-%m-%d')})<br>"
                  f"CAR={car[-1]:.4f}, t={car_t_stat:.2f}, p={car_p_value:.4f}({sig_text})",
            height=650,
            template="plotly_white",
            showlegend=True,
        )
        return fig

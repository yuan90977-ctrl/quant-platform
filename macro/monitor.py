import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from data.fetcher import Fetcher
from config import MACRO_INDICATORS

class MacroMonitor:
    """
    宏观检测器

    功能：
    1. 获取核心宏观指标(GDP/CPI/PMI/M2/社融/国债收益率)
    2. 可视化趋势
    3. 美林时钟定位(判断当前经济周期阶段)

    为什么关注宏观？
    - 自上而下的投资逻辑：宏观定仓位 → 行业选赛道 → 个股挑标的
    - 在美林时钟框架下，不同阶段最优资产完全不同
    """

    def __init__(self):
        self.fetcher = Fetcher()
        self.data = {}

    def fetch_all(self):
        """获取全部宏观指标"""
        indicators = {
            "cpi": "CPI同比(%)",
            "pmi": "PMI",
            "gdp": "GDP同比(%)",
            "m2": "M2同比(%)",
            "social_finance": "社融增速(%)",
            "bond_yield": "10年国债(%)",
        }

        for key, label in indicators.items():
            try:
                df = self.fetcher.get_macro_indicator(key)
                if df is not None and not df.empty:
                    self.data[label] = df
            except Exception as e:
                print(f"获取 {key} 失败: {e}")

        return self.data

    def get_merrill_clock_signal(self):
        """
        美林时钟判断

        基于GDP增速方向和CPI方向判断经济周期：
        - GDP↑ CPI↓ → 复苏期 → 超配股票
        - GDP↑ CPI↑ → 过热期 → 超配商品
        - GDP↓ CPI↑ → 滞涨期 → 持有现金
        - GDP↓ CPI↓ → 衰退期 → 超配债券

        为什么用美林时钟？
        - 2004年美林证券提出的经典框架，经历多轮周期验证
        - 简单直观，适合大类资产配置
        """
        signal = {
            "phase": "未知",
            "recommendation": "数据不足，无法判断",
            "gdp_trend": "未知",
            "cpi_trend": "未知",
        }

        try:
            gdp_df = self.data.get("GDP同比(%)", pd.DataFrame())
            cpi_df = self.data.get("CPI同比(%)", pd.DataFrame())

            if gdp_df.empty or cpi_df.empty:
                return signal

            # 尝试从DataFrame中提取最近两期的数值
            gdp_trend = self._detect_trend(gdp_df)
            cpi_trend = self._detect_trend(cpi_df)

            signal["gdp_trend"] = "上升" if gdp_trend == 1 else "下降"
            signal["cpi_trend"] = "上升" if cpi_trend == 1 else "下降"

            if gdp_trend == 1 and cpi_trend == -1:
                signal["phase"] = "复苏期"
                signal["recommendation"] = "经济回暖、通胀温和 → 超配股票，关注周期性行业"
            elif gdp_trend == 1 and cpi_trend == 1:
                signal["phase"] = "过热期"
                signal["recommendation"] = "经济扩张、通胀上升 → 超配大宗商品，警惕政策收紧"
            elif gdp_trend == -1 and cpi_trend == 1:
                signal["phase"] = "滞涨期"
                signal["recommendation"] = "经济减速、通胀高企 → 持有现金为主，防御为主"
            elif gdp_trend == -1 and cpi_trend == -1:
                signal["phase"] = "衰退期"
                signal["recommendation"] = "经济下行、通缩压力 → 超配债券，降息利好固收"

        except Exception as e:
            print(f"美林时钟判断失败: {e}")

        return signal

    def _detect_trend(self, df):
        """判断数据趋势：1=上升, -1=下降, 0=不变"""
        try:
            if df.empty or df.shape[1] < 2:
                return 0
            numeric_cols = df.select_dtypes(include=[np.number]).columns
            if len(numeric_cols) == 0:
                return 0

            target_col = None
            for col in numeric_cols:
                col_str = str(col).lower()
                if any(kw in col_str for kw in ["同比", "增长", "yoy", "值"]):
                    target_col = col
                    break
            if target_col is None:
                target_col = numeric_cols[-1]

            vals = pd.to_numeric(df[target_col], errors="coerce").dropna()
            if len(vals) < 2:
                return 0

            date_cols = [c for c in df.columns if any(kw in str(c) for kw in ["日期", "date", "时间", "月份"])]
            if date_cols and len(vals) > 1:
                sort_idx = pd.to_datetime(df[date_cols[0]], errors="coerce").dropna().sort_values(ascending=False).index
                vals = vals.reindex(sort_idx).dropna()
                if len(vals) < 2:
                    vals = pd.to_numeric(df[target_col], errors="coerce").dropna()

            recent = vals.head(3).mean() if len(vals) >= 3 else vals.iloc[0]
            older = vals.iloc[3:6].mean() if len(vals) >= 6 else vals.tail(3).mean()
            if pd.isna(recent) or pd.isna(older) or older == 0:
                return 0
            change = (recent - older) / abs(older)
            if change > 0.005:
                return 1
            elif change < -0.005:
                return -1
            return 0
        except Exception:
            return 0

    def create_dashboard(self):
        """创建宏观仪表盘图表"""
        indicators_to_plot = [
            "CPI同比(%)", "PMI", "GDP同比(%)",
            "M2同比(%)", "社融增速(%)", "10年国债(%)",
        ]

        available = []
        for name in indicators_to_plot:
            if name in self.data and not self.data[name].empty:
                available.append(name)

        if not available:
            return go.Figure()

        rows = (len(available) + 2) // 3
        fig = make_subplots(
            rows=rows, cols=min(3, len(available)),
            subplot_titles=available,
            vertical_spacing=0.12,
        )

        for i, name in enumerate(available):
            df = self.data[name]
            row = i // 3 + 1
            col = i % 3 + 1
            try:
                numeric_cols = df.select_dtypes(include=[np.number]).columns
                if len(numeric_cols) == 0:
                    continue
                val_col = numeric_cols[0]
                series = df[val_col].dropna()
                if len(series) == 0:
                    continue
                x_vals = list(range(len(series)))
                fig.add_trace(
                    go.Scatter(
                        x=x_vals, y=series.values,
                        mode="lines+markers",
                        name=name,
                        line=dict(width=2),
                    ),
                    row=row, col=col,
                )
                if name == "PMI":
                    fig.add_hline(y=50, line_dash="dash", line_color="red",
                                  annotation_text="荣枯线50", row=row, col=col)
            except Exception:
                pass

        fig.update_layout(
            title="宏观指标仪表盘",
            height=300 * rows,
            template="plotly_white",
            showlegend=False,
        )
        return fig

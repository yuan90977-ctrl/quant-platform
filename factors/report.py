import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from factors.calculator import FactorCalculator

class FactorReport:
    """
    因子报告生成器

    功能：
    1. 因子标准化(z-score)，使不同量纲的因子可比
    2. 因子排名
    3. 多因子综合评分(等权或自定义权重)
    4. 可视化
    """

    def __init__(self):
        self.calculator = FactorCalculator()

    def generate(self, symbols, start_date=None, end_date=None, weights=None):
        """
        生成因子报告
        weights: dict，指定各因子在综合评分中的权重，不指定则等权
        """
        factor_df = self.calculator.calculate(symbols, start_date, end_date)
        if factor_df.empty:
            return {
                "factor_df": factor_df,
                "rankings": {},
                "composite_score": pd.Series(dtype=float),
                "heatmap_fig": None,
            }

        factor_df = factor_df.dropna(axis=1, how="all")

        rankings = {}
        zscore_df = pd.DataFrame(index=factor_df.index)

        for col in factor_df.columns:
            series = factor_df[col].dropna()
            if len(series) < 3:
                continue

            # z-score标准化
            mean_val = series.mean()
            std_val = series.std()
            if std_val == 0:
                zscore_df[col] = 0
            else:
                zscore_df[col] = (series - mean_val) / std_val

            # 对于估值因子(PE/PB/PS)，值越小越好，取反
            if col in ["PE_TTM", "PB_LF", "PS_TTM"]:
                zscore_df[col] = -zscore_df[col]

            rankings[col] = factor_df[col].rank(ascending=(col in ["PE_TTM", "PB_LF", "PS_TTM"]))

        if weights is None:
            weights = {col: 1.0 for col in zscore_df.columns}

        total_weight = sum(w for col, w in weights.items() if col in zscore_df.columns)
        if total_weight == 0:
            composite_score = pd.Series(index=factor_df.index, dtype=float)
        else:
            composite_score = pd.Series(0.0, index=factor_df.index)
            for col, w in weights.items():
                if col in zscore_df.columns:
                    composite_score += (w / total_weight) * zscore_df[col]
            composite_score = composite_score.sort_values(ascending=False)

        rankings["综合评分"] = composite_score.rank(ascending=False).astype(int)

        report = {
            "factor_df": factor_df,
            "zscore_df": zscore_df,
            "rankings": rankings,
            "composite_score": composite_score,
            "heatmap_fig": self._create_heatmap(zscore_df),
        }
        return report

    def _create_heatmap(self, zscore_df):
        """生成因子热力图"""
        if zscore_df.empty:
            return go.Figure()

        data_sorted = zscore_df.copy()
        top_n = min(30, len(data_sorted))

        fig = go.Figure(
            data=go.Heatmap(
                z=data_sorted.iloc[:top_n].values,
                x=data_sorted.columns.tolist(),
                y=data_sorted.index[:top_n].tolist(),
                colorscale="RdBu_r",
                zmid=0,
                text=np.round(data_sorted.iloc[:top_n].values, 2),
                texttemplate="%{text}",
                textfont={"size": 10},
            )
        )
        fig.update_layout(
            title="因子Z-Score热力图(红=优于均值, 蓝=低于均值)",
            xaxis_title="因子",
            yaxis_title="股票代码",
            height=600,
            template="plotly_white",
        )
        return fig

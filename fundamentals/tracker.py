import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from data.fetcher import Fetcher

class FundamentalTracker:
    """
    财报跟踪器

    功能：
    1. 获取并展示三大报表(资产负债表、利润表、现金流量表)
    2. 计算关键财务比率
    3. 杜邦分析(ROE拆解)
    4. 同比环比对比

    为什么做杜邦分析？
    - 两个公司ROE相同但驱动因素完全不同
    - 一个可能是高利润率(茅台)，另一个可能是高杠杆(银行)
    - 杜邦分析帮你理解ROE的真实来源
    """

    def __init__(self):
        self.fetcher = Fetcher()

    def analyze(self, symbol):
        """
        分析单只股票的财务状况
        返回包含三大报表和比率的字典
        """
        financial_data = self.fetcher.get_financial_data(symbol)
        if not financial_data:
            return {"error": f"未获取到 {symbol} 的财务数据"}

        ratios = self._calculate_ratios(financial_data)
        dupont = self._dupont_analysis(financial_data)

        return {
            "symbol": symbol,
            "balance": financial_data.get("balance", pd.DataFrame()),
            "income": financial_data.get("income", pd.DataFrame()),
            "cashflow": financial_data.get("cashflow", pd.DataFrame()),
            "ratios": ratios,
            "dupont": dupont,
            "dupont_figure": self._create_dupont_figure(dupont, ratios),
        }

    def _calculate_ratios(self, financial_data):
        """计算关键财务比率（兼容 akshare 和 baostock 格式）"""
        ratios = {}

        income = financial_data.get("income", pd.DataFrame())
        balance = financial_data.get("balance", pd.DataFrame())

        if income.empty and balance.empty:
            return ratios

        try:
            if not income.empty:
                cols = income.columns.tolist()
                item_col = cols[0]

                net_profit_row = income[income[item_col].astype(str).str.contains("净利润", na=False)]
                revenue_row = income[income[item_col].astype(str).str.contains("营业收入|营业总收入", na=False)]
                gross_margin_row = income[income[item_col].astype(str).str.contains("毛利", na=False)]
                net_margin_row = income[income[item_col].astype(str).str.contains("净利率", na=False)]
                roe_row = income[income[item_col].astype(str).str.contains("ROE", na=False)]
                eps_row = income[income[item_col].astype(str).str.contains("每股收益", na=False)]

                if not net_profit_row.empty and len(cols) > 1:
                    profits = pd.to_numeric(net_profit_row.iloc[0, 1:], errors="coerce").dropna()
                    ratios["净利润(TTM,万元)"] = profits.iloc[:4].sum() if len(profits) >= 4 else np.nan
                    if len(profits) > 0:
                        ratios["净利润(最新)"] = profits.iloc[0]

                if not revenue_row.empty and len(cols) > 1:
                    revenues = pd.to_numeric(revenue_row.iloc[0, 1:], errors="coerce").dropna()
                    ratios["营业收入(TTM,万元)"] = revenues.iloc[:4].sum() if len(revenues) >= 4 else np.nan
                    if len(revenues) > 0:
                        ratios["营业收入(最新)"] = revenues.iloc[0]

                if not net_profit_row.empty and not revenue_row.empty and len(cols) > 1:
                    p = pd.to_numeric(net_profit_row.iloc[0, 1:], errors="coerce")
                    r = pd.to_numeric(revenue_row.iloc[0, 1:], errors="coerce")
                    p0 = p.dropna().iloc[0] if not p.dropna().empty else np.nan
                    r0 = r.dropna().iloc[0] if not r.dropna().empty else np.nan
                    if not np.isnan(p0) and not np.isnan(r0) and r0 != 0:
                        ratios["净利润率"] = p0 / r0

                if not gross_margin_row.empty and len(cols) > 1:
                    g = pd.to_numeric(gross_margin_row.iloc[0, 1:], errors="coerce").dropna()
                    if len(g) > 0:
                        ratios["毛利率"] = g.iloc[0]

                if not net_margin_row.empty and len(cols) > 1:
                    n = pd.to_numeric(net_margin_row.iloc[0, 1:], errors="coerce").dropna()
                    if len(n) > 0:
                        ratios["净利率"] = n.iloc[0]

                if not roe_row.empty and len(cols) > 1:
                    r = pd.to_numeric(roe_row.iloc[0, 1:], errors="coerce").dropna()
                    if len(r) > 0:
                        ratios["ROE"] = r.iloc[0]

                if not eps_row.empty and len(cols) > 1:
                    e = pd.to_numeric(eps_row.iloc[0, 1:], errors="coerce").dropna()
                    if len(e) > 0:
                        ratios["每股收益(TTM)"] = e.iloc[0]

            if not balance.empty:
                cols_b = balance.columns.tolist()
                item_col_b = cols_b[0]

                equity_row = balance[balance[item_col_b].astype(str).str.contains("归属母公司股东权益合计|股东权益合计", na=False)]
                total_assets_row = balance[balance[item_col_b].astype(str).str.contains("资产总计", na=False)]
                total_liability_row = balance[balance[item_col_b].astype(str).str.contains("负债合计", na=False)]
                debt_ratio_row = balance[balance[item_col_b].astype(str).str.contains("资产负债率", na=False)]
                roe_bal_row = balance[balance[item_col_b].astype(str).str.contains("净资产收益率", na=False)]
                current_ratio_row = balance[balance[item_col_b].astype(str).str.contains("流动比率", na=False)]
                quick_ratio_row = balance[balance[item_col_b].astype(str).str.contains("速动比率", na=False)]

                if not equity_row.empty and len(cols_b) > 1:
                    ratios["净资产(万元)"] = pd.to_numeric(equity_row.iloc[0, 1], errors="coerce")
                if not total_assets_row.empty and len(cols_b) > 1:
                    ratios["总资产(万元)"] = pd.to_numeric(total_assets_row.iloc[0, 1], errors="coerce")
                if not total_liability_row.empty and len(cols_b) > 1:
                    tl = pd.to_numeric(total_liability_row.iloc[0, 1], errors="coerce")
                    ta = ratios.get("总资产(万元)")
                    if tl is not None and ta is not None and ta > 0:
                        ratios["资产负债率"] = tl / ta

                if not debt_ratio_row.empty and len(cols_b) > 1:
                    d = pd.to_numeric(debt_ratio_row.iloc[0, 1:], errors="coerce").dropna()
                    if len(d) > 0:
                        ratios["资产负债率"] = d.iloc[0]

                if not roe_bal_row.empty and len(cols_b) > 1:
                    r = pd.to_numeric(roe_bal_row.iloc[0, 1:], errors="coerce").dropna()
                    if len(r) > 0 and "ROE" not in ratios:
                        ratios["ROE"] = r.iloc[0]

                if not current_ratio_row.empty and len(cols_b) > 1:
                    c = pd.to_numeric(current_ratio_row.iloc[0, 1:], errors="coerce").dropna()
                    if len(c) > 0:
                        ratios["流动比率"] = c.iloc[0]

                if not quick_ratio_row.empty and len(cols_b) > 1:
                    q = pd.to_numeric(quick_ratio_row.iloc[0, 1:], errors="coerce").dropna()
                    if len(q) > 0:
                        ratios["速动比率"] = q.iloc[0]

        except Exception:
            pass

        return ratios

    def _dupont_analysis(self, financial_data):
        """
        杜邦分析：ROE = 净利润率 × 资产周转率 × 权益乘数

        三层含义：
        - 净利润率(盈利能力)：你能从每元收入中赚多少利润？越高越好
        - 资产周转率(运营效率)：你能用每元资产产生多少收入？越高越好
        - 权益乘数(财务杠杆)：每元净资产撬动了多少总资产？越高风险越大
        """
        dupont = {}

        income = financial_data.get("income", pd.DataFrame())
        balance = financial_data.get("balance", pd.DataFrame())

        if income.empty or balance.empty:
            return dupont

        try:
            cols = income.columns.tolist()
            item_col = cols[0]

            net_profit_row = income[income[item_col].astype(str).str.contains("净利润", na=False)]
            revenue_row = income[income[item_col].astype(str).str.contains("营业收入|营业总收入", na=False)]

            cols_b = balance.columns.tolist()
            item_col_b = cols_b[0]

            equity_row = balance[balance[item_col_b].astype(str).str.contains("归属母公司股东权益合计|股东权益合计", na=False)]
            total_assets_row = balance[balance[item_col_b].astype(str).str.contains("资产总计", na=False)]

            if not net_profit_row.empty and not revenue_row.empty and len(cols) > 1:
                p = pd.to_numeric(net_profit_row.iloc[0, 1], errors="coerce")
                r = pd.to_numeric(revenue_row.iloc[0, 1], errors="coerce")
                net_margin = p / r if r != 0 else 0
                dupont["净利润率"] = net_margin

            if not revenue_row.empty and not total_assets_row.empty and len(cols_b) > 1:
                r = pd.to_numeric(revenue_row.iloc[0, 1], errors="coerce")
                if len(revenue_row.columns) > 1 and pd.notna(r):
                    a = pd.to_numeric(total_assets_row.iloc[0, 1], errors="coerce")
                    asset_turnover = r / a if a != 0 else 0
                    dupont["资产周转率"] = asset_turnover

            if not total_assets_row.empty and not equity_row.empty and len(cols_b) > 1:
                a = pd.to_numeric(total_assets_row.iloc[0, 1], errors="coerce")
                e = pd.to_numeric(equity_row.iloc[0, 1], errors="coerce")
                equity_multiplier = a / e if e != 0 else 0
                dupont["权益乘数"] = equity_multiplier

            if all(k in dupont for k in ["净利润率", "资产周转率", "权益乘数"]):
                dupont["ROE(杜邦)"] = dupont["净利润率"] * dupont["资产周转率"] * dupont["权益乘数"]
            else:
                dupont["ROE(杜邦)"] = np.nan

        except Exception:
            pass

        return dupont

    def _create_dupont_figure(self, dupont, ratios=None):
        """绘制杜邦分析图（兼容 akshare 和 baostock 数据源）"""
        if ratios is None:
            ratios = {}

        has_classic = all(k in dupont and not np.isnan(dupont[k]) for k in ["净利润率", "资产周转率", "权益乘数"])

        if has_classic:
            net_margin = dupont.get("净利润率", 0)
            asset_turnover = dupont.get("资产周转率", 0)
            equity_multiplier = dupont.get("权益乘数", 0)
            roe_dupont = dupont.get("ROE(杜邦)", 0)

            fig = make_subplots(
                rows=1, cols=3,
                subplot_titles=("盈利能力", "运营效率", "财务杠杆"),
                specs=[[{"type": "indicator"}, {"type": "indicator"}, {"type": "indicator"}]],
            )
            fig.add_trace(
                go.Indicator(mode="number+gauge", value=net_margin * 100,
                             title={"text": "净利润率"},
                             gauge={"axis": {"range": [None, 50]}, "bar": {"color": "#2ca02c"}},
                             number={"suffix": "%"}), row=1, col=1)
            fig.add_trace(
                go.Indicator(mode="number+gauge", value=asset_turnover,
                             title={"text": "资产周转率"},
                             gauge={"axis": {"range": [None, 2]}, "bar": {"color": "#1f77b4"}},
                             number={"valueformat": ".3f"}), row=1, col=2)
            fig.add_trace(
                go.Indicator(mode="number+gauge", value=equity_multiplier,
                             title={"text": "权益乘数"},
                             gauge={"axis": {"range": [None, 10]}, "bar": {"color": "#ff7f0e"}},
                             number={"valueformat": ".2f"}), row=1, col=3)
            fig.update_layout(
                title=f"杜邦分析: ROE = {net_margin:.2%} x {asset_turnover:.3f} x {equity_multiplier:.2f} = {roe_dupont:.2%}",
                height=350, template="plotly_white")
            return fig

        available = {}
        for key in ["净利润率", "毛利率", "净利率", "ROE", "资产负债率", "流动比率", "速动比率"]:
            v = ratios.get(key)
            if v is not None and not (isinstance(v, float) and np.isnan(v)):
                available[key] = v

        if not available:
            return go.Figure()

        n = len(available)
        cols_layout = min(n, 4)
        rows_layout = (n + cols_layout - 1) // cols_layout

        fig = make_subplots(
            rows=rows_layout, cols=cols_layout,
            subplot_titles=list(available.keys()),
            specs=[[{"type": "indicator"} for _ in range(cols_layout)] for _ in range(rows_layout)],
        )

        for i, (name, val) in enumerate(available.items()):
            row = i // cols_layout + 1
            col = i % cols_layout + 1
            is_pct = val is not None and abs(val) < 10
            display_val = val * 100 if is_pct else val
            suffix = "%" if is_pct else ""
            fmt = ".2f" if is_pct else ".4f"

            fig.add_trace(
                go.Indicator(
                    mode="number+gauge",
                    value=display_val,
                    title={"text": name},
                    gauge={"axis": {"range": [None, max(display_val * 1.5, 50)]},
                           "bar": {"color": "#1f77b4"}},
                    number={"suffix": suffix, "valueformat": fmt},
                ), row=row, col=col,
            )

        fig.update_layout(
            title="关键财务比率仪表盘 (数据源: Baostock 摘要数据)",
            height=200 * rows_layout + 100,
            template="plotly_white",
        )
        return fig

    def compare_symbols(self, symbols):
        """比较多个股票的财务指标"""
        results = []
        for sym in symbols:
            try:
                analysis = self.analyze(sym)
                if "error" not in analysis:
                    row = {"symbol": sym}
                    row.update(analysis.get("ratios", {}))
                    row.update(analysis.get("dupont", {}))
                    results.append(row)
                else:
                    results.append({"symbol": sym, "error": analysis["error"]})
            except Exception as e:
                results.append({"symbol": sym, "error": str(e)})
        return pd.DataFrame(results)

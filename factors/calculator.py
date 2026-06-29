import numpy as np
import pandas as pd

from data.fetcher import Fetcher
from config import FACTOR_LIST

class FactorCalculator:
    """
    因子计算引擎

    负责从原始数据(价格、财务)中计算出各项因子值。
    每个因子都有明确的经济学含义和计算公式。
    """

    def __init__(self):
        self.fetcher = Fetcher()

    def calculate(self, symbols, start_date=None, end_date=None):
        """
        计算指定股票池的因子矩阵
        返回 DataFrame: 行=股票代码, 列=因子名称
        """
        if start_date is None:
            start_date = "2023-01-01"
        if end_date is None:
            end_date = "2024-12-31"

        factor_results = {}
        price_data = {}

        for sym in symbols:
            try:
                df = self.fetcher.get_stock_price(sym, start_date, end_date)
                if df is None or df.empty or "close" not in df.columns:
                    continue
                price_data[sym] = df
            except Exception:
                continue

        if not price_data:
            return pd.DataFrame()

        for sym, df in price_data.items():
            factors = {}

            ret = df["close"].pct_change().dropna()
            if len(ret) < 252:
                ret = df["close"].pct_change().fillna(0)

            factors["momentum_1m"] = self._momentum(df["close"], 20)
            factors["momentum_3m"] = self._momentum(df["close"], 60)
            factors["momentum_6m"] = self._momentum(df["close"], 120)
            factors["momentum_12m"] = self._momentum(df["close"], 252)

            if len(ret) >= 3:
                factors["volatility_1m"] = ret.tail(20).std() * np.sqrt(252)
            else:
                factors["volatility_1m"] = np.nan

            factors["PE_TTM"] = np.nan
            factors["PB_LF"] = np.nan
            factors["PS_TTM"] = np.nan
            factors["ROE"] = np.nan
            factors["ROA"] = np.nan
            factors["revenue_yoy"] = np.nan
            factors["profit_yoy"] = np.nan

            try:
                financial_data = self.fetcher.get_financial_data(sym)
                fin_factors = self._calc_financial_factors(symbol=sym, financial_data=financial_data)
                factors.update(fin_factors)
            except Exception:
                pass

            factor_results[sym] = factors

        factor_df = pd.DataFrame(factor_results).T
        factor_df.index.name = "symbol"

        return factor_df

    def _momentum(self, price_series, window):
        """计算动量因子：过去 window 个交易日的涨跌幅"""
        if len(price_series) < window:
            window = len(price_series) - 1
        if window <= 0:
            return np.nan
        return (price_series.iloc[-1] / price_series.iloc[-window - 1] - 1) if len(price_series) > window else 0

    def _calc_financial_factors(self, symbol, financial_data):
        """
        从财务数据计算估值和盈利因子
        财务数据来自 akshare 的三大报表接口
        """
        factors = {
            "PE_TTM": np.nan,
            "PB_LF": np.nan,
            "PS_TTM": np.nan,
            "ROE": np.nan,
            "ROA": np.nan,
            "revenue_yoy": np.nan,
            "profit_yoy": np.nan,
        }

        try:
            income = financial_data.get("income", pd.DataFrame())
            balance = financial_data.get("balance", pd.DataFrame())

            if income.empty and balance.empty:
                return factors

            # 尝试从利润表提取数据
            if not income.empty:
                cols = income.columns.tolist()
                # akshare返回的利润表，第一列是科目名称，后续列是按期数据
                item_col = cols[0]

                net_profit_row = income[income[item_col].astype(str).str.contains("净利润", na=False)]
                revenue_row = income[income[item_col].astype(str).str.contains("营业收入|营业总收入", na=False)]

                if not net_profit_row.empty and len(cols) > 1:
                    profits = pd.to_numeric(net_profit_row.iloc[0, 1:], errors="coerce")
                    if len(profits) >= 4:
                        annual_profit = profits.iloc[:4].sum()
                    elif len(profits) >= 1:
                        annual_profit = profits.iloc[0] * (4 / len(profits)) if profits.iloc[0] != 0 else np.nan
                    else:
                        annual_profit = np.nan

                    factors["profit_yoy"] = self._safe_growth(profits)

                if not revenue_row.empty and len(cols) > 1:
                    revenues = pd.to_numeric(revenue_row.iloc[0, 1:], errors="coerce")
                    factors["revenue_yoy"] = self._safe_growth(revenues)

                roe_row_inc = income[income[item_col].astype(str).str.contains("ROE", na=False)]
                if not roe_row_inc.empty and len(cols) > 1:
                    roe_vals = pd.to_numeric(roe_row_inc.iloc[0, 1:], errors="coerce").dropna()
                    if len(roe_vals) > 0:
                        factors["ROE"] = float(roe_vals.iloc[0])

            if not balance.empty:
                cols_b = balance.columns.tolist()
                item_col_b = cols_b[0]
                equity_row = balance[balance[item_col_b].astype(str).str.contains("归属于母公司股东权益合计|股东权益合计", na=False)]
                total_assets_row = balance[balance[item_col_b].astype(str).str.contains("资产总计", na=False)]

                equity = None
                total_assets = None
                if not equity_row.empty and len(cols_b) > 1:
                    equity = pd.to_numeric(equity_row.iloc[0, 1], errors="coerce")
                if not total_assets_row.empty and len(cols_b) > 1:
                    total_assets = pd.to_numeric(total_assets_row.iloc[0, 1], errors="coerce")

                market_cap = self.fetcher.get_market_cap(symbol)
                if market_cap is not None and market_cap > 0:
                    try:
                        if 'annual_profit' in dir() and annual_profit is not None and not (isinstance(annual_profit, float) and np.isnan(annual_profit)):
                            factors["PE_TTM"] = market_cap / (annual_profit * 10000) if annual_profit != 0 else np.nan
                    except Exception:
                        pass

            return factors
        except Exception:
            return factors

    def _safe_growth(self, series):
        """安全计算同比增长率"""
        series = series.dropna()
        if len(series) < 5:
            return np.nan
        current = series.iloc[0]
        prev = series.iloc[4] if len(series) >= 5 else series.iloc[-1]
        if pd.notna(prev) and pd.notna(current) and prev != 0:
            return (current - prev) / abs(prev)
        return np.nan

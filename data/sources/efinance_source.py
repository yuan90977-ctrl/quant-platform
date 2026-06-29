import pandas as pd

from data.sources.base import BaseDataSource


class EfinanceSource(BaseDataSource):
    """
    Efinance 数据源

    覆盖范围：A股/基金/债券，侧重基金数据

    优点：
    - 免费无需注册
    - 基金数据完整（开放式基金净值、持仓等）
    - API简洁

    缺点：
    - 个股行情数据不如akshare全面
    - 社区较小
    """

    name = "efinance"
    description = "EFinance - 轻量级金融数据接口(侧重基金)"

    def is_available(self):
        try:
            import efinance as ef
            test = ef.stock.get_quote_history("000001", beg="20250101", end="20250110")
            return test is not None and not test.empty
        except Exception:
            return False

    def get_stock_daily(self, symbol, start_date, end_date):
        import efinance as ef

        try:
            df = ef.stock.get_quote_history(symbol, beg=start_date, end=end_date)
            if df is None or df.empty:
                return pd.DataFrame()
            return self.normalize_price_df(df)
        except Exception as e:
            raise RuntimeError(f"EFinance获取{symbol}日线失败: {e}")

    def get_index_daily(self, code, start_date, end_date):
        return self.get_stock_daily(code, start_date, end_date)

    def get_stock_list(self):
        import efinance as ef
        try:
            df = ef.stock.get_realtime_quotes()
            if df is None or df.empty:
                return pd.DataFrame()
            return df[["股票代码", "股票名称"]].rename(
                columns={"股票代码": "symbol", "股票名称": "name"}
            )
        except Exception:
            return pd.DataFrame()

    def get_financial_statements(self, symbol):
        return {"balance": pd.DataFrame(), "income": pd.DataFrame(), "cashflow": pd.DataFrame()}

    def get_macro_indicator(self, indicator_name, start_date, end_date):
        return pd.DataFrame()

    def get_fund_info(self, code):
        """获取基金信息"""
        import efinance as ef
        try:
            return ef.fund.get_fund_info(code)
        except Exception:
            return pd.DataFrame()

    def get_fund_history(self, code, start_date=None, end_date=None):
        """获取基金历史净值"""
        import efinance as ef
        try:
            return ef.fund.get_quote_history(code)
        except Exception:
            return pd.DataFrame()

    def get_stock_billboard(self):
        """获取龙虎榜数据"""
        import efinance as ef
        try:
            return ef.stock.get_daily_billboard()
        except Exception:
            return pd.DataFrame()

import pandas as pd

from data.sources.base import BaseDataSource


class TushareSource(BaseDataSource):
    """
    Tushare 数据源

    覆盖范围：A股行情/财务/指数/基金/期货/宏观等

    优点：
    - 数据质量高，字段丰富
    - API设计规范，文档详细
    - 社区活跃，问题容易找到答案

    缺点：
    - 需要注册获取token（免费注册 https://tushare.pro）
    - 免费用户有调用频率限制
    - 部分高级数据需积分

    使用前设置token：
    - 在平台"数据源管理"页面输入token
    - 或设置环境变量 TUSHARE_TOKEN
    """

    name = "tushare"
    description = "Tushare Pro - 专业金融数据接口(需注册获取token)"

    def __init__(self, token=None):
        self._token = token
        self._pro = None

    def set_token(self, token):
        self._token = token
        self._pro = None

    @property
    def pro(self):
        if self._pro is None and self._token:
            import tushare as ts
            ts.set_token(self._token)
            self._pro = ts.pro_api()
        return self._pro

    def is_available(self):
        if not self._token:
            return False
        try:
            if self.pro is None:
                return False
            test = self.pro.trade_cal(exchange="SSE", start_date="20240101", end_date="20240105")
            return test is not None and not test.empty
        except Exception:
            return False

    def get_stock_daily(self, symbol, start_date, end_date):
        if self.pro is None:
            raise RuntimeError("Tushare token未设置或无效")

        start_fmt = start_date.replace("-", "") if "-" in start_date else start_date
        end_fmt = end_date.replace("-", "") if "-" in end_date else end_date

        symbol_fmt = f"{symbol}.SZ" if symbol.startswith(("0", "3")) else f"{symbol}.SH"

        try:
            df = self.pro.daily(
                ts_code=symbol_fmt,
                start_date=start_fmt,
                end_date=end_fmt,
            )
            if df is None or df.empty:
                return pd.DataFrame()

            df = df.rename(columns={
                "trade_date": "date",
                "vol": "volume",
            })
            return self.normalize_price_df(df)
        except Exception as e:
            raise RuntimeError(f"Tushare获取{symbol}日线失败: {e}")

    def get_index_daily(self, code, start_date, end_date):
        if self.pro is None:
            raise RuntimeError("Tushare token未设置或无效")

        start_fmt = start_date.replace("-", "") if "-" in start_date else start_date
        end_fmt = end_date.replace("-", "") if "-" in end_date else end_date

        index_map = {
            "000001": "000001.SH",
            "000300": "000300.SH",
            "000905": "000905.SH",
            "399006": "399006.SZ",
            "000688": "000688.SH",
        }
        ts_code = index_map.get(code, f"{code}.SH")

        try:
            df = self.pro.index_daily(ts_code=ts_code, start_date=start_fmt, end_date=end_fmt)
            if df is None or df.empty:
                return pd.DataFrame()
            df = df.rename(columns={"trade_date": "date", "vol": "volume"})
            return self.normalize_price_df(df)
        except Exception as e:
            raise RuntimeError(f"Tushare获取指数{code}失败: {e}")

    def get_stock_list(self):
        if self.pro is None:
            return pd.DataFrame()
        try:
            df = self.pro.stock_basic(exchange="", list_status="L",
                                       fields="ts_code,symbol,name,area,industry,list_date")
            if df is not None and not df.empty:
                df = df.rename(columns={"ts_code": "full_symbol"})
            return df
        except Exception:
            return pd.DataFrame()

    def get_financial_statements(self, symbol):
        if self.pro is None:
            return {"balance": pd.DataFrame(), "income": pd.DataFrame(), "cashflow": pd.DataFrame()}

        symbol_fmt = f"{symbol}.SZ" if symbol.startswith(("0", "3")) else f"{symbol}.SH"
        result = {"balance": pd.DataFrame(), "income": pd.DataFrame(), "cashflow": pd.DataFrame()}

        try:
            result["income"] = self.pro.income(ts_code=symbol_fmt, period="20231231")
        except Exception:
            pass
        try:
            result["balance"] = self.pro.balancesheet(ts_code=symbol_fmt, period="20231231")
        except Exception:
            pass
        try:
            result["cashflow"] = self.pro.cashflow(ts_code=symbol_fmt, period="20231231")
        except Exception:
            pass
        return result

    def get_macro_indicator(self, indicator_name, start_date, end_date):
        if self.pro is None:
            return pd.DataFrame()

        mapping = {
            "cpi": "cpi",
            "pmi": "pmi",
            "gdp": "gdp",
            "m2": "m2",
        }
        ts_name = mapping.get(indicator_name)
        if ts_name is None:
            return pd.DataFrame()

        try:
            df = self.pro.cn_m(ts_name=ts_name, start_date=start_date.replace("-", ""),
                                end_date=end_date.replace("-", ""), fields="month,value")
            return df
        except Exception:
            return pd.DataFrame()

    def get_daily_basic(self, trade_date):
        """获取每日指标(PE/PB/换手率等)"""
        if self.pro is None:
            return pd.DataFrame()
        try:
            return self.pro.daily_basic(trade_date=trade_date)
        except Exception:
            return pd.DataFrame()

    def get_index_weight(self, index_code, trade_date):
        """获取指数成分股权重"""
        if self.pro is None:
            return pd.DataFrame()
        try:
            ts_code = f"{index_code}.SH" if not index_code.startswith("399") else f"{index_code}.SZ"
            return self.pro.index_weight(index_code=ts_code, trade_date=trade_date)
        except Exception:
            return pd.DataFrame()

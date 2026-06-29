import pandas as pd
from datetime import datetime

from data.sources.base import BaseDataSource


class AkshareSource(BaseDataSource):
    """
    AKShare 数据源

    覆盖范围：A股/港股/期货/宏观/债券等，国内数据最全面的免费源

    优点：
    - 无需注册、无需token
    - 数据种类全（行情、财务、宏观、新闻等等）
    - 更新及时

    缺点：
    - 部分接口不稳定，偶尔503
    - 大量调用时速度较慢
    - 财务数据格式不够标准，解析较复杂
    """

    name = "akshare"
    description = "AKShare - 国内最全免费金融数据接口(东方财富/新浪/同花顺)"

    def is_available(self):
        try:
            import akshare as ak
            test = ak.stock_zh_a_hist(symbol="000001", period="daily", start_date="20250101", end_date="20250110", adjust="")
            return test is not None and not test.empty
        except Exception:
            return False

    def get_stock_daily(self, symbol, start_date, end_date):
        import akshare as ak

        try:
            start_fmt = start_date.replace("-", "") if "-" in start_date else start_date
            end_fmt = end_date.replace("-", "") if "-" in end_date else end_date

            df = ak.stock_zh_a_hist(
                symbol=symbol,
                period="daily",
                start_date=start_fmt,
                end_date=end_fmt,
                adjust="qfq",
            )
            return self.normalize_price_df(df)
        except Exception as e:
            raise RuntimeError(f"AKShare获取{symbol}日线失败: {e}")

    def get_index_daily(self, code, start_date, end_date):
        import akshare as ak

        for prefix in ["sh", "sz"]:
            try:
                df = ak.stock_zh_index_daily(symbol=f"{prefix}{code}")
                if df is not None and not df.empty:
                    result = self.normalize_price_df(df)
                    if not result.empty:
                        if start_date and end_date:
                            result = result.loc[start_date:end_date]
                        return result
            except Exception:
                continue
        raise RuntimeError(f"AKShare获取指数{code}失败")

    def get_stock_list(self):
        import akshare as ak
        df = ak.stock_zh_a_spot_em()
        return df[["代码", "名称"]].rename(columns={"代码": "symbol", "名称": "name"})

    def get_financial_statements(self, symbol):
        import akshare as ak
        result = {"balance": pd.DataFrame(), "income": pd.DataFrame(), "cashflow": pd.DataFrame()}
        try:
            result["balance"] = ak.stock_balance_sheet_by_report_em(symbol=symbol)
        except Exception:
            pass
        try:
            result["income"] = ak.stock_profit_sheet_by_report_em(symbol=symbol)
        except Exception:
            pass
        try:
            result["cashflow"] = ak.stock_cash_flow_sheet_by_report_em(symbol=symbol)
        except Exception:
            pass
        return result

    def get_macro_indicator(self, indicator_name, start_date, end_date):
        import akshare as ak

        mapping = {
            "cpi": ak.macro_china_cpi_yearly,
            "pmi": ak.macro_china_pmi,
            "gdp": ak.macro_china_gdp,
            "m2": ak.macro_china_money_supply,
            "social_finance": ak.macro_china_shrzgm,
            "bond_yield": ak.bond_china_yield,
        }
        func = mapping.get(indicator_name)
        if func is None:
            return pd.DataFrame()
        try:
            return func()
        except Exception:
            return pd.DataFrame()

    def get_stock_info(self, symbol):
        """获取个股基本信息（所属行业、上市日期等）"""
        import akshare as ak
        try:
            df = ak.stock_individual_info_em(symbol=symbol)
            return df
        except Exception:
            return pd.DataFrame()

    def get_fund_daily(self, code, start_date, end_date):
        """获取基金净值"""
        import akshare as ak
        try:
            df = ak.fund_open_fund_info_em(symbol=code, indicator="单位净值走势")
            return df
        except Exception:
            return pd.DataFrame()

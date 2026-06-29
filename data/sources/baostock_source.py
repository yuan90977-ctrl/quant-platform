import numpy as np
import pandas as pd

from data.sources.base import BaseDataSource


class BaostockSource(BaseDataSource):
    """
    Baostock 数据源 - 覆盖A股历史行情/财务/宏观
    免费免注册，历史数据从1990年起
    """

    name = "baostock"
    description = "Baostock - 免费免注册证券数据"

    def is_available(self):
        try:
            import baostock as bs
            lg = bs.login()
            if lg.error_code == "0":
                bs.logout()
                return True
            return False
        except Exception:
            return False

    def _login(self):
        import baostock as bs
        lg = bs.login()
        return bs, lg.error_code == "0"

    def _bs_code(self, symbol):
        if symbol.startswith(("8", "4", "92")):
            return None
        if symbol.startswith(("6", "9")):
            return f"sh.{symbol}"
        return f"sz.{symbol}"

    def _normalize_to_akshare_format(self, indicator_dict, period_labels, indicator_col_name="科目"):
        if not indicator_dict:
            return pd.DataFrame()
        max_len = max(len(v) for v in indicator_dict.values())
        rows = []
        for indicator_name, values in indicator_dict.items():
            row = [indicator_name] + list(values) + [np.nan] * (max_len - len(values))
            rows.append(row)
        cols = [indicator_col_name] + list(period_labels[:max_len])
        return pd.DataFrame(rows, columns=cols)

    def get_stock_daily(self, symbol, start_date, end_date):
        import baostock as bs
        symbol_fmt = self._bs_code(symbol)
        if symbol_fmt is None:
            raise RuntimeError(f"Baostock不支持北交所/新三板股票 {symbol}")
        bs, ok = self._login()
        if not ok:
            raise RuntimeError("Baostock登录失败")
        try:
            rs = bs.query_history_k_data_plus(
                symbol_fmt, "date,open,high,low,close,volume,amount,turn,pctChg",
                start_date=start_date.replace("-", "-"),
                end_date=end_date.replace("-", "-"),
                frequency="d", adjustflag="2",
            )
            data_list = []
            while (rs.error_code == "0") & rs.next():
                data_list.append(rs.get_row_data())
            if not data_list:
                return pd.DataFrame()
            df = pd.DataFrame(data_list, columns=rs.fields)
            return self.normalize_price_df(df)
        finally:
            bs.logout()

    def get_index_daily(self, code, start_date, end_date):
        import baostock as bs
        bs, ok = self._login()
        if not ok:
            raise RuntimeError("Baostock登录失败")
        try:
            index_map = {"000001": "sh.000001", "000300": "sh.000300", "000905": "sh.000905", "399006": "sz.399006"}
            symbol_fmt = index_map.get(code, f"sh.{code}")
            rs = bs.query_history_k_data_plus(
                symbol_fmt, "date,open,high,low,close,volume",
                start_date=start_date.replace("-", "-"),
                end_date=end_date.replace("-", "-"),
                frequency="d", adjustflag="2",
            )
            data_list = []
            while (rs.error_code == "0") & rs.next():
                data_list.append(rs.get_row_data())
            if not data_list:
                return pd.DataFrame()
            df = pd.DataFrame(data_list, columns=rs.fields)
            return self.normalize_price_df(df)
        finally:
            bs.logout()

    def get_stock_list(self):
        import baostock as bs
        bs, ok = self._login()
        if not ok:
            return pd.DataFrame()
        try:
            rs = bs.query_stock_basic()
            data_list = []
            while (rs.error_code == "0") & rs.next():
                data_list.append(rs.get_row_data())
            if not data_list:
                return pd.DataFrame()
            df = pd.DataFrame(data_list, columns=rs.fields)
            df = df[df["type"] == "1"]
            df = df.rename(columns={"code": "symbol", "code_name": "name"})
            return df[["symbol", "name"]]
        finally:
            bs.logout()

    def get_financial_statements(self, symbol):
        import baostock as bs
        from datetime import datetime

        symbol_fmt = self._bs_code(symbol)
        if symbol_fmt is None:
            raise RuntimeError(f"Baostock不支持北交所/新三板股票 {symbol}")

        bs_instance, ok = self._login()
        if not ok:
            return {"balance": pd.DataFrame(), "income": pd.DataFrame(), "cashflow": pd.DataFrame()}

        current_year = datetime.now().year
        result = {"balance": pd.DataFrame(), "income": pd.DataFrame(), "cashflow": pd.DataFrame()}

        try:
            all_income_rows = []
            income_fields = None
            for year in [current_year, current_year - 1, current_year - 2]:
                for q in [4, 3, 2, 1]:
                    rs = bs_instance.query_profit_data(code=symbol_fmt, year=year, quarter=q)
                    if rs.error_code == "0":
                        income_fields = rs.fields
                        row_data = []
                        while rs.next():
                            row_data.append(rs.get_row_data())
                        if row_data:
                            all_income_rows.extend(row_data)
                            break

            if all_income_rows and income_fields:
                income_df = pd.DataFrame(all_income_rows, columns=income_fields)
                periods = income_df["statDate"].tolist() if "statDate" in income_df.columns else ["Q4"]
                indicator_dict = {}
                if "netProfit" in income_df.columns:
                    indicator_dict["净利润"] = pd.to_numeric(income_df["netProfit"], errors="coerce").values / 10000
                if "MBRevenue" in income_df.columns:
                    indicator_dict["营业收入"] = pd.to_numeric(income_df["MBRevenue"], errors="coerce").values / 10000
                if "grMargin" in income_df.columns:
                    indicator_dict["毛利率(%)"] = pd.to_numeric(income_df["grMargin"], errors="coerce").values
                if "npMargin" in income_df.columns:
                    indicator_dict["净利率(%)"] = pd.to_numeric(income_df["npMargin"], errors="coerce").values
                if "roeAvg" in income_df.columns:
                    indicator_dict["ROE(%)"] = pd.to_numeric(income_df["roeAvg"], errors="coerce").values
                if "epsTTM" in income_df.columns:
                    indicator_dict["每股收益(TTM)"] = pd.to_numeric(income_df["epsTTM"], errors="coerce").values
                result["income"] = self._normalize_to_akshare_format(indicator_dict, periods)

            all_balance_rows = []
            balance_fields = None
            for year in [current_year, current_year - 1, current_year - 2]:
                for q in [4, 3, 2, 1]:
                    rs = bs_instance.query_balance_data(code=symbol_fmt, year=year, quarter=q)
                    if rs.error_code == "0":
                        balance_fields = rs.fields
                        row_data = []
                        while rs.next():
                            row_data.append(rs.get_row_data())
                        if row_data:
                            all_balance_rows.extend(row_data)
                            break

            if all_balance_rows and balance_fields:
                bal_df = pd.DataFrame(all_balance_rows, columns=balance_fields)
                periods = bal_df["statDate"].tolist() if "statDate" in bal_df.columns else ["Q4"]
                indicator_dict = {}
                if "currentRatio" in bal_df.columns:
                    indicator_dict["流动比率"] = pd.to_numeric(bal_df["currentRatio"], errors="coerce").values
                if "quickRatio" in bal_df.columns:
                    indicator_dict["速动比率"] = pd.to_numeric(bal_df["quickRatio"], errors="coerce").values
                if "debtToAssets" in bal_df.columns:
                    indicator_dict["资产负债率(%)"] = pd.to_numeric(bal_df["debtToAssets"], errors="coerce").values
                if "ROE" in bal_df.columns:
                    indicator_dict["净资产收益率(%)"] = pd.to_numeric(bal_df["ROE"], errors="coerce").values
                result["balance"] = self._normalize_to_akshare_format(indicator_dict, periods)

            all_cf_rows = []
            cf_fields = None
            for year in [current_year, current_year - 1, current_year - 2]:
                for q in [4, 3, 2, 1]:
                    rs = bs_instance.query_cash_flow_data(code=symbol_fmt, year=year, quarter=q)
                    if rs.error_code == "0":
                        cf_fields = rs.fields
                        row_data = []
                        while rs.next():
                            row_data.append(rs.get_row_data())
                        if row_data:
                            all_cf_rows.extend(row_data)
                            break

            if all_cf_rows and cf_fields:
                cf_df = pd.DataFrame(all_cf_rows, columns=cf_fields)
                periods = cf_df["statDate"].tolist() if "statDate" in cf_df.columns else ["Q4"]
                indicator_dict = {}
                if "CFOToOR" in cf_df.columns:
                    indicator_dict["经营现金流/营收"] = pd.to_numeric(cf_df["CFOToOR"], errors="coerce").values
                if "CFOToNP" in cf_df.columns:
                    indicator_dict["经营现金流/净利润"] = pd.to_numeric(cf_df["CFOToNP"], errors="coerce").values
                if "CFOToGr" in cf_df.columns:
                    indicator_dict["经营现金流/毛利"] = pd.to_numeric(cf_df["CFOToGr"], errors="coerce").values
                if "CAToAsset" in cf_df.columns:
                    indicator_dict["流动资产/总资产"] = pd.to_numeric(cf_df["CAToAsset"], errors="coerce").values
                if "tangibleAssetToAsset" in cf_df.columns:
                    indicator_dict["有形资产/总资产"] = pd.to_numeric(cf_df["tangibleAssetToAsset"], errors="coerce").values
                result["cashflow"] = self._normalize_to_akshare_format(indicator_dict, periods)

        finally:
            bs_instance.logout()

        return result

    def get_macro_indicator(self, indicator_name, start_date, end_date):
        import baostock as bs
        bs_instance, ok = self._login()
        if not ok:
            return pd.DataFrame()
        mapping = {"cpi": "cpi", "pmi": "pmi", "gdp": "gdp", "m2": "m2"}
        bs_name = mapping.get(indicator_name)
        if bs_name is None:
            bs_instance.logout()
            return pd.DataFrame()
        try:
            rs = bs_instance.query_macro_data(bs_name)
            data_list = []
            while (rs.error_code == "0") & rs.next():
                data_list.append(rs.get_row_data())
            if data_list:
                return pd.DataFrame(data_list, columns=rs.fields)
        finally:
            bs_instance.logout()
        return pd.DataFrame()

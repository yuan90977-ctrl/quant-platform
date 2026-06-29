import os
import pickle
from datetime import datetime

import numpy as np
import pandas as pd

from config import CACHE_DIR
from data.source_manager import SourceManager


class Fetcher:
    """
    数据获取层统一入口（重构版）

    现在对接了 SourceManager，支持：
    - 多数据源自动切换（akshare/tushare/baostock/efinance）
    - 容灾：主源挂了自动用备源
    - 缓存：相同数据不重复下载

    上层业务代码无需改动，接口保持兼容。
    """

    def __init__(self):
        self.cache_dir = CACHE_DIR
        self.manager = SourceManager()

    def _cache_path(self, key):
        safe_key = key.replace("/", "_").replace("\\", "_").replace(":", "_")
        return os.path.join(self.cache_dir, f"{safe_key}.pkl")

    def _load_cache(self, key):
        path = self._cache_path(key)
        if os.path.exists(path):
            try:
                with open(path, "rb") as f:
                    return pickle.load(f)
            except Exception:
                os.remove(path)
        return None

    def _save_cache(self, key, data):
        path = self._cache_path(key)
        try:
            with open(path, "wb") as f:
                pickle.dump(data, f)
        except Exception:
            pass

    def get_stock_price(self, symbol, start_date=None, end_date=None, use_cache=True):
        if start_date is None:
            start_date = "2020-01-01"
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")

        cache_key = f"stock_price_{symbol}_{start_date}_{end_date}"
        if use_cache:
            cached = self._load_cache(cache_key)
            if cached is not None and not cached.empty:
                return cached

        try:
            df = self.manager.get_stock_daily(symbol, start_date, end_date)
            if df is not None and not df.empty:
                self._save_cache(cache_key, df)
                return df
        except Exception as e:
            print(f"获取 {symbol} 行情失败: {e}")

        return pd.DataFrame()

    def get_index_price(self, index_code, start_date=None, end_date=None, use_cache=True):
        if start_date is None:
            start_date = "2020-01-01"
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")

        cache_key = f"index_price_{index_code}_{start_date}_{end_date}"
        if use_cache:
            cached = self._load_cache(cache_key)
            if cached is not None and not cached.empty:
                return cached

        try:
            df = self.manager.get_index_daily(index_code, start_date, end_date)
            if df is not None and not df.empty:
                self._save_cache(cache_key, df)
                return df
        except Exception as e:
            print(f"获取指数 {index_code} 失败: {e}")

        return pd.DataFrame()

    def batch_get_prices(self, symbols, start_date=None, end_date=None, use_cache=True):
        result = {}
        for sym in symbols:
            df = self.get_stock_price(sym, start_date, end_date, use_cache)
            if not df.empty and "close" in df.columns:
                result[sym] = df["close"]
        if not result:
            return pd.DataFrame()
        price_df = pd.DataFrame(result)
        return price_df.sort_index()

    def get_stock_list(self):
        cache_key = "stock_list"
        cached = self._load_cache(cache_key)
        if cached is not None:
            return cached
        try:
            df = self.manager.get_stock_list()
            if df is not None and not df.empty:
                self._save_cache(cache_key, df)
                return df
        except Exception as e:
            print(f"获取股票列表失败: {e}")
        return pd.DataFrame()

    def get_financial_data(self, symbol):
        cache_key = f"financial_{symbol}"
        cached = self._load_cache(cache_key)
        if cached is not None:
            if isinstance(cached, dict):
                has_data = any(not v.empty for v in cached.values())
                if has_data:
                    return cached
            else:
                return cached
        try:
            result = self.manager.get_financial_statements(symbol)
            if result:
                has_data = any(not v.empty for v in result.values())
                if has_data:
                    self._save_cache(cache_key, result)
                return result
        except Exception as e:
            print(f"财务数据获取失败 {symbol}: {e}")
        return {"balance": pd.DataFrame(), "income": pd.DataFrame(), "cashflow": pd.DataFrame()}

    def get_macro_indicator(self, indicator_name, start_date=None, end_date=None):
        if start_date is None:
            start_date = "2020-01-01"
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")

        cache_key = f"macro_{indicator_name}_{start_date}_{end_date}"
        cached = self._load_cache(cache_key)
        if cached is not None and not cached.empty:
            return cached
        try:
            df = self.manager.get_macro_indicator(indicator_name, start_date, end_date)
            if df is not None and not df.empty:
                self._save_cache(cache_key, df)
                return df
        except Exception as e:
            print(f"获取宏观指标 {indicator_name} 失败: {e}")
        return pd.DataFrame()

    def get_event_dates(self, symbol, event_type="earnings"):
        cache_key = f"events_{symbol}_{event_type}"
        cached = self._load_cache(cache_key)
        if cached is not None:
            return cached
        result = pd.DataFrame()
        try:
            if event_type == "earnings":
                import akshare as ak
                result = ak.stock_yjbb_em(date=datetime.now().strftime("%Y%m%d"))
                if result is not None and not result.empty:
                    result = result[result["股票代码"] == symbol]
        except Exception as e:
            print(f"获取事件日期失败 {symbol} {event_type}: {e}")

        self._save_cache(cache_key, result)
        return result

    def get_market_cap(self, symbol):
        cache_key = f"market_cap_{symbol}"
        cached = self._load_cache(cache_key)
        if cached is not None:
            return cached
        try:
            import akshare as ak
            df = ak.stock_zh_a_spot_em()
            if df is not None and not df.empty:
                row = df[df["代码"] == symbol]
                if not row.empty:
                    result = float(row["总市值"].values[0])
                    self._save_cache(cache_key, result)
                    return result
        except Exception:
            pass
        try:
            price_df = self.get_stock_price(symbol, use_cache=True)
            if price_df.empty or "close" not in price_df.columns:
                return None
            latest_price = float(price_df["close"].iloc[-1])
            import baostock as bs
            lg = bs.login()
            if lg.error_code != "0":
                return latest_price * 1e9
            symbol_fmt = f"sh.{symbol}" if symbol.startswith(("6", "9")) else f"sz.{symbol}"
            if symbol.startswith(("8", "4", "92")):
                bs.logout()
                return None
            try:
                from datetime import datetime
                current_year = datetime.now().year
                for year in [current_year, current_year - 1]:
                    for q in [4, 3, 2, 1]:
                        rs = bs.query_profit_data(code=symbol_fmt, year=year, quarter=q)
                        if rs.error_code == "0" and rs.next():
                            row_data = rs.get_row_data()
                            if len(row_data) > 10 and row_data[10]:
                                total_shares = float(row_data[10])
                                market_cap = latest_price * total_shares
                                self._save_cache(cache_key, market_cap)
                                return market_cap
            finally:
                bs.logout()
        except Exception as e:
            print(f"获取市值失败 {symbol}: {e}")
        return None

    def get_fund_daily(self, code, start_date=None, end_date=None, use_cache=True):
        if start_date is None:
            start_date = "2020-01-01"
        if end_date is None:
            end_date = datetime.now().strftime("%Y-%m-%d")

        cache_key = f"fund_{code}_{start_date}_{end_date}"
        if use_cache:
            cached = self._load_cache(cache_key)
            if cached is not None:
                return cached
        try:
            df = self.manager.get_fund_daily(code, start_date, end_date)
            if df is not None and not df.empty:
                self._save_cache(cache_key, df)
                return df
        except Exception as e:
            print(f"获取基金 {code} 失败: {e}")
        return pd.DataFrame()

    def get_source_status(self):
        return self.manager.list_sources()

    def get_source_priorities(self):
        return self.manager.get_priorities()

    def update_source_priority(self, data_type, ordered_sources):
        self.manager.update_priority(data_type, ordered_sources)

    def set_tushare_token(self, token):
        self.manager.set_tushare_token(token)

    def get_tushare_token(self):
        return self.manager.get_tushare_token()

    def check_source_health(self):
        return self.manager.check_all_health()

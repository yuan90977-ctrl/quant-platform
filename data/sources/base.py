from abc import ABC, abstractmethod
import pandas as pd


class BaseDataSource(ABC):
    """
    数据源抽象基类

    所有数据源必须实现此接口。定义了中国金融市场数据的标准获取方法。

    为什么用抽象基类？
    - 统一接口：上层调用方不关心底层是 akshare 还是 tushare
    - 可插拔：新增数据源只需实现这个类，其他代码不用改
    - 容灾切换：一个数据源挂了，自动切到备选
    """

    @property
    @abstractmethod
    def name(self):
        """数据源名称，如 'akshare', 'tushare', 'baostock'"""
        pass

    @property
    @abstractmethod
    def description(self):
        """数据源描述"""
        pass

    @abstractmethod
    def is_available(self):
        """检查数据源是否可用（网络连通、token有效等）"""
        pass

    @abstractmethod
    def get_stock_daily(self, symbol, start_date, end_date):
        """
        获取个股日线行情
        返回 DataFrame，必须含 date(索引), open, high, low, close, volume
        """
        pass

    @abstractmethod
    def get_index_daily(self, code, start_date, end_date):
        """
        获取指数日线行情
        返回 DataFrame，必须含 date(索引), close
        """
        pass

    @abstractmethod
    def get_stock_list(self):
        """
        获取A股股票列表
        返回 DataFrame，含 symbol, name 列
        """
        pass

    @abstractmethod
    def get_financial_statements(self, symbol):
        """
        获取个股财务报表
        返回 dict: {'balance': DataFrame, 'income': DataFrame, 'cashflow': DataFrame}
        """
        pass

    @abstractmethod
    def get_macro_indicator(self, indicator_name, start_date, end_date):
        """
        获取宏观指标
        indicator_name: 'cpi', 'pmi', 'gdp', 'm2', 'social_finance', 'bond_yield'
        返回 DataFrame
        """
        pass

    def normalize_price_df(self, df, symbol=None):
        """
        将不同数据源的列名统一为标准格式
        标准列：date(索引), open, high, low, close, volume
        """
        if df is None or df.empty:
            return pd.DataFrame()

        rename_map = {
            "日期": "date", "开盘": "open", "最高": "high",
            "最低": "low", "收盘": "close", "成交量": "volume",
            "成交额": "amount", "涨跌幅": "pct_change", "换手率": "turnover",
            "开盘价": "open", "最高价": "high", "最低价": "low",
            "收盘价": "close", "成交数量": "volume",
        }
        df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

        if "date" in df.columns:
            df["date"] = pd.to_datetime(df["date"])
            df = df.set_index("date").sort_index()
        elif df.index.name == "date":
            df.index = pd.to_datetime(df.index)
            df = df.sort_index()
        elif "trade_date" in df.columns:
            df["trade_date"] = pd.to_datetime(df["trade_date"])
            df = df.rename(columns={"trade_date": "date"}).set_index("date").sort_index()

        for col in ["open", "high", "low", "close", "volume"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        if "close" not in df.columns:
            return pd.DataFrame()

        return df.dropna(subset=["close"])

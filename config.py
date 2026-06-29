import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

CACHE_DIR = os.path.join(BASE_DIR, "data", "cache")
os.makedirs(CACHE_DIR, exist_ok=True)

DEFAULT_START_DATE = "2020-01-01"
DEFAULT_END_DATE = "2024-12-31"

DEFAULT_STOCK_POOL = [
    "000001", "000002", "000333", "000651", "000725",
    "000858", "002415", "002594", "300750", "600000",
    "600009", "600016", "600028", "600030", "600036",
    "600048", "600050", "600104", "600276", "600309",
    "600519", "600585", "600809", "600887", "601012",
    "601088", "601166", "601288", "601318", "601398",
    "601668", "601857", "601888", "601899", "603259",
]

DEFAULT_INDEX_MAP = {
    "沪深300": "000300",
    "上证指数": "000001",
    "中证500": "000905",
    "创业板指": "399006",
    "科创50": "000688",
}

FACTOR_LIST = [
    "PE_TTM", "PB_LF", "PS_TTM",
    "ROE", "ROA",
    "revenue_yoy", "profit_yoy",
    "momentum_1m", "momentum_3m", "momentum_6m", "momentum_12m",
    "volatility_1m",
]

MACRO_INDICATORS = [
    "gdp_yoy", "cpi_yoy", "pmi",
    "m2_yoy", "social_finance_yoy",
    "bond_10y_yield",
]

BACKTEST_DEFAULTS = {
    "commission": 0.001,
    "slippage": 0.001,
    "benchmark": "000300",
    "risk_free_rate": 0.03,
}

CHART_COLORS = {
    "primary": "#1f77b4",
    "secondary": "#ff7f0e",
    "positive": "#2ca02c",
    "negative": "#d62728",
    "benchmark": "#9467bd",
    "background": "#fafafa",
}

AVAILABLE_DATA_SOURCES = ["akshare", "tushare", "baostock", "efinance"]

DATA_SOURCE_LABELS = {
    "akshare": "AKShare（东方财富/新浪/同花顺）",
    "tushare": "Tushare Pro（需注册token）",
    "baostock": "Baostock（免费免注册）",
    "efinance": "EFinance（侧重基金数据）",
}

DATA_SOURCE_PRIORITY_DEFAULTS = {
    "stock_daily": ["baostock", "akshare", "tushare", "efinance"],
    "index_daily": ["baostock", "akshare", "tushare"],
    "stock_list": ["baostock", "akshare", "tushare", "efinance"],
    "financial": ["baostock", "akshare", "tushare"],
    "macro": ["baostock", "akshare", "tushare"],
    "fund": ["baostock", "efinance", "akshare"],
}

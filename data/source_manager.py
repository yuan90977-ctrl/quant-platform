import os
import json

from data.sources.akshare_source import AkshareSource
from data.sources.baostock_source import BaostockSource
from data.sources.tushare_source import TushareSource
from data.sources.efinance_source import EfinanceSource
from config import BASE_DIR


class SourceManager:
    """
    数据源管理器

    职责：
    1. 注册/注销数据源
    2. 根据优先级路由数据请求
    3. 容灾自动切换（主源挂了用备源）
    4. 数据源健康检查
    5. 配置持久化

    为什么需要管理器？
    - akshare偶尔503，要能自动切到baostock
    - tushare需要token，没配就不能用
    - 不同数据类型的最佳源不同（比如基金数据efinance最好）
    """

    CONFIG_FILE = os.path.join(BASE_DIR, "data", "source_config.json")

    DEFAULT_PRIORITY = {
        "stock_daily": ["akshare", "baostock", "tushare", "efinance"],
        "stock_list": ["akshare", "baostock", "tushare", "efinance"],
        "financial": ["akshare", "baostock", "tushare"],
        "macro": ["akshare", "baostock", "tushare"],
        "fund": ["efinance", "akshare", "baostock"],
        "index_daily": ["akshare", "baostock", "tushare"],
    }

    def __init__(self):
        self._sources = {}
        self._priorities = {}
        self._tushare_token = None

        self._register_default_sources()
        self._load_config()

    def _register_default_sources(self):
        self.register(AkshareSource())
        self.register(BaostockSource())
        self.register(TushareSource())
        self.register(EfinanceSource())

    def _load_config(self):
        """从配置文件加载优先级和token"""
        if os.path.exists(self.CONFIG_FILE):
            try:
                with open(self.CONFIG_FILE, "r", encoding="utf-8") as f:
                    config = json.load(f)
                self._priorities = config.get("priorities", self.DEFAULT_PRIORITY.copy())
                self._tushare_token = config.get("tushare_token")
                if self._tushare_token:
                    tushare_src = self._sources.get("tushare")
                    if tushare_src:
                        tushare_src.set_token(self._tushare_token)
            except (json.JSONDecodeError, IOError):
                self._priorities = self.DEFAULT_PRIORITY.copy()

        if not self._priorities:
            self._priorities = self.DEFAULT_PRIORITY.copy()

    def _save_config(self):
        config = {
            "priorities": self._priorities,
            "tushare_token": self._tushare_token,
        }
        with open(self.CONFIG_FILE, "r+", encoding="utf-8") if os.path.exists(self.CONFIG_FILE) else open(self.CONFIG_FILE, "w", encoding="utf-8") as f:
            pass
        with open(self.CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def save_config(self):
        config = {
            "priorities": self._priorities,
            "tushare_token": self._tushare_token,
        }
        with open(self.CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(config, f, ensure_ascii=False, indent=2)

    def register(self, source):
        self._sources[source.name] = source

    def unregister(self, name):
        self._sources.pop(name, None)

    def list_sources(self):
        """列出所有已注册数据源及其状态"""
        result = []
        for name, src in self._sources.items():
            available = False
            try:
                available = src.is_available()
            except Exception:
                available = False
            result.append({
                "name": name,
                "description": src.description,
                "available": available,
                "configured": name != "tushare" or (self._tushare_token is not None),
            })
        return result

    def get_priorities(self):
        return self._priorities

    def update_priority(self, data_type, ordered_sources):
        self._priorities[data_type] = ordered_sources
        self.save_config()

    def set_tushare_token(self, token):
        self._tushare_token = token
        tushare_src = self._sources.get("tushare")
        if tushare_src:
            tushare_src.set_token(token)
        self.save_config()

    def get_tushare_token(self):
        return self._tushare_token or ""

    def _call_with_fallback(self, data_type, method_name, *args, **kwargs):
        """
        按优先级依次尝试数据源，直到成功
        不预检is_available()，直接调用——失败就自动切下一个
        """
        priorities = self._priorities.get(data_type, self.DEFAULT_PRIORITY.get(data_type, []))
        errors = []
        sources_tried = []

        for src_name in priorities:
            src = self._sources.get(src_name)
            if src is None:
                continue

            if src_name == "tushare" and not self._tushare_token:
                errors.append(f"tushare: token未配置")
                continue

            try:
                method = getattr(src, method_name, None)
                if method is None:
                    errors.append(f"{src_name}: 不支持此操作")
                    continue

                result = method(*args, **kwargs)

                from pandas import DataFrame
                if isinstance(result, DataFrame) and result.empty:
                    errors.append(f"{src_name}: 返回空数据")
                    sources_tried.append(src_name)
                    continue

                if isinstance(result, dict) and all(isinstance(v, DataFrame) and v.empty for v in result.values()):
                    errors.append(f"{src_name}: 返回空数据")
                    sources_tried.append(src_name)
                    continue

                return result

            except Exception as e:
                error_msg = str(e)[:150]
                errors.append(f"{src_name}: {error_msg}")
                sources_tried.append(src_name)
                continue

        args_str = str(args[0]) if args else ""
        hint = ""
        if args_str.startswith(("8", "9", "4")) and len(args_str) == 6:
            hint = " (提示: 北交所/新三板股票当前数据源(basoock)不支持，可尝试在数据源管理中配置Tushare或切换网络使用AKShare)"
        elif args_str.startswith("68") and len(args_str) == 6:
            hint = " (提示: 科创板股票，baostock使用sh前缀)"

        error_summary = "; ".join(errors) if errors else "无可用数据源"
        raise RuntimeError(f"所有数据源均失败 [{data_type}] {args_str}: {error_summary}{hint}")

    def get_stock_daily(self, symbol, start_date, end_date):
        return self._call_with_fallback("stock_daily", "get_stock_daily", symbol, start_date, end_date)

    def get_index_daily(self, code, start_date, end_date):
        return self._call_with_fallback("index_daily", "get_index_daily", code, start_date, end_date)

    def get_stock_list(self):
        return self._call_with_fallback("stock_list", "get_stock_list")

    def get_financial_statements(self, symbol):
        return self._call_with_fallback("financial", "get_financial_statements", symbol)

    def get_macro_indicator(self, indicator_name, start_date, end_date):
        return self._call_with_fallback("macro", "get_macro_indicator", indicator_name, start_date, end_date)

    def get_fund_daily(self, code, start_date, end_date):
        return self._call_with_fallback("fund", "get_fund_daily", code, start_date, end_date)

    def check_all_health(self):
        """检查所有数据源健康状态"""
        results = {}
        for name, src in self._sources.items():
            try:
                available = src.is_available()
                results[name] = {"available": available, "error": None}
            except Exception as e:
                results[name] = {"available": False, "error": str(e)[:100]}
        return results

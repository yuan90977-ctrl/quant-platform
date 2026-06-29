import streamlit as st
import pandas as pd
import numpy as np

from backtest.engine import BacktestEngine
from config import DEFAULT_STOCK_POOL, DEFAULT_INDEX_MAP, BACKTEST_DEFAULTS

st.set_page_config(page_title="组合回测", page_icon="📈", layout="wide")

st.title("📈 组合回测")
st.markdown("用历史数据模拟策略表现，验证选股思路的有效性")

engine = BacktestEngine()

with st.sidebar:
    st.header("⚙️ 参数设置")

    input_mode = st.radio("股票池", ["默认蓝筹池", "自定义"], index=0)
    if input_mode == "默认蓝筹池":
        stock_pool = DEFAULT_STOCK_POOL
    else:
        code_input = st.text_area("输入股票代码", value="000001\n000002\n000333\n000858\n600519", height=100)
        stock_pool = [s.strip() for s in code_input.strip().split("\n") if s.strip()]

    st.divider()

    st.subheader("策略类型")
    strategy_type = st.selectbox(
        "选择策略",
        ["PE最低选股", "动量最强选股", "等权持有全部"],
        help="PE最低选股=选市盈率最低的股票\n动量最强=选近期涨得最多的\n等权持有=持有池内所有股票",
    )

    top_n = st.slider("持仓数量", min_value=3, max_value=20, value=10,
                      help="每期持有多少只股票")

    rebalance = st.selectbox(
        "调仓频率",
        ["月度(M)", "周度(W)", "季度(Q)"],
        index=0,
        help="多久调一次仓。月度=每月换一次股",
    )
    freq_map = {"月度(M)": "M", "周度(W)": "W", "季度(Q)": "Q"}
    rebalance_freq = freq_map[rebalance]

    st.divider()

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("回测起始日期", value=pd.to_datetime("2022-01-01"))
    with col2:
        end_date = st.date_input("回测结束日期", value=pd.to_datetime("2024-12-31"))

    benchmark = st.selectbox(
        "业绩基准",
        list(DEFAULT_INDEX_MAP.keys()),
        index=0,
    )
    benchmark_code = DEFAULT_INDEX_MAP[benchmark]

    commission = st.number_input(
        "单边费率(%%)", min_value=0.0, max_value=1.0, value=0.1, step=0.01,
        help="交易成本，含佣金+印花税，默认0.1%%(万10)"
    ) / 100

    run_btn = st.button("🚀 开始回测", type="primary", use_container_width=True)


def pe_lowest_strategy(date, prices, available_symbols):
    """PE最低选股：选最近PE最低的股票（简化版：用近期跌幅作为代理变量）"""
    if len(prices) < 60:
        return available_symbols[:top_n]
    recent = prices.iloc[-60:]
    ret = recent.pct_change().dropna().mean().sort_values()
    return list(ret.index[:top_n])

def momentum_strategy(date, prices, available_symbols):
    """动量选股：选近期涨得最多的股票"""
    if len(prices) < 20:
        return available_symbols[:top_n]
    recent_ret = prices.iloc[-1] / prices.iloc[-21] - 1
    recent_ret = recent_ret.dropna().sort_values(ascending=False)
    return list(recent_ret.index[:top_n])

def equal_weight_strategy(date, prices, available_symbols):
    """等权持有全部"""
    return available_symbols

strategy_map = {
    "PE最低选股": pe_lowest_strategy,
    "动量最强选股": momentum_strategy,
    "等权持有全部": equal_weight_strategy,
}

if run_btn:
    if len(stock_pool) < 3:
        st.error("股票池至少需要3只股票")
    else:
        with st.spinner("正在执行回测... 首次运行需下载价格数据，请耐心等待"):
            result = engine.run(
                stock_pool=stock_pool,
                strategy_func=strategy_map[strategy_type],
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
                rebalance_freq=rebalance_freq,
                benchmark=benchmark_code,
                commission=commission,
            )

        if "error" in result:
            st.error(result["error"])
        else:
            metrics = result["metrics"]
            n_cols = 4
            cols = st.columns(n_cols)
            metric_items = list(metrics.items())

            for i, (key, val) in enumerate(metric_items[:n_cols]):
                with cols[i]:
                    st.metric(key, val)

            if len(metric_items) > n_cols:
                cols2 = st.columns(n_cols)
                for i, (key, val) in enumerate(metric_items[n_cols:n_cols * 2]):
                    with cols2[i]:
                        st.metric(key, val)

            st.divider()
            st.plotly_chart(result["nav_figure"], use_container_width=True)

            st.divider()
            st.subheader("绩效指标明细")
            st.table(pd.DataFrame(list(metrics.items()), columns=["指标", "数值"]).set_index("指标"))

            if result.get("turnover"):
                avg_turnover = np.mean(result["turnover"])
                st.caption(f"平均换手率: {avg_turnover:.2%}")
else:
    st.info("👈 在左侧设置参数后，点击 **开始回测** 按钮")
    st.markdown("""
    ### 回测须知

    #### ⚠️ 回测三大陷阱
    1. **幸存者偏差**：回测池里的股票都是"活到现在"的，被退市的股票不会出现在当前列表中，导致结果虚高
    2. **过拟合**：反复调整参数直到回测结果最好看，但样本外表现往往很差
    3. **忽视交易成本**：实盘中的冲击成本(大单影响价格)在回测中难以模拟

    #### 📊 指标速查
    | 指标 | 优秀 | 良好 | 一般 | 差 |
    |------|------|------|------|---|
    | 年化收益率 | >20% | 10-20% | 5-10% | <5% |
    | 夏普比率 | >2 | 1-2 | 0.5-1 | <0.5 |
    | 最大回撤 | <10% | 10-20% | 20-30% | >30% |
    | Calmar比率 | >2 | 1-2 | 0.5-1 | <0.5 |
    """)

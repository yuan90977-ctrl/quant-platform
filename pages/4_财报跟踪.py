import streamlit as st
import pandas as pd

from fundamentals.tracker import FundamentalTracker
from config import DEFAULT_STOCK_POOL

st.set_page_config(page_title="财报跟踪", page_icon="📑", layout="wide")

st.title("📑 财报跟踪")
st.markdown("查询个股三大财务报表，进行杜邦分析和财务比率比较")

tracker = FundamentalTracker()

with st.sidebar:
    st.header("⚙️ 参数设置")

    mode = st.radio("分析模式", ["单股深度分析", "多股对比"], index=0)

    if mode == "单股深度分析":
        symbol = st.text_input("股票代码", value="600519",
                               help="如 600519=贵州茅台")
    else:
        code_input = st.text_area(
            "输入股票代码（每行一个，建议3~5只）",
            value="600519\n000858\n000568",
            height=100,
        )
        symbols = [s.strip() for s in code_input.strip().split("\n") if s.strip()]

    run_btn = st.button("🚀 开始分析", type="primary", use_container_width=True)

if run_btn:
    if mode == "单股深度分析":
        if not symbol:
            st.error("请输入股票代码")
        else:
            with st.spinner(f"正在获取 {symbol} 的财务数据..."):
                result = tracker.analyze(symbol)

            if "error" in result:
                st.error(result["error"])
            else:
                ratios = result.get("ratios", {})
                dupont = result.get("dupont", {})

                if ratios:
                    n_cols = 4
                    cols = st.columns(n_cols)
                    ratio_items = list(ratios.items())
                    for i, (k, v) in enumerate(ratio_items[:n_cols]):
                        with cols[i]:
                            val_str = f"{v:.2%}" if isinstance(v, (int, float)) and 0 <= abs(v) <= 1 else str(v)
                            try:
                                if isinstance(v, (int, float)):
                                    val_str = f"{v:,.2f}" if abs(v) > 100 else f"{v:.4f}"
                            except Exception:
                                val_str = str(v)
                            st.metric(k, val_str)

                    if len(ratio_items) > n_cols:
                        cols2 = st.columns(n_cols)
                        for i, (k, v) in enumerate(ratio_items[n_cols:n_cols * 2]):
                            with cols2[i]:
                                try:
                                    val_str = f"{v:.2%}" if isinstance(v, (int, float)) and 0 <= abs(v) <= 1 else f"{v:,.2f}"
                                except Exception:
                                    val_str = str(v)
                                st.metric(k, val_str)

                st.divider()

                tab1, tab2, tab3, tab4 = st.tabs(
                    ["杜邦分析", "利润表", "资产负债表", "现金流量表"]
                )

                with tab1:
                    st.subheader("杜邦分析 - ROE拆解")
                    if dupont:
                        st.plotly_chart(result["dupont_figure"], use_container_width=True)
                        st.table(pd.DataFrame(list(dupont.items()), columns=["指标", "数值"]).set_index("指标"))
                    else:
                        st.info("无杜邦分析数据")

                with tab2:
                    st.subheader("利润表")
                    income_df = result.get("income", pd.DataFrame())
                    if not income_df.empty:
                        st.dataframe(income_df, use_container_width=True, height=400)
                    else:
                        st.info("无利润表数据")

                with tab3:
                    st.subheader("资产负债表")
                    balance_df = result.get("balance", pd.DataFrame())
                    if not balance_df.empty:
                        st.dataframe(balance_df, use_container_width=True, height=400)
                    else:
                        st.info("无资产负债表数据")

                with tab4:
                    st.subheader("现金流量表")
                    cashflow_df = result.get("cashflow", pd.DataFrame())
                    if not cashflow_df.empty:
                        st.dataframe(cashflow_df, use_container_width=True, height=400)
                    else:
                        st.info("无现金流量表数据")

    else:
        if len(symbols) == 0:
            st.error("请至少输入一只股票代码")
        else:
            with st.spinner(f"正在比较 {len(symbols)} 只股票的财务指标..."):
                compare_df = tracker.compare_symbols(symbols)

            if compare_df.empty:
                st.error("未获取到财务数据")
            else:
                st.subheader("多股财务对比")
                st.dataframe(compare_df, use_container_width=True, height=400)

                numeric_cols = compare_df.select_dtypes(include=["float64", "int64"]).columns
                if len(numeric_cols) > 0 and "symbol" in compare_df.columns:
                    col_to_plot = st.selectbox("选择对比指标", numeric_cols.tolist())
                    plot_df = compare_df.set_index("symbol")[col_to_plot].dropna()
                    if not plot_df.empty:
                        st.bar_chart(plot_df, height=400)
else:
    st.info("👈 在左侧设置参数后，点击 **开始分析** 按钮")
    st.markdown("""
    ### 财务报表速览

    #### 三大报表的关系
    ```
    资产负债表(某一天)        利润表(一段时间)         现金流量表(一段时间)
    ┌──────────────┐        ┌──────────────┐        ┌──────────────┐
    │ 资产 = 负债 + 权益│ ←→  │ 收入 − 费用 = 利润│ ←→  │ 现金流入 − 流出 │
    └──────────────┘        └──────────────┘        └──────────────┘
           ↑                       ↑                       ↑
           ←←←←← 净利润进入留存收益 ←←←←                ←←←← 利润的质量验证 ←←←←
    ```

    #### 杜邦分析
    ```
    ROE = 净利润率 × 资产周转率 × 权益乘数
        = (净利/收入) × (收入/总资产) × (总资产/净资产)
        盈利能力           运营效率          财务杠杆
    ```

    #### 常见问题
    - **为什么高ROE的公司要小心？** 可能是通过高杠杆(大量借债)实现的，风险大
    - **为什么利润高但现金流差？** 可能大量应收账款未收回，利润质量存疑
    - **为什么毛利率高但净利率低？** 费用控制可能有问题(管理/销售/财务费用过高)
    """)

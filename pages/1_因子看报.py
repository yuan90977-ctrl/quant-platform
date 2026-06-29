import streamlit as st
import pandas as pd

from factors.calculator import FactorCalculator
from factors.report import FactorReport
from config import DEFAULT_STOCK_POOL, FACTOR_LIST

st.set_page_config(page_title="因子看报", page_icon="📋", layout="wide")

st.title("📋 因子看报")
st.markdown("计算并排名多只股票的核心因子，辅助选股决策")

calculator = FactorCalculator()
reporter = FactorReport()

with st.sidebar:
    st.header("⚙️ 参数设置")

    input_mode = st.radio("股票池来源", ["使用默认池(35只蓝筹)", "手动输入"], index=0)

    if input_mode == "使用默认池(35只蓝筹)":
        symbols = DEFAULT_STOCK_POOL
        st.info(f"已选择 {len(symbols)} 只股票")
    else:
        code_input = st.text_area(
            "输入股票代码（每行一个）",
            value="000001\n000002\n000333\n000858\n600519",
            height=120,
        )
        symbols = [s.strip() for s in code_input.strip().split("\n") if s.strip()]

    start_date = st.date_input("数据起始日期", value=pd.to_datetime("2023-01-01"))
    end_date = st.date_input("数据截止日期", value=pd.to_datetime("2024-12-31"))

    st.divider()

    st.markdown("**因子权重（可选）**")
    st.caption("不填则等权重。数值越大权重越大。")
    weight_dict = {}
    for f in FACTOR_LIST:
        w = st.number_input(f"{f}", min_value=0.0, max_value=10.0, value=0.0, step=0.5,
                           key=f"w_{f}", format="%.1f")
        if w > 0:
            weight_dict[f] = w

    run_btn = st.button("🚀 开始因子分析", type="primary", use_container_width=True)

if run_btn:
    if not symbols:
        st.error("请至少输入一只股票代码")
    else:
        with st.spinner(f"正在计算 {len(symbols)} 只股票的因子... 首次运行需下载数据，请耐心等待"):
            weights = weight_dict if weight_dict else None
            report = reporter.generate(
                symbols,
                start_date=start_date.strftime("%Y-%m-%d"),
                end_date=end_date.strftime("%Y-%m-%d"),
                weights=weights,
            )

        factor_df = report.get("factor_df", pd.DataFrame())

        if factor_df.empty:
            st.error("未计算出任何因子值，请检查股票代码是否正确")
        else:
            col1, col2, col3 = st.columns(3)

            with col1:
                st.metric("有效股票数", len(factor_df))
            with col2:
                st.metric("因子数", len(factor_df.columns))
            with col3:
                count_missing = factor_df.isnull().sum().sum()
                st.metric("缺失值", count_missing, delta=None)

            st.divider()

            tab1, tab2, tab3 = st.tabs(["因子排名", "综合评分", "热力图"])

            with tab1:
                st.subheader("因子排名表")
                rankings = report.get("rankings", {})
                if rankings:
                    rank_cols = min(len(rankings), 5)
                    rank_names = list(rankings.keys())[:rank_cols]
                    display_df = pd.DataFrame({k: rankings[k] for k in rank_names})
                    display_df.index = factor_df.index
                    st.dataframe(display_df, use_container_width=True, height=400)

            with tab2:
                st.subheader("多因子综合评分")
                composite = report.get("composite_score", pd.Series(dtype=float))
                if not composite.empty:
                    top_n = min(20, len(composite))
                    comp_df = composite.head(top_n).reset_index()
                    comp_df.columns = ["股票代码", "综合得分"]
                    comp_df["排名"] = range(1, len(comp_df) + 1)

                    st.bar_chart(comp_df.set_index("股票代码")["综合得分"], height=400)
                    st.dataframe(comp_df, use_container_width=True, hide_index=True)
                else:
                    st.info("无综合评分数据")

            with tab3:
                st.subheader("因子Z-Score热力图")
                heatmap_fig = report.get("heatmap_fig")
                if heatmap_fig is not None:
                    st.plotly_chart(heatmap_fig, use_container_width=True)

            st.divider()
            st.subheader("原始因子值")
            st.dataframe(factor_df.style.format("{:.4f}"), use_container_width=True, height=400)
else:
    st.info("👈 在左侧设置参数后，点击 **开始因子分析** 按钮")
    st.markdown("""
    ### 因子说明
    | 因子 | 类型 | 含义 | 选股偏好 |
    |------|------|------|----------|
    | PE_TTM | 估值 | 滚动市盈率 | 越低越可能被低估 |
    | PB_LF | 估值 | 市净率 | 越低越安全 |
    | PS_TTM | 估值 | 市销率 | 适用于亏损公司 |
    | ROE | 盈利 | 净资产收益率 | 越高盈利能力越强 |
    | ROA | 盈利 | 总资产收益率 | 越高资产效率越高 |
    | revenue_yoy | 成长 | 营收同比增速 | 越高增长越快 |
    | profit_yoy | 成长 | 利润同比增速 | 越高盈利增长越强 |
    | momentum_1m | 动量 | 近1月涨跌幅 | 正值表示近期强势 |
    | momentum_3m | 动量 | 近3月涨跌幅 | 反映中期趋势 |
    | volatility_1m | 风险 | 近1月年化波动率 | 越低越稳定 |
    """)

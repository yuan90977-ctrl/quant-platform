import streamlit as st
import pandas as pd
import traceback

from event_study.analyzer import EventStudyAnalyzer
from config import DEFAULT_INDEX_MAP

st.set_page_config(page_title="事件研究", page_icon="📅", layout="wide")

st.title("📅 事件研究")
st.markdown("分析特定事件（如业绩公告）对股价的异常影响，量化事件冲击程度")

analyzer = EventStudyAnalyzer()

with st.sidebar:
    st.header("⚙️ 参数设置")

    symbol = st.text_input("股票代码", value="600519", help="如 600519=贵州茅台, 000858=五粮液")

    event_date = st.date_input("事件日期", value=pd.to_datetime("2024-04-01"),
                                help="如业绩公告日、分红公告日等")

    market_index = st.selectbox(
        "市场基准指数",
        options=list(DEFAULT_INDEX_MAP.keys()),
        index=0,
        help="用于市场模型回归的基准指数",
    )
    index_code = DEFAULT_INDEX_MAP[market_index]

    st.divider()
    st.markdown("**事件窗口设置**")

    col1, col2 = st.columns(2)
    with col1:
        est_start = st.number_input("估计窗口起始(天)", value=-120, max_value=0,
                                     help="事件前多少天开始估计市场模型")
        est_end = st.number_input("估计窗口结束(天)", value=-21, max_value=0,
                                   help="估计窗口截止日（通常事件前21天，避免事件本身干扰）")

    with col2:
        evt_start = st.number_input("事件窗口起始(天)", value=-5,
                                     help="事件窗口开始日")
        evt_end = st.number_input("事件窗口结束(天)", value=10,
                                   help="事件窗口结束日")

    run_btn = st.button("🚀 开始事件分析", type="primary", use_container_width=True)

if run_btn:
    if not symbol:
        st.error("请输入股票代码")
    else:
        with st.spinner(f"正在对 {symbol} 进行事件研究分析... 云端首次运行需下载数据，请耐心等待"):
            try:
                result = analyzer.analyze(
                    symbol=symbol,
                    event_date=event_date.strftime("%Y-%m-%d"),
                    market_index=index_code,
                    estimation_window=(est_start, est_end),
                    event_window=(evt_start, evt_end),
                )
            except Exception as e:
                st.error(f"分析出错: {str(e)}")
                st.code(traceback.format_exc())
                result = {"error": str(e)}

        if "error" in result:
            st.error(f"分析失败: {result['error']}")
            st.info("可能原因: (1) 云端数据接口首次连接需1-2分钟预热，请稍后重试 (2) 该股票/指数暂无数据 (3) 事件日附近交易日不足")
        else:
            col1, col2, col3, col4 = st.columns(4)

            with col1:
                st.metric("Alpha(α)", f"{result['alpha']:.6f}")
            with col2:
                st.metric("Beta(β)", f"{result['beta']:.4f}")
            with col3:
                car_val = result["car"]
                st.metric("累计异常收益(CAR)", f"{car_val:.4f}")
            with col4:
                sig = "✅ 显著(5%水平)" if result["significant"] else "❌ 不显著"
                st.metric("显著性", sig)

            st.divider()

            st.plotly_chart(result["figure"], use_container_width=True)

            st.divider()

            col_a, col_b = st.columns(2)

            with col_a:
                st.subheader("AR序列（异常收益）")
                ar_df = result["ar_series"].reset_index()
                ar_df.columns = ["日期", "AR"]
                ar_df["t值"] = result["ar_t_stats"]
                ar_df["显著"] = ar_df["t值"].apply(lambda x: "⭐" if abs(x) > 1.96 else "")
                st.dataframe(ar_df.style.format({"AR": "{:.6f}", "t值": "{:.3f}"}),
                            use_container_width=True, height=400)

            with col_b:
                st.subheader("统计检验结果")
                st.markdown(f"""
                | 指标 | 数值 |
                |------|------|
                | CAR | {result["car"]:.6f} |
                | CAR t统计量 | {result["car_t_stat"]:.3f} |
                | CAR p值 | {result["car_p_value"]:.4f} |
                | 显著性 | {"✅ p<0.05 显著" if result["significant"] else "❌ p≥0.05 不显著"} |

                **解读：**
                - **CAR > 0**: 事件有正面影响（股价跑赢大盘）
                - **CAR < 0**: 事件有负面影响（股价跑输大盘）
                - **p < 0.05**: 统计上显著，事件确实产生了影响
                - **p ≥ 0.05**: 统计上不显著，可能是随机波动
                """)

            st.divider()
            st.subheader("回归方程")
            st.latex(f"R_{{i,t}} = {result['alpha']:.6f} + {result['beta']:.4f} \\cdot R_{{m,t}} + \\varepsilon_t")
else:
    st.info("👈 在左侧设置参数后，点击 **开始事件分析** 按钮")
    st.markdown("""
    ### 事件研究法简介

    事件研究法(Event Study)是金融学中最经典的研究方法之一，由 Fama、Fisher、Jensen 和 Roll(1969)首次提出。

    #### 核心逻辑
    1. **估计期**（事件前120~21天）：回归市场模型 `R_stock = α + β × R_market`
    2. **事件期**（如事件日前后5天）：用回归出来的α和β预测"正常收益"
    3. **异常收益 AR** = 实际收益 − 预测收益
    4. **累计异常收益 CAR** = ΣAR（窗口内加总）
    5. **t检验**：CAR是否显著不等于0？

    #### 典型应用场景
    - 📄 业绩公告：利好出尽还是超预期？
    - 💰 分红公告：市场喜欢分红吗？
    - 🏛️ 政策发布：产业政策对板块的影响
    - 📰 重大新闻：负面事件的市场反应
    """)

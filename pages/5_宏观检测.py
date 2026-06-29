import streamlit as st

from macro.monitor import MacroMonitor

st.set_page_config(page_title="宏观检测", page_icon="🌍", layout="wide")

st.title("🌍 宏观检测")
st.markdown("监测宏观经济核心指标，基于美林时钟判断当前市场环境")

monitor = MacroMonitor()

with st.sidebar:
    st.header("⚙️ 参数设置")
    st.markdown("""
    宏观检测模块自动获取以下指标：
    - GDP同比增速
    - CPI同比
    - PMI
    - M2同比增速
    - 社融增速
    - 10年期国债收益率
    """)

    run_btn = st.button("🚀 获取宏观数据", type="primary", use_container_width=True)
    st.caption("提示：数据从网络获取，首次可能较慢")

if run_btn:
    with st.spinner("正在获取宏观数据... 请耐心等待"):
        data = monitor.fetch_all()

    if not data:
        st.error("未获取到任何宏观数据，请检查网络连接")
    else:
        col1, col2 = st.columns([2, 1])

        with col1:
            st.subheader("宏观指标仪表盘")
            fig = monitor.create_dashboard()
            if fig is not None:
                st.plotly_chart(fig, use_container_width=True)
            else:
                st.info("无可用指标数据")

        with col2:
            st.subheader("美林时钟定位")
            clock = monitor.get_merrill_clock_signal()

            phase_colors = {
                "复苏期": "#2ca02c",
                "过热期": "#d62728",
                "滞涨期": "#ff7f0e",
                "衰退期": "#1f77b4",
                "未知": "#7f7f7f",
            }
            phase = clock.get("phase", "未知")
            color = phase_colors.get(phase, "#7f7f7f")

            st.markdown(f"""
            <div style="
                background-color: {color};
                color: white;
                padding: 20px;
                border-radius: 10px;
                text-align: center;
                margin-bottom: 20px;
            ">
                <h2 style="margin:0; color:white;">{phase}</h2>
            </div>
            """, unsafe_allow_html=True)

            st.markdown(f"""
            **GDP趋势**: {clock.get('gdp_trend', '未知')}

            **CPI趋势**: {clock.get('cpi_trend', '未知')}

            ---

            **投资建议**:

            {clock.get('recommendation', '数据不足')}
            """)

            st.divider()

            st.markdown("""
            #### 美林时钟详解
            | 阶段 | GDP | CPI | 最优资产 | 最优股票板块 |
            |------|-----|-----|----------|------------|
            | 复苏期 | ↑ | ↓ | 股票 | 可选消费、科技 |
            | 过热期 | ↑ | ↑ | 大宗商品 | 能源、材料 |
            | 滞涨期 | ↓ | ↑ | 现金 | 公用事业、必选消费 |
            | 衰退期 | ↓ | ↓ | 债券 | 高股息防御股 |

            > 美林时钟是美林证券2004年提出的经典大类资产配置框架，
            > 基于美国1970-2004年数据验证，虽非100%准确，但提供了
            > 宏观择时的基本逻辑。
            """)

        st.divider()

        st.subheader("原始数据")
        tabs = st.tabs(list(data.keys()))
        for tab, (name, df) in zip(tabs, data.items()):
            with tab:
                if df is not None and not df.empty:
                    st.dataframe(df, use_container_width=True, height=300)
                else:
                    st.info(f"{name} 暂无数据")
else:
    st.info("👈 点击左侧按钮获取宏观数据")
    st.markdown("""
    ### 宏观分析框架

    #### 为什么宏观分析重要？

    投资决策自上而下有三个层次：
    ```
    第一层 宏观经济 → 决定仓位(满仓/半仓/空仓)
    第二层 行业配置 → 决定方向(消费/科技/周期)
    第三层 个股选择 → 决定标的
    ```

    宏观决定的是**贝塔(β)**，即市场整体的系统性机会或风险。

    #### 核心指标解读

    | 指标 | 投资含义 |
    |------|----------|
    | **GDP增速** | 经济总体增长速度。<5%经济偏冷，>6%偏热 |
    | **CPI** | 通胀水平。>3%可能触发加息，股票估值承压 |
    | **PMI** | 制造业景气度。<50收缩，>50扩张。股市的领先指标 |
    | **M2** | 流动性指标。M2增速>12%说明"水多"，利好资产价格 |
    | **社融增速** | 实体经济融资需求。社融企稳回升是经济复苏信号 |
    | **10年国债** | 无风险利率。收益率下行利好股票估值(分母变小) |

    #### 常见问题
    - **"经济不好但股市涨"**：可能因为政策放水(M2增速高)，流动性推动估值扩张
    - **"经济好但股市跌"**：可能因为通胀过高，市场预期央行将收紧货币政策
    - **美林时钟中国适用吗？**：中国受政策干预大，时钟"走得快"，但大致方向仍有效
    """)

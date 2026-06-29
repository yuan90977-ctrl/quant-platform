import streamlit as st
import pandas as pd

from data.fetcher import Fetcher

st.set_page_config(page_title="数据源管理", page_icon="🔌", layout="wide")

st.title("🔌 数据源管理")
st.markdown("管理平台接入的数据接口，配置优先级和容灾策略")

fetcher = Fetcher()

with st.sidebar:
    st.header("📡 数据源架构")
    st.markdown("""
    ```
    用户请求
       ↓
    Fetcher (缓存层)
       ↓
    SourceManager (路由+容灾)
       ↓
    ┌──────┬────────┬──────────┬──────────┐
    │akshare│ tushare │ baostock │ efinance │
    └──────┴────────┴──────────┴──────────┘
    ```

    **容灾机制**：优先用排第一的数据源，
    失败自动切到下一个。
    """)

tab1, tab2, tab3 = st.tabs(["📊 数据源状态", "⚙️ 优先级配置", "🔑 Tushare Token"])

with tab1:
    st.subheader("数据源健康检查")

    if st.button("🔄 刷新状态", type="primary"):
        st.cache_data.clear()

    sources = fetcher.get_source_status()
    health = fetcher.check_source_health()

    if sources:
        rows = []
        for s in sources:
            name = s["name"]
            h = health.get(name, {})
            available = h.get("available", False)
            error = h.get("error")
            rows.append({
                "数据源": name,
                "描述": s["description"],
                "状态": "✅ 可用" if available else "❌ 不可用",
                "已配置": "✅" if s.get("configured", True) else "⚠️ 待配置",
                "错误信息": error or "-",
            })

        status_df = pd.DataFrame(rows)
        st.dataframe(status_df, use_container_width=True, hide_index=True, height=300)

        st.divider()
        st.markdown("""
        ### 各数据源对比

        | 维度 | AKShare | Tushare | Baostock | EFinance |
        |------|---------|---------|----------|----------|
        | 注册要求 | 无需注册 | 需注册获取token | 无需注册 | 无需注册 |
        | 费用 | 完全免费 | 免费(有调用限制) | 完全免费 | 完全免费 |
        | 行情数据 | ★★★★★ | ★★★★ | ★★★★ | ★★★ |
        | 财务数据 | ★★★ | ★★★★ | ★★★ | ★ |
        | 宏观数据 | ★★★★ | ★★★ | ★★ | ★ |
        | 基金数据 | ★★★ | ★★ | ★ | ★★★★★ |
        | 稳定性 | ★★★ | ★★★★★ | ★★★★ | ★★★ |
        | 更新速度 | T+1 | T+1 | T+2 | T+1 |
        """)
    else:
        st.warning("无法获取数据源状态")

with tab2:
    st.subheader("数据源优先级配置")
    st.caption("拖拽排序：排在上面的数据源优先使用。所有类型都支持容灾自动切换。")

    priorities = fetcher.get_source_priorities()

    data_type_labels = {
        "stock_daily": "个股日线行情",
        "index_daily": "指数日线行情",
        "stock_list": "股票列表",
        "financial": "财务报表",
        "macro": "宏观经济指标",
        "fund": "基金数据",
    }

    all_source_names = ["akshare", "tushare", "baostock", "efinance"]

    for dtype, label in data_type_labels.items():
        st.divider()
        st.markdown(f"**{label}** (`{dtype}`)")

        current = priorities.get(dtype, all_source_names.copy())

        cols = st.columns(len(current))
        for i, (col, src) in enumerate(zip(cols, current)):
            with col:
                color_map = {
                    "akshare": "#1f77b4",
                    "tushare": "#ff7f0e",
                    "baostock": "#2ca02c",
                    "efinance": "#9467bd",
                }
                st.markdown(
                    f"""<div style="background:{color_map.get(src, '#ccc')};color:white;
                    padding:8px;border-radius:6px;text-align:center;font-weight:bold;">
                    {i+1}️⃣ {src}</div>""",
                    unsafe_allow_html=True,
                )

        st.caption("💡 若要调整顺序，在下方选择新的顺序后点保存：")

        new_order = st.multiselect(
            f"调整 {label} 的优先级",
            options=all_source_names,
            default=current,
            key=f"priority_{dtype}",
            help="按顺序选择，排第一最优先",
        )

        if new_order != current:
            col1, col2 = st.columns([1, 5])
            with col1:
                if st.button(f"💾 保存", key=f"save_{dtype}"):
                    fetcher.update_source_priority(dtype, new_order)
                    st.success(f"{label} 优先级已更新")
                    st.rerun()

with tab3:
    st.subheader("Tushare Token 配置")
    st.markdown("""
    Tushare 需要注册获取 token 才能使用。
    1. 访问 https://tushare.pro 注册账号
    2. 登录后进入"个人主页" → "接口TOKEN" → 复制token
    3. 粘贴到下方

    > 免费用户每分钟最多120次调用，足够日常研究使用
    """)

    current_token = fetcher.get_tushare_token()
    masked = ""
    if current_token:
        masked = current_token[:6] + "****" + current_token[-4:] if len(current_token) > 10 else "****"

    token_input = st.text_input(
        "Tushare Token",
        value="",
        type="password",
        placeholder="输入你的 Tushare Token",
    )

    col1, col2 = st.columns([1, 5])
    with col1:
        if st.button("🔗 保存Token", type="primary"):
            if token_input.strip():
                fetcher.set_tushare_token(token_input.strip())
                st.success("Token已保存，Tushare数据源可用")
                st.rerun()
            else:
                st.error("请输入Token")

    if current_token:
        st.info(f"当前Token: {masked}")

        with col2:
            if st.button("🗑️ 清除Token"):
                fetcher.set_tushare_token("")
                st.success("Token已清除")
                st.rerun()

st.divider()
st.caption("""
**技术说明**：数据源配置保存在 `data/source_config.json`。
删除此文件可恢复默认配置。缓存文件存储在 `data/cache/` 目录。
""")

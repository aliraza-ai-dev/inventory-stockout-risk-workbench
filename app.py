from pathlib import Path
import seaborn as sns
import streamlit as st
from src.data_ingest import (
    audit_and_merge_sources,
    clean_and_engineer_inventory,
    load_multi_source_raw,
    prepare_sample_sources,
)
from src.inventory_metrics import (
    build_daily_trend,
    build_sku_risk_ranking,
    build_warehouse_summary,
    summarize_inventory_kpis,
)
from src.visuals import (
    plot_daily_demand_trend,
    plot_dos_by_category,
    plot_reorder_alerts_by_warehouse,
    plot_warehouse_shocks,
)

st.set_page_config(page_title="Multi-Warehouse Inventory Risk Workbench", layout="wide")
sns.set_theme(style="whitegrid")


@st.cache_data
def load_workbench_data():
    base_dir = Path(__file__).resolve().parent
    paths = prepare_sample_sources(base_dir / "data", seed=404)
    catalog_raw, movements_raw, shocks = load_multi_source_raw(paths)
    merged, audit = audit_and_merge_sources(catalog_raw, movements_raw)
    clean_df, audit = clean_and_engineer_inventory(merged, shocks, audit)
    return clean_df, shocks, audit


df, shocks, audit = load_workbench_data()

st.title("Multi-Warehouse Demand, Stockout & Reorder Risk Workbench")
st.caption("Supply Chain & Inventory Analytics • Multi-Source Data (CSV + SQLite + JSON)")

st.sidebar.header("Operational Filters")
warehouses = sorted(df["warehouse_id"].unique())
categories = sorted(df["category"].unique())

sel_wh = st.sidebar.multiselect("Warehouse", warehouses, default=warehouses)
sel_cat = st.sidebar.multiselect("Category", categories, default=categories)
only_alerts = st.sidebar.checkbox("Only Reorder Point Alerts", value=False)

sub = df[df["warehouse_id"].isin(sel_wh) & df["category"].isin(sel_cat)]
if only_alerts:
    sub = sub[sub["reorder_alert"] == 1]

if sub.empty:
    st.warning("No inventory records match the selected filters.")
    st.stop()

kpis = summarize_inventory_kpis(sub, shocks)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Inventory Value", f"${kpis['total_inventory_value']:,.0f}")
c2.metric("Median Days of Supply", f"{kpis['avg_days_of_supply']:.2f} d")
c3.metric("Stockout Rate", f"{kpis['stockout_rate_pct']:.2f}%")
c4.metric("Reorder Alert Rate", f"{kpis['reorder_alert_rate_pct']:.2f}%")

tab_ov, tab_vis, tab_tbl, tab_code = st.tabs([
    "Overview",
    "Visual Analytics",
    "Tables & Audit",
    "Source Code",
])

with tab_ov:
    st.subheader("Problem")
    st.write(
        "Multi-warehouse inventory operations span SKU catalogs, daily movement ledgers, and sudden demand or supply "
        "lead-time shocks. Looking at static stock averages misses rolling demand spikes, low Days of Supply (DOS), "
        "and reorder shortfalls before stockouts hit fulfillment."
    )
    st.subheader("Solution")
    st.write(
        "This workbench unifies SKU catalog CSV data, SQLite daily movement logs, and JSON demand/lead-time shocks, "
        "computes rolling demand, DOS, reorder points, and shortfall costs, and provides interactive filtering across "
        "warehouses, categories, and reorder alerts."
    )
    st.subheader("Process")
    st.markdown(
        "- **1. Multi-Source Load & Audit (`src/data_ingest.py`):** Load catalog CSV, SQLite daily movements, and JSON shock scenarios; audit duplicates, negative quantities, and missing stock; deduplicate SKUs before merging.\n"
        "- **2. Clean & Engineer Risk Metrics:** Sanitize impossible values, impute missing values by group median, and compute 7-day rolling demand, Days of Supply (DOS), reorder alerts, and scenario shortfall costs.\n"
        "- **3. Visualize, Rank & Inspect:** Explore demand trends, shock exposure, DOS spread, and warehouse alert rates (`src/inventory_metrics.py` & `src/visuals.py`), plus summary tables, audit JSON, and source code."
    )

with tab_vis:
    trend_df = build_daily_trend(sub)
    wh_df = build_warehouse_summary(sub, shocks)

    r1_l, r1_r = st.columns(2)
    with r1_l:
        fig, _ = plot_daily_demand_trend(trend_df)
        st.pyplot(fig)
    with r1_r:
        fig, _ = plot_warehouse_shocks(wh_df, shocks)
        st.pyplot(fig)

    r2_l, r2_r = st.columns(2)
    with r2_l:
        fig, _ = plot_dos_by_category(sub)
        st.pyplot(fig)
    with r2_r:
        fig, _ = plot_reorder_alerts_by_warehouse(wh_df)
        st.pyplot(fig)

with tab_tbl:
    st.subheader("Warehouse Risk & Shock Summary")
    st.dataframe(build_warehouse_summary(sub, shocks), use_container_width=True)

    st.subheader("SKU Risk Ranking")
    st.dataframe(build_sku_risk_ranking(sub), use_container_width=True)

    st.subheader("Data Quality Audit")
    st.json(audit)

with tab_code:
    selected_file = st.selectbox(
        "Inspect file",
        ["src/data_ingest.py", "src/inventory_metrics.py", "src/visuals.py"],
    )
    file_path = Path(__file__).resolve().parent / selected_file
    st.code(file_path.read_text(encoding="utf-8"), language="python")
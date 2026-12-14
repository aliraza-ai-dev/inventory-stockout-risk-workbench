import pandas as pd


def summarize_inventory_kpis(df: pd.DataFrame, shocks: list[dict]) -> dict:
    """Compute top-level inventory, stockout, reorder alert, and shock shortfall KPIs."""
    kpis = {
        "movement_rows": int(len(df)),
        "unique_skus": int(df["sku_id"].nunique()),
        "total_inventory_value": round(float(df["inventory_value"].sum()), 2),
        "avg_days_of_supply": round(float(df["days_of_supply"].median()), 2),
        "stockout_rate_pct": round(float(df["stockout_flag"].mean() * 100), 2),
        "reorder_alert_rate_pct": round(float(df["reorder_alert"].mean() * 100), 2),
    }

    for sc in shocks:
        col_name = "shortfall_" + sc["scenario_name"].lower().replace(" ", "_")
        if col_name in df.columns:
            kpis[f"{col_name}_total"] = round(float(df[col_name].sum()), 2)

    return kpis


def build_warehouse_summary(df: pd.DataFrame, shocks: list[dict]) -> pd.DataFrame:
    """Aggregate inventory value, stockout rate, reorder alerts, and shock exposure by warehouse."""
    summary = (
        df.groupby("warehouse_id", as_index=False)
        .agg(
            skus=("sku_id", "nunique"),
            total_units_sold=("units_sold", "sum"),
            avg_on_hand=("on_hand_qty", "mean"),
            median_dos=("days_of_supply", "median"),
            stockout_rate=("stockout_flag", "mean"),
            reorder_alert_rate=("reorder_alert", "mean"),
            inventory_value=("inventory_value", "sum"),
        )
        .sort_values("inventory_value", ascending=False)
        .reset_index(drop=True)
    )

    for sc in shocks:
        col_name = "shortfall_" + sc["scenario_name"].lower().replace(" ", "_")
        if col_name in df.columns:
            sc_df = df.groupby("warehouse_id", as_index=False)[col_name].sum()
            summary = summary.merge(sc_df, on="warehouse_id", how="left")

    return summary.round({
        "total_units_sold": 1,
        "avg_on_hand": 1,
        "median_dos": 2,
        "stockout_rate": 4,
        "reorder_alert_rate": 4,
        "inventory_value": 2,
    })


def build_daily_trend(df: pd.DataFrame) -> pd.DataFrame:
    """Build daily demand, 7-day rolling demand average, and stockout rate trend."""
    return (
        df.groupby("movement_date", as_index=False)
        .agg(
            total_units_sold=("units_sold", "sum"),
            avg_7d_demand=("demand_7d_avg", "mean"),
            stockout_rate=("stockout_flag", "mean"),
        )
        .sort_values("movement_date")
        .reset_index(drop=True)
        .round({"total_units_sold": 1, "avg_7d_demand": 2, "stockout_rate": 4})
    )


def build_sku_risk_ranking(df: pd.DataFrame) -> pd.DataFrame:
    """Rank SKUs by reorder alert rate, stockout rate, and median days of supply."""
    return (
        df.groupby(["sku_id", "warehouse_id", "category"], as_index=False)
        .agg(
            avg_daily_sold=("units_sold", "mean"),
            median_dos=("days_of_supply", "median"),
            reorder_alert_rate=("reorder_alert", "mean"),
            stockout_rate=("stockout_flag", "mean"),
            inventory_value=("inventory_value", "mean"),
        )
        .sort_values(["reorder_alert_rate", "stockout_rate"], ascending=[False, False])
        .reset_index(drop=True)
        .round({
            "avg_daily_sold": 2,
            "median_dos": 2,
            "reorder_alert_rate": 4,
            "stockout_rate": 4,
            "inventory_value": 2,
        })
    )
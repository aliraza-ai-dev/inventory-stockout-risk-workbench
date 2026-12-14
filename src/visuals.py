import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


def plot_daily_demand_trend(trend_df: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    """Plot daily total units sold and 7-day rolling demand average."""
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    ax.plot(
        trend_df["movement_date"],
        trend_df["total_units_sold"],
        marker="o",
        markersize=3.5,
        alpha=0.65,
        color="#2563EB",
        label="Daily Units Sold",
    )
    ax.plot(
        trend_df["movement_date"],
        trend_df["avg_7d_demand"],
        linewidth=2.2,
        color="#DC2626",
        label="7-Day Rolling Avg / SKU",
    )
    ax.set_title("Daily Demand & 7-Day Rolling Average")
    ax.set_xlabel("Movement Date")
    ax.set_ylabel("Units")
    ax.tick_params(axis="x", rotation=25)
    ax.legend()
    plt.tight_layout()
    return fig, ax


def plot_warehouse_shocks(wh_df: pd.DataFrame, shocks: list[dict]) -> tuple[plt.Figure, plt.Axes]:
    """Compare shortfall exposure ($) across warehouses under demand/lead-time shocks."""
    cols = ["shortfall_" + sc["scenario_name"].lower().replace(" ", "_") for sc in shocks]
    avail = [c for c in cols if c in wh_df.columns]
    melted = wh_df.melt(
        id_vars="warehouse_id",
        value_vars=avail,
        var_name="scenario",
        value_name="shortfall_cost",
    )

    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    sns.barplot(
        data=melted,
        x="warehouse_id",
        y="shortfall_cost",
        hue="scenario",
        palette="Set2",
        ax=ax,
    )
    ax.set_title("Projected Shortfall Exposure ($) by Warehouse")
    ax.set_xlabel("Warehouse")
    ax.set_ylabel("Shortfall Cost ($)")
    plt.tight_layout()
    return fig, ax


def plot_dos_by_category(df: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    """Plot Days of Supply (DOS) distribution across SKU categories."""
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    sns.boxplot(
        data=df,
        x="category",
        y="days_of_supply",
        hue="category",
        palette="pastel",
        legend=False,
        ax=ax,
    )
    ax.axhline(5.0, color="#D97706", linestyle="--", linewidth=1.4, label="5-Day Cover Watch")
    ax.set_title("Days of Supply (DOS) by Category")
    ax.set_xlabel("Category")
    ax.set_ylabel("Days of Supply")
    ax.tick_params(axis="x", rotation=20)
    ax.legend()
    plt.tight_layout()
    return fig, ax


def plot_reorder_alerts_by_warehouse(wh_df: pd.DataFrame) -> tuple[plt.Figure, plt.Axes]:
    """Plot reorder alert rate across warehouses."""
    fig, ax = plt.subplots(figsize=(6.8, 4.0))
    sns.barplot(
        data=wh_df,
        x="warehouse_id",
        y="reorder_alert_rate",
        hue="warehouse_id",
        palette="flare",
        legend=False,
        ax=ax,
    )
    ax.set_title("Reorder Point Alert Rate by Warehouse")
    ax.set_xlabel("Warehouse")
    ax.set_ylabel("Reorder Alert Share")
    ax.set_ylim(0, 1.0)
    plt.tight_layout()
    return fig, ax
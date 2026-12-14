from pathlib import Path
import json
import sqlite3
import numpy as np
import pandas as pd


def prepare_sample_sources(data_dir: Path, seed: int = 404) -> dict[str, Path]:
    """Create multi-source inventory files (CSV catalog, SQLite movements DB, JSON shocks)."""
    data_dir.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    csv_path = data_dir / "sku_catalog.csv"
    db_path = data_dir / "daily_movements.db"
    json_path = data_dir / "demand_shocks.json"

    n_skus = 24
    skus = pd.DataFrame({
        "sku_id": [f"SKU-{i:03d}" for i in range(1, n_skus + 1)],
        "category": rng.choice(["Electronics", "Apparel", "Home & Kitchen", "Industrial"], size=n_skus),
        "warehouse_id": rng.choice(["WH-North", "WH-South", "WH-Central"], size=n_skus),
        "unit_cost": np.round(rng.uniform(12.0, 240.0, size=n_skus), 2),
        "lead_time_days": rng.integers(2, 11, size=n_skus),
        "safety_stock_target": rng.integers(30, 120, size=n_skus),
    })
    skus = pd.concat([skus, skus.iloc[[1, 7]]], ignore_index=True)
    skus.to_csv(csv_path, index=False)

    dates = pd.date_range("2026-09-01", "2026-10-30", freq="D")
    rows = []
    for sid in skus["sku_id"].unique():
        base_demand = float(rng.uniform(15.0, 65.0))
        stock = float(rng.uniform(120.0, 420.0))
        for dt in dates:
            sold = round(max(0.0, float(rng.normal(base_demand, base_demand * 0.25))), 1)
            if rng.random() < 0.02:
                sold = -5.0
            inbound = round(float(rng.choice([0.0, 0.0, 0.0, 140.0, 200.0])), 1)
            stock = max(0.0, round(stock - max(sold, 0.0) + inbound, 1))
            on_hand = np.nan if rng.random() < 0.03 else stock
            stockout_flag = int(stock <= 5.0)
            rows.append((sid, dt.strftime("%Y-%m-%d"), sold, on_hand, inbound, stockout_flag))

    movements = pd.DataFrame(
        rows,
        columns=["sku_id", "movement_date", "units_sold", "on_hand_qty", "inbound_qty", "stockout_flag"],
    )
    movements = pd.concat([movements, movements.iloc[[4, 25]]], ignore_index=True)

    with sqlite3.connect(db_path) as conn:
        movements.to_sql("daily_movements", conn, if_exists="replace", index=False)

    shocks = [
        {"scenario_name": "Baseline", "demand_mult": 1.0, "lead_time_add_days": 0},
        {"scenario_name": "Promo Spike", "demand_mult": 1.4, "lead_time_add_days": 1},
        {"scenario_name": "Port Delay Shock", "demand_mult": 1.15, "lead_time_add_days": 5},
    ]
    json_path.write_text(json.dumps(shocks, indent=2), encoding="utf-8")

    return {"csv": csv_path, "db": db_path, "json": json_path}


def load_multi_source_raw(paths: dict[str, Path]) -> tuple[pd.DataFrame, pd.DataFrame, list[dict]]:
    """Load SKU catalog CSV, SQLite daily movements, and JSON demand shock scenarios."""
    catalog_raw = pd.read_csv(paths["csv"])
    with sqlite3.connect(paths["db"]) as conn:
        movements_raw = pd.read_sql("SELECT * FROM daily_movements", conn)
    shocks = json.loads(paths["json"].read_text(encoding="utf-8"))
    return catalog_raw, movements_raw, shocks


def audit_and_merge_sources(catalog_raw: pd.DataFrame, movements_raw: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Audit raw issues across sources and merge movements with SKU master attributes."""
    audit = {
        "catalog_raw_rows": int(len(catalog_raw)),
        "movements_raw_rows": int(len(movements_raw)),
        "catalog_duplicates": int(catalog_raw.duplicated().sum()),
        "movements_duplicates": int(movements_raw.duplicated().sum()),
        "negative_units_sold": int((movements_raw["units_sold"] < 0).sum()),
        "missing_on_hand_qty": int(movements_raw["on_hand_qty"].isna().sum()),
    }

    catalog_clean = catalog_raw.drop_duplicates(subset=["sku_id"], keep="first").copy()
    movements_clean = movements_raw.drop_duplicates().copy()

    merged = pd.merge(movements_clean, catalog_clean, on="sku_id", how="left")
    audit["merged_rows"] = int(len(merged))
    return merged, audit


def clean_and_engineer_inventory(
    merged_df: pd.DataFrame,
    shocks: list[dict],
    audit: dict,
) -> tuple[pd.DataFrame, dict]:
    """Clean invalid/missing values, compute rolling/lag metrics, DOS, ROP, and shock exposure."""
    df = (
        merged_df.assign(
            movement_date=lambda d: pd.to_datetime(d["movement_date"]),
            units_sold=lambda d: d["units_sold"].where(d["units_sold"] >= 0, np.nan),
            on_hand_qty=lambda d: d["on_hand_qty"].where(d["on_hand_qty"] >= 0, np.nan),
            inbound_qty=lambda d: d["inbound_qty"].where(d["inbound_qty"] >= 0, np.nan),
        )
        .sort_values(["sku_id", "movement_date"])
        .reset_index(drop=True)
    )

    df["units_sold"] = (
        df["units_sold"]
        .fillna(df.groupby("sku_id")["units_sold"].transform("median"))
        .fillna(0.0)
        .round(1)
    )
    df["on_hand_qty"] = (
        df["on_hand_qty"]
        .fillna(df.groupby("sku_id")["on_hand_qty"].transform("median"))
        .fillna(0.0)
        .round(1)
    )
    df["inbound_qty"] = df["inbound_qty"].fillna(0.0).round(1)

    g = df.groupby("sku_id")
    df["prev_day_sold"] = g["units_sold"].shift(1).fillna(df["units_sold"])
    df["demand_7d_avg"] = g["units_sold"].transform(lambda s: s.rolling(7, min_periods=1).mean()).round(2)
    df["demand_7d_std"] = g["units_sold"].transform(lambda s: s.rolling(7, min_periods=1).std().fillna(0.0)).round(2)
    df["cum_units_sold"] = g["units_sold"].cumsum().round(1)

    df = df.assign(
        days_of_supply=lambda d: np.where(
            d["demand_7d_avg"] > 0,
            (d["on_hand_qty"] / d["demand_7d_avg"]).round(2),
            0.0,
        ),
        reorder_point=lambda d: (d["demand_7d_avg"] * d["lead_time_days"] + d["safety_stock_target"]).round(1),
        inventory_value=lambda d: (d["on_hand_qty"] * d["unit_cost"]).round(2),
    )
    df["reorder_alert"] = (df["on_hand_qty"] <= df["reorder_point"]).astype(int)

    for sc in shocks:
        col_name = "shortfall_" + sc["scenario_name"].lower().replace(" ", "_")
        stressed_demand = df["demand_7d_avg"] * sc["demand_mult"]
        stressed_lt = df["lead_time_days"] + sc["lead_time_add_days"]
        needed_qty = stressed_demand * stressed_lt + df["safety_stock_target"]
        shortfall_units = np.maximum(0.0, needed_qty - df["on_hand_qty"])
        df[col_name] = (shortfall_units * df["unit_cost"]).round(2)

    audit["clean_rows"] = int(len(df))
    audit["remaining_nans"] = int(df.isna().sum().sum())
    return df, audit
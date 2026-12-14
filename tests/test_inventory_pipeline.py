from pathlib import Path
from src.data_ingest import (
    audit_and_merge_sources,
    clean_and_engineer_inventory,
    load_multi_source_raw,
    prepare_sample_sources,
)
from src.inventory_metrics import summarize_inventory_kpis


def test_end_to_end_pipeline(tmp_path: Path):
    paths = prepare_sample_sources(tmp_path, seed=404)
    catalog_raw, movements_raw, shocks = load_multi_source_raw(paths)
    merged, audit = audit_and_merge_sources(catalog_raw, movements_raw)
    clean_df, audit = clean_and_engineer_inventory(merged, shocks, audit)

    assert len(clean_df) > 0
    assert audit["remaining_nans"] == 0
    assert (clean_df["on_hand_qty"] >= 0).all()
    assert (clean_df["units_sold"] >= 0).all()

    kpis = summarize_inventory_kpis(clean_df, shocks)
    assert kpis["unique_skus"] == 24
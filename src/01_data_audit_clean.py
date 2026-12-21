"""
src/01_data_audit_clean.py — Zippto Night Owl Data Quality Audit & Cleaning (M1)
Reproduces the exact cleaning funnel from raw orders.csv to cleaned delivered orders
and optionally exports cleaned CSVs to data/processed/.
"""

from pathlib import Path
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
OUT_DIR = DATA_DIR / "processed"


def main(save_outputs: bool = False):
    orders = pd.read_csv(DATA_DIR / "orders.csv")
    raw_n = len(orders)

    # 1. Timestamp audit & UTC -> IST (+05:30) conversion
    utc_mask = orders["created_at"].astype(str).str.endswith("Z")
    n_utc = int(utc_mask.sum())
    ts_utc = (
        pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True)
        .dt.tz_convert("Asia/Kolkata")
        .dt.tz_localize(None)
    )
    ts_ist = pd.to_datetime(orders.loc[~utc_mask, "created_at"])
    orders["created_at_ist"] = pd.NaT
    orders.loc[utc_mask, "created_at_ist"] = ts_utc
    orders.loc[~utc_mask, "created_at_ist"] = ts_ist

    # 2. City name normalization
    canonical = {"Bengaluru", "Mumbai", "Gurugram", "Hyderabad"}
    n_nonstd_cities = int((~orders["city"].isin(canonical)).sum())
    city_map = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    }
    orders["city_clean"] = (
        orders["city"].astype(str).str.strip().str.lower().map(city_map)
    )
    n_unmapped = int(orders["city_clean"].isna().sum())

    # 3. Deduplicate on (order_id, status)
    orders_dedup = orders.drop_duplicates(
        subset=["order_id", "status"], keep="first"
    ).copy()
    dedup_n = len(orders_dedup)
    n_dups = raw_n - dedup_n

    # 4. Remove test orders (is_test == True)
    orders_notest = orders_dedup[~orders_dedup["is_test"]].copy()
    notest_n = len(orders_notest)
    n_test = dedup_n - notest_n

    # 5. Separate REFUNDED rows & strip '-R' suffix to match parent order_id
    refunds = orders_notest[orders_notest["status"] == "REFUNDED"].copy()
    refunds["parent_order_id"] = (
        refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    )
    refund_by_order = (
        refunds.groupby("parent_order_id")["gmv"].sum().rename("refund_gmv")
    )
    n_refund_rows = len(refunds)
    non_refund_n = notest_n - n_refund_rows

    # 6. Exclude CANCELLED rows -> final DELIVERED table
    n_cancelled = int((orders_notest["status"] == "CANCELLED").sum())
    delivered = orders_notest[orders_notest["status"] == "DELIVERED"].copy()
    delivered = delivered.merge(
        refund_by_order, left_on="order_id", right_index=True, how="left"
    )
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
    delivered["net_gmv"] = delivered["gmv"] + delivered["refund_gmv"]
    delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]
    delivered["date_ist"] = delivered["created_at_ist"].dt.normalize()
    delivered["hour_ist"] = delivered["created_at_ist"].dt.hour
    delivered["is_night"] = delivered["hour_ist"].between(0, 3)
    delivered["since_launch"] = delivered["created_at_ist"] >= pd.Timestamp("2026-09-28 00:00:00")
    delivered["week"] = (
        (delivered["created_at_ist"] - pd.Timestamp("2026-08-03 00:00:00")).dt.days // 7
    ) + 1

    matched_refunds = int((delivered["refund_gmv"] < 0).sum())

    # 7. Print M1 Audit Summary
    print("=== M1 DATA QUALITY AUDIT & CLEANING FUNNEL ===")
    print(f"Raw rows ingested:              {raw_n:,}")
    print(f"UTC timestamps converted:       {n_utc:,} -> 0")
    print(f"Non-standard cities fixed:      {n_nonstd_cities:,} -> {n_unmapped}")
    print(f"After deduplication (-{n_dups:,}):   {dedup_n:,}")
    print(f"After test removal (-{n_test:,}):      {notest_n:,}")
    print(f"After refund split (-{n_refund_rows:,}):  {non_refund_n:,}")
    print(f"After cancel excl. (-{n_cancelled:,}):  {len(delivered):,}")
    print(f"Delivered since launch:         {int(delivered['since_launch'].sum()):,}")
    print(f"Night orders since launch:      {int((delivered['since_launch'] & delivered['is_night']).sum()):,}")
    print(f"Refunds matched (-R stripped):  {matched_refunds:,} / {n_refund_rows:,}")

    if save_outputs:
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        delivered.to_csv(OUT_DIR / "orders_clean.csv", index=False)
        refunds.to_csv(OUT_DIR / "refunds_clean.csv", index=False)
        print(f"\nSaved cleaned outputs to: {OUT_DIR}")


if __name__ == "__main__":
    main(save_outputs=False)

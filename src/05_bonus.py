"""
src/05_bonus.py — Zippto Night Owl Bonus Analysis
Reproduces:
  1. Observational Daytime Halo DiD (Night users vs. Other users, Pre vs. Post)
  2. 4-Week Night Demand Forecast (Linear Trend Weeks 9–16 -> 17–20) + Flat Scenario
  3. Store Consolidation Savings (Hyderabad & Gurugram, 4 -> 2 stores/city)
"""

from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


def load_delivered():
    orders = pd.read_csv(DATA_DIR / "orders.csv")
    utc_mask = orders["created_at"].astype(str).str.endswith("Z")
    ts_utc = pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    ts_ist = pd.to_datetime(orders.loc[~utc_mask, "created_at"])
    orders["created_at_ist"] = pd.NaT
    orders.loc[utc_mask, "created_at_ist"] = ts_utc
    orders.loc[~utc_mask, "created_at_ist"] = ts_ist

    clean = orders.drop_duplicates(subset=["order_id", "status"], keep="first")
    clean = clean[(~clean["is_test"]) & (clean["status"] == "DELIVERED")].copy()
    clean["hour_ist"] = clean["created_at_ist"].dt.hour
    clean["is_night"] = clean["hour_ist"].between(0, 3)
    clean["since_launch"] = clean["created_at_ist"] >= pd.Timestamp("2026-09-28 00:00:00")
    clean["week"] = ((clean["created_at_ist"] - pd.Timestamp("2026-08-03 00:00:00")).dt.days // 7) + 1
    return clean


def main():
    df = load_delivered()
    all_users = pd.read_csv(DATA_DIR / "customers.csv")[["customer_id"]].drop_duplicates()  # all 42,000 customers

    # 1. Daytime Halo DiD
    night_users = set(df[df["since_launch"] & df["is_night"]]["customer_id"].unique())
    all_users["is_night_user"] = all_users["customer_id"].isin(night_users)

    pre_day = df[(~df["since_launch"]) & (~df["is_night"])].groupby("customer_id").agg(
        pre_day_orders=("order_id", "count"), pre_day_gmv=("gmv", "sum")
    )
    post_day = df[df["since_launch"] & (~df["is_night"])].groupby("customer_id").agg(
        post_day_orders=("order_id", "count"), post_day_gmv=("gmv", "sum")
    )
    u = all_users.merge(pre_day, on="customer_id", how="left").merge(post_day, on="customer_id", how="left").fillna(0)
    u["d_orders"] = u["post_day_orders"] - u["pre_day_orders"]
    u["d_gmv"] = u["post_day_gmv"] - u["pre_day_gmv"]

    nu = u[u["is_night_user"]]
    ou = u[~u["is_night_user"]]
    did_ord = nu["d_orders"].mean() - ou["d_orders"].mean()
    did_gmv = nu["d_gmv"].mean() - ou["d_gmv"].mean()
    t_ord, p_ord = stats.ttest_ind(nu["d_orders"], ou["d_orders"], equal_var=False)
    t_gmv, p_gmv = stats.ttest_ind(nu["d_gmv"], ou["d_gmv"], equal_var=False)

    se_ord = np.sqrt(nu["d_orders"].var(ddof=1) / len(nu) + ou["d_orders"].var(ddof=1) / len(ou))
    ci_lo, ci_hi = did_ord - 1.96 * se_ord, did_ord + 1.96 * se_ord

    print("=== 1. OBSERVATIONAL DAYTIME HALO (DiD) ===")
    print(f"Night users  (n={len(nu):,}): pre={nu['pre_day_orders'].mean():.4f}, post={nu['post_day_orders'].mean():.4f}, delta={nu['d_orders'].mean():+.4f}")
    print(f"Other users  (n={len(ou):,}): pre={ou['pre_day_orders'].mean():.4f}, post={ou['post_day_orders'].mean():.4f}, delta={ou['d_orders'].mean():+.4f}")
    print(f"DiD orders/user: {did_ord:+.4f} (95% CI: [{ci_lo:+.4f}, {ci_hi:+.4f}], p={p_ord:.4f})")
    print(f"DiD GMV/user:    INR {did_gmv:+.2f} (p={p_gmv:.4f})")

    # 2. 4-Week Linear Demand Forecast (Weeks 9–16 -> 17–20)
    wk = df[df["since_launch"] & df["is_night"]].groupby("week")["order_id"].count().reset_index()
    x = wk["week"].values.astype(float)
    y = wk["order_id"].values.astype(float)
    slope, intercept, r_val, _, _ = stats.linregress(x, y)
    r2 = r_val ** 2

    y_hat = intercept + slope * x
    resid_std = np.sqrt(np.sum((y - y_hat) ** 2) / (len(x) - 2))
    x_bar = x.mean()
    sxx = np.sum((x - x_bar) ** 2)
    t_crit = stats.t.ppf(0.975, df=len(x) - 2)

    print(f"\n=== 2. 4-WEEK NIGHT DEMAND FORECAST (R^2 = {r2:.3f}) ===")
    for fw in [17, 18, 19, 20]:
        pred = intercept + slope * fw
        se_pred = resid_std * np.sqrt(1 + 1 / len(x) + ((fw - x_bar) ** 2) / sxx)
        print(f"Week {fw}: {pred:,.0f} orders [{pred - t_crit * se_pred:,.0f}, {pred + t_crit * se_pred:,.0f}]")

    flat_avg = wk[wk["week"].between(12, 16)]["order_id"].mean()
    print(f"Flat scenario (Weeks 12–16 avg): {flat_avg:,.0f} orders/week (assumes free-delivery waiver stays)")

    # 3. Store Consolidation Savings
    savings = 4 * 56 * 2300
    print(f"\n=== 3. CONSOLIDATION SAVINGS (HYD & GGN: 4 -> 2 STORES/CITY) ===")
    print(f"Fixed cost saved (4 stores x 56 nights x INR 2,300): INR {savings:,.0f} (INR {savings/1e5:.2f}L)")


if __name__ == "__main__":
    main()

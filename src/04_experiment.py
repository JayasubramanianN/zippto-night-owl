"""
src/04_experiment.py — Zippto Night Owl Free-Delivery A/B Test Readout (M4)
Reproduces SRM, pre-launch balance, ITT Welch t-tests, weekly novelty decay,
and pooled Weeks 13–16 residual lift.
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib.pyplot as plt

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"


def welch_diff_ci(x, y, alpha=0.05):
    """Welch two-sample t-test and 95% CI for mean(x) - mean(y)."""
    x, y = np.asarray(x, dtype=float), np.asarray(y, dtype=float)
    nx, ny = len(x), len(y)
    mx, my = x.mean(), y.mean()
    vx, vy = x.var(ddof=1), y.var(ddof=1)
    se = np.sqrt(vx / nx + vy / ny)
    df = (vx / nx + vy / ny) ** 2 / ((vx / nx) ** 2 / (nx - 1) + (vy / ny) ** 2 / (ny - 1))
    t_stat, p_val = stats.ttest_ind(x, y, equal_var=False)
    t_crit = stats.t.ppf(1 - alpha / 2, df)
    diff = mx - my
    return mx, my, diff, diff - t_crit * se, diff + t_crit * se, t_stat, p_val


def load_clean():
    orders = pd.read_csv(DATA_DIR / "orders.csv")
    rider_cost = pd.read_csv(DATA_DIR / "cost_rider_by_hour.csv")
    exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")
    with open(DATA_DIR / "cost_sheet.json") as f:
        cs = json.load(f)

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

    clean = clean.merge(rider_cost.rename(columns={"hour": "hour_ist"}), on="hour_ist", how="left")
    clean["net_rev"] = cs["gross_margin_on_goods"] * (clean["gmv"] - clean["discount"]) + clean["delivery_fee"]
    clean["var_margin"] = clean["net_rev"] - clean["rider_cost_per_order"] - cs["packaging_cost_per_order"]
    return clean, exp


def main():
    delivered, exp = load_clean()
    exp_users = exp[["customer_id", "experiment_group"]].drop_duplicates().copy()

    # 1. SRM check
    grp_counts = exp_users["experiment_group"].value_counts()
    n_free = int(grp_counts["free_delivery"])
    n_ctrl = int(grp_counts["control"])
    chi2_srm, p_srm = stats.chisquare([n_free, n_ctrl])
    print("=== 1. SRM & PRE-LAUNCH BALANCE ===")
    print(f"SRM: free_delivery={n_free:,} ({100*n_free/(n_free+n_ctrl):.2f}%), "
          f"control={n_ctrl:,} ({100*n_ctrl/(n_free+n_ctrl):.2f}%) | chi2={chi2_srm:.4f}, p={p_srm:.4f}")

    # Pre-launch (Weeks 1–8) balance
    pre = delivered[~delivered["since_launch"]].groupby("customer_id").agg(
        pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum")
    )
    u_pre = exp_users.merge(pre, on="customer_id", how="left").fillna(0)
    f_pre, c_pre = u_pre[u_pre["experiment_group"] == "free_delivery"], u_pre[u_pre["experiment_group"] == "control"]
    for col, label in [("pre_orders", "Pre Orders/User"), ("pre_gmv", "Pre GMV/User")]:
        mx, my, diff, lo, hi, t, p = welch_diff_ci(f_pre[col], c_pre[col])
        print(f"{label:16s}: free={mx:.4f}, ctrl={my:.4f} | p={p:.4f}")

    # 2. ITT Analysis — Since Launch (Night Orders)
    night = delivered[delivered["since_launch"] & delivered["is_night"]].copy()
    night_u = night.groupby("customer_id").agg(
        n_orders=("order_id", "count"),
        gmv=("gmv", "sum"),
        var_margin=("var_margin", "sum"),
    )
    u = exp_users.merge(night_u, on="customer_id", how="left").fillna(0)
    u["converted"] = (u["n_orders"] >= 1).astype(float)

    uf = u[u["experiment_group"] == "free_delivery"]
    uc = u[u["experiment_group"] == "control"]

    print("\n=== 2. ITT IMPACT (SINCE LAUNCH, NIGHT ORDERS) ===")
    for col, label in [
        ("converted", "Night Conversion"),
        ("n_orders", "Night Orders / User"),
        ("gmv", "Night GMV / User"),
        ("var_margin", "Var Margin / User"),
    ]:
        mx, my, diff, lo, hi, t, p = welch_diff_ci(uf[col], uc[col])
        lift = 100.0 * (mx - my) / my
        print(f"{label:20s}: free={mx:8.4f} | ctrl={my:8.4f} | diff={diff:+8.4f} [{lo:+.4f}, {hi:+.4f}] | lift={lift:+6.2f}% | p={p:.3e}")

    # Order-level AOV & Variable Margin / Order
    night_exp = night.merge(exp_users, on="customer_id", how="inner")
    of = night_exp[night_exp["experiment_group"] == "free_delivery"]
    oc = night_exp[night_exp["experiment_group"] == "control"]
    for col, label in [("gmv", "Night AOV / Order"), ("var_margin", "Var Margin / Order")]:
        mx, my, diff, lo, hi, t, p = welch_diff_ci(of[col], oc[col])
        lift = 100.0 * (mx - my) / my
        print(f"{label:20s}: free={mx:8.2f} | ctrl={my:8.2f} | diff={diff:+8.2f} [{lo:+.2f}, {hi:+.2f}] | lift={lift:+6.2f}% | p={p:.3e}")

    # 3. Weekly Novelty Decay (Weeks 9–16)
    print("\n=== 3. WEEKLY NOVELTY EFFECT (WEEKS 9–16) ===")
    wk = night_exp.groupby(["week", "experiment_group"])["order_id"].count().unstack(fill_value=0)
    wk["free_opu"] = wk["free_delivery"] / n_free
    wk["ctrl_opu"] = wk["control"] / n_ctrl
    wk["lift_pct"] = 100.0 * (wk["free_opu"] - wk["ctrl_opu"]) / wk["ctrl_opu"]
    for w, r in wk.iterrows():
        print(f"Week {int(w):2d} | free={int(r['free_delivery']):,} ({r['free_opu']:.4f}) | ctrl={int(r['control']):,} ({r['ctrl_opu']:.4f}) | lift={r['lift_pct']:+6.2f}%")

    # Pooled Weeks 13–16 residual lift
    late = night_exp[night_exp["week"].between(13, 16)].groupby("customer_id")["order_id"].count()
    ul = exp_users.merge(late.rename("late_orders"), on="customer_id", how="left").fillna(0)
    mx, my, diff, lo, hi, t, p = welch_diff_ci(
        ul[ul["experiment_group"] == "free_delivery"]["late_orders"],
        ul[ul["experiment_group"] == "control"]["late_orders"],
    )
    print(f"\nWeeks 13–16 pooled lift: {100*(mx-my)/my:+.2f}% (95% CI: [{100*lo/my:+.2f}%, {100*hi/my:+.2f}%], p={p:.4f})")

    # Plot novelty effect
    fig, ax = plt.subplots(figsize=(8, 4))
    colors = ["#10B981" if v > 0 else "#EF4444" for v in wk["lift_pct"]]
    ax.bar(wk.index, wk["lift_pct"], color=colors)
    ax.axhline(0, color="#64748B", linewidth=1)
    ax.set_title("Zippto Night Owl: Weekly Free-Delivery Lift Decay (Weeks 9–16)")
    ax.set_xlabel("Week (9 = Launch)")
    ax.set_ylabel("% Lift in Night Orders / Assigned User")
    for w, v in zip(wk.index, wk["lift_pct"]):
        ax.text(w, v + (1 if v >= 0 else -2.5), f"{v:+.1f}%", ha="center", fontsize=8.5)
    plt.tight_layout()
    plt.savefig(ROOT_DIR / "src" / "m4_novelty_effect.png", dpi=150)
    print("\nSaved chart: src/m4_novelty_effect.png")


if __name__ == "__main__":
    main()

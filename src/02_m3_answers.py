"""
src/02_m3_answers.py — Zippto Night Owl M3: the 12 business questions (DuckDB SQL).
Builds the cleaned tables used by the M3 report, then runs Q1–Q12 in the order of questions.md.
"""
import json
from pathlib import Path
import duckdb
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
CITY_MAP = {"bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
            "mumbai": "Mumbai", "bombay": "Mumbai", "gurugram": "Gurugram",
            "gurgaon": "Gurugram", "hyderabad": "Hyderabad", "hyd": "Hyderabad"}


def build_tables(con):
    raw = pd.read_csv(DATA_DIR / "orders.csv")
    con.register("orders_raw", raw)

    o = raw.copy()
    utc = o["created_at"].astype(str).str.endswith("Z")
    ist = pd.Series(pd.NaT, index=o.index, dtype="datetime64[ns]")
    ist[utc] = (pd.to_datetime(o.loc[utc, "created_at"], utc=True)
                .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None))
    ist[~utc] = pd.to_datetime(o.loc[~utc, "created_at"])
    o["created_at_ist"] = ist
    o["city"] = o["city"].astype(str).str.strip().str.lower().map(CITY_MAP)
    o["is_night"] = o["created_at_ist"].dt.hour < 4
    o = o.drop_duplicates(subset=["order_id", "status"], keep="first")
    o = o[~o["is_test"]]

    refunds = o[o["status"] == "REFUNDED"].copy()
    refunds["order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
    refunds["refund_amt"] = -refunds["gmv"]          # positive amount refunded
    con.register("refunds_clean", refunds[["order_id", "refund_amt"]]
                 .groupby("order_id", as_index=False).sum())
    con.register("orders_clean", o[o["status"] == "DELIVERED"].copy())

    for name, f in [("stores", "stores"), ("cost_rider_by_hour", "cost_rider_by_hour"),
                    ("experiment_assignment", "experiment_assignment")]:
        con.register(name, pd.read_csv(DATA_DIR / f"{f}.csv"))


LAUNCH = "'2026-09-28 00:00:00'"
QUERIES = {
 "Q1 Delivered orders after cleaning (all 16 weeks)":
  "SELECT COUNT(*) AS delivered_orders FROM orders_clean",
 "Q2 Net GMV by city since launch, ranked": f"""
  SELECT o.city, ROUND(SUM(o.gmv - COALESCE(r.refund_amt, 0)), 2) AS net_gmv,
         RANK() OVER (ORDER BY SUM(o.gmv - COALESCE(r.refund_amt, 0)) DESC) AS rnk
  FROM orders_clean o LEFT JOIN refunds_clean r ON o.order_id = r.order_id
  WHERE o.created_at_ist >= {LAUNCH} GROUP BY o.city ORDER BY rnk""",
 "Q3 Night share of orders since launch (%)": f"""
  SELECT ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
  FROM orders_clean WHERE created_at_ist >= {LAUNCH}""",
 "Q4 AOV (GMV) night vs day": f"""
  SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band, ROUND(AVG(gmv), 2) AS aov
  FROM orders_clean WHERE created_at_ist >= {LAUNCH} GROUP BY 1""",
 "Q5 On-time % night vs day": f"""
  SELECT CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS band,
         ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
  FROM orders_clean WHERE created_at_ist >= {LAUNCH} GROUP BY 1""",
 "Q6 Contribution margin per order, night vs day": f"""
  WITH base AS (
    SELECT o.is_night,
           SUM(0.22*(o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0) AS var_margin,
           COUNT(*) AS orders
    FROM orders_clean o JOIN cost_rider_by_hour c ON EXTRACT(HOUR FROM o.created_at_ist) = c.hour
    WHERE o.created_at_ist >= {LAUNCH} GROUP BY 1),
  fixed_cost AS (SELECT COUNT(*) * 56 * 2300.0 AS night_store_cost FROM stores WHERE night_enabled = TRUE)
  SELECT b.is_night,
         ROUND((b.var_margin - CASE WHEN b.is_night THEN f.night_store_cost ELSE 0 END) / b.orders, 2) AS cm_per_order
  FROM base b CROSS JOIN fixed_cost f""",
 "Q7 City with most negative night CM per order": f"""
  WITH city_var AS (
    SELECT o.city, COUNT(*) AS orders,
           SUM(0.22*(o.gmv - o.discount) + o.delivery_fee - c.rider_cost_per_order - 7.0) AS var_margin
    FROM orders_clean o JOIN cost_rider_by_hour c ON EXTRACT(HOUR FROM o.created_at_ist) = c.hour
    WHERE o.created_at_ist >= {LAUNCH} AND o.is_night GROUP BY o.city),
  city_fix AS (SELECT city, COUNT(*) * 56 * 2300.0 AS fix_cost FROM stores WHERE night_enabled = TRUE GROUP BY city)
  SELECT v.city, ROUND((v.var_margin - f.fix_cost) / v.orders, 2) AS cm_per_order
  FROM city_var v JOIN city_fix f ON v.city = f.city ORDER BY cm_per_order ASC LIMIT 1""",
 "Q8 Night repeat rate (>=2 night orders / >=1)": f"""
  WITH cust AS (SELECT customer_id, COUNT(*) AS n_orders FROM orders_clean
                WHERE created_at_ist >= {LAUNCH} AND is_night GROUP BY customer_id)
  SELECT ROUND(100.0 * SUM(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS repeat_rate_pct,
         SUM(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END) AS repeaters, COUNT(*) AS night_customers
  FROM cust""",
 "Q9 Refund rate (% of GMV) night vs day": f"""
  SELECT CASE WHEN o.is_night THEN 'Night' ELSE 'Day' END AS band,
         ROUND(100.0 * SUM(COALESCE(r.refund_amt, 0)) / SUM(o.gmv), 2) AS refund_rate_pct
  FROM orders_clean o LEFT JOIN refunds_clean r ON o.order_id = r.order_id
  WHERE o.created_at_ist >= {LAUNCH} GROUP BY 1""",
 "Q10 Duplicate order rows removed":
  "SELECT COUNT(*) - COUNT(DISTINCT (order_id, status)) AS duplicate_rows_removed FROM orders_raw",
 "Q11 Raw rows with UTC timestamps":
  "SELECT COUNT(*) AS utc_rows FROM orders_raw WHERE created_at LIKE '%Z'",
 "Q12 Experiment: night orders per assigned user and % lift": f"""
  WITH grp AS (
    SELECT e.experiment_group, COUNT(DISTINCT e.customer_id) AS users, COUNT(o.order_id) AS night_orders,
           1.0 * COUNT(o.order_id) / COUNT(DISTINCT e.customer_id) AS orders_per_user
    FROM experiment_assignment e
    LEFT JOIN orders_clean o ON e.customer_id = o.customer_id
         AND o.created_at_ist >= {LAUNCH} AND o.is_night
    GROUP BY e.experiment_group)
  SELECT g.experiment_group, g.users, g.night_orders, ROUND(g.orders_per_user, 4) AS orders_per_user,
         ROUND(100.0 * (g.orders_per_user - c.orders_per_user) / c.orders_per_user, 2) AS lift_pct
  FROM grp g CROSS JOIN (SELECT orders_per_user FROM grp WHERE experiment_group = 'control') c""",
}


def main():
    con = duckdb.connect()
    build_tables(con)
    for name, sql in QUERIES.items():
        print(f"\n--- {name} ---")
        print(con.execute(sql).fetchdf().to_string(index=False))


if __name__ == "__main__":
    main()

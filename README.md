# 🌙 Zippto Night Owl Analytics (India AI Open — Round 2, Data Analyst Track)

[![Live Dashboard](https://img.shields.io/badge/Streamlit-Live%20Dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://zippto-night-owl-cxaw9rur44jxkwxzmwmcvb.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)

Data quality audit, unit economics, free-delivery A/B test readout, CFO memo, bonus analyses and an interactive dashboard for **Zippto Night Owl** (00:00–04:00 IST delivery in Bengaluru, Mumbai, Gurugram and Hyderabad).

**Live dashboard:** https://zippto-night-owl-cxaw9rur44jxkwxzmwmcvb.streamlit.app/
*(Free Streamlit apps sleep when idle. If you see a "wake up" button, click it and wait a minute.)*

---

## Summary

1. **Keep** night delivery in **Bengaluru** (-₹1.77/order) and **Mumbai** (-₹9.41/order), which are near break-even.
2. **Consolidate** night dark stores in **Hyderabad** (-₹52.14/order) and **Gurugram** (-₹50.65/order) from 4 to 2 per city. This saves ₹5.15L per 8-week cycle and cuts the night loss from ₹6.32L to about ₹1.16L, *if no orders are lost*.
3. **End** the blanket free-delivery waiver. It cut variable margin by ₹24.73 per order and the lift in orders was fading.

---

## Key results (since launch: 28 Sep 2026, 00:00 IST, 56 nights)

| Metric | Night (00:00–04:00 IST) | Day |
| :--- | :---: | :---: |
| Delivered orders | 29,343 (16.89%) | 144,383 |
| AOV (GMV) | ₹475.08 | ₹575.30 |
| On-time delivery | 80.31% | 66.58% |
| Refund rate (% of GMV) | 2.72% | 1.81% |
| Contribution margin / order | **-₹21.52** (includes ₹2,300 per store-night, empty store-nights too) | ₹97.17 |
| Night repeat rate (≥2 night orders) | 85.72% (7,687 / 8,968) | — |

**Cleaning funnel:** 340,249 raw rows → 336,547 (−3,702 duplicates) → 335,647 (−900 test orders) → 325,642 (−10,005 refund rows) → **316,981 delivered** (−8,661 cancelled). Other issues fixed: 102,224 UTC timestamps converted to IST and 102,359 non-standard city spellings.

### Free-delivery experiment (intent-to-treat, n = 42,000)
- **Randomisation:** passed SRM (χ² = 0.9147, p = 0.3389) and pre-launch balance (orders/user p = 0.8257, GMV/user p = 0.5337).
- **Night orders per assigned user:** 0.7467 vs 0.6501, a **+14.85%** lift (p = 1.66e-10).
- **Lift fades unevenly:** +36.57% in Week 9, but **Weeks 13–16 still average +7.46%** (95% CI +2.44% to +12.48%). Week 16 alone is −0.03%.
- **No significant effect** on conversion (p = 0.377) or AOV (p = 0.707).
- **Margin:** −₹24.73 per order (−39.89%) and −₹12.48 per assigned user (−30.96%).

### Bonus
- **Daytime halo:** no statistically significant effect. The difference-in-differences is −0.053 day orders per user (95% CI −0.114 to +0.008), and a small daytime decline cannot be ruled out. *Caveat:* "night users" are defined by post-launch behaviour, so this is observational.
- **4-week night demand forecast (Weeks 17–20):** linear trend 3,436 → 3,281 orders per week (R² = 0.705). A flat scenario (Weeks 12–16 average) gives about 3,568. Both assume the free-delivery waiver stays.
- **Ask the Data:** a chat tab in the dashboard (rule-based, no API key).

---

## Repository structure

```text
zippto-night-owl/
├── app/
│   └── streamlit_app.py                 # M5 dashboard + Ask the Data chat
├── data/                                # raw v1.1 files (orders, customers, stores, riders, ...)
├── reports/
│   ├── Zippto_Night_Owl_M1_to_M3_Report.pdf   # M1 audit, M2 unit economics, M3 answers + SQL
│   ├── M4_Experiment_Readout.pdf
│   ├── M6_CFO_Memo.pdf
│   ├── M7_AI_Judgment.pdf
│   └── Zippto_Night_Owl_Bonus_Analysis_Report.pdf
├── src/
│   ├── 01_data_audit_clean.py           # M1: cleaning funnel (340,249 → 316,981)
│   ├── 02_m3_answers.py                 # M3: DuckDB SQL for the 12 questions
│   ├── 04_experiment.py                 # M4: SRM, balance, ITT tests, novelty decay
│   ├── 05_bonus.py                      # Bonus: halo DiD, forecast, consolidation savings
│   └── m4_novelty_effect.png
├── requirements.txt
└── README.md
```

## Run it

```bash
pip install -r requirements.txt            # add duckdb if it is not listed

python src/01_data_audit_clean.py          # M1 funnel
python src/02_m3_answers.py                # prints the answers to the 12 questions
python src/04_experiment.py                # M4 tables + chart
python src/05_bonus.py                     # bonus analyses

streamlit run app/streamlit_app.py         # dashboard
```

Scripts read from `data/` and need no setup beyond the install.

## Method notes

- **Night** = 00:00–03:59 IST; **since launch** = on or after 2026-09-28 00:00 IST. UTC rows (those ending in `Z`) are converted to IST before either is applied.
- **Duplicates:** removed on `(order_id, status)`. **Refunds:** negative rows are linked to their order by removing the `-R` suffix.
- **Margin:** net revenue = 22% × (GMV − discount) + delivery fee. Costs are the rider cost per order by hour, ₹7 packaging, and ₹2,300 per night-enabled store per night (16 stores × 56 nights = ₹20.61L), including store-nights with no orders. The dashboard spreads each store-night's cost across its orders.
- **Experiment:** all metrics are per *assigned* user, so users who never ordered at night are included.

## Dashboard

Filter by city, hour band, week and experiment group. Tabs: city and hour economics, experiment and novelty decay, a data drill-down by city and store, and Ask the Data.

*Author: Jayasubramanian N*

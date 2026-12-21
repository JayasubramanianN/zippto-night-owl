# 🌙 Zippto Night Owl Analytics (India AI Open — Round 2)

[![Live Dashboard](https://img.shields.io/badge/Streamlit-Live%20Dashboard-FF4B4B?logo=streamlit&logoColor=white)](https://zippto-night-owl-cxaw9rur44jxkwxzmwmcvb.streamlit.app/)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)

End-to-end data quality audit, unit economics waterfall, free-delivery A/B test readout, executive CFO memorandum, and interactive Streamlit dashboard evaluating **Zippto Night Owl** (00:00–04:00 IST delivery across Bengaluru, Mumbai, Gurugram, and Hyderabad).

---

## Executive Decision
1. **Keep** midnight-to-4 AM delivery active in **Bengaluru** (`-₹1.77/order`) and **Mumbai** (`-₹9.41/order`), which are near break-even.
2. **Consolidate** night-enabled dark stores in **Hyderabad** (`-₹52.14/order`) and **Gurugram** (`-₹50.65/order`) from **4 to 2 stores per city**, saving **₹5.15L per 8-week cycle** and reducing the night loss from **₹6.32L to ~₹1.16L** (*if no orders are lost*).
3. **End** the blanket free-delivery waiver immediately; test targeted minimum-order thresholds (e.g., **₹599+ AOV**) only after unit economics stabilize.

---

## Key Verified Metrics (Weeks 9–16, Since Launch)

| Metric | Night (00:00–04:00 IST) | Day (04:00–24:00 IST) |
| :--- | :---: | :---: |
| Delivered Orders | **29,343** | **144,383** |
| On-Time Delivery % | **80.31%** | **66.58%** |
| Refund Rate (% of GMV) | **2.72%** | **1.81%** |
| Contribution Margin / Order | **-₹21.52** *(incl. ₹2,300/store-night fixed cost)* | Variable-margin positive |
| Repeat Customer Rate (≥2 orders) | **85.72%** *(7,687 / 8,968)* | — |

### Free-Delivery A/B Test (ITT, n = 42,000)
- **Randomization:** Passed SRM (`χ² = 0.9147, p = 0.3389`) and pre-launch balance (orders/user `p = 0.8257`; GMV/user `p = 0.5337`).
- **Volume Lift:** **+14.85%** pooled (`0.7467` vs. `0.6501` night orders/user, `p = 1.66e-10`). Lift faded unevenly from **+36.57% (Week 9)** to **-0.03% (Week 16)**, with **Weeks 13–16 averaging +7.46% (95% CI: +2.44% to +12.48%, p = 0.0036)**.
- **Margin Impact:** **-₹24.73/order (-39.89%)** and **-₹12.48/user (-30.96%)**; no significant lift in conversion (`p = 0.3773`) or AOV (`p = 0.7072`).

---

## Repository Structure

```text
zippto-night-owl/
├── app/
│   └── streamlit_app.py              # Live interactive dashboard + Ask the Data chat
├── reports/
│   ├── Zippto_Night_Owl_M1_to_M3_Report.pdf
│   ├── M4_Experiment_Readout.pdf
│   ├── M6_CFO_Memo.pdf
│   └── M7_AI_Judgment.pdf
├── src/
│   ├── 01_data_audit_clean.py        # M1 audit funnel (340,249 → 316,981 delivered)
│   ├── 04_experiment.py              # M4 SRM, balance, ITT tests, novelty decay chart
│   └── m4_novelty_effect.png
├── requirements.txt
└── README.md

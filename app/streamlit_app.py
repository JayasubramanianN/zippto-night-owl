"""
app/streamlit_app.py — Zippto Night Owl Analytics Dashboard (M5 + Bonus Ask the Data)
Executive dark-mode UI with custom KPI cards, color-coded margin signals,
per-order night fixed-cost allocation, city P&L, novelty decay, and Ask the Data chat.
"""

import json
from pathlib import Path
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl | Analytics",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .hero-banner {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 55%, #1E1B4B 100%);
        border: 1px solid #334155;
        border-radius: 14px;
        padding: 1.25rem 1.6rem;
        margin-bottom: 1.2rem;
    }
    .hero-title { font-size: 1.85rem; font-weight: 800; color: #F8FAFC; margin: 0; letter-spacing: -0.02em; }
    .hero-sub { font-size: 0.92rem; color: #94A3B8; margin-top: 0.25rem; }
    .kpi-card {
        background: linear-gradient(180deg, #1E293B 0%, #0F172A 100%);
        border: 1px solid #334155; border-top: 3px solid #6366F1;
        border-radius: 12px; padding: 0.95rem 1.1rem; margin-bottom: 0.8rem;
    }
    .kpi-card.pos { border-top-color: #10B981; }
    .kpi-card.neg { border-top-color: #EF4444; }
    .kpi-card.amber { border-top-color: #F59E0B; }
    .kpi-label { font-size: 0.75rem; text-transform: uppercase; letter-spacing: 0.06em; color: #94A3B8; font-weight: 600; margin-bottom: 0.25rem; }
    .kpi-value { font-size: 1.55rem; font-weight: 700; color: #F8FAFC; line-height: 1.15; }
    .kpi-sub { font-size: 0.76rem; color: #64748B; margin-top: 0.25rem; }
    .val-pos { color: #34D399 !important; }
    .val-neg { color: #F87171 !important; }
    .stTabs [data-baseweb="tab-list"] { gap: 0.5rem; }
    .stTabs [data-baseweb="tab"] {
        background-color: #1E293B; border-radius: 8px 8px 0 0; padding: 0.5rem 1.1rem;
        border: 1px solid #334155; border-bottom: none; color: #CBD5E1; font-weight: 600;
    }
    .stTabs [aria-selected="true"] { background-color: #312E81 !important; color: #FFFFFF !important; border-color: #6366F1 !important; }
    </style>
    """,
    unsafe_allow_html=True,
)


def style_fig(fig, height=350):
    fig.update_layout(
        template="plotly_dark", height=height,
        paper_bgcolor="rgba(15,23,42,0.0)", plot_bgcolor="rgba(30,41,59,0.35)",
        font=dict(family="Inter, sans-serif", color="#E2E8F0", size=12),
        title_font=dict(size=15, color="#F8FAFC"),
        margin=dict(l=16, r=16, t=48, b=16),
        legend=dict(orientation="h", yanchor="bottom", y=1.08, xanchor="right", x=1),
        xaxis=dict(showgrid=False, linecolor="#334155"),
        yaxis=dict(gridcolor="rgba(148,163,184,0.15)", zerolinecolor="#475569"),
    )
    return fig


def kpi_card(label, value, sub, card_class="", val_class=""):
    return f"""
    <div class="kpi-card {card_class}">
        <div class="kpi-label">{label}</div>
        <div class="kpi-value {val_class}">{value}</div>
        <div class="kpi-sub">{sub}</div>
    </div>
    """


@st.cache_data
def load_data():
    APP_DIR = Path(__file__).resolve().parent
    ROOT_DIR = APP_DIR.parent
    # Automatically finds data/ from either root or app/
    if (ROOT_DIR / "data" / "orders.csv").exists():
        DATA_DIR = ROOT_DIR / "data"
    elif (APP_DIR / "data" / "orders.csv").exists():
        DATA_DIR = APP_DIR / "data"
    else:
        DATA_DIR = ROOT_DIR

    orders = pd.read_csv(DATA_DIR / "orders.csv")
    stores = pd.read_csv(DATA_DIR / "stores.csv")
    rider_cost = pd.read_csv(DATA_DIR / "cost_rider_by_hour.csv")
    exp = pd.read_csv(DATA_DIR / "experiment_assignment.csv")
    with open(DATA_DIR / "cost_sheet.json") as f:
        cost_sheet = json.load(f)

    utc_mask = orders["created_at"].astype(str).str.endswith("Z")
    city_map = {
        "bengaluru": "Bengaluru", "bangalore": "Bengaluru", "blr": "Bengaluru",
        "mumbai": "Mumbai", "bombay": "Mumbai",
        "gurugram": "Gurugram", "gurgaon": "Gurugram",
        "hyderabad": "Hyderabad", "hyd": "Hyderabad",
    }
    orders["city_clean"] = orders["city"].astype(str).str.strip().str.lower().map(city_map)

    ts_utc = pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True).dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
    ts_ist = pd.to_datetime(orders.loc[~utc_mask, "created_at"])
    orders["created_at_ist"] = pd.NaT
    orders.loc[utc_mask, "created_at_ist"] = ts_utc
    orders.loc[~utc_mask, "created_at_ist"] = ts_ist

    orders_dedup = orders.drop_duplicates(subset=["order_id", "status"], keep="first").copy()
    orders_clean = orders_dedup[~orders_dedup["is_test"]].copy()

    orders_clean["date_ist"] = orders_clean["created_at_ist"].dt.normalize()
    orders_clean["hour_ist"] = orders_clean["created_at_ist"].dt.hour
    orders_clean["hour_band"] = np.where(orders_clean["hour_ist"].between(0, 3), "Night (00-04 IST)", "Day (04-24 IST)")
    orders_clean["is_night"] = orders_clean["hour_ist"].between(0, 3)
    launch_dt = pd.Timestamp("2026-09-28 00:00:00")
    orders_clean["since_launch"] = orders_clean["created_at_ist"] >= launch_dt
    orders_clean["week"] = ((orders_clean["created_at_ist"] - pd.Timestamp("2026-08-03 00:00:00")).dt.days // 7) + 1

    refunds = orders_clean[orders_clean["status"] == "REFUNDED"].copy()
    refunds["parent_order_id"] = refunds["order_id"].astype(str).str.replace(r"-R$", "", regex=True)
    refund_by_order = refunds.groupby("parent_order_id")["gmv"].sum().rename("refund_gmv")

    delivered = orders_clean[orders_clean["status"] == "DELIVERED"].copy()
    delivered = delivered.merge(refund_by_order, left_on="order_id", right_index=True, how="left")
    delivered["refund_gmv"] = delivered["refund_gmv"].fillna(0.0)
    delivered["net_gmv"] = delivered["gmv"] + delivered["refund_gmv"]
    delivered["on_time"] = delivered["delivered_minutes"] <= delivered["promised_minutes"]
    delivered = delivered.merge(rider_cost.rename(columns={"hour": "hour_ist"}), on="hour_ist", how="left")
    delivered = delivered.merge(exp[["customer_id", "experiment_group"]], on="customer_id", how="left")
    delivered = delivered.merge(stores[["store_id", "night_enabled"]], on="store_id", how="left")

    gm_rate = cost_sheet["gross_margin_on_goods"]
    pkg_cost = cost_sheet["packaging_cost_per_order"]
    delivered["net_rev"] = gm_rate * (delivered["gmv"] - delivered["discount"]) + delivered["delivery_fee"]
    delivered["var_margin"] = delivered["net_rev"] - delivered["rider_cost_per_order"] - pkg_cost

    # Exact per-order night store cost allocation (M5 fix)
    m = delivered["is_night"] & delivered["since_launch"]
    n = delivered[m].groupby(["store_id", "date_ist"])["order_id"].transform("size")
    delivered["cm"] = delivered["var_margin"]
    delivered.loc[m, "cm"] -= cost_sheet["night_store_cost_per_store_per_night_inr"] / n

    return delivered, stores, exp, cost_sheet


df_all, stores, exp, cost_sheet = load_data()

# Sidebar Filters
st.sidebar.markdown("## 🌙 Zippto Controls")
st.sidebar.caption("Filter across cities, hour bands, experiment arms, and weeks.")

cities = sorted(df_all["city_clean"].dropna().unique())
sel_cities = st.sidebar.multiselect("City", cities, default=cities)
hour_bands = ["Night (00-04 IST)", "Day (04-24 IST)"]
sel_bands = st.sidebar.multiselect("Hour Band", hour_bands, default=hour_bands)
exp_groups = ["free_delivery", "control"]
sel_groups = st.sidebar.multiselect("Experiment Group", exp_groups, default=exp_groups)
week_min, week_max = int(df_all["week"].min()), int(df_all["week"].max())
sel_weeks = st.sidebar.slider("Week Range (Week 9 = Launch)", week_min, week_max, (9, week_max))

f = df_all[
    df_all["city_clean"].isin(sel_cities)
    & df_all["hour_band"].isin(sel_bands)
    & df_all["experiment_group"].isin(sel_groups)
    & df_all["week"].between(sel_weeks[0], sel_weeks[1])
].copy()

# Hero Banner
st.markdown(
    """
    <div class="hero-banner">
        <div class="hero-title">🌙 Zippto Night Owl Analytics Dashboard</div>
        <div class="hero-sub">Midnight-to-4 AM Unit Economics, SLA Performance & Free-Delivery A/B Test Readout · India AI Open Round 2</div>
    </div>
    """,
    unsafe_allow_html=True,
)

# KPI Cards (using per-order cm without double-subtracting fixed store cost)
n_orders = len(f)
net_gmv = f["net_gmv"].sum()
aov = f["gmv"].mean() if n_orders else 0.0
on_time_pct = 100.0 * f["on_time"].mean() if n_orders else 0.0
refund_pct = 100.0 * (-f["refund_gmv"].sum()) / f["gmv"].sum() if f["gmv"].sum() else 0.0

cust_counts = f.groupby("customer_id")["order_id"].count()
repeat_rate = 100.0 * (cust_counts >= 2).sum() / len(cust_counts) if len(cust_counts) else 0.0

cm_total = f["cm"].sum()
cm_per_order = f["cm"].mean() if n_orders else 0.0
cm_card_cls = "pos" if cm_per_order >= 0 else "neg"
cm_val_cls = "val-pos" if cm_per_order >= 0 else "val-neg"

c1, c2, c3, c4, c5, c6 = st.columns(6)
with c1:
    st.markdown(kpi_card("Delivered Orders", f"{n_orders:,}", f"Weeks {sel_weeks[0]}–{sel_weeks[1]}"), unsafe_allow_html=True)
with c2:
    st.markdown(kpi_card("Net GMV", f"₹{net_gmv/1e6:,.2f}M", f"Refunds: {refund_pct:.2f}%"), unsafe_allow_html=True)
with c3:
    st.markdown(kpi_card("AOV (GMV)", f"₹{aov:,.2f}", "Avg basket value", "amber"), unsafe_allow_html=True)
with c4:
    st.markdown(kpi_card("CM / Order", f"₹{cm_per_order:,.2f}", f"Total: ₹{cm_total/1e5:,.2f}L", cm_card_cls, cm_val_cls), unsafe_allow_html=True)
with c5:
    st.markdown(kpi_card("Repeat Rate (selected orders)", f"{repeat_rate:.1f}%", "≥2 orders / customer", "pos"), unsafe_allow_html=True)
with c6:
    st.markdown(kpi_card("On-Time %", f"{on_time_pct:.1f}%", "Delivered ≤ promised", "amber"), unsafe_allow_html=True)

tab1, tab2, tab3, tab4 = st.tabs([
    "📊 City & Hour Economics",
    "🧪 Experiment & Novelty Decay",
    "🗂️ Data Drill-Down",
    "💬 Ask the Data",
])

with tab1:
    col_l, col_r = st.columns(2)
    with col_l:
        city_agg = f.groupby(["city_clean", "hour_band"], as_index=False).agg(orders=("order_id", "count"), net_gmv=("net_gmv", "sum"))
        fig_city = px.bar(
            city_agg, x="city_clean", y="net_gmv", color="hour_band", barmode="group",
            title="Net GMV by City & Hour Band", labels={"city_clean": "City", "net_gmv": "Net GMV (₹)", "hour_band": ""},
            color_discrete_map={"Day (04-24 IST)": "#6366F1", "Night (00-04 IST)": "#38BDF8"},
        )
        st.plotly_chart(style_fig(fig_city), use_container_width=True)

    with col_r:
        hr_agg = f.groupby("hour_ist", as_index=False).agg(var_margin=("var_margin", "mean"))
        fig_hr = go.Figure()
        fig_hr.add_trace(go.Scatter(
            x=hr_agg["hour_ist"], y=hr_agg["var_margin"], mode="lines+markers",
            line=dict(color="#10B981", width=3), marker=dict(size=7, color="#34D399"),
            fill="tozeroy", fillcolor="rgba(16,185,129,0.12)", name="Var Margin / Order",
        ))
        fig_hr.add_hline(y=0, line_dash="dash", line_color="#EF4444")
        fig_hr.update_layout(title="Variable Margin per Order by Hour (IST)", xaxis_title="Hour of Day (IST)", yaxis_title="₹ / Order")
        st.plotly_chart(style_fig(fig_hr), use_container_width=True)

    f_night_city = f[f["is_night"] & f["since_launch"]].groupby("city_clean", as_index=False).agg(cm_per_order=("cm", "mean"))
    if not f_night_city.empty and "Night (00-04 IST)" in sel_bands:
        f_night_city = f_night_city.sort_values("cm_per_order")
        bar_colors = ["#EF4444" if v < 0 else "#10B981" for v in f_night_city["cm_per_order"]]
        fig_ncm = go.Figure(go.Bar(
            x=f_night_city["city_clean"], y=f_night_city["cm_per_order"],
            marker_color=bar_colors, text=[f"₹{v:,.2f}" for v in f_night_city["cm_per_order"]], textposition="outside",
        ))
        fig_ncm.add_hline(y=0, line_color="#94A3B8", line_width=1)
        fig_ncm.update_layout(title="Night Contribution Margin / Order by City (incl. ₹2,300/store-night fixed cost)", yaxis_title="₹ / Night Order")
        st.plotly_chart(style_fig(fig_ncm, height=300), use_container_width=True)

with tab2:
    exp_night = df_all[
        df_all["city_clean"].isin(sel_cities) & df_all["is_night"] & df_all["since_launch"]
        & df_all["week"].between(max(9, sel_weeks[0]), sel_weeks[1])
    ]
    user_counts = exp["experiment_group"].value_counts().to_dict()
    wk_exp = exp_night.groupby(["week", "experiment_group"], as_index=False)["order_id"].count()
    wk_exp["orders_per_user"] = wk_exp.apply(lambda r: r["order_id"] / user_counts.get(r["experiment_group"], 1), axis=1)

    c_left, c_right = st.columns(2)
    with c_left:
        fig_exp = px.line(
            wk_exp, x="week", y="orders_per_user", color="experiment_group", markers=True,
            title="Weekly Night Orders per Assigned User (ITT)",
            labels={"week": "Week (9 = Launch)", "orders_per_user": "Orders / User", "experiment_group": ""},
            color_discrete_map={"free_delivery": "#38BDF8", "control": "#94A3B8"},
        )
        st.plotly_chart(style_fig(fig_exp), use_container_width=True)

    with c_right:
        piv = wk_exp.pivot(index="week", columns="experiment_group", values="orders_per_user").fillna(0)
        if "free_delivery" in piv.columns and "control" in piv.columns:
            piv["lift_pct"] = 100.0 * (piv["free_delivery"] - piv["control"]) / piv["control"].replace(0, np.nan)
            piv = piv.reset_index()
            lift_colors = ["#10B981" if v > 0 else "#EF4444" for v in piv["lift_pct"]]
            fig_lift = go.Figure(go.Bar(
                x=piv["week"], y=piv["lift_pct"], marker_color=lift_colors,
                text=[f"{v:+.1f}%" for v in piv["lift_pct"]], textposition="outside",
            ))
            fig_lift.add_hline(y=0, line_color="#94A3B8", line_width=1)
            fig_lift.update_layout(title="Novelty Effect: Weekly % Lift Decay", xaxis_title="Week (9 = Launch)", yaxis_title="% Lift vs Control")
            st.plotly_chart(style_fig(fig_lift), use_container_width=True)

with tab3:
    summary_tbl = f.groupby(["city_clean", "hour_band", "experiment_group"], as_index=False).agg(
        orders=("order_id", "count"), gmv=("gmv", "sum"), net_gmv=("net_gmv", "sum"),
        avg_aov=("gmv", "mean"), avg_cm=("cm", "mean"), on_time_pct=("on_time", lambda s: 100.0 * s.mean()),
    )
    st.dataframe(
        summary_tbl.style.format({
            "orders": "{:,}", "gmv": "₹{:,.0f}", "net_gmv": "₹{:,.0f}",
            "avg_aov": "₹{:,.2f}", "avg_cm": "₹{:,.2f}", "on_time_pct": "{:.1f}%",
        }),
        use_container_width=True, hide_index=True,
    )
    st.markdown("#### Drill into a city (by store)")
    city = st.selectbox("City", sel_cities) if sel_cities else None
    if city:
        drill = (
            f[f["city_clean"] == city]
            .groupby(["store_id", "hour_band"], as_index=False)
            .agg(orders=("order_id", "count"),
                 cm_per_order=("cm", "mean"),
                 on_time_pct=("on_time", lambda s: 100.0 * s.mean()))
        )
        st.dataframe(drill, use_container_width=True, hide_index=True)

with tab4:
    st.subheader("💬 Ask the Data — Zippto Night Owl Assistant")
    st.caption("Answers use full post-launch dataset metrics unless labeled 'Active filter'. No API key needed.")

    def answer_question(q: str) -> str:
        ql = q.lower().strip()
        scope = f"(Active filter: {len(f):,} delivered orders, Weeks {sel_weeks[0]}–{sel_weeks[1]})"

        if any(k in ql for k in ["worst city", "most negative", "lose", "loss", "least profitable"]):
            g = df_all[df_all["is_night"] & df_all["since_launch"]].groupby("city_clean").agg(orders=("order_id", "count"), cm_per_order=("cm", "mean")).sort_values("cm_per_order")
            worst = g.index[0]
            lines = [f"**{worst}** has the most negative night contribution margin at **₹{g.loc[worst, 'cm_per_order']:,.2f}/order**.\n"]
            for c, r in g.iterrows():
                lines.append(f"- **{c}**: ₹{r['cm_per_order']:,.2f}/order ({int(r['orders']):,} night orders)")
            return "\n".join(lines)

        if any(k in ql for k in ["repeat", "habit", "loyal"]):
            night_c = df_all[df_all["is_night"] & df_all["since_launch"]].groupby("customer_id")["order_id"].count()
            rr = 100.0 * (night_c >= 2).sum() / len(night_c)
            return f"Since launch, **{rr:.2f}%** of night customers ({(night_c >= 2).sum():,} of {len(night_c):,}) placed **2 or more** night orders."

        if any(k in ql for k in ["refund", "return"]):
            fn = df_all[df_all["is_night"] & df_all["since_launch"]]
            fd = df_all[~df_all["is_night"] & df_all["since_launch"]]
            rn = 100.0 * (-fn["refund_gmv"].sum()) / fn["gmv"].sum()
            rd = 100.0 * (-fd["refund_gmv"].sum()) / fd["gmv"].sum()
            return f"**Refund Rate (% of GMV) since launch:**\n- **Night:** {rn:.2f}% (₹{-fn['refund_gmv'].sum():,.0f})\n- **Day:** {rd:.2f}% (₹{-fd['refund_gmv'].sum():,.0f})"

        if any(k in ql for k in ["on-time", "on time", "sla", "late", "fast", "delivery time"]):
            fn = df_all[df_all["is_night"] & df_all["since_launch"]]
            fd = df_all[~df_all["is_night"] & df_all["since_launch"]]
            return f"**On-Time Delivery % since launch:**\n- **Night:** {100*fn['on_time'].mean():.2f}%\n- **Day:** {100*fd['on_time'].mean():.2f}%"

        if any(k in ql for k in ["experiment", "a/b", "ab test", "free delivery", "lift", "novelty", "waiver"]):
            fn = df_all[df_all["is_night"] & df_all["since_launch"]]
            uc = exp["experiment_group"].value_counts().to_dict()
            oc = fn.groupby("experiment_group")["order_id"].count().to_dict()
            rf, rc = oc["free_delivery"] / uc["free_delivery"], oc["control"] / uc["control"]
            lift = 100.0 * (rf - rc) / rc
            return (
                f"**Free Delivery Experiment (ITT, Night Orders/Assigned User):**\n"
                f"- `free_delivery`: **{rf:.4f}** ({oc['free_delivery']:,} / {uc['free_delivery']:,})\n"
                f"- `control`: **{rc:.4f}** ({oc['control']:,} / {uc['control']:,})\n"
                f"- **Pooled Lift:** **+{lift:.2f}%** — lift faded from **36.6% in Week 9**, while **Weeks 13–16 still averaged +7.46% (95% CI: +2.4% to +12.5%)**."
            )

        if any(k in ql for k in ["gmv", "revenue", "top city", "rank"]):
            g = f.groupby("city_clean")["net_gmv"].sum().sort_values(ascending=False)
            lines = [f"**Net GMV by City** {scope}:"]
            for i, (c, v) in enumerate(g.items(), 1):
                lines.append(f"{i}. **{c}**: ₹{v:,.2f}")
            return "\n".join(lines)

        if any(k in ql for k in ["margin", "cm", "profit", "burn"]):
            return (
                f"**Current Filter Margin Summary** {scope}:\n"
                f"- **Orders:** {n_orders:,}\n"
                f"- **Avg AOV:** ₹{aov:,.2f}\n"
                f"- **Contribution Margin / Order:** **₹{cm_per_order:,.2f}** (Total: ₹{cm_total:,.0f})"
            )

        if any(k in ql for k in ["forecast", "next 4 weeks", "week 17", "week 20"]):
            return (
                "**4-Week Night Demand Forecast (Linear Trend, R² = 0.705):**\n"
                "- **Week 17:** 3,436 orders `[3,162, 3,710]`\n"
                "- **Week 18:** 3,384 orders `[3,091, 3,678]`\n"
                "- **Week 19:** 3,332 orders `[3,017, 3,648]`\n"
                "- **Week 20:** 3,281 orders `[2,942, 3,620]`"
            )

        if any(k in ql for k in ["recommend", "decision", "cfo", "should we", "what to do"]):
            return (
                "**CFO Recommendation:**\n"
                "1. **Keep** night delivery in **Bengaluru** (-₹1.77/order) and **Mumbai** (-₹9.41/order).\n"
                "2. **Consolidate** Hyderabad (-₹52.14/order) and Gurugram (-₹50.65/order) from 4 to 2 night dark stores/city (cutting the loss from ₹6.32L to about ₹1.16L, *if no orders are lost*).\n"
                "3. **End** the blanket free-delivery waiver (residual Weeks 13–16 lift of +7.46% does not justify the -₹24.73/order margin reduction)."
            )

        return (
            "Try asking about:\n"
            "- *Which city has the most negative night margin?*\n"
            "- *What is the free delivery experiment lift?*\n"
            "- *What is the night repeat rate or refund rate?*\n"
            "- *What is the 4-week night demand forecast?*\n"
            "- *What is the CFO recommendation?*"
        )

    q_cols = st.columns(4)
    presets = ["Which city loses the most?", "What is the A/B test lift?", "Compare night vs day refunds", "4-week night forecast"]
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = [
            {"role": "assistant", "content": "Hi! Ask me anything about Zippto Night Owl—unit economics, cities, SLA, refunds, A/B test lift, or the 4-week forecast."}
        ]

    for col, prompt_txt in zip(q_cols, presets):
        if col.button(prompt_txt, use_container_width=True):
            st.session_state.chat_history.append({"role": "user", "content": prompt_txt})
            st.session_state.chat_history.append({"role": "assistant", "content": answer_question(prompt_txt)})

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if user_q := st.chat_input("Ask a question about the Zippto dataset..."):
        st.session_state.chat_history.append({"role": "user", "content": user_q})
        with st.chat_message("user"):
            st.markdown(user_q)
        reply = answer_question(user_q)
        st.session_state.chat_history.append({"role": "assistant", "content": reply})
        with st.chat_message("assistant"):
            st.markdown(reply)

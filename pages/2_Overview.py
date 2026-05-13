"""pages/2_Overview.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import streamlit as st
from src.data_processor import compute_kpis, revenue_timeseries, category_breakdown
from src.forecasting import mom_growth
from src.ui_helpers import ai_insight_box, friendly_empty, page_css, safe_stop, section_header, sidebar_category_filter, sidebar_date_filter
from src.viz_utils import bar_chart, donut_chart, fmt_number, kpi_card, revenue_line
from src._branding import inject_sidebar_logo

st.set_page_config(page_title="Overview · Novalytics", page_icon="📊", layout="wide")
st.markdown(page_css(), unsafe_allow_html=True)
inject_sidebar_logo()
st.title("📊 Overview")

if "master" not in st.session_state or "role_mapping" not in st.session_state:
    safe_stop("Please complete <strong>1 — Data Setup</strong> before viewing this page.")

master   = st.session_state["master"]
role_map = st.session_state["role_mapping"]

with st.sidebar:
    st.markdown("### 🔧 Filters")

filtered = sidebar_date_filter(master, key="overview_date")
filtered = sidebar_category_filter(filtered, role_map, key="overview_cat")

try:
    kpis = compute_kpis(filtered, role_map)
except Exception:
    kpis = {}

KPI_DEFS = [
    ("total_revenue",   "💰 Total Revenue",   lambda v: fmt_number(v, "$")),
    ("total_orders",    "🛒 Total Orders",     lambda v: fmt_number(v)),
    ("total_customers", "👥 Customers",        lambda v: fmt_number(v)),
    ("total_products",  "📦 Products",         lambda v: fmt_number(v)),
    ("avg_order_value", "💵 Avg Order Value",  lambda v: fmt_number(v, "$")),
]
available_kpis = [(label, fmt(kpis[key])) for key, label, fmt in KPI_DEFS if key in kpis]

if available_kpis:
    cols = st.columns(min(len(available_kpis), 5))
    for i, (label, value) in enumerate(available_kpis):
        cols[i % len(cols)].markdown(kpi_card(label, value), unsafe_allow_html=True)
else:
    friendly_empty("No KPIs available yet.", "Complete Data Setup and ensure your CSV has value or order columns.")

if "date_min" in kpis and "date_max" in kpis:
    try:
        days_span = (kpis["date_max"] - kpis["date_min"]).days
        st.caption(f"📅 Data spans **{days_span}** days: {kpis['date_min'].date()} → {kpis['date_max'].date()}")
    except Exception:
        pass

st.markdown("---")
section_header("Revenue Trend", "📈")

ts = None
try:
    ts = revenue_timeseries(filtered, freq="D")
except Exception:
    pass

if ts is None or ts.empty:
    friendly_empty("Revenue trend unavailable.", "A date column and a value column are both needed.", icon="📈")
else:
    try:
        st.plotly_chart(revenue_line(ts), use_container_width=True)
    except Exception as e:
        friendly_empty("Could not render revenue chart.", f"Error: {e}", icon="📈")

cb = None
try:
    cb = category_breakdown(filtered, role_map)
except Exception:
    pass

if cb is not None and not cb.empty:
    st.markdown("---")
    ca, ccb = st.columns(2)
    with ca:
        section_header("Revenue by Category", "🏷️")
        try:
            st.plotly_chart(donut_chart(cb.head(12), names="category", values="revenue", title="Revenue by Category"), use_container_width=True)
        except Exception as e:
            friendly_empty("Could not render category donut.", f"Error: {e}", icon="🏷️")
    with ccb:
        section_header("Top Categories", "📊")
        try:
            st.plotly_chart(bar_chart(cb.head(15), x="category", y="revenue", horizontal=True, title="Top Categories by Revenue"), use_container_width=True)
        except Exception as e:
            friendly_empty("Could not render category bar.", f"Error: {e}", icon="📊")

pay_col = role_map.get("payment_type")
if pay_col and pay_col in filtered.columns:
    st.markdown("---")
    section_header("Payment Methods", "💳")
    try:
        pay_counts = filtered[pay_col].value_counts().reset_index()
        pay_counts.columns = ["payment_type", "count"]
        if not pay_counts.empty:
            col1, _ = st.columns([1, 1])
            with col1:
                st.plotly_chart(donut_chart(pay_counts, names="payment_type", values="count", title="Payment Method Distribution"), use_container_width=True)
    except Exception as e:
        friendly_empty("Could not render payment chart.", f"Error: {e}", icon="💳")

insights: list = []
try:
    if "total_revenue" in kpis:
        insights.append(f"Total revenue in the selected period: **{fmt_number(kpis['total_revenue'], '$')}**.")
    if "total_orders" in kpis and "total_customers" in kpis:
        opc = kpis["total_orders"] / max(kpis["total_customers"], 1)
        insights.append(f"**{fmt_number(kpis['total_customers'])} unique customers** averaging **{opc:.1f} orders** each.")
    if ts is not None and not ts.empty:
        mom = mom_growth(ts)
        if mom is not None:
            insights.append(f"Month-over-month revenue is trending **{'up' if mom>0 else 'down'} {abs(mom):.1f}%**.")
    if cb is not None and not cb.empty:
        insights.append(f"**{cb.iloc[0]['category']}** is the top category, contributing **{float(cb.iloc[0]['revenue_pct']):.1f}%** of revenue.")
except Exception:
    pass

if not insights:
    insights.append("Upload a more complete CSV to unlock richer business insights.")

ai_insight_box(insights, "🤖 AI Business Insight")

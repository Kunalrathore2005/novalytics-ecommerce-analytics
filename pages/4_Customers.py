"""pages/4_Customers.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import plotly.express as px
import streamlit as st
from src.ui_helpers import ai_insight_box, friendly_empty, merge_extra_into_master, missing_data_uploader, page_css, safe_stop, section_header, sidebar_date_filter
from src.viz_utils import bar_chart, donut_chart, fmt_number, heatmap, kpi_card
from src._branding import inject_sidebar_logo

st.set_page_config(page_title="Customers · Novalytics", page_icon="👥", layout="wide")
st.markdown(page_css(), unsafe_allow_html=True)
inject_sidebar_logo()
st.title("👥 Customer Segmentation")

if "master" not in st.session_state or "role_mapping" not in st.session_state:
    safe_stop("Please complete <strong>1 — Data Setup</strong> before using this page.")

master   = st.session_state["master"]
role_map = st.session_state["role_mapping"]
cust_col = role_map.get("customer_id")
has_cust  = bool(cust_col and cust_col in master.columns and master[cust_col].dropna().shape[0]>0)
has_date  = "_date"  in master.columns and master["_date"].dropna().shape[0]>0
has_value = "_value" in master.columns and master["_value"].dropna().shape[0]>0

if not (has_cust and has_date and has_value):
    missing_items = ([" a <strong>customer ID</strong>"] if not has_cust else []) + ([" an <strong>order date</strong>"] if not has_date else []) + ([" a <strong>monetary value</strong>"] if not has_value else [])
    friendly_empty("Customer segmentation data not available", f"This page needs {', '.join(missing_items)} column(s). Upload a supplementary file below.", icon="👥")
    extra_df = missing_data_uploader(key="customers", reason=f"Upload a file that links customers to orders with dates and amounts.", required_hint="customer_id, order_date, total/revenue columns.")
    if extra_df is not None:
        new_master, new_role_map = merge_extra_into_master(extra_df, master, role_map)
        st.session_state["master"]=new_master; st.session_state["role_mapping"]=new_role_map
        st.success("✅ Merged — reloading…"); st.rerun()
    st.stop()

with st.sidebar:
    st.markdown("### ⚙️ Segmentation Settings")
    k_clusters = st.slider("Number of segments (K)", 2, 8, 4)

filtered = sidebar_date_filter(master, key="cust_date")

@st.cache_data(show_spinner="Computing RFM scores…")
def _get_rfm(cache_key, df, rm):
    try:
        from src.data_processor import build_rfm
        return build_rfm(df, rm)
    except: return None

rfm = _get_rfm(f"{filtered.shape}_{sorted(filtered.columns.tolist())}", filtered, role_map)
if rfm is None or rfm.empty:
    friendly_empty("Could not build RFM table.", "Make sure customer ID, date, and value columns have enough non-null values. Try widening the date range.", icon="👥")
    st.stop()

@st.cache_data(show_spinner="Clustering customers…")
def _get_segments(cache_key, rfm_df, k):
    try:
        from src.customers import segment_customers
        return segment_customers(rfm_df, k=k)
    except Exception as e: return None, str(e)

seg_result = _get_segments(f"{rfm.shape}_{k_clusters}", rfm, k_clusters)
seg_df, seg_err = seg_result if isinstance(seg_result, tuple) else (seg_result, "")
if seg_df is None or seg_df.empty:
    friendly_empty("Customer segmentation failed.", f"{'Error: '+seg_err+'. ' if seg_err else ''}Try reducing K in the sidebar.", icon="👥")
    st.stop()

c1,c2,c3,c4 = st.columns(4)
c1.markdown(kpi_card("Total Customers",    fmt_number(len(rfm))),                     unsafe_allow_html=True)
c2.markdown(kpi_card("Avg Order Frequency", f"{rfm['frequency'].mean():.1f}"),        unsafe_allow_html=True)
c3.markdown(kpi_card("Avg Monetary Value",  fmt_number(rfm["monetary"].mean(),"$")),  unsafe_allow_html=True)
c4.markdown(kpi_card("Avg Recency (days)",  f"{rfm['recency'].mean():.0f}"),          unsafe_allow_html=True)
st.markdown("---")

ca, cb = st.columns(2)
with ca:
    section_header("Segment Distribution", "🎯")
    try:
        seg_counts = seg_df["segment"].value_counts().reset_index(); seg_counts.columns=["Segment","Customers"]
        st.plotly_chart(donut_chart(seg_counts, names="Segment", values="Customers", title="Customers per Segment"), use_container_width=True)
    except Exception as e: friendly_empty("Could not render segment donut.", f"Error: {e}", icon="🎯")

with cb:
    section_header("Revenue per Segment", "💰")
    try:
        seg_rev = seg_df.groupby("segment")["monetary"].sum().reset_index(); seg_rev.columns=["Segment","Revenue"]
        st.plotly_chart(bar_chart(seg_rev.sort_values("Revenue",ascending=False), x="Segment", y="Revenue", horizontal=True, title="Revenue by Segment"), use_container_width=True)
    except Exception as e: friendly_empty("Could not render revenue bar.", f"Error: {e}", icon="💰")

st.markdown("---"); section_header("RFM Customer Map", "🔭")
try:
    size_col = seg_df["monetary"].clip(upper=seg_df["monetary"].quantile(0.95))
    fig3 = px.scatter(seg_df, x="recency", y="frequency", size=size_col, color="segment",
                      hover_data={"customer_id":True,"monetary":True,"recency":True,"frequency":True},
                      labels={"recency":"Recency (days)","frequency":"Orders","monetary":"Revenue ($)"},
                      template="plotly_dark", color_discrete_sequence=px.colors.qualitative.Plotly, title="RFM Scatter — bubble size = monetary value")
    fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    st.plotly_chart(fig3, use_container_width=True)
except Exception as e: friendly_empty("Could not render RFM scatter.", f"Error: {e}", icon="🔭")

st.markdown("---"); section_header("Segment Summary", "📋")
try:
    seg_summary = (seg_df.groupby("segment").agg(customers=("customer_id","count"),avg_recency=("recency","mean"),avg_frequency=("frequency","mean"),avg_monetary=("monetary","mean"),total_revenue=("monetary","sum")).reset_index().sort_values("total_revenue",ascending=False))
    st.dataframe(seg_summary.style.format({"avg_recency":"{:.0f} days","avg_frequency":"{:.1f}","avg_monetary":"${:,.2f}","total_revenue":"${:,.2f}"}), use_container_width=True)
except Exception as e: friendly_empty("Could not render summary table.", f"Error: {e}", icon="📋")

st.markdown("---"); section_header("Cohort Retention", "🔄")
try:
    from src.customers import cohort_retention
    retention = cohort_retention(filtered, cust_col)
except: retention = None

if retention is None or retention.empty:
    friendly_empty("Not enough data for cohort retention.", "Requires customers who purchased across multiple months.", icon="🔄")
else:
    try:
        st.plotly_chart(heatmap(retention.head(12).fillna(0), title="Monthly Cohort Retention (%)"), use_container_width=True)
        st.caption("Each cell shows what % of the cohort made another purchase N months later.")
    except Exception as e: friendly_empty("Could not render cohort heatmap.", f"Error: {e}", icon="🔄")

insights: list = []
try:
    champ_segs = [s for s in seg_df["segment"].unique() if "Champion" in str(s)]
    for seg in champ_segs:
        ch=seg_df[seg_df["segment"]==seg]; pct=len(ch)/len(seg_df)*100; rev=ch["monetary"].sum()/seg_df["monetary"].sum()*100
        insights.append(f"**{seg}** make up **{pct:.1f}%** of customers but drive **{rev:.1f}%** of revenue.")
    risk_segs = [s for s in seg_df["segment"].unique() if any(w in str(s) for w in ["Risk","Lost","risk","lost"])]
    for seg in risk_segs:
        insights.append(f"**{int((seg_df['segment']==seg).sum()):,} customers** in **{seg}** — consider win-back campaigns.")
    avg_rec = float(rfm["recency"].mean())
    if avg_rec > 90: insights.append(f"Average recency is **{avg_rec:.0f} days** — many customers haven't purchased recently.")
except Exception: pass

if not insights: insights.append("Upload customer, date, and value data to unlock segmentation insights.")
ai_insight_box(insights, "🤖 AI Customer Insight")

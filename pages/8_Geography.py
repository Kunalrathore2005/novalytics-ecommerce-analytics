"""pages/8_Geography.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import plotly.express as px
import streamlit as st
from src.ui_helpers import ai_insight_box, friendly_empty, merge_extra_into_master, missing_data_uploader, page_css, safe_stop, section_header, warn_box
from src.viz_utils import bar_chart, fmt_number, kpi_card
from src._branding import inject_sidebar_logo

st.set_page_config(page_title="Geography · Novalytics", page_icon="🌍", layout="wide")
st.markdown(page_css(), unsafe_allow_html=True)
inject_sidebar_logo()
st.title("🌍 Geographic Breakdown")

if "master" not in st.session_state or "role_mapping" not in st.session_state:
    safe_stop("Please complete <strong>1 — Data Setup</strong> before using this page.")

master   = st.session_state["master"]
role_map = st.session_state["role_mapping"]

GEO_ROLES=["city","state","country"]
available_geo={role:role_map[role] for role in GEO_ROLES if role in role_map and role_map[role] in master.columns and master[role_map[role]].dropna().shape[0]>0}

if not available_geo:
    friendly_empty("No geographic data found","This page needs a city, state, or country column. Upload a supplementary file below.",icon="🌍")
    extra_df=missing_data_uploader(key="geography",reason="Upload a file with customer location fields.",required_hint="Column examples: city, customer_city, state, province, country, region.")
    if extra_df is not None:
        new_master,new_role_map=merge_extra_into_master(extra_df,master,role_map)
        st.session_state["master"]=new_master; st.session_state["role_mapping"]=new_role_map
        st.success("✅ Merged — reloading…"); st.rerun()
    st.stop()

has_value="_value" in master.columns and master["_value"].dropna().shape[0]>0
has_date ="_date"  in master.columns and master["_date"].dropna().shape[0]>0
date_range=None

with st.sidebar:
    st.markdown("### ⚙️ Settings")
    geo_level=st.selectbox("Geographic level",options=list(available_geo.keys()),format_func=str.title)
    top_n=st.slider("Top N regions",5,30,15)
    if has_date:
        min_d=master["_date"].dropna().min().date(); max_d=master["_date"].dropna().max().date()
        date_range=st.date_input("Date range",value=(min_d,max_d),min_value=min_d,max_value=max_d)

filtered=master.copy()
if has_date and isinstance(date_range,(list,tuple)) and len(date_range)==2:
    try: filtered=filtered[(filtered["_date"].dt.date>=date_range[0])&(filtered["_date"].dt.date<=date_range[1])]
    except: pass

geo_col=available_geo[geo_level]

try:
    agg_spec={"orders":(geo_col,"count")}
    if has_value: agg_spec["revenue"]=("_value","sum")
    cust_col=role_map.get("customer_id")
    if cust_col and cust_col in filtered.columns: agg_spec["customers"]=(cust_col,"nunique")
    geo_agg=(filtered.dropna(subset=[geo_col]).groupby(geo_col).agg(**agg_spec).reset_index().rename(columns={geo_col:"region"}))
    sort_col="revenue" if has_value and "revenue" in geo_agg.columns else "orders"
    metric=sort_col; metric_label="Revenue ($)" if metric=="revenue" else "Orders"
    geo_agg=geo_agg.sort_values(sort_col,ascending=False).reset_index(drop=True)
except Exception as e:
    friendly_empty("Could not aggregate geographic data.",f"Error: {e}",icon="🌍"); st.stop()

if geo_agg is None or geo_agg.empty:
    friendly_empty("No geographic data after filtering.","Try widening the date range.",icon="🌍"); st.stop()

top_val=float(geo_agg.iloc[0][metric]) if not geo_agg.empty else 0.0
top_name=str(geo_agg.iloc[0]["region"])[:22] if not geo_agg.empty else "N/A"
vp="$" if metric=="revenue" else ""
c1,c2,c3=st.columns(3)
c1.markdown(kpi_card(f"Unique {geo_level.title()}s",fmt_number(len(geo_agg))),unsafe_allow_html=True)
c2.markdown(kpi_card(f"Top {geo_level.title()} {metric_label}",fmt_number(top_val,vp)),unsafe_allow_html=True)
c3.markdown(kpi_card(f"Top {geo_level.title()}",top_name),unsafe_allow_html=True)
st.markdown("---")

ca,cb=st.columns(2)
with ca:
    section_header(f"Top {top_n} {geo_level.title()}s by {metric_label}")
    try: st.plotly_chart(bar_chart(geo_agg,x="region",y=metric,horizontal=True,title=f"Top {top_n} {geo_level.title()}s",top_n=top_n),use_container_width=True)
    except Exception as e: friendly_empty("Could not render bar chart.",f"Error: {e}",icon="📊")

with cb:
    section_header(f"Cumulative {metric_label} Share")
    try:
        top_data=geo_agg.head(top_n).copy(); total=float(top_data[metric].sum())
        if total<=0: friendly_empty("All values are zero — nothing to chart.")
        else:
            top_data["cum_pct"]=top_data[metric].cumsum()/total*100
            fig2=px.line(top_data,x="region",y="cum_pct",template="plotly_dark",color_discrete_sequence=["#7C3AED"],markers=True,title=f"Cumulative % of {metric_label}",labels={"cum_pct":"Cumulative %","region":geo_level.title()})
            fig2.add_hline(y=80,line_dash="dash",line_color="#FFD93D",annotation_text="80% threshold")
            fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig2,use_container_width=True)
    except Exception as e: friendly_empty("Could not render cumulative chart.",f"Error: {e}",icon="📊")

if has_date and has_value:
    st.markdown("---"); section_header(f"Revenue Over Time — Top 5 {geo_level.title()}s","📅")
    try:
        top5=geo_agg.head(5)["region"].tolist()
        time_data=filtered[filtered[geo_col].isin(top5)].copy()
        time_data["month"]=time_data["_date"].dt.to_period("M").dt.to_timestamp()
        time_agg=(time_data.groupby([geo_col,"month"])["_value"].sum().reset_index().rename(columns={geo_col:"region","_value":"revenue"}))
        if time_agg.empty or time_agg["month"].nunique()<2:
            friendly_empty("Not enough months of data for trend.","At least 2 months needed.",icon="📅")
        else:
            fig3=px.line(time_agg,x="month",y="revenue",color="region",template="plotly_dark",color_discrete_sequence=px.colors.qualitative.Plotly,title=f"Monthly Revenue by {geo_level.title()}")
            fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig3,use_container_width=True)
    except Exception as e: friendly_empty("Could not render time-trend chart.",f"Error: {e}",icon="📅")

st.markdown("---"); section_header("Full Regional Table","📋")
try:
    display=geo_agg.copy()
    if "revenue" in display.columns:
        tot=display["revenue"].sum()
        if tot>0: display["revenue_pct"]=display["revenue"]/tot*100
    fmt: dict={"orders":"{:,.0f}"}
    if "revenue"     in display.columns: fmt["revenue"]    ="${:,.2f}"
    if "revenue_pct" in display.columns: fmt["revenue_pct"]="{:.1f}%"
    if "customers"   in display.columns: fmt["customers"]  ="{:,.0f}"
    st.dataframe(display.style.format(fmt),use_container_width=True)
except Exception as e: friendly_empty("Could not render table.",f"Error: {e}",icon="📋")

insights: list=[]
try:
    if not geo_agg.empty:
        top3=geo_agg.head(3)["region"].tolist(); grand=float(geo_agg[metric].sum())
        if grand>0:
            top3_share=float(geo_agg.head(3)[metric].sum())/grand*100
            insights.append(f"**{', '.join(str(r) for r in top3)}** account for **{top3_share:.1f}%** of total {metric_label.lower()}.")
        top1_share=float(geo_agg.iloc[0][metric])/grand*100 if grand>0 else 0
        if top1_share>50: insights.append(f"⚠️ **{geo_agg.iloc[0]['region']}** alone drives **{top1_share:.1f}%** — high concentration risk.")
        if len(geo_agg)>5:
            bottom_share=float(geo_agg.tail(5)[metric].sum())/grand*100 if grand>0 else 0
            if bottom_share<2: insights.append(f"The bottom 5 {geo_level}s contribute just **{bottom_share:.1f}%** combined — evaluate ROI.")
except Exception: pass

if not insights: insights.append(f"Add {geo_level} data alongside revenue for geographic insights.")
ai_insight_box(insights,"🤖 AI Geographic Insight")

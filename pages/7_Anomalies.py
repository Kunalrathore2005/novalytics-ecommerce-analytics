"""pages/7_Anomalies.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import numpy as np, pandas as pd
import plotly.express as px
import streamlit as st
from src.ui_helpers import ai_insight_box, friendly_empty, merge_extra_into_master, missing_data_uploader, page_css, safe_stop, section_header, warn_box
from src.viz_utils import fmt_number, kpi_card
from src._branding import inject_sidebar_logo

st.set_page_config(page_title="Anomalies · Novalytics", page_icon="🚨", layout="wide")
st.markdown(page_css(), unsafe_allow_html=True)
st.markdown("<style>.kpi-value{color:#FF6B6B!important;}</style>", unsafe_allow_html=True)
inject_sidebar_logo()
st.title("🚨 Anomaly Detection")

if "master" not in st.session_state or "role_mapping" not in st.session_state:
    safe_stop("Please complete <strong>1 — Data Setup</strong> before using this page.")

master   = st.session_state["master"]
role_map = st.session_state["role_mapping"]
has_value = "_value" in master.columns and master["_value"].dropna().shape[0]>=20
has_date  = "_date"  in master.columns and master["_date"].dropna().shape[0]>=10

if not has_value and not has_date:
    friendly_empty("Anomaly detection data not available","This page needs a numeric value or date column. Upload a supplementary file below.",icon="🚨")
    extra_df=missing_data_uploader(key="anomalies",reason="Upload a file with order values and/or dates.",required_hint="Numeric: total, revenue, amount (min 20 rows). Date: order_date, created_at (min 10 rows).")
    if extra_df is not None:
        new_master,new_role_map=merge_extra_into_master(extra_df,master,role_map)
        st.session_state["master"]=new_master; st.session_state["role_mapping"]=new_role_map
        st.success("✅ Merged — reloading…"); st.rerun()
    st.stop()

date_range = None
with st.sidebar:
    st.markdown("### ⚙️ Settings")
    contamination=st.slider("Anomaly sensitivity",0.01,0.20,0.05,step=0.01,help="Higher = more records flagged.")
    if has_date:
        min_d=master["_date"].dropna().min().date(); max_d=master["_date"].dropna().max().date()
        date_range=st.date_input("Date range",value=(min_d,max_d),min_value=min_d,max_value=max_d)

filtered=master.copy()
if has_date and isinstance(date_range,(list,tuple)) and len(date_range)==2:
    try: filtered=filtered[(filtered["_date"].dt.date>=date_range[0])&(filtered["_date"].dt.date<=date_range[1])]
    except: pass

def _detect_value(df,cont):
    if "_value" not in df.columns: return None
    sub=df.dropna(subset=["_value"]).copy()
    if len(sub)<20: return None
    mean=float(sub["_value"].mean()); std=float(sub["_value"].std())
    sub["_zscore"]=(sub["_value"]-mean)/(std+1e-9)
    try:
        from sklearn.ensemble import IsolationForest
        features=sub[["_value"]].values
        if "_quantity" in sub.columns:
            q=pd.to_numeric(sub["_quantity"],errors="coerce").fillna(1).values
            features=np.column_stack([features,q])
        iso=IsolationForest(contamination=cont,random_state=42)
        sub["_anomaly"]=(iso.fit_predict(features)==-1)|(sub["_zscore"].abs()>3)
    except: sub["_anomaly"]=sub["_zscore"].abs()>3
    return sub

def _detect_freq(df):
    if "_date" not in df.columns: return None
    try:
        daily=(df.dropna(subset=["_date"]).groupby(df["_date"].dt.date).size().reset_index().rename(columns={"_date":"date",0:"order_count"}))
        if len(daily)<10: return None
        mean=float(daily["order_count"].mean()); std=float(daily["order_count"].std())
        daily["_zscore"]=(daily["order_count"]-mean)/(std+1e-9)
        daily["_anomaly"]=daily["_zscore"].abs()>2.5
        return daily
    except: return None

val_anom=None; freq_anom=None

section_header("Order Value Anomalies","💸")
if not has_value:
    friendly_empty("Value anomaly detection unavailable.","No numeric value column with at least 20 rows found.")
else:
    with st.spinner("Detecting value anomalies…"):
        val_anom=_detect_value(filtered,contamination)
    if val_anom is None:
        friendly_empty("Not enough value data in the selected date range.",f"Need at least 20 rows. Current: {int(filtered['_value'].dropna().shape[0])} valid rows.")
    else:
        n_anom=int(val_anom["_anomaly"].sum()); total_r=len(val_anom); rate=n_anom/total_r*100 if total_r>0 else 0
        anom_sub=val_anom[val_anom["_anomaly"]]; avg_av=float(anom_sub["_value"].mean()) if not anom_sub.empty else None
        c1,c2,c3,c4=st.columns(4)
        c1.markdown(kpi_card("Total Records",  fmt_number(total_r)),                          unsafe_allow_html=True)
        c2.markdown(kpi_card("Anomalies Found",fmt_number(n_anom)),                           unsafe_allow_html=True)
        c3.markdown(kpi_card("Anomaly Rate",   f"{rate:.1f}%"),                               unsafe_allow_html=True)
        c4.markdown(kpi_card("Avg Anomaly Val",fmt_number(avg_av,"$") if avg_av else "N/A"),  unsafe_allow_html=True)
        try:
            plot_df=val_anom.reset_index(drop=True).copy()
            plot_df["Status"]=plot_df["_anomaly"].map({True:"⚠️ Anomaly",False:"Normal"})
            x_col="_date" if "_date" in plot_df.columns else None
            if x_col is None: plot_df["_idx"]=plot_df.index; x_col="_idx"
            fig1=px.scatter(plot_df,x=x_col,y="_value",color="Status",color_discrete_map={"⚠️ Anomaly":"#FF6B6B","Normal":"#3B82F6"},opacity=0.55,template="plotly_dark",title="Order Values — Anomalous Records Highlighted")
            fig1.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig1,use_container_width=True)
        except Exception as e: friendly_empty("Could not render scatter.",f"Error: {e}",icon="📊")
        try:
            fig2=px.histogram(val_anom,x="_zscore",nbins=60,template="plotly_dark",color_discrete_sequence=["#7C3AED"],title="Z-Score Distribution (beyond ±3 are outliers)")
            fig2.add_vline(x=3,line_dash="dash",line_color="#FF6B6B",annotation_text="+3σ")
            fig2.add_vline(x=-3,line_dash="dash",line_color="#FF6B6B",annotation_text="−3σ")
            fig2.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig2,use_container_width=True)
        except Exception as e: friendly_empty("Could not render Z-score histogram.",f"Error: {e}",icon="📊")
        if anom_sub.empty: st.success("✅ No anomalous records detected with current sensitivity.")
        else:
            st.markdown(f"**{n_anom:,} flagged records:**")
            try:
                dc=[c for c in anom_sub.columns if not c.startswith("_") or c in ("_value","_zscore")][:10]
                st.dataframe(anom_sub[dc].sort_values("_zscore",key=abs,ascending=False).head(50),use_container_width=True)
            except Exception as e: friendly_empty("Could not display table.",f"Error: {e}",icon="📋")

st.markdown("---"); section_header("Daily Order Frequency Anomalies","📅")
if not has_date:
    friendly_empty("Frequency anomaly detection unavailable.","No date column with at least 10 rows found.")
else:
    with st.spinner("Detecting frequency anomalies…"):
        freq_anom=_detect_freq(filtered)
    if freq_anom is None:
        friendly_empty("Not enough date data for frequency analysis.","Need at least 10 days of order data.")
    else:
        try:
            fp=freq_anom.copy(); fp["Status"]=fp["_anomaly"].map({True:"⚠️ Unusual",False:"Normal"})
            fig3=px.bar(fp,x="date",y="order_count",color="Status",color_discrete_map={"⚠️ Unusual":"#FF6B6B","Normal":"#3B82F6"},template="plotly_dark",title="Daily Order Volume — Unusual Days Highlighted")
            fig3.update_layout(paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig3,use_container_width=True)
        except Exception as e: friendly_empty("Could not render frequency chart.",f"Error: {e}",icon="📅")
        spike_days=freq_anom[freq_anom["_anomaly"]]
        if spike_days.empty: st.success("✅ No unusual order-volume days detected.")
        else:
            st.markdown(f"**{len(spike_days)} days** with abnormal order volumes:")
            try: st.dataframe(spike_days[["date","order_count","_zscore"]].sort_values("order_count",ascending=False).rename(columns={"_zscore":"z_score"}).head(20),use_container_width=True)
            except Exception as e: friendly_empty("Could not display table.",f"Error: {e}",icon="📋")

if not has_value:
    st.markdown("---")
    extra_df=missing_data_uploader(key="anomalies_value",reason="Upload a file with a numeric order value column to enable value anomaly detection.",required_hint="Column examples: total, order_total, payment_value, amount, revenue.")
    if extra_df is not None:
        new_master,new_role_map=merge_extra_into_master(extra_df,master,role_map)
        st.session_state["master"]=new_master; st.session_state["role_mapping"]=new_role_map
        st.success("✅ Merged — reloading…"); st.rerun()

insights: list=[]
try:
    if val_anom is not None and "_anomaly" in val_anom.columns:
        rate=float(val_anom["_anomaly"].mean()*100)
        if rate>10: insights.append(f"⚠️ **{rate:.1f}%** anomaly rate is high. Review for potential fraud or data errors.")
        elif rate>5: insights.append(f"**{rate:.1f}%** anomaly rate is slightly elevated — spot-check flagged transactions.")
        else: insights.append(f"**{rate:.1f}%** anomaly rate is within normal range.")
        av=val_anom[val_anom["_anomaly"]]
        if not av.empty: insights.append(f"Largest flagged transaction: **{fmt_number(float(av['_value'].max()),'$')}** — verify this is legitimate.")
    if freq_anom is not None and "_anomaly" in freq_anom.columns:
        n_sp=int(freq_anom["_anomaly"].sum())
        if n_sp>0: insights.append(f"**{n_sp} day(s)** had unusual order volumes — may indicate promotions, outages, or import artifacts.")
        else: insights.append("Order frequency is consistent — no unusual volume spikes detected.")
except Exception: pass

if not insights: insights.append("Upload date and value columns for meaningful anomaly insights.")
ai_insight_box(insights,"🤖 AI Anomaly Insight")

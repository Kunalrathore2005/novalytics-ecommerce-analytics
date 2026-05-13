"""pages/5_Products.py"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import plotly.express as px
import streamlit as st
from src.ui_helpers import ai_insight_box, friendly_empty, merge_extra_into_master, missing_data_uploader, page_css, safe_stop, section_header, sidebar_category_filter, sidebar_date_filter
from src.viz_utils import bar_chart, donut_chart, fmt_number, kpi_card
from src._branding import inject_sidebar_logo

st.set_page_config(page_title="Products · Novalytics", page_icon="📦", layout="wide")
st.markdown(page_css(), unsafe_allow_html=True)
inject_sidebar_logo()
st.title("📦 Product Performance")

if "master" not in st.session_state or "role_mapping" not in st.session_state:
    safe_stop("Please complete <strong>1 — Data Setup</strong> before using this page.")

master   = st.session_state["master"]
role_map = st.session_state["role_mapping"]
has_prod  = bool(role_map.get("product_id") or role_map.get("product_name"))
has_value = "_value" in master.columns and master["_value"].dropna().shape[0]>0

if not has_prod or not has_value:
    missing_items = ([" a <strong>product ID or name</strong>"] if not has_prod else []) + ([" a <strong>monetary value</strong>"] if not has_value else [])
    friendly_empty("Product performance data not available", f"This page needs {' and '.join(missing_items)} column(s). Upload a supplementary file below.", icon="📦")
    extra_df = missing_data_uploader(key="products", reason=f"Upload a file with product identifiers and sales values.", required_hint="product_id, SKU, product_name — plus unit_price or total.")
    if extra_df is not None:
        new_master, new_role_map = merge_extra_into_master(extra_df, master, role_map)
        st.session_state["master"]=new_master; st.session_state["role_mapping"]=new_role_map
        st.success("✅ Merged — reloading…"); st.rerun()
    st.stop()

with st.sidebar:
    st.markdown("### ⚙️ Settings")
    top_n = st.slider("Top N products", 5, 50, 20)

filtered = sidebar_date_filter(master, key="prod_date")
filtered = sidebar_category_filter(filtered, role_map, key="prod_cat")

prod_agg = None
try:
    from src.data_processor import build_product_agg
    prod_agg = build_product_agg(filtered, role_map)
except Exception as e:
    friendly_empty("Could not build product aggregation.", f"Error: {e}", icon="📦"); st.stop()

if prod_agg is None or prod_agg.empty:
    friendly_empty("No product data found after filtering.", "Try widening the date range or removing category filters.", icon="📦"); st.stop()

try:
    total_products = len(prod_agg); total_revenue = float(prod_agg["revenue"].sum())
    a_count = int((prod_agg["abc"]=="A").sum()) if "abc" in prod_agg.columns else 0
    top_prod_name = str(prod_agg.iloc[0]["product"])[:22]
    c1,c2,c3,c4 = st.columns(4)
    c1.markdown(kpi_card("Total Products",  fmt_number(total_products)),   unsafe_allow_html=True)
    c2.markdown(kpi_card("Total Revenue",   fmt_number(total_revenue,"$")), unsafe_allow_html=True)
    c3.markdown(kpi_card("Class A Products", fmt_number(a_count)),          unsafe_allow_html=True)
    c4.markdown(kpi_card("Top Product",     top_prod_name),                 unsafe_allow_html=True)
except Exception as e: friendly_empty("Could not compute KPIs.", f"Error: {e}", icon="📊")

st.markdown("---"); section_header(f"Top {top_n} Products by Revenue", "🏆")
try:
    st.plotly_chart(bar_chart(prod_agg, x="product", y="revenue", horizontal=True, title=f"Top {top_n} Products", top_n=top_n), use_container_width=True)
except Exception as e: friendly_empty("Could not render top products chart.", f"Error: {e}", icon="🏆")

if "abc" in prod_agg.columns:
    st.markdown("---"); section_header("ABC Classification", "🔤")
    st.markdown("| Class | Definition | Action |\n|-------|-----------|--------|\n| **A** | Top 80% of revenue | Protect |\n| **B** | Next 15% | Grow |\n| **C** | Bottom 5% | Review |")
    ca, cb = st.columns(2)
    with ca:
        try:
            abc_counts = prod_agg["abc"].value_counts().reset_index(); abc_counts.columns=["Class","Products"]
            st.plotly_chart(donut_chart(abc_counts, names="Class", values="Products", title="Products by ABC Class"), use_container_width=True)
        except Exception as e: friendly_empty("Could not render ABC donut.", f"Error: {e}", icon="🔤")
    with cb:
        try:
            abc_rev = prod_agg.groupby("abc")["revenue"].sum().reset_index(); abc_rev.columns=["Class","Revenue"]
            st.plotly_chart(donut_chart(abc_rev, names="Class", values="Revenue", title="Revenue by ABC Class"), use_container_width=True)
        except Exception as e: friendly_empty("Could not render ABC revenue donut.", f"Error: {e}", icon="🔤")

cat_col = role_map.get("category")
if cat_col and cat_col in filtered.columns and "_date" in filtered.columns:
    st.markdown("---"); section_header("Category Revenue Over Time", "📅")
    try:
        trend_df = filtered.dropna(subset=[cat_col,"_date","_value"]).copy()
        trend_df["month"] = trend_df["_date"].dt.to_period("M").dt.to_timestamp()
        trend_agg = trend_df.groupby([cat_col,"month"])["_value"].sum().reset_index().rename(columns={cat_col:"category","_value":"revenue"})
        if trend_agg.empty or trend_agg["month"].nunique()<2:
            friendly_empty("Not enough monthly data for category trend.", "At least 2 months needed.", icon="📅")
        else:
            fig4 = px.line(trend_agg, x="month", y="revenue", color="category", template="plotly_dark", color_discrete_sequence=px.colors.qualitative.Plotly, title="Monthly Revenue by Category")
            fig4.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig4, use_container_width=True)
    except Exception as e: friendly_empty("Could not render category trend.", f"Error: {e}", icon="📅")

price_col = role_map.get("price")
if price_col and price_col in filtered.columns:
    st.markdown("---"); section_header("Price Distribution", "💲")
    try:
        price_data = pd.to_numeric(filtered[price_col], errors="coerce").dropna()
        if price_data.empty: friendly_empty("No valid price values found.")
        else:
            fig5 = px.histogram(price_data.to_frame("price"), x="price", nbins=50, template="plotly_dark", color_discrete_sequence=["#3B82F6"], title="Product Price Distribution")
            fig5.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
            st.plotly_chart(fig5, use_container_width=True)
    except Exception as e: friendly_empty("Could not render price distribution.", f"Error: {e}", icon="💲")

st.markdown("---"); section_header("Product Detail Table", "📋")
try:
    display_cols = [c for c in ["product","revenue","abc","quantity","category"] if c in prod_agg.columns]
    fmt: dict = {"revenue":"${:,.2f}"}
    if "quantity" in prod_agg.columns: fmt["quantity"]="{:,.0f}"
    st.dataframe(prod_agg[display_cols].head(top_n).style.format(fmt), use_container_width=True)
except Exception as e: friendly_empty("Could not render product table.", f"Error: {e}", icon="📋")

insights: list = []
try:
    if "abc" in prod_agg.columns:
        a_prods=prod_agg[prod_agg["abc"]=="A"]; c_prods=prod_agg[prod_agg["abc"]=="C"]; grand=float(prod_agg["revenue"].sum())
        if grand>0:
            insights.append(f"**{len(a_prods)} Class-A products** drive **{float(a_prods['revenue'].sum())/grand*100:.1f}%** of total revenue.")
            if not c_prods.empty: insights.append(f"**{len(c_prods)} Class-C products** contribute only **{fmt_number(float(c_prods['revenue'].sum()),'$')}** combined.")
    if "category" in prod_agg.columns:
        insights.append(f"Category **{prod_agg.groupby('category')['revenue'].sum().idxmax()}** leads all categories in revenue.")
except Exception: pass

if not insights: insights.append("Add product and value data to unlock performance insights.")
ai_insight_box(insights, "🤖 AI Product Insight")

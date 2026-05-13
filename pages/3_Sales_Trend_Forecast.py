"""pages/3_Sales_Trend_Forecast.py
Fix: forecasting runs outside st.spinner to prevent WebSocket disconnect.
Prophet/XGBoost subprocess spawning inside a spinner drops the connection.
Default method changed to linear_trend (instant, zero subprocess risk).
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import plotly.express as px
import streamlit as st
from src.forecasting import forecast_revenue, mom_growth
from src.ui_helpers import (
    ai_insight_box, friendly_empty, merge_extra_into_master,
    missing_data_uploader, page_css, safe_stop, section_header,
    sidebar_date_filter,
)
from src.viz_utils import fmt_number, kpi_card, revenue_line
from src._branding import inject_sidebar_logo

st.set_page_config(page_title="Sales Trend · Novalytics", page_icon="📈", layout="wide")
st.markdown(page_css(), unsafe_allow_html=True)
inject_sidebar_logo()
st.title("📈 Sales Trend & Forecasting")

# ── Guard ─────────────────────────────────────────────────────────────────────
if "master" not in st.session_state or "role_mapping" not in st.session_state:
    safe_stop("Please complete <strong>1 — Data Setup</strong> before using this page.")

master   = st.session_state["master"]
role_map = st.session_state["role_mapping"]

has_date  = "_date"  in master.columns and master["_date"].dropna().shape[0] > 0
has_value = "_value" in master.columns and master["_value"].dropna().shape[0] > 0

if not has_date or not has_value:
    missing_items = []
    if not has_date:  missing_items.append("an <strong>order date</strong> column")
    if not has_value: missing_items.append("a <strong>revenue / total value</strong> column")
    friendly_empty(
        "Sales trend data not available",
        f"This page needs {' and '.join(missing_items)}, but those columns were not found. "
        "Upload a supplementary file below.",
        icon="📈",
    )
    extra_df = missing_data_uploader(
        key="sales_trend",
        reason=f"Your primary CSV is missing {' and '.join(missing_items)}. Upload a file with dates and revenue totals.",
        required_hint="Date: order_date, created_at. Value: total, revenue, payment_value.",
    )
    if extra_df is not None:
        new_master, new_role_map = merge_extra_into_master(extra_df, master, role_map)
        st.session_state["master"] = new_master
        st.session_state["role_mapping"] = new_role_map
        st.success("✅ File merged — reloading…")
        st.rerun()
    st.stop()

# ── Sidebar ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("### ⚙️ Settings")
    freq_options  = {"Daily": "D", "Weekly": "W-SUN", "Monthly": "ME"}
    freq_label    = st.selectbox("Aggregation", list(freq_options.keys()), index=0)
    freq_code     = freq_options[freq_label]
    forecast_days = st.slider("Forecast horizon (days)", 7, 90, 30, step=7)

    # KEY FIX: linear_trend is the default.
    # Prophet spawns cmdstan subprocesses inside a thread which drops the
    # Streamlit WebSocket. Linear trend is pure numpy — zero subprocess risk.
    method = st.radio(
        "Forecast method",
        ["linear_trend", "xgboost", "prophet"],
        index=0,
        help=(
            "linear_trend — instant, always stable ✅ recommended\n"
            "xgboost — fast ML, no subprocess risk ✅\n"
            "prophet — best quality but may disconnect ⚠️"
        ),
    )
    st.markdown("---")

# ── Date filter ───────────────────────────────────────────────────────────────
filtered = sidebar_date_filter(master, key="sales_date")

# ── Build time-series ─────────────────────────────────────────────────────────
def _build_ts(df: pd.DataFrame, freq: str):
    try:
        ts = (
            df.dropna(subset=["_date", "_value"])
            .set_index("_date")["_value"]
            .resample(freq)
            .sum()
            .reset_index()
            .rename(columns={"_date": "date", "_value": "revenue"})
        )
        return ts if not ts.empty else None
    except Exception:
        return None

ts = _build_ts(filtered, freq_code)
if ts is None or ts.empty:
    friendly_empty(
        "No revenue data for the selected date range.",
        "Try widening the date range in the sidebar.",
    )
    st.stop()

# ── KPI row ───────────────────────────────────────────────────────────────────
total_rev = float(ts["revenue"].sum())
avg_per   = float(ts["revenue"].mean())
peak_val  = float(ts["revenue"].max())
mom       = mom_growth(ts)
mom_str   = f"{'▲' if mom and mom > 0 else '▼'} {abs(mom):.1f}%" if mom is not None else "N/A"

c1, c2, c3, c4 = st.columns(4)
c1.markdown(kpi_card("Total Revenue",       fmt_number(total_rev, "$")), unsafe_allow_html=True)
c2.markdown(kpi_card(f"Avg / {freq_label}", fmt_number(avg_per,   "$")), unsafe_allow_html=True)
c3.markdown(kpi_card("Peak Revenue",        fmt_number(peak_val,  "$")), unsafe_allow_html=True)
c4.markdown(kpi_card("MoM Growth",          mom_str),                     unsafe_allow_html=True)
st.markdown("---")

section_header("Revenue Trend & Forecast", "📊")

# ── KEY FIX: run forecast OUTSIDE st.spinner ──────────────────────────────────
# st.spinner holds the WebSocket open during execution. If the forecast method
# internally spawns OS subprocesses (Prophet → cmdstan), the process forking
# corrupts the WebSocket state and Streamlit disconnects.
#
# Solution:
#   1. Show a plain st.info() progress message (no WebSocket lock)
#   2. Run forecast_revenue() as normal Python (no spinner, no thread lock)
#   3. Clear the message and render results
#
_progress = st.empty()
_progress.info("⏳ Computing forecast… please wait.")

fc_df, fc_method, fc_warn = None, "none", ""
try:
    fc_df, fc_method, fc_warn = forecast_revenue(
        ts, periods=forecast_days, method=method
    )
except Exception as ex:
    fc_warn = f"Unexpected forecasting error: {ex}"

_progress.empty()   # remove the "please wait" message

if fc_warn:
    st.info(f"ℹ️ {fc_warn}")

# ── Method badge ──────────────────────────────────────────────────────────────
METHOD_LABELS = {
    "prophet":      "🔮 Prophet",
    "xgboost":      "⚡ XGBoost",
    "linear_trend": "📏 Linear Trend",
}
method_label = METHOD_LABELS.get(fc_method, fc_method)
if fc_df is not None:
    st.caption(f"Forecast method used: **{method_label}**")

# ── Revenue chart ─────────────────────────────────────────────────────────────
try:
    fig = revenue_line(ts, fc_df)
    title_suffix = (
        f" + {forecast_days}d Forecast ({method_label})"
        if fc_df is not None else " (forecast unavailable)"
    )
    fig.update_layout(title=f"Revenue Trend{title_suffix}")
    st.plotly_chart(fig, use_container_width=True)
except Exception as e:
    friendly_empty("Could not render revenue chart.", f"Error: {e}", icon="📊")

# ── Forecast summary ──────────────────────────────────────────────────────────
fc_future = None
if fc_df is not None:
    try:
        hist_end  = ts["date"].max()
        fc_future = fc_df[fc_df["ds"] > hist_end]
        if not fc_future.empty:
            st.info(
                f"📅 **{forecast_days}-day forecast total:** "
                f"**{fmt_number(float(fc_future['yhat'].sum()), '$')}**  |  "
                f"Daily avg: **{fmt_number(float(fc_future['yhat'].mean()), '$')}**"
            )
    except Exception:
        pass

# ── Period breakdown ──────────────────────────────────────────────────────────
st.markdown("---")
section_header(f"Revenue by {freq_label}", "🗂️")
try:
    fmt_map  = {"D": "%Y-%m-%d", "W-SUN": "W%W %Y", "ME": "%b %Y"}
    ts_view  = ts.copy()
    ts_view["period"] = pd.to_datetime(ts_view["date"]).dt.strftime(
        fmt_map.get(freq_code, "%Y-%m-%d")
    )
    ca, cb = st.columns(2)
    with ca:
        top10 = ts_view.nlargest(10, "revenue")[["period", "revenue"]].reset_index(drop=True)
        top10.index += 1
        st.markdown("**Top 10 Periods**")
        st.dataframe(top10.style.format({"revenue": "${:,.2f}"}), use_container_width=True)
    with cb:
        bot10 = ts_view.nsmallest(10, "revenue")[["period", "revenue"]].reset_index(drop=True)
        bot10.index += 1
        st.markdown("**Bottom 10 Periods**")
        st.dataframe(bot10.style.format({"revenue": "${:,.2f}"}), use_container_width=True)
except Exception as e:
    friendly_empty("Could not build period breakdown.", f"Error: {e}", icon="🗂️")

# ── Day-of-week chart ─────────────────────────────────────────────────────────
dow_avg = None
if freq_code == "D":
    st.markdown("---")
    section_header("Average Revenue by Day of Week", "📅")
    try:
        ts_hm       = ts.copy()
        ts_hm["dow"] = pd.to_datetime(ts_hm["date"]).dt.day_name()
        dow_order   = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
        dow_avg     = (
            ts_hm.groupby("dow")["revenue"]
            .mean()
            .reindex(dow_order)
            .reset_index()
        )
        dow_avg.columns = ["Day", "Avg Revenue"]
        fig2 = px.bar(
            dow_avg, x="Day", y="Avg Revenue",
            color="Avg Revenue", color_continuous_scale="Blues",
            template="plotly_dark", title="Avg Revenue by Day of Week",
        )
        fig2.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            showlegend=False,
        )
        st.plotly_chart(fig2, use_container_width=True)
    except Exception as e:
        friendly_empty("Could not render day-of-week chart.", f"Error: {e}", icon="📅")
        dow_avg = None

# ── AI Insight ────────────────────────────────────────────────────────────────
insights: list = []
try:
    if mom is not None:
        direction = "up" if mom > 0 else "down"
        severity  = "strong" if abs(mom) > 20 else ("moderate" if abs(mom) > 5 else "slight")
        insights.append(
            f"Revenue is trending **{direction}** MoM by **{abs(mom):.1f}%** "
            f"— a {severity} {'growth' if mom > 0 else 'decline'}."
        )
    if fc_future is not None and not fc_future.empty:
        avg_hist = float(ts["revenue"].mean())
        avg_fc   = float(fc_future["yhat"].mean())
        insights.append(
            f"Forecast ({method_label}) shows "
            f"**{'growth' if avg_fc > avg_hist else 'softening'}** "
            f"over the next {forecast_days} days. "
            f"Expected daily avg: **{fmt_number(avg_fc, '$')}** "
            f"vs current **{fmt_number(avg_hist, '$')}**."
        )
    if dow_avg is not None and not dow_avg.empty:
        best  = dow_avg.loc[dow_avg["Avg Revenue"].idxmax(), "Day"]
        worst = dow_avg.loc[dow_avg["Avg Revenue"].idxmin(), "Day"]
        insights.append(
            f"**{best}** is the strongest revenue day; **{worst}** is the weakest."
        )
except Exception:
    pass

if not insights:
    insights.append("Add more historical data to enable richer trend analysis.")

ai_insight_box(insights, "🤖 AI Sales Insight")
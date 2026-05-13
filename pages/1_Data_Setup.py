"""pages/1_Data_Setup.py"""
import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import pandas as pd
import streamlit as st
from src.column_detector import CONF_HIGH, CONF_LOW, CONF_MEDIUM, ROLE_KEYWORDS, ColumnRoleDetector
from src.data_processor import build_master
from src.ui_helpers import friendly_empty, page_css, warn_box
from src._branding import inject_sidebar_logo

st.set_page_config(page_title="Data Setup · Novalytics", page_icon="📂", layout="wide")
st.markdown(page_css(), unsafe_allow_html=True)
inject_sidebar_logo()
st.title("📂 Data Setup")
st.markdown("Upload your e-commerce CSV(s). Novalytics will automatically detect column roles — no configuration needed.")

uploaded = st.file_uploader("Upload one or more CSV files", type=["csv"], accept_multiple_files=True, help="Supports any e-commerce export: Shopify, WooCommerce, Olist, custom ERP, etc.")

if not uploaded:
    st.info("⬆️  Please upload at least one CSV file to begin.")
    if "role_mapping" in st.session_state and st.session_state["role_mapping"]:
        st.success("✅ Previously loaded data is still in session. Navigate to any analysis page.")
    st.stop()

@st.cache_data(show_spinner="Reading CSV files…")
def _load_csvs(files):
    results = {}
    for f in files:
        try:
            df = pd.read_csv(f, low_memory=False)
            results[f.name] = df if not df.empty else "File is empty."
        except Exception as e:
            results[f.name] = f"Could not read: {e}"
    return results

raw = _load_csvs(uploaded)
valid_dfs = {k: v for k, v in raw.items() if isinstance(v, pd.DataFrame)}
error_dfs = {k: v for k, v in raw.items() if not isinstance(v, pd.DataFrame)}

for name, err in error_dfs.items():
    warn_box(f"<strong>{name}</strong> — {err}")

if not valid_dfs:
    friendly_empty("No valid CSV files could be loaded.", "Check that your files are properly formatted CSV files.", icon="❌")
    st.stop()

with st.expander(f"📄 Loaded {len(valid_dfs)} file(s) — click to preview", expanded=False):
    for name, df in valid_dfs.items():
        st.markdown(f"**{name}** — {len(df):,} rows × {len(df.columns)} columns")
        st.dataframe(df.head(5), use_container_width=True)
        st.markdown("---")

if len(valid_dfs) == 1:
    combined_df = list(valid_dfs.values())[0]
else:
    try:
        dfs_list = list(valid_dfs.values())
        col_sets = [set(d.columns) for d in dfs_list]
        ref_cols = col_sets[0]
        overlaps = [len(ref_cols & s)/max(len(ref_cols | s),1) for s in col_sets[1:]]
        avg_overlap = sum(overlaps)/len(overlaps) if overlaps else 0
        if avg_overlap >= 0.5:
            combined_df = pd.concat(dfs_list, ignore_index=True)
            st.success(f"✅ {len(valid_dfs)} files merged ({len(combined_df):,} total rows).")
        else:
            combined_df = max(dfs_list, key=len)
            st.warning("⚠️ Files have very different schemas. Using the largest file.")
    except Exception as e:
        combined_df = max(valid_dfs.values(), key=len)
        warn_box(f"Could not merge files ({e}). Using the largest file.")

st.session_state["combined_df"] = combined_df

st.markdown("---")
st.subheader("🔍 Auto-Detected Column Roles")

@st.cache_data(show_spinner="Running auto-detection…")
def _run_detection(df):
    detector = ColumnRoleDetector(df)
    detections = detector.detect()
    return detections, detector.to_summary_df(detections), detector

detections, summary_df, detector = _run_detection(combined_df)

if summary_df.empty or len(detections) == 0:
    friendly_empty("No column roles could be detected.", "Use the manual assignment section below to map columns yourself.", icon="🔍")
else:
    CONF_COLOURS = {CONF_HIGH:"color:#3ECFCF;font-weight:600", CONF_MEDIUM:"color:#FFD93D;font-weight:600", CONF_LOW:"color:#FF6B6B;font-weight:600"}
    def _colour_conf(val): return CONF_COLOURS.get(val,"")
    try:
        st.dataframe(summary_df.style.map(_colour_conf, subset=["Confidence"]), use_container_width=True, height=min(40+35*len(summary_df),600))
    except:
        st.dataframe(summary_df, use_container_width=True)

    with st.expander("🔬 Debug: All role scores (advanced)", expanded=False):
        try:
            all_scores = detector.detect_all_scores()
            threshold  = st.slider("Minimum combined score", 0.0, 1.0, 0.20, step=0.05, key="debug_threshold")
            st.dataframe(all_scores[all_scores["combined_score"]>=threshold], use_container_width=True, height=400)
        except Exception as e:
            st.info(f"Debug scores unavailable: {e}")

st.markdown("---")
st.subheader("✏️ Correct Low / Medium Confidence Detections")

role_mapping = {row["Role"]: row["Column"] for _, row in summary_df.iterrows()}
correctable  = summary_df[summary_df["Confidence"].isin([CONF_MEDIUM, CONF_LOW])].copy()

if correctable.empty:
    st.success("✅ All detected roles are High confidence — no corrections needed!")
else:
    st.markdown('<div class="info-box">Review Medium/Low confidence detections below. Select the correct column or choose <em>— skip —</em> to exclude a role.</div>', unsafe_allow_html=True)
    all_cols = ["— skip —"] + list(combined_df.columns)
    for _, row in correctable.iterrows():
        role = row["Role"]; current_col = row["Column"]; conf_label = row["Confidence"]
        idx  = all_cols.index(current_col) if current_col in all_cols else 0
        chosen = st.selectbox(f"**{role}** — currently `{current_col}` ({'⚠️ Medium' if conf_label==CONF_MEDIUM else '🔴 Low'})", options=all_cols, index=idx, key=f"correction_{role}")
        if chosen == "— skip —": role_mapping.pop(role, None)
        else: role_mapping[role] = chosen

with st.expander("➕ Manually assign additional roles", expanded=False):
    unmapped = [r for r in ROLE_KEYWORDS if r not in role_mapping]
    if unmapped:
        for role in unmapped:
            chosen = st.selectbox(role, options=["— skip —"]+list(combined_df.columns), index=0, key=f"manual_{role}")
            if chosen != "— skip —": role_mapping[role] = chosen
    else:
        st.markdown("All known roles are already assigned.")

st.markdown("---")
col_a, col_b = st.columns([3,1])
with col_a:
    st.markdown(f"**{len(role_mapping)} roles** assigned and ready.")
with col_b:
    proceed = st.button("✅ Accept & Proceed", use_container_width=True)

if proceed:
    with st.spinner("Building analytical views…"):
        try:
            master = build_master(combined_df, role_mapping)
        except Exception as e:
            warn_box(f"Could not build master view: {e}.")
            st.stop()

        st.session_state["role_mapping"] = role_mapping
        st.session_state["master"]       = master
        st.session_state["dataframes"]   = valid_dfs

        has_date  = "_date"  in master.columns
        has_value = "_value" in master.columns
        has_cust  = bool(role_mapping.get("customer_id") and role_mapping["customer_id"] in master.columns)
        has_prod  = bool(role_mapping.get("product_id") or role_mapping.get("product_name"))
        has_rv_t  = bool(role_mapping.get("review_text")  and role_mapping["review_text"]  in master.columns)
        has_rv_s  = bool(role_mapping.get("review_score") and role_mapping["review_score"] in master.columns)
        has_geo   = any(role_mapping.get(r) in master.columns for r in ["city","state","country"] if role_mapping.get(r))

        available = {"sales_trend":has_date and has_value,"customers":has_cust and has_date and has_value,"products":has_prod and has_value,"reviews":has_rv_t or has_rv_s,"anomalies":has_date or has_value,"geography":has_geo}
        st.session_state["available_modules"] = [k for k,v in available.items() if v]

        try:
            os.makedirs("mappings", exist_ok=True)
            with open("mappings/last_mapping.json","w") as fh: json.dump(role_mapping, fh, indent=2)
        except: pass

    st.success("✅ Setup complete! Navigate to any analysis page in the sidebar.")
    st.markdown("---")
    st.subheader("📋 What's Now Available")
    MODULE_LABELS = {"sales_trend":("📈 Sales Trend & Forecast","date + value"),"customers":("👥 Customer Segmentation","customer_id + date + value"),"products":("📦 Product Performance","product + value"),"reviews":("⭐ Reviews & Sentiment","review text or rating"),"anomalies":("🚨 Anomaly Detection","date or value"),"geography":("🌍 Geography","city / state / country")}
    for mod,(label,req) in MODULE_LABELS.items():
        is_on = mod in st.session_state.get("available_modules",[])
        st.markdown(f"{'✅' if is_on else '❌'} **{label}**{'  ' if is_on else f'  *(needs: {req})*'}")
    with st.expander("📋 Full Role Mapping", expanded=False):
        st.json(role_mapping)

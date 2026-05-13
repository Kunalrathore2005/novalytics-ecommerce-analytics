"""
src/ui_helpers.py
─────────────────
Shared UI building blocks used by every page.
"""
from __future__ import annotations
from typing import Dict, List, Optional, Tuple
import pandas as pd
import streamlit as st


def page_css() -> str:
    return """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;700&display=swap');
    html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
    h1, h2, h3 { font-family: 'Space Mono', monospace; }
    .kpi-card { background:#1A1A2E; border:1px solid #2A2A4A; border-radius:12px; padding:1.2rem 1.5rem; text-align:center; }
    .kpi-value { font-size:1.8rem; font-weight:700; color:#3B82F6; }
    .kpi-label { font-size:0.8rem; color:#888; text-transform:uppercase; letter-spacing:1px; }
    .kpi-delta { font-size:0.75rem; color:#3ECFCF; margin-top:0.2rem; }
    .info-box { background:#1A1A2E; border-left:3px solid #3B82F6; border-radius:0 8px 8px 0; padding:1rem 1.2rem; margin:0.8rem 0; font-size:0.9rem; color:#B8B8D0; }
    .warn-box { background:#1F1A10; border-left:3px solid #FFD93D; border-radius:0 8px 8px 0; padding:1rem 1.2rem; margin:0.8rem 0; font-size:0.9rem; color:#D0C0A0; }
    .empty-state { background:#12121F; border:1.5px dashed #2A2A4A; border-radius:14px; padding:2.5rem 2rem; text-align:center; margin:1.5rem 0; }
    .empty-state .es-icon  { font-size:2.4rem; margin-bottom:0.5rem; }
    .empty-state .es-title { font-size:1.05rem; font-weight:600; color:#888; margin-bottom:0.4rem; }
    .empty-state .es-hint  { font-size:0.82rem; color:#555; line-height:1.5; }
    .upload-nudge { background:#1A1A2E; border:1px solid #3A3A5A; border-radius:12px; padding:1.2rem 1.5rem; margin:1rem 0; }
    .upload-nudge .un-title  { font-size:0.95rem; font-weight:600; color:#B8B8D0; margin-bottom:0.5rem; }
    .upload-nudge .un-reason { font-size:0.88rem; color:#9090B0; margin-bottom:0.6rem; line-height:1.5; }
    .upload-nudge .un-hint   { font-size:0.78rem; color:#606080; margin-top:0.4rem; }
    .status-high   { color:#3ECFCF; font-weight:600; }
    .status-medium { color:#FFD93D; font-weight:600; }
    .status-low    { color:#FF6B6B; font-weight:600; }
    .stButton > button { background:linear-gradient(135deg,#3B82F6,#7C3AED); color:white; border:none; border-radius:8px; font-weight:600; letter-spacing:0.4px; transition:opacity 0.18s; }
    .stButton > button:hover { opacity:0.85; }
    section[data-testid="stSidebar"] { background:#0D0D1A; border-right:1px solid #1E1E3A; }
    </style>
    """


def section_header(title: str, icon: str = "") -> None:
    prefix = f"{icon} " if icon else ""
    st.subheader(f"{prefix}{title}")


def safe_stop(message: str) -> None:
    st.markdown(f'<div class="warn-box">⚠️ &nbsp;<strong>Action needed</strong><br>{message}</div>', unsafe_allow_html=True)
    st.markdown("👈 Use the **sidebar** to go to **1 — Data Setup** and upload your CSV file first.")
    st.stop()


def friendly_empty(title: str, hint: str = "", icon: str = "📭") -> None:
    hint_html = f'<div class="es-hint">{hint}</div>' if hint else ""
    st.markdown(f'<div class="empty-state"><div class="es-icon">{icon}</div><div class="es-title">{title}</div>{hint_html}</div>', unsafe_allow_html=True)


def warn_box(message: str) -> None:
    st.markdown(f'<div class="warn-box">⚠️ &nbsp;{message}</div>', unsafe_allow_html=True)


def missing_data_uploader(key: str, reason: str, required_hint: str = "") -> Optional[pd.DataFrame]:
    hint_html = f'<div class="un-hint">💡 The file should contain: {required_hint}</div>' if required_hint else ""
    st.markdown(f'<div class="upload-nudge"><div class="un-title">📂 Upload additional data</div><div class="un-reason">{reason}</div>{hint_html}</div>', unsafe_allow_html=True)
    uploaded = st.file_uploader("Choose a supplementary CSV file", type=["csv"], key=f"extra_upload_{key}", help="This file is only used for this section.")
    if uploaded is None:
        return None
    try:
        df = pd.read_csv(uploaded, low_memory=False)
        if df.empty:
            warn_box(f"The file <strong>{uploaded.name}</strong> appears to be empty.")
            return None
        st.success(f"✅ **{uploaded.name}** loaded — {len(df):,} rows × {len(df.columns)} columns.")
        with st.expander("Preview uploaded file", expanded=False):
            st.dataframe(df.head(5), use_container_width=True)
        return df
    except Exception as e:
        friendly_empty("Could not read the uploaded file.", f"Error: {e}. Make sure the file is a valid CSV.", icon="❌")
        return None


def merge_extra_into_master(extra_df: pd.DataFrame, existing_master: pd.DataFrame, existing_role_map: Dict[str, str]) -> Tuple[pd.DataFrame, Dict[str, str]]:
    try:
        from src.column_detector import ColumnRoleDetector
        from src.data_processor import build_master
        detector     = ColumnRoleDetector(extra_df)
        new_detects  = detector.detect()
        updated_role_map = dict(existing_role_map)
        for role, det in new_detects.items():
            if role not in updated_role_map:
                updated_role_map[role] = det.column
        extra_master = build_master(extra_df, updated_role_map)
        combined = pd.concat([existing_master, extra_master], ignore_index=True, sort=False)
        return combined, updated_role_map
    except Exception as e:
        warn_box(f"Could not merge the supplementary file: {e}. Your existing data is unchanged.")
        return existing_master, existing_role_map


def ai_insight_box(insights: List[str], title: str = "🤖 AI Business Insight") -> None:
    st.markdown("---")
    with st.expander(title, expanded=False):
        if not insights:
            st.markdown("_No insights available yet — upload more complete data to enable business analysis._")
            return
        for line in insights:
            st.markdown(f"- {line}")


def sidebar_date_filter(master: pd.DataFrame, key: str = "date_filter") -> pd.DataFrame:
    if "_date" not in master.columns:
        return master
    valid = master["_date"].dropna()
    if valid.empty:
        return master
    try:
        min_d = valid.min().date()
        max_d = valid.max().date()
    except Exception:
        return master
    dr = st.sidebar.date_input("Date range", value=(min_d, max_d), min_value=min_d, max_value=max_d, key=key)
    if isinstance(dr, (list, tuple)) and len(dr) == 2:
        try:
            from src.data_processor import filter_by_date
            return filter_by_date(master, dr[0], dr[1])
        except Exception:
            return master
    return master


def sidebar_category_filter(master: pd.DataFrame, role_map: Dict[str, str], key: str = "cat_filter") -> pd.DataFrame:
    cat_col = role_map.get("category")
    if not cat_col or cat_col not in master.columns:
        return master
    cats = sorted(master[cat_col].dropna().unique().tolist())
    if not cats:
        return master
    selected = st.sidebar.multiselect("Category", options=cats, default=[], placeholder="All categories", key=key)
    if selected:
        return master[master[cat_col].isin(selected)]
    return master

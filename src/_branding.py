"""
src/_branding.py
────────────────
Centralised Novalytics branding.
Import and call `inject_sidebar_logo()` once at the top of any page.
"""
from __future__ import annotations

import base64
import os

import streamlit as st

# ── Resolve logo path relative to this file ───────────────────────────────────
_ASSETS_DIR = os.path.join(os.path.dirname(__file__), "..", "assets")
_LOGO_PATH  = os.path.join(_ASSETS_DIR, "novalytics_logo.png")

APP_NAME    = "Novalytics"
APP_TAGLINE = "AI-Powered E-Commerce Insights"


def _logo_b64() -> str:
    """Return the logo as a base64-encoded PNG string, or '' on failure."""
    try:
        with open(_LOGO_PATH, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except Exception:
        return ""


# Cache at module level — only read from disk once per session
_LOGO_DATA: str = _logo_b64()


def logo_img_tag(height: int = 52) -> str:
    """Return an <img> HTML tag for the Novalytics logo."""
    if not _LOGO_DATA:
        return f"<span style='font-size:1.1rem;font-weight:700;color:#3B82F6;'>{APP_NAME}</span>"
    return (
        f'<img src="data:image/png;base64,{_LOGO_DATA}" '
        f'style="height:{height}px;object-fit:contain;" '
        f'alt="{APP_NAME} Logo">'
    )


def inject_sidebar_logo() -> None:
    """
    Inject the Novalytics logo + app name into the sidebar header.
    Call once at the top of each page after st.set_page_config().
    """
    st.sidebar.markdown(
        f"""
        <div style="
            padding: 0.8rem 0.6rem 0.6rem 0.6rem;
            margin-bottom: 0.5rem;
            border-bottom: 1px solid #1E1E3A;
            text-align: left;
        ">
            {logo_img_tag(height=44)}
            <div style="
                font-size: 0.7rem;
                color: #6B7280;
                margin-top: 0.3rem;
                letter-spacing: 0.4px;
            ">{APP_TAGLINE}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

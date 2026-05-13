import base64
import os
import streamlit as st

st.set_page_config(
    page_title="Novalytics — AI-Powered E-Commerce Insights",
    page_icon="🔮",
    layout="wide",
    initial_sidebar_state="expanded",
)

def load_logo():
    logo_path = os.path.join(
        os.path.dirname(__file__),
        "assets",
        "novalytics_logo.png"
    )

    try:
        with open(logo_path, "rb") as f:
            return base64.b64encode(f.read()).decode()
    except:
        return ""

logo_b64 = load_logo()

logo_html = (
    f'''
    <img
        src="data:image/png;base64,{logo_b64}"
        style="height:90px;object-fit:contain;margin-bottom:0.5rem;"
        alt="Novalytics Logo"
    >
    '''
    if logo_b64 else ""
)

st.markdown(
    """
    <style>
    @import url('https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=DM+Sans:wght@300;400;500;700&display=swap');

    html, body, [class*="css"] {
        font-family: 'DM Sans', sans-serif;
    }

    h1, h2, h3 {
        font-family: 'Space Mono', monospace;
    }

    .nova-headline {
        font-size: 2.6rem;
        font-weight: 700;
        font-family: 'Space Mono', monospace;
        background: linear-gradient(135deg, #3B82F6 0%, #7C3AED 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        line-height: 1.2;
        margin: 0.4rem 0 0.2rem 0;
    }

    .nova-subheadline {
        font-size: 1.15rem;
        font-weight: 600;
        color: #A5B4FC;
        margin-bottom: 0.6rem;
        letter-spacing: 0.2px;
    }

    .nova-description {
        font-size: 0.97rem;
        color: #94A3B8;
        max-width: 620px;
        line-height: 1.65;
        margin-bottom: 1.8rem;
    }

    .info-box {
        background: #1A1A2E;
        border-left: 3px solid #3B82F6;
        border-radius: 0 8px 8px 0;
        padding: 1rem 1.2rem;
        margin: 1rem 0;
        font-size: .9rem;
        color: #B8B8D0;
    }

    .kpi-card {
        background: #1A1A2E;
        border: 1px solid #2A2A4A;
        border-radius: 12px;
        padding: 1.2rem 1.5rem;
        text-align: center;
    }

    .kpi-value {
        font-size: 1.8rem;
        font-weight: 700;
        color: #3B82F6;
    }

    .kpi-label {
        font-size: 0.8rem;
        color: #888;
        text-transform: uppercase;
        letter-spacing: 1px;
    }

    .stButton > button {
        background: linear-gradient(135deg, #3B82F6, #7C3AED);
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
        letter-spacing: 0.4px;
        transition: opacity 0.18s;
    }

    .stButton > button:hover {
        opacity: 0.85;
    }

    section[data-testid="stSidebar"] {
        background: #0D0D1A;
        border-right: 1px solid #1E1E3A;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

st.markdown(logo_html, unsafe_allow_html=True)

st.markdown(
    '<div class="nova-headline">Novalytics</div>',
    unsafe_allow_html=True,
)

st.markdown(
    '''
    <div class="nova-subheadline">
        AI-Powered E-Commerce Insights & Analytics
    </div>
    ''',
    unsafe_allow_html=True,
)

st.markdown(
    '''
    <div class="nova-description">
        Analyze sales, customer trends, product performance,
        and business growth with intelligent AI-driven insights
        designed for modern e-commerce.
    </div>
    ''',
    unsafe_allow_html=True,
)

col1, col2, col3 = st.columns(3)

with col1:
    st.markdown(
        """
        <div class="info-box">
            <b>🔍 Auto-Detection</b><br>
            Upload any e-commerce CSV. Fuzzy matching +
            statistical heuristics detect column roles
            automatically — no configuration needed.
        </div>
        """,
        unsafe_allow_html=True,
    )

with col2:
    st.markdown(
        """
        <div class="info-box">
            <b>📊 Adaptive Modules</b><br>
            Only shows analysis modules your data supports.
            Missing columns? Sections are gracefully skipped
            with clear guidance.
        </div>
        """,
        unsafe_allow_html=True,
    )

with col3:
    st.markdown(
        """
        <div class="info-box">
            <b>🤖 AI Summaries</b><br>
            Every page includes plain-language business
            interpretation of charts, trends,
            and anomalies found in your data.
        </div>
        """,
        unsafe_allow_html=True,
    )

st.markdown("---")

st.markdown("### 🚀 Getting Started")

st.markdown(
    """
    1. Go to **1 — Data Setup** in the sidebar  
    2. Upload one or more CSV files  
    3. Review the auto-detected column roles  
    4. Click **Accept & Proceed**  
    5. Explore the analysis pages
    """
)

if "role_mapping" in st.session_state and st.session_state["role_mapping"]:
    st.success(
        "✅ Data already loaded. Navigate to analysis pages from the sidebar."
    )
else:
    st.info(
        "⬆️ No data loaded yet. Start with **1 — Data Setup**."
    )
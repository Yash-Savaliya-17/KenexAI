"""Anthropic-inspired custom CSS theme for Streamlit.

Call inject_custom_css() at the top of every page, after st.set_page_config().
"""

import streamlit as st

# ── Color Tokens (importable for charts and custom HTML) ──

COLORS = {
    "primary": "#D97757",
    "primary_hover": "#C4684A",
    "primary_light": "#F0D4C8",
    "bg": "#FFFDF9",
    "bg_secondary": "#F3ECE2",
    "sidebar_bg": "#1E1E2C",
    "sidebar_bg_secondary": "#2A2A3C",
    "sidebar_text": "#E5DDD3",
    "text": "#1A1A2E",
    "text_secondary": "#5C5C6E",
    "border": "#DDD5CA",
    "success": "#5B8C7A",
    "warning": "#C4956A",
    "error": "#C45B5B",
}

CHART_COLORS = [
    "#D97757",  # terra-cotta
    "#5B8C7A",  # sage green
    "#8B7355",  # warm umber
    "#C4956A",  # caramel
    "#6B8FA3",  # steel blue
    "#A67C94",  # dusty mauve
]

# ── Plotly layout defaults ──

PLOTLY_LAYOUT = dict(
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Space Grotesk, sans-serif", color="#1A1A2E"),
    title_font=dict(family="Space Grotesk, sans-serif", size=16, color="#1A1A2E"),
    margin=dict(l=10, r=10, t=40, b=10),
    colorway=CHART_COLORS,
)


def inject_custom_css():
    """Inject Anthropic-inspired custom CSS into the Streamlit page."""
    st.markdown(_CSS, unsafe_allow_html=True)


_CSS = """
<style>
/* ── Google Fonts ── */
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=Space+Mono:wght@400;700&display=swap');

/* ── Global Typography ── */
html, body, [class*="css"] {
    font-family: 'Space Grotesk', sans-serif;
}
h1, h2, h3, h4, h5, h6 {
    font-family: 'Space Grotesk', sans-serif;
    font-weight: 600;
    color: #1A1A2E;
}
code, pre, .stCodeBlock {
    font-family: 'Space Mono', monospace;
}

/* ── Main Container ── */
.stApp {
    background-color: #FFFDF9;
}
.main .block-container {
    max-width: 1200px;
    padding-top: 2rem;
    padding-bottom: 2rem;
}

/* ── Metric Cards ── */
[data-testid="stMetric"] {
    background-color: #F3ECE2;
    border: 1px solid #DDD5CA;
    border-radius: 0.5rem;
    padding: 1rem 1.25rem;
}
[data-testid="stMetricLabel"] {
    font-size: 0.8rem;
    font-weight: 500;
    color: #5C5C6E;
    text-transform: uppercase;
    letter-spacing: 0.03em;
}
[data-testid="stMetricValue"] {
    font-size: 1.75rem;
    font-weight: 600;
    color: #1A1A2E;
}
[data-testid="stMetricDelta"] {
    font-size: 0.75rem;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background-color: #1E1E2C;
}
[data-testid="stSidebar"] * {
    color: #E5DDD3;
    font-size: 1.05rem;
}
[data-testid="stSidebar"] .stMarkdown h1,
[data-testid="stSidebar"] .stMarkdown h2,
[data-testid="stSidebar"] .stMarkdown h3 {
    color: #FFFDF9;
}
[data-testid="stSidebar"] [data-testid="stMetric"] {
    background-color: #2A2A3C;
    border-color: #3A3A50;
}
[data-testid="stSidebar"] [data-testid="stMetricLabel"] {
    color: #B0A898 !important;
}
[data-testid="stSidebar"] [data-testid="stMetricValue"] {
    color: #FFFDF9 !important;
}
[data-testid="stSidebar"] [data-testid="stMetricDelta"] {
    color: #D97757 !important;
}
[data-testid="stSidebar"] input,
[data-testid="stSidebar"] select,
[data-testid="stSidebar"] [data-baseweb="select"] {
    background-color: #2A2A3C;
    border-color: #3A3A50;
    color: #E5DDD3;
}

/* ── Buttons ── */
.stButton > button[kind="primary"],
.stButton > button[data-testid="stBaseButton-primary"] {
    background-color: #D97757;
    border: none;
    color: #FFFDF9;
    font-weight: 500;
    border-radius: 0.5rem;
    transition: background-color 0.2s ease;
}
.stButton > button[kind="primary"]:hover,
.stButton > button[data-testid="stBaseButton-primary"]:hover {
    background-color: #C4684A;
    border: none;
    color: #FFFDF9;
}
.stButton > button[kind="secondary"],
.stButton > button[data-testid="stBaseButton-secondary"] {
    background-color: transparent;
    border: 1px solid #DDD5CA;
    color: #1A1A2E;
    border-radius: 0.5rem;
    transition: all 0.2s ease;
}
.stButton > button[kind="secondary"]:hover,
.stButton > button[data-testid="stBaseButton-secondary"]:hover {
    background-color: #F3ECE2;
    border-color: #D97757;
    color: #D97757;
}

/* ── Expanders ── */
[data-testid="stExpander"] {
    background-color: #F3ECE2;
    border: 1px solid #DDD5CA;
    border-radius: 0.5rem;
}

/* ── Tabs ── */
.stTabs [data-baseweb="tab-list"] {
    gap: 0.25rem;
    border-bottom: 2px solid #DDD5CA;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 0.5rem 0.5rem 0 0;
    color: #5C5C6E;
    font-weight: 500;
    padding: 0.5rem 1.25rem;
}
.stTabs [aria-selected="true"] {
    background-color: #F3ECE2;
    color: #D97757;
    border-bottom: 2px solid #D97757;
}

/* ── Chat Messages ── */
[data-testid="stChatMessage"] {
    background-color: #F3ECE2;
    border: 1px solid #DDD5CA;
    border-radius: 0.75rem;
    padding: 1rem;
    margin-bottom: 0.75rem;
}
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) {
    background-color: #FFFDF9;
    border: 1px solid #DDD5CA;
}

/* ── Chat Input ── */
[data-testid="stChatInput"] textarea {
    border: 1px solid #DDD5CA;
    border-radius: 0.5rem;
    background-color: #FFFDF9;
}
[data-testid="stChatInput"] textarea:focus {
    border-color: #D97757;
    box-shadow: 0 0 0 1px #D97757;
}

/* ── Dividers ── */
hr {
    border-color: #DDD5CA;
    opacity: 0.6;
}

/* ── Data tables ── */
[data-testid="stDataFrame"] {
    border: 1px solid #DDD5CA;
    border-radius: 0.5rem;
}

/* ── Feature Cards (landing page) ── */
.feature-card {
    background-color: #F3ECE2;
    border: 1px solid #DDD5CA;
    border-radius: 0.75rem;
    padding: 1.75rem 1.5rem;
    text-align: center;
    transition: all 0.2s ease;
    height: 100%;
}
.feature-card:hover {
    border-color: #D97757;
    box-shadow: 0 2px 12px rgba(217, 119, 87, 0.10);
    transform: translateY(-2px);
}
.feature-card h4 {
    color: #D97757;
    margin-bottom: 0.5rem;
    font-size: 1.1rem;
}
.feature-card p {
    color: #5C5C6E;
    font-size: 0.9rem;
    line-height: 1.5;
}
.feature-card .card-icon {
    font-size: 2rem;
    margin-bottom: 0.75rem;
    display: block;
}

/* ── Architecture Cards (landing page) ── */
.arch-card {
    background: linear-gradient(135deg, #F3ECE2 0%, #FFFDF9 100%);
    border: 1px solid #DDD5CA;
    border-left: 4px solid #D97757;
    border-radius: 0 0.5rem 0.5rem 0;
    padding: 1.25rem 1.5rem;
    margin-bottom: 0.75rem;
}
.arch-card h5 {
    color: #D97757;
    font-weight: 600;
    margin-bottom: 0.4rem;
}
.arch-card p, .arch-card li {
    color: #5C5C6E;
    font-size: 0.88rem;
}

/* ── Info / Warning / Error Boxes ── */
[data-testid="stAlert"] {
    border-radius: 0.5rem;
}

/* ── File Uploader ── */
[data-testid="stFileUploader"] {
    border: 2px dashed #DDD5CA;
    border-radius: 0.5rem;
    padding: 0.5rem;
}

/* ── Spinner ── */
.stSpinner > div {
    border-top-color: #D97757 !important;
}
</style>
"""

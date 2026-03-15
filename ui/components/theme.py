"""Shared Anthropic-inspired theme for all Streamlit pages.

Usage:
    from ui.components.theme import apply_theme
    apply_theme()
"""

import streamlit as st

ANTHROPIC_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@300;400;500;600;700&family=Space+Mono:wght@400;700&display=swap');

/* ── Global Typography ────────────────────────────────────────────── */
html, body, [class*="css"],
[data-testid="stMarkdownContainer"],
[data-testid="stMarkdownContainer"] p,
.stSelectbox label, .stSlider label, .stTextInput label,
.stNumberInput label, .stTextArea label, .stFileUploader label,
.stCheckbox label, .stRadio label, .stButton button {
    font-family: 'Space Grotesk', sans-serif !important;
}
h1, h2, h3, h4, h5, h6,
[data-testid="stMarkdownContainer"] h1,
[data-testid="stMarkdownContainer"] h2,
[data-testid="stMarkdownContainer"] h3,
[data-testid="stMarkdownContainer"] h4,
[data-testid="stMarkdownContainer"] h5 {
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 600 !important;
    letter-spacing: -0.025em;
    color: #1A1A1A;
}
code, pre, [data-testid="stCode"] {
    font-family: 'Space Mono', monospace !important;
}

/* ── Main Background ─────────────────────────────────────────────── */
.stApp {
    background-color: #FAF9F7;
}

/* ── Sidebar ─────────────────────────────────────────────────────── */
section[data-testid="stSidebar"] {
    background: linear-gradient(180deg, #1A1A1A 0%, #111111 100%) !important;
    border-right: none !important;
}
section[data-testid="stSidebar"] * {
    color: #D4D0C8 !important;
}
section[data-testid="stSidebar"] [data-testid="stMetric"] {
    background: rgba(255,255,255,0.05) !important;
    border: 1px solid rgba(255,255,255,0.08) !important;
    border-radius: 12px !important;
    padding: 14px 16px !important;
    margin-bottom: 4px !important;
    backdrop-filter: blur(8px);
    transition: background 0.2s ease;
}
section[data-testid="stSidebar"] [data-testid="stMetric"]:hover {
    background: rgba(255,255,255,0.08) !important;
}
section[data-testid="stSidebar"] [data-testid="stMetricValue"] {
    color: #FFFFFF !important;
    font-family: 'Space Mono', monospace !important;
    font-size: 1.4rem !important;
    font-weight: 700 !important;
}
section[data-testid="stSidebar"] [data-testid="stMetricDelta"] {
    font-family: 'Space Mono', monospace !important;
    font-size: 0.72rem !important;
    opacity: 0.85;
}
section[data-testid="stSidebar"] [data-testid="stMetricLabel"] {
    color: #8C857E !important;
    font-size: 0.7rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.1em !important;
    font-weight: 500 !important;
}
section[data-testid="stSidebar"] hr {
    border-color: rgba(255,255,255,0.08) !important;
    margin: 1rem 0 !important;
}
section[data-testid="stSidebar"] .stMarkdown h1 {
    font-size: 0.7rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.15em !important;
    color: #D97757 !important;
    margin-bottom: 1rem !important;
    font-weight: 600 !important;
    padding-bottom: 0.5rem !important;
    border-bottom: 1px solid rgba(217,119,87,0.2) !important;
}
section[data-testid="stSidebar"] input,
section[data-testid="stSidebar"] textarea,
section[data-testid="stSidebar"] [data-baseweb="select"],
section[data-testid="stSidebar"] [data-baseweb="input"] {
    background: rgba(255,255,255,0.06) !important;
    border-color: rgba(255,255,255,0.12) !important;
    border-radius: 8px !important;
    color: #E8E4DE !important;
}
section[data-testid="stSidebar"] input:focus,
section[data-testid="stSidebar"] textarea:focus {
    border-color: #D97757 !important;
    box-shadow: 0 0 0 1px rgba(217,119,87,0.3) !important;
}

/* ── Metric Cards ────────────────────────────────────────────────── */
[data-testid="stMetric"] {
    background: #FFFFFF;
    border: 1px solid #E8E4DE;
    border-radius: 12px;
    padding: 18px 22px;
    box-shadow: 0 1px 3px rgba(0,0,0,0.03), 0 1px 2px rgba(0,0,0,0.02);
    transition: box-shadow 0.2s ease, transform 0.15s ease;
}
[data-testid="stMetric"]:hover {
    box-shadow: 0 4px 12px rgba(0,0,0,0.06), 0 1px 3px rgba(0,0,0,0.03);
    transform: translateY(-1px);
}
[data-testid="stMetricLabel"] {
    font-family: 'Space Grotesk', sans-serif !important;
    font-size: 0.72rem !important;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #8C857E !important;
    font-weight: 500 !important;
}
[data-testid="stMetricValue"] {
    font-family: 'Space Mono', monospace !important;
    font-size: 1.5rem !important;
    color: #1A1A1A !important;
    font-weight: 700 !important;
    letter-spacing: -0.02em;
}
[data-testid="stMetricDelta"] {
    font-family: 'Space Mono', monospace !important;
    font-size: 0.72rem !important;
}

/* ── Tabs ────────────────────────────────────────────────────────── */
.stTabs [data-baseweb="tab-list"] {
    gap: 2px;
    background: #EDE9E3;
    border-radius: 12px;
    padding: 4px;
}
.stTabs [data-baseweb="tab"] {
    border-radius: 10px;
    padding: 10px 28px;
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 500;
    font-size: 0.85rem;
    letter-spacing: 0.01em;
    color: #8C857E;
    background: transparent;
    transition: all 0.2s ease;
}
.stTabs [data-baseweb="tab"]:hover {
    color: #5A564F;
    background: rgba(255,255,255,0.5);
}
.stTabs [aria-selected="true"] {
    background: #FFFFFF !important;
    color: #1A1A1A !important;
    box-shadow: 0 2px 8px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04);
    font-weight: 600;
}
.stTabs [data-baseweb="tab-highlight"] {
    display: none;
}
.stTabs [data-baseweb="tab-border"] {
    display: none;
}

/* ── Buttons ─────────────────────────────────────────────────────── */
.stButton button {
    font-family: 'Space Grotesk', sans-serif !important;
    font-weight: 500 !important;
    letter-spacing: 0.01em;
    border-radius: 10px !important;
    transition: all 0.2s ease !important;
}
.stButton button:hover {
    transform: translateY(-1px);
    box-shadow: 0 4px 12px rgba(0,0,0,0.08);
}
.stButton button[kind="primary"] {
    background-color: #D97757 !important;
    border-color: #D97757 !important;
}
.stButton button[kind="primary"]:hover {
    background-color: #C4684A !important;
    border-color: #C4684A !important;
}

/* ── Containers & Cards ──────────────────────────────────────────── */
[data-testid="stExpander"] {
    background: #FFFFFF;
    border: 1px solid #E8E4DE;
    border-radius: 12px;
    box-shadow: 0 1px 2px rgba(0,0,0,0.02);
}
[data-testid="stExpander"]:hover {
    border-color: #D5D0C9;
}

/* ── Dataframes ──────────────────────────────────────────────────── */
[data-testid="stDataFrame"] {
    border: 1px solid #E8E4DE;
    border-radius: 12px;
    overflow: hidden;
    box-shadow: 0 1px 2px rgba(0,0,0,0.02);
}

/* ── Text inputs / Text areas ────────────────────────────────────── */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input {
    font-family: 'Space Grotesk', sans-serif !important;
    border-radius: 10px !important;
    border-color: #E8E4DE !important;
    transition: border-color 0.2s ease, box-shadow 0.2s ease !important;
}
[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus,
[data-testid="stNumberInput"] input:focus {
    border-color: #D97757 !important;
    box-shadow: 0 0 0 1px rgba(217,119,87,0.2) !important;
}

/* ── File Uploader ───────────────────────────────────────────────── */
[data-testid="stFileUploader"] {
    border-radius: 12px;
}
[data-testid="stFileUploader"] section {
    border-radius: 12px !important;
    border-color: #E8E4DE !important;
}

/* ── Info / Success / Warning Boxes ──────────────────────────────── */
[data-testid="stAlert"] {
    border-radius: 10px;
    font-family: 'Space Grotesk', sans-serif !important;
}

/* ── Dividers ────────────────────────────────────────────────────── */
hr {
    border-color: #EDE9E3 !important;
    margin: 1.5rem 0 !important;
}

/* ── Section Headers ─────────────────────────────────────────────── */
[data-testid="stMarkdownContainer"] h4 {
    font-size: 1.15rem !important;
    margin-top: 0.5rem !important;
    margin-bottom: 0.25rem !important;
    color: #1A1A1A !important;
}
[data-testid="stMarkdownContainer"] h5 {
    font-size: 0.82rem !important;
    text-transform: uppercase !important;
    letter-spacing: 0.08em !important;
    color: #8C857E !important;
    margin-top: 1.5rem !important;
    margin-bottom: 0.75rem !important;
    font-weight: 600 !important;
    padding-bottom: 0.4rem !important;
    border-bottom: 1px solid #EDE9E3 !important;
}

/* ── Selectbox / Inputs ──────────────────────────────────────────── */
[data-baseweb="select"] {
    font-family: 'Space Grotesk', sans-serif !important;
    border-radius: 10px !important;
}

/* ── Caption text ────────────────────────────────────────────────── */
.stCaption, [data-testid="stCaptionContainer"] {
    font-family: 'Space Grotesk', sans-serif !important;
    color: #8C857E !important;
    font-size: 0.82rem !important;
}

/* ── Plotly Charts Container ─────────────────────────────────────── */
[data-testid="stPlotlyChart"] {
    background: #FFFFFF;
    border: 1px solid #E8E4DE;
    border-radius: 12px;
    padding: 8px;
    box-shadow: 0 1px 2px rgba(0,0,0,0.02);
}

/* ── Chat messages ───────────────────────────────────────────────── */
[data-testid="stChatMessage"] {
    font-family: 'Space Grotesk', sans-serif !important;
    border-radius: 12px;
}
[data-testid="stChatInput"] textarea {
    font-family: 'Space Grotesk', sans-serif !important;
    border-radius: 12px !important;
    border-color: #E8E4DE !important;
}
[data-testid="stChatInput"] textarea:focus {
    border-color: #D97757 !important;
    box-shadow: 0 0 0 1px rgba(217,119,87,0.2) !important;
}

/* ── Spinner ─────────────────────────────────────────────────────── */
[data-testid="stSpinner"] {
    font-family: 'Space Grotesk', sans-serif !important;
}

/* ── Tooltip / Help icons ────────────────────────────────────────── */
[data-testid="stTooltipIcon"] {
    color: #B5B0A8 !important;
    transition: color 0.2s ease;
}
[data-testid="stTooltipIcon"]:hover {
    color: #D97757 !important;
}

/* ── Progress bar ────────────────────────────────────────────────── */
[data-testid="stProgress"] > div > div {
    background-color: #D97757 !important;
}

/* ── Toast notification ──────────────────────────────────────────── */
[data-testid="stToast"] {
    font-family: 'Space Grotesk', sans-serif !important;
    border-radius: 10px !important;
}

/* ── Slider ──────────────────────────────────────────────────────── */
[data-testid="stSlider"] [data-baseweb="slider"] [role="slider"] {
    background-color: #D97757 !important;
}

/* ── Checkbox ────────────────────────────────────────────────────── */
[data-testid="stCheckbox"] label span[data-testid="stCheckbox-label"] {
    font-family: 'Space Grotesk', sans-serif !important;
}
</style>
"""


def apply_theme():
    """Inject the Anthropic-inspired CSS theme into the current page."""
    st.markdown(ANTHROPIC_CSS, unsafe_allow_html=True)

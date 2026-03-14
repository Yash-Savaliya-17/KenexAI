import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from config.settings import get_settings
from warehouse.database import init_db
from ui.components.theme import inject_custom_css

settings = get_settings()

st.set_page_config(
    page_title="Resume Screening & Talent Analytics",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

inject_custom_css()

# Initialize database on first run
if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True

# ─── Hero Section ────────────────────────────────────────────────────────────

st.markdown("""
<div style="text-align: center; padding: 2.5rem 0 1.5rem;">
    <h1 style="font-size: 2.25rem; font-weight: 700; color: #1A1A2E; margin-bottom: 0.5rem;">
        Resume Screening & Talent Analytics
    </h1>
    <p style="font-size: 1.1rem; color: #5C5C6E; max-width: 700px; margin: 0 auto; line-height: 1.6;">
        An AI-powered end-to-end pipeline for resume ingestion, analysis, and candidate matching.
    </p>
</div>
""", unsafe_allow_html=True)

# ─── Feature Cards ───────────────────────────────────────────────────────────

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown("""
    <div class="feature-card">
        <span class="card-icon">&#128172;</span>
        <h4>RAG Chatbot</h4>
        <p>Ask questions about candidates using natural language powered by retrieval-augmented generation.</p>
    </div>
    """, unsafe_allow_html=True)

with col2:
    st.markdown("""
    <div class="feature-card">
        <span class="card-icon">&#128202;</span>
        <h4>Analytics</h4>
        <p>Explore skill distributions, candidate categories, and pipeline health metrics.</p>
    </div>
    """, unsafe_allow_html=True)

with col3:
    st.markdown("""
    <div class="feature-card">
        <span class="card-icon">&#127919;</span>
        <h4>Job Matching</h4>
        <p>Find the best candidates for any job description with SBERT similarity scoring.</p>
    </div>
    """, unsafe_allow_html=True)

with col4:
    st.markdown("""
    <div class="feature-card">
        <span class="card-icon">&#128260;</span>
        <h4>Data Pipeline</h4>
        <p>Manage ingestion, ETL processing, and real-time data source simulation.</p>
    </div>
    """, unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ─── Architecture Overview ───────────────────────────────────────────────────

st.markdown("### Architecture Overview")

st.markdown("""
<div class="arch-card">
    <h5>1. Data Ingestion & Synthesis</h5>
    <p>Ingest resumes from PDF, Word, or CSV files. PII anonymization via synthetic data generation. Stream simulation for real-time ingestion testing.</p>
</div>
<div class="arch-card">
    <h5>2. Medallion Data Warehouse</h5>
    <p><strong>Bronze</strong> &mdash; Raw unstructured resume data &bull; <strong>Silver</strong> &mdash; Cleaned, parsed & skill-extracted &bull; <strong>Gold</strong> &mdash; Star schema (Candidates, Skills, Applications)</p>
</div>
<div class="arch-card">
    <h5>3. AI Intelligence Hub</h5>
    <p><strong>ML Matching Engine</strong> &mdash; SBERT embeddings + cosine similarity scoring &bull; <strong>RAG Chatbot</strong> &mdash; ChromaDB vector search + LLM-powered candidate analysis</p>
</div>
""", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# ─── Getting Started ─────────────────────────────────────────────────────────

st.markdown("### Getting Started")

st.markdown("""
1. **Set up your API key** in the sidebar (Nebius/OpenAI-compatible)
2. **Load data** through the Data Pipeline page
3. **Explore analytics** on the Analytics dashboard
4. **Match candidates** using the Matching engine
5. **Chat with your data** using the RAG Chatbot
""")

# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("# Control Panel")

    st.text_input(
        "Base URL (optional)",
        value=settings.base_url,
        key="base_url",
    )
    st.selectbox(
        "RAG Mode",
        ["Generic RAG", "RAG Fusion"],
        key="rag_selection",
    )
    st.text_input("LLM Model", settings.LLM_MODEL, key="gpt_selection")

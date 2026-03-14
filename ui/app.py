import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import streamlit as st

from config.settings import get_settings
from warehouse.database import init_db

settings = get_settings()

st.set_page_config(
    page_title="Resume Screening & Talent Analytics",
    page_icon="📋",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Initialize database on first run
if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True

# ─── Landing Page ─────────────────────────────────────────────────────────────

st.title("Resume Screening & Talent Analytics Platform")

st.markdown("""
### Welcome to the AI-Powered Talent Analytics Platform

This platform provides an end-to-end pipeline for resume screening, analysis, and talent matching.

---

#### Architecture Overview

The system consists of **three core layers**:

**1. Data Ingestion & Synthesis**
- Ingest resumes from PDF, Word, or CSV files
- PII anonymization using synthetic data generation
- Data source simulation for streaming ingestion

**2. Medallion Data Warehouse**
- **Bronze Layer** — Raw unstructured resume data
- **Silver Layer** — Cleaned, parsed, and skill-extracted data
- **Gold Layer** — Star schema warehouse (Candidates, Skills, Applications)

**3. AI Intelligence Hub**
- **ML Matching Engine** — SBERT embeddings + cosine similarity scoring
- **RAG Chatbot** — ChromaDB vector search + LLM-powered candidate analysis

---

#### Getting Started

1. **Set up your API key** in the sidebar (Nebius/OpenAI-compatible)
2. **Load data** through the Data Pipeline page
3. **Explore analytics** on the Analytics dashboard
4. **Match candidates** using the Matching engine
5. **Chat with your data** using the RAG Chatbot

---
""")

col1, col2, col3, col4 = st.columns(4)

with col1:
    st.markdown("#### 💬 Chatbot")
    st.markdown("Ask questions about candidates using natural language.")

with col2:
    st.markdown("#### 📊 Analytics")
    st.markdown("Explore skill distributions, categories, and trends.")

with col3:
    st.markdown("#### 🎯 Matching")
    st.markdown("Find the best candidates for any job description.")

with col4:
    st.markdown("#### 🔄 Pipeline")
    st.markdown("Manage data ingestion and ETL processing.")

# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("# Control Panel")

    st.text_input(
        "API Key (Nebius/OpenAI-compatible)",
        type="password",
        value=settings.api_key,
        key="api_key",
    )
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

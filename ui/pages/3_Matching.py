import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

import streamlit as st

from config.settings import get_settings
from warehouse.database import init_db, get_session
from warehouse.models import DimCandidate
from matching.embeddings import EmbeddingGenerator
from matching.matcher import MatchEngine
from ui.components.charts import match_score_chart
from ui.components.theme import apply_theme

settings = get_settings()

st.set_page_config(page_title="Job Matching", page_icon="🎯", layout="wide")
apply_theme()

st.markdown(
    "<h1 style='margin-bottom:0;font-size:1.8rem'>Job-Candidate Matching</h1>"
    "<p style='color:#8C857E; font-size:0.85rem; margin-top:0.25rem; margin-bottom:1.5rem;"
    " font-family:Space Grotesk,sans-serif; letter-spacing:0.01em'>"
    "SBERT embeddings + cosine similarity scoring to rank candidates against job descriptions"
    "</p>",
    unsafe_allow_html=True,
)

# Initialize DB
if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True

# Initialize embedding model
if "match_embedder" not in st.session_state:
    st.session_state.match_embedder = EmbeddingGenerator(settings.EMBEDDING_MODEL)

# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("# Matching Controls")
    top_k = st.slider("Top K Candidates", min_value=3, max_value=30, value=settings.MATCH_TOP_K)

# ─── Job Description Input ────────────────────────────────────────────────────

job_description = st.text_area(
    "Enter Job Description",
    height=200,
    placeholder="Paste a job description here to find the best matching candidates...",
)

match_button = st.button("Find Matching Candidates", type="primary")

# ─── Results ──────────────────────────────────────────────────────────────────

if match_button and job_description.strip():
    with st.spinner("Computing embeddings and matching candidates..."):
        engine = MatchEngine(st.session_state.match_embedder)

        with get_session() as session:
            # Check if we have candidates
            candidate_count = session.query(DimCandidate).count()
            if candidate_count == 0:
                st.warning("No candidates in the warehouse. Please run the ETL pipeline first via the Data Pipeline page.")
                st.stop()

            results = engine.match_job_to_candidates(
                job_description=job_description,
                session=session,
                top_k=top_k,
            )

    if results:
        st.markdown(f"##### Top {len(results)} Matching Candidates")

        # Score chart
        st.plotly_chart(match_score_chart(results), use_container_width=True)

        # Detailed results
        for i, result in enumerate(results):
            score_pct = round(result["score"] * 100, 1)
            with st.expander(
                f"#{i+1} — {result['name']} (Score: {score_pct}%)",
                expanded=(i == 0),
            ):
                col1, col2 = st.columns([1, 3])
                with col1:
                    st.metric("Match Score", f"{score_pct}%")
                    st.markdown(f"**ID:** {result['candidate_id']}")
                    if result.get("category"):
                        st.markdown(f"**Category:** {result['category']}")
                with col2:
                    st.markdown("**Resume Preview:**")
                    st.text(result.get("resume_preview", "No preview available."))
    else:
        st.info("No matching candidates found.")

elif match_button:
    st.warning("Please enter a job description first.")

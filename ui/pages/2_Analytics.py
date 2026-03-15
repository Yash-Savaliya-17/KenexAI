import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

import streamlit as st

from config.settings import get_settings
from warehouse.database import init_db, get_session
from warehouse.queries import (
    get_pipeline_stats,
    get_skill_distribution,
    get_category_breakdown,
    get_all_candidates,
    search_candidates,
    get_candidate_profile,
)
from ui.components.charts import (
    skill_distribution_chart,
    category_breakdown_chart,
    pipeline_stats_chart,
)
from ui.components.theme import apply_theme

settings = get_settings()

st.set_page_config(page_title="Talent Analytics", page_icon="📊", layout="wide")
apply_theme()

st.markdown(
    "<h1 style='margin-bottom:0;font-size:1.8rem'>Talent Analytics</h1>"
    "<p style='color:#8C857E; font-size:0.85rem; margin-top:0.25rem; margin-bottom:1.5rem;"
    " font-family:Space Grotesk,sans-serif; letter-spacing:0.01em'>"
    "Explore skill distributions, categories, and candidate insights"
    "</p>",
    unsafe_allow_html=True,
)

# Initialize DB
if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True

# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("# Analytics Controls")
    top_n_skills = st.slider("Top N Skills", min_value=10, max_value=50, value=20)
    candidate_limit = st.slider("Candidates per page", min_value=10, max_value=200, value=50)

# ─── Pipeline Overview ────────────────────────────────────────────────────────

st.markdown("##### Pipeline Overview")

with get_session() as session:
    stats = get_pipeline_stats(session)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Bronze (Raw)", stats.get("bronze_total", 0))
col2.metric("Silver (Processed)", stats.get("silver_total", 0))
col3.metric("Gold (Candidates)", stats.get("gold_candidates", 0))
col4.metric("Skills Tracked", stats.get("gold_skills", 0))

with get_session() as session:
    stats_for_chart = get_pipeline_stats(session)
st.plotly_chart(pipeline_stats_chart(stats_for_chart), use_container_width=True)

st.divider()

# ─── Skill Distribution ──────────────────────────────────────────────────────

st.markdown("##### Skill Distribution")

with get_session() as session:
    skill_df = get_skill_distribution(session, top_n=top_n_skills)

if not skill_df.empty:
    st.plotly_chart(skill_distribution_chart(skill_df), use_container_width=True)
else:
    st.info("No skill data available. Run the ETL pipeline to populate data.")

st.divider()

# ─── Category Breakdown ──────────────────────────────────────────────────────

st.markdown("##### Category Breakdown")

with get_session() as session:
    category_df = get_category_breakdown(session)

if not category_df.empty:
    st.plotly_chart(category_breakdown_chart(category_df), use_container_width=True)
else:
    st.info("No category data available.")

st.divider()

# ─── Candidate Explorer ──────────────────────────────────────────────────────

st.markdown("##### Candidate Explorer")

search_query = st.text_input("Search candidates by name or keyword", key="candidate_search")

with get_session() as session:
    if search_query:
        candidates_df = search_candidates(session, search_query, limit=candidate_limit)
    else:
        candidates_df = get_all_candidates(session, limit=candidate_limit)

if not candidates_df.empty:
    st.dataframe(candidates_df, use_container_width=True)

    # Candidate detail viewer
    selected_id = st.number_input(
        "Enter Candidate ID to view profile",
        min_value=0,
        step=1,
        key="selected_candidate",
    )
    if selected_id > 0:
        with get_session() as session:
            profile = get_candidate_profile(session, selected_id)
        if profile:
            st.markdown(f"#### {profile.get('name', 'Unknown')}")
            col1, col2 = st.columns(2)
            with col1:
                st.markdown(f"**Email:** {profile.get('email', 'N/A')}")
                st.markdown(f"**Category:** {profile.get('category', 'N/A')}")
            with col2:
                skills = profile.get("skills", [])
                skill_names = [s["skill"] for s in skills]
                st.markdown(f"**Skills ({len(skill_names)}):** {', '.join(skill_names[:15])}")

            with st.expander("Full Resume"):
                st.text(profile.get("resume_text", "No resume text available."))
        else:
            st.warning(f"Candidate ID {selected_id} not found.")
else:
    st.info("No candidates in the warehouse. Run the ETL pipeline first.")

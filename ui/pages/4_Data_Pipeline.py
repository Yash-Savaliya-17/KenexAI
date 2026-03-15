import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

import streamlit as st

from config.settings import get_settings
from warehouse.database import init_db, get_session
from warehouse.queries import get_pipeline_stats
from pipeline.etl_runner import run_full_pipeline, run_incremental
from pipeline.bronze import BronzeLayer
from ingestion.sources import load_uploaded_files
from ui.components.charts import pipeline_stats_chart
from ui.components.theme import apply_theme

settings = get_settings()

st.set_page_config(page_title="Data Pipeline", page_icon="🔄", layout="wide")
apply_theme()

st.markdown(
    "<h1 style='margin-bottom:0;font-size:1.8rem'>Data Pipeline</h1>"
    "<p style='color:#8C857E; font-size:0.85rem; margin-top:0.25rem; margin-bottom:1.5rem;"
    " font-family:Space Grotesk,sans-serif; letter-spacing:0.01em'>"
    "Manage data ingestion, ETL processing, and simulation"
    "</p>",
    unsafe_allow_html=True,
)

# Initialize DB
if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True

# ─── Pipeline Status ──────────────────────────────────────────────────────────

st.markdown("##### Pipeline Status")

with get_session() as session:
    stats = get_pipeline_stats(session)

col1, col2, col3 = st.columns(3)
col1.metric("Bronze (Raw)", stats.get("bronze_total", 0), delta=f"{stats.get('bronze_unprocessed', 0)} unprocessed")
col2.metric("Silver (Processed)", stats.get("silver_total", 0), delta=f"{stats.get('silver_unpromoted', 0)} unpromoted")
col3.metric("Gold (Candidates)", stats.get("gold_candidates", 0))

col4, col5 = st.columns(2)
col4.metric("Skills Tracked", stats.get("gold_skills", 0))
col5.metric("Applications", stats.get("gold_applications", 0))

with get_session() as session:
    chart_stats = get_pipeline_stats(session)
st.plotly_chart(pipeline_stats_chart(chart_stats), use_container_width=True)

st.divider()

# ─── Upload New Resumes ──────────────────────────────────────────────────────

st.markdown("##### Upload New Resumes")
st.caption("Upload PDF, Word (.docx), or CSV files to add resumes to the pipeline.")

uploaded_files = st.file_uploader(
    "Choose resume files",
    type=["csv", "pdf", "docx"],
    accept_multiple_files=True,
    key="pipeline_upload",
)

if uploaded_files:
    if st.button("Ingest Uploaded Files", type="primary"):
        with st.spinner("Reading and ingesting files..."):
            df_uploaded = load_uploaded_files(uploaded_files)

            if not df_uploaded.empty:
                with get_session() as session:
                    result_stats = run_full_pipeline(
                        session=session,
                        df=df_uploaded,
                        batch_size=500,
                        pii_enabled=settings.SYNTHETIC_FILL_ENABLED,
                    )
                st.success(
                    f"Ingested {result_stats['bronze']} resumes. "
                    f"Processed {result_stats['silver']} to silver. "
                    f"Promoted {result_stats['gold']} to gold."
                )
                st.rerun()
            else:
                st.error("No valid resumes found in uploaded files.")

st.divider()

# ─── ETL from Existing Data ──────────────────────────────────────────────────

st.markdown("##### Run ETL Pipeline")

col1, col2 = st.columns(2)

with col1:
    st.markdown("**Full Pipeline** — Load from configured data source")
    source_path = st.text_input("Data Source Path", value=settings.DATA_PATH)
    pii_toggle = st.checkbox("Fill missing contact fields with synthetic data", value=settings.SYNTHETIC_FILL_ENABLED)

    if st.button("Run Full ETL"):
        if not os.path.exists(source_path):
            st.error(f"File not found: {source_path}")
        else:
            with st.spinner("Running full ETL pipeline..."):
                with get_session() as session:
                    result_stats = run_full_pipeline(
                        session=session,
                        source_path=source_path,
                        batch_size=500,
                        pii_enabled=pii_toggle,
                    )
            st.success(
                f"Bronze: {result_stats['bronze']} | "
                f"Silver: {result_stats['silver']} | "
                f"Gold: {result_stats['gold']}"
            )
            st.rerun()

with col2:
    st.markdown("**Incremental** — Process unprocessed records only")

    if st.button("Run Incremental ETL"):
        with st.spinner("Processing unprocessed records..."):
            with get_session() as session:
                result_stats = run_incremental(
                    session=session,
                    batch_size=500,
                    pii_enabled=settings.SYNTHETIC_FILL_ENABLED,
                )
        st.success(
            f"Silver: {result_stats['silver']} | "
            f"Gold: {result_stats['gold']}"
        )
        st.rerun()

st.divider()

# ─── Data Simulator ──────────────────────────────────────────────────────────

st.markdown("##### Data Source Simulator")
st.caption("Simulate real-time resume ingestion by streaming records at intervals.")

sim_col1, sim_col2 = st.columns(2)
with sim_col1:
    sim_count = st.number_input("Records to simulate", min_value=1, max_value=100, value=10)
with sim_col2:
    sim_interval = st.number_input("Interval (seconds)", min_value=0.5, max_value=10.0, value=settings.SIMULATOR_INTERVAL_SEC)

if st.button("Start Simulation"):
    import pandas as pd
    from ingestion.data_simulator import DataSourceSimulator

    source_df = pd.read_csv(settings.DATA_PATH)
    simulator = DataSourceSimulator(interval_sec=sim_interval)

    progress_bar = st.progress(0)
    status_text = st.empty()
    counter = {"count": 0}

    def sim_callback(idx, row_dict):
        with get_session() as session:
            bronze = BronzeLayer(session)
            bronze.ingest_raw(
                raw_text=str(row_dict.get("Resume", "")),
                source_file="simulator",
                file_type="simulated",
            )
        counter["count"] += 1
        progress_bar.progress(min(counter["count"] / sim_count, 1.0))
        status_text.text(f"Ingested {counter['count']}/{sim_count} records...")

    simulator.stream_rows(source_df, sim_callback, limit=sim_count)
    st.success(f"Simulation complete. Ingested {counter['count']} records into Bronze layer.")
    st.info("Run **Incremental ETL** above to process these records through Silver and Gold layers.")

# ─── Sidebar ──────────────────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("# Pipeline Info")
    st.markdown(f"**Data Source:** `{settings.DATA_PATH}`")
    st.markdown(f"**Database:** `{settings.DB_URL}`")
    st.markdown(f"**ChromaDB:** `{settings.CHROMA_PATH}`")
    st.markdown(f"**Synthetic Fill:** `{settings.SYNTHETIC_FILL_ENABLED}`")

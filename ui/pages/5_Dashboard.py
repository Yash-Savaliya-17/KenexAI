import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

import streamlit as st

from config.settings import get_settings
from ui.components.theme import inject_custom_css
from warehouse.database import init_db, get_session
from warehouse.queries import (
    get_pipeline_stats,
    get_skill_distribution,
    get_category_breakdown,
    get_avg_match_score,
    get_pii_completion_stats,
    get_quality_score_distribution,
    get_quality_flags_breakdown,
    get_resume_text_stats,
    get_source_breakdown,
    get_candidate_skill_categories,
    get_quality_tier_counts,
    get_section_completeness,
    get_skill_richness_stats,
    get_skill_confidence_distribution,
    get_skills_per_category_counts,
    get_processing_latency,
    get_ingestion_timeline,
    get_data_freshness,
    get_resume_length_distribution,
)
from ui.components.charts import (
    skill_distribution_chart,
    category_breakdown_chart,
    pipeline_stats_chart,
    match_score_chart,
    quality_score_histogram,
    quality_flags_chart,
    skill_gap_radar_chart,
    source_breakdown_chart,
    pii_completion_chart,
    quality_tier_chart,
    section_completeness_chart,
    skill_confidence_histogram,
    skills_heatmap_chart,
    ingestion_timeline_chart,
    resume_length_histogram,
)
from matching.embeddings import EmbeddingGenerator
from matching.matcher import MatchEngine
from pipeline.skill_extractor import SkillExtractor, SKILL_TAXONOMY

settings = get_settings()

st.set_page_config(page_title="Executive Dashboard", page_icon="📈", layout="wide")
inject_custom_css()
st.title("📈 Executive Dashboard")

if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True


# ─── Sidebar: Live Metrics ────────────────────────────────────────────────────

with st.sidebar:
    st.markdown("# Dashboard Metrics")

    with get_session() as session:
        stats = get_pipeline_stats(session)
        avg_score = get_avg_match_score(session)
        pii_stats = get_pii_completion_stats(session)
        tier_counts = get_quality_tier_counts(session)

    st.metric(
        "Total Resumes Processed",
        stats.get("silver_total", 0),
        delta=f"{stats.get('bronze_unprocessed', 0)} pending",
        help="Number of resumes that have passed through the Silver (cleaning & parsing) layer. Delta shows how many Bronze records are still awaiting processing.",
    )
    st.metric(
        "Avg. Match Score",
        f"{round(avg_score * 100, 1)}%" if avg_score else "N/A",
        help="Mean cosine similarity between candidate resumes and job descriptions across all scored applications. Higher means better overall candidate-job alignment.",
    )
    st.metric(
        "Anonymization Status",
        f"{pii_stats['all_secured_pct']}% PII Secured",
        help="Percentage of Silver-layer resumes where all three PII fields (name, email, phone) are filled — either extracted from the resume or synthesized via Faker.",
    )
    st.metric(
        "Avg. Data Quality",
        f"{round(tier_counts['avg_score'] * 100, 1)}%" if tier_counts["avg_score"] else "N/A",
        help="Average quality score (0–100%) across all Silver resumes. Computed by starting at 100% and subtracting penalties for missing sections, invalid contacts, and other quality flags.",
    )

    st.divider()
    st.markdown(f"**Gold Candidates:** {stats.get('gold_candidates', 0)}")
    st.markdown(f"**Skills Tracked:** {stats.get('gold_skills', 0)}")


# ─── Persona Tabs ─────────────────────────────────────────────────────────────

tab_admin, tab_recruiter, tab_manager = st.tabs([
    "🔧 Admin / Data Engineer",
    "🔍 Recruiter",
    "📊 Hiring Manager",
])


# ─── Tab 1: Admin / Data Engineer ─────────────────────────────────────────────

with tab_admin:
    st.markdown("### Data Quality Overview")

    col1, col2 = st.columns(2)

    with col1:
        with get_session() as session:
            quality_df = get_quality_score_distribution(session)
        if not quality_df.empty:
            st.plotly_chart(quality_score_histogram(quality_df), use_container_width=True)
        else:
            st.info("No quality score data. Run the ETL pipeline first.")

    with col2:
        with get_session() as session:
            flags_df = get_quality_flags_breakdown(session)
        if not flags_df.empty:
            st.plotly_chart(quality_flags_chart(flags_df), use_container_width=True)
        else:
            st.info("No quality flag data available.")

    st.divider()

    # ── EDA: Basic Stats ──
    st.markdown("### Exploratory Data Analysis")

    with get_session() as session:
        text_stats = get_resume_text_stats(session)
        cat_df = get_category_breakdown(session)
        length_df = get_resume_length_distribution(session)

    eda_col1, eda_col2, eda_col3, eda_col4 = st.columns(4)
    eda_col1.metric("Total Resumes (Silver)", text_stats["count"],
                    help="Total number of resumes in the Silver layer after cleaning, parsing, and deduplication.")
    eda_col2.metric("Avg. Resume Length", f"{text_stats['avg_length']:,.0f} chars",
                    help="Average character count of cleaned resume text. Very short resumes may indicate parsing issues; very long ones may include noise.")
    eda_col3.metric("Min Length", f"{text_stats['min_length']:,} chars",
                    help="Shortest cleaned resume text in the Silver layer. Resumes below 100 characters are flagged as 'too_short'.")
    eda_col4.metric("Max Length", f"{text_stats['max_length']:,} chars",
                    help="Longest cleaned resume text. Resumes exceeding 50,000 characters are flagged as 'too_long'.")

    eda_chart1, eda_chart2 = st.columns(2)
    with eda_chart1:
        if not length_df.empty:
            st.plotly_chart(resume_length_histogram(length_df), use_container_width=True)
        else:
            st.info("No text length data available.")
    with eda_chart2:
        if not cat_df.empty:
            st.plotly_chart(category_breakdown_chart(cat_df), use_container_width=True)
        else:
            st.info("No category data available.")

    st.divider()

    # ── PII Synthesis Logs ──
    st.markdown("### PII Anonymization Report")

    if pii_stats["total"] > 0:
        pii_col1, pii_col2, pii_col3 = st.columns(3)
        pii_col1.metric("Resumes with Name", pii_stats["has_name"],
                        delta=f"{pii_stats['total'] - pii_stats['has_name']} synthesized",
                        help="Count of resumes where a candidate name was extracted from the text. Delta shows how many had names generated by Faker.")
        pii_col2.metric("Resumes with Email", pii_stats["has_email"],
                        delta=f"{pii_stats['total'] - pii_stats['has_email']} synthesized",
                        help="Count of resumes where a valid email address was found. Delta shows how many had emails synthesized to fill the gap.")
        pii_col3.metric("Resumes with Phone", pii_stats["has_phone"],
                        delta=f"{pii_stats['total'] - pii_stats['has_phone']} synthesized",
                        help="Count of resumes where a phone number was detected. Delta shows how many had phone numbers synthesized via Faker.")

        st.plotly_chart(pii_completion_chart(pii_stats), use_container_width=True)
    else:
        st.info("No resumes processed yet. Run the ETL pipeline to see PII statistics.")

    st.divider()

    # ── Data Quality Tiers ──
    with st.expander("📊 Data Quality Tiers", expanded=True):
        if tier_counts["total"] > 0:
            tc1, tc2, tc3 = st.columns(3)
            tc1.metric("High Quality (≥0.8)", tier_counts["high"],
                       delta=f"{round(tier_counts['high'] / tier_counts['total'] * 100, 1)}%",
                       help="Resumes with quality score ≥ 0.8. These have most sections present, valid contact info, and extracted skills — ready for Gold promotion.")
            tc2.metric("Medium (0.5–0.8)", tier_counts["medium"],
                       delta=f"{round(tier_counts['medium'] / tier_counts['total'] * 100, 1)}%",
                       help="Resumes scoring 0.5–0.8. Typically missing 1–2 sections (e.g., no education or no skills). May need manual review before promotion.")
            tc3.metric("Low Quality (<0.5)", tier_counts["low"],
                       delta=f"{round(tier_counts['low'] / tier_counts['total'] * 100, 1)}%",
                       help="Resumes scoring below 0.5. Often too short, missing multiple sections, or have invalid contact info. Likely need re-ingestion or source cleanup.")
            st.plotly_chart(quality_tier_chart(tier_counts), use_container_width=True)
        else:
            st.info("No quality tier data. Run the ETL pipeline first.")

    # ── Resume Section Completeness ──
    with st.expander("📋 Resume Section Completeness"):
        with get_session() as session:
            section_stats = get_section_completeness(session)
        if section_stats["total"] > 0:
            sc1, sc2, sc3 = st.columns(3)
            sc1.metric("Has Education", f"{section_stats['education_pct']}%",
                       delta=f"{section_stats['has_education']}/{section_stats['total']}",
                       help="Percentage of resumes where an education section was successfully parsed. Low values suggest parser improvements needed or non-standard resume formats.")
            sc2.metric("Has Experience", f"{section_stats['experience_pct']}%",
                       delta=f"{section_stats['has_experience']}/{section_stats['total']}",
                       help="Percentage of resumes with a detected work experience section. Missing experience is penalized 0.10 in the quality score.")
            sc3.metric("Has Skills", f"{section_stats['skills_pct']}%",
                       delta=f"{section_stats['has_skills']}/{section_stats['total']}",
                       help="Percentage of resumes where at least one skill was extracted via taxonomy matching. Missing skills carries a 0.20 penalty — the heaviest section penalty.")
            st.plotly_chart(section_completeness_chart(section_stats), use_container_width=True)
        else:
            st.info("No section completeness data available.")

    # ── Skill Extraction Analytics ──
    with st.expander("🔬 Skill Extraction Analytics"):
        with get_session() as session:
            richness = get_skill_richness_stats(session)
            conf_df = get_skill_confidence_distribution(session)
            cat_counts_df = get_skills_per_category_counts(session)

        if richness["total_resumes"] > 0:
            sr1, sr2, sr3, sr4 = st.columns(4)
            sr1.metric("Avg. Skills / Resume", richness["avg_skills"],
                       help="Mean number of skills extracted per resume using exact regex + fuzzy matching against the 250+ skill taxonomy.")
            sr2.metric("Median Skills", richness["median_skills"],
                       help="Median skill count per resume. Compare with average — a large gap indicates skewed distribution (some resumes with many skills, others with few).")
            sr3.metric("Min Skills", richness["min_skills"],
                       help="Fewest skills found on any single resume. Zero means the skill extractor found no taxonomy matches for that resume.")
            sr4.metric("Max Skills", richness["max_skills"],
                       help="Most skills found on a single resume. Very high counts may indicate false positives from fuzzy matching.")

            skill_col1, skill_col2 = st.columns(2)
            with skill_col1:
                if not conf_df.empty:
                    st.plotly_chart(skill_confidence_histogram(conf_df), use_container_width=True)
                else:
                    st.info("No skill confidence data.")
            with skill_col2:
                if not cat_counts_df.empty:
                    st.plotly_chart(skills_heatmap_chart(cat_counts_df), use_container_width=True)
                else:
                    st.info("No skill category data.")
        else:
            st.info("No skill extraction data available. Run the ETL pipeline first.")

    # ── Pipeline Throughput & Freshness ──
    with st.expander("⏱ Pipeline Throughput & Freshness"):
        with get_session() as session:
            latency = get_processing_latency(session)
            freshness = get_data_freshness(session)
            timeline_df = get_ingestion_timeline(session)

        silver_total = stats.get("silver_total", 0)
        silver_promoted = silver_total - stats.get("silver_unpromoted", 0)
        promo_rate = round(silver_promoted / silver_total * 100, 1) if silver_total > 0 else 0

        pt1, pt2, pt3 = st.columns(3)
        pt1.metric("Avg. Processing Latency",
                   f"{latency['avg_seconds']:.1f}s" if latency["count"] > 0 else "N/A",
                   help="Average time between Bronze ingestion (received_at) and Silver processing completion (processed_at). Measures ETL throughput per record.")
        pt2.metric("Gold Promotion Rate", f"{promo_rate}%",
                   delta=f"{silver_promoted}/{silver_total} promoted",
                   help="Percentage of Silver resumes that have been promoted to the Gold star-schema layer. Unpromoted resumes may be pending or failed quality checks.")

        if freshness["last_processed"]:
            from datetime import datetime, timezone
            now = datetime.now(timezone.utc)
            ago = now - freshness["last_processed"].replace(tzinfo=timezone.utc) if freshness["last_processed"].tzinfo is None else now - freshness["last_processed"]
            hours_ago = ago.total_seconds() / 3600
            if hours_ago < 1:
                freshness_str = f"{int(ago.total_seconds() / 60)}m ago"
            elif hours_ago < 24:
                freshness_str = f"{int(hours_ago)}h ago"
            else:
                freshness_str = f"{int(hours_ago / 24)}d ago"
            pt3.metric("Data Freshness", freshness_str,
                       help="Time elapsed since the last Silver-layer record was processed. Stale data (>24h) may indicate the ETL pipeline needs to be re-run.")
        else:
            pt3.metric("Data Freshness", "No data",
                       help="Time elapsed since the last Silver-layer record was processed. No data means the ETL pipeline has never been run.")

        if not timeline_df.empty:
            st.plotly_chart(ingestion_timeline_chart(timeline_df), use_container_width=True)
        else:
            st.info("No ingestion timeline data available.")

    # ── Deduplication Efficiency ──
    with st.expander("🔄 Deduplication Efficiency"):
        bronze_total = stats.get("bronze_total", 0)
        bronze_processed = bronze_total - stats.get("bronze_unprocessed", 0)
        silver_count = stats.get("silver_total", 0)
        dupes_rejected = max(0, bronze_processed - silver_count)
        dedup_rate = round(dupes_rejected / bronze_processed * 100, 1) if bronze_processed > 0 else 0
        unique_ratio = round(silver_count / bronze_total * 100, 1) if bronze_total > 0 else 0

        if bronze_total > 0:
            dd1, dd2, dd3 = st.columns(3)
            dd1.metric("Unique-to-Total Ratio", f"{unique_ratio}%",
                       delta=f"{silver_count}/{bronze_total}",
                       help="Percentage of Bronze records that survived deduplication into Silver. Low ratios indicate high redundancy in source data.")
            dd2.metric("Duplicates Rejected", dupes_rejected,
                       help="Number of Bronze records that had identical content (SHA-256 hash collision) to an existing Silver record and were rejected.")
            dd3.metric("Dedup Rate", f"{dedup_rate}%",
                       delta=f"of {bronze_processed} processed",
                       help="Percentage of processed Bronze records that were duplicates. High dedup rates suggest redundant data sources or repeated uploads.")
        else:
            st.info("No data ingested yet.")


# ─── Tab 2: Recruiter ─────────────────────────────────────────────────────────

with tab_recruiter:
    st.markdown("### Candidate Ranking & Skill Gap Analysis")

    jd_input = st.text_area(
        "Enter Job Description to rank candidates",
        height=150,
        placeholder="Paste a job description here...",
        key="dashboard_jd_input",
    )
    top_k = st.slider("Number of candidates to rank", 5, 30, 10,
                       key="dashboard_top_k")

    if st.button("Rank Candidates", type="primary", key="dashboard_rank_btn"):
        if not jd_input.strip():
            st.warning("Please enter a job description.")
        else:
            if "dashboard_embedder" not in st.session_state:
                st.session_state.dashboard_embedder = EmbeddingGenerator(
                    settings.EMBEDDING_MODEL
                )

            with st.spinner("Computing match scores..."):
                engine = MatchEngine(st.session_state.dashboard_embedder)
                with get_session() as session:
                    results = engine.match_job_to_candidates(
                        job_description=jd_input,
                        session=session,
                        top_k=top_k,
                    )

            if results:
                st.session_state.dashboard_match_results = results
                st.session_state.dashboard_jd_text = jd_input
            else:
                st.info("No candidates found. Run the ETL pipeline first.")

    # ── Display Ranked Results ──
    if "dashboard_match_results" in st.session_state:
        results = st.session_state.dashboard_match_results

        st.markdown(f"#### Top {len(results)} Candidates")
        st.plotly_chart(match_score_chart(results), use_container_width=True)

        st.divider()
        st.markdown("#### Skill Gap Analysis")
        st.markdown("Select a candidate to compare their skills against the job requirements.")

        candidate_options = {
            f"{r['name']} (Score: {round(r['score'] * 100, 1)}%)": r["candidate_id"]
            for r in results
        }
        selected_label = st.selectbox(
            "Select candidate for skill gap analysis",
            options=list(candidate_options.keys()),
            key="dashboard_radar_select",
        )

        if selected_label:
            selected_cid = candidate_options[selected_label]

            extractor = SkillExtractor()
            jd_skills = extractor.extract_skills(st.session_state.dashboard_jd_text)
            jd_by_category = {}
            for s in jd_skills:
                cat = s["category"]
                jd_by_category[cat] = jd_by_category.get(cat, 0) + 1

            with get_session() as session:
                cand_by_category = get_candidate_skill_categories(session, selected_cid)

            all_categories = list(SKILL_TAXONOMY.keys())
            active_categories = [
                c for c in all_categories
                if c in cand_by_category or c in jd_by_category
            ]

            if active_categories:
                st.plotly_chart(
                    skill_gap_radar_chart(cand_by_category, jd_by_category, active_categories),
                    use_container_width=True,
                )

                gaps = []
                for cat in active_categories:
                    jd_count = jd_by_category.get(cat, 0)
                    cand_count = cand_by_category.get(cat, 0)
                    if jd_count > cand_count:
                        gaps.append(f"**{cat}**: job requires {jd_count}, candidate has {cand_count}")
                if gaps:
                    st.markdown("**Identified Skill Gaps:**")
                    for gap in gaps:
                        st.markdown(f"- {gap}")
                else:
                    st.success("Candidate meets or exceeds all job skill categories.")
            else:
                st.info("No overlapping skill categories to compare.")


# ─── Tab 3: Hiring Manager ────────────────────────────────────────────────────

with tab_manager:
    st.markdown("### Talent Pipeline Health")

    bronze = stats.get("bronze_total", 0)
    silver = stats.get("silver_total", 0)
    gold = stats.get("gold_candidates", 0)

    b2s_rate = round(silver / bronze * 100, 1) if bronze > 0 else 0
    s2g_rate = round(gold / silver * 100, 1) if silver > 0 else 0
    overall_rate = round(gold / bronze * 100, 1) if bronze > 0 else 0

    kpi_col1, kpi_col2, kpi_col3, kpi_col4 = st.columns(4)
    kpi_col1.metric("Total Candidates", gold,
                    help="Number of unique candidates in the Gold (star-schema) layer, ready for matching and analytics.")
    kpi_col2.metric("Bronze → Silver", f"{b2s_rate}%",
                    help="Conversion rate from raw ingestion (Bronze) to cleaned & parsed (Silver). Losses here are due to deduplication and empty/invalid resumes.")
    kpi_col3.metric("Silver → Gold", f"{s2g_rate}%",
                    help="Promotion rate from Silver to Gold. Each promoted resume becomes a DimCandidate with linked skills and a FactApplication record.")
    kpi_col4.metric("End-to-End Yield", f"{overall_rate}%",
                    help="Overall pipeline efficiency: what fraction of raw ingested resumes become Gold-layer candidates. Multiply Bronze→Silver × Silver→Gold.")

    st.plotly_chart(pipeline_stats_chart(stats), use_container_width=True)

    st.divider()

    # ── Skill Coverage ──
    st.markdown("### Skill Coverage")

    with get_session() as session:
        skill_df = get_skill_distribution(session, top_n=20)

    skill_kpi1, skill_kpi2 = st.columns(2)
    skill_kpi1.metric("Unique Skills Tracked", stats.get("gold_skills", 0),
                      help="Total distinct skills in the DimSkill dimension table, extracted from all Gold-layer candidates across 12 taxonomy categories.")
    skill_kpi2.metric("Total Applications", stats.get("gold_applications", 0),
                      help="Number of FactApplication records — each represents one candidate's ingestion event with source file, file type, and optional match score.")

    if not skill_df.empty:
        st.plotly_chart(skill_distribution_chart(skill_df), use_container_width=True)
    else:
        st.info("No skill data available.")

    st.divider()

    # ── Source Efficiency ──
    st.markdown("### Source Efficiency")

    with get_session() as session:
        source_df = get_source_breakdown(session)

    if not source_df.empty:
        st.plotly_chart(source_breakdown_chart(source_df), use_container_width=True)
        st.dataframe(source_df, use_container_width=True)
    else:
        st.info("No application source data available.")

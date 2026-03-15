import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

import json
import statistics as pystats

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from sqlalchemy import func

from config.settings import get_settings
from warehouse.database import init_db, get_session
from warehouse.models import (
    BronzeResume, SilverResume, DimCandidate, DimSkill,
    CandidateSkill, FactApplication, DimJobDescription,
)
from warehouse.queries import (
    get_pipeline_stats,
    get_skill_distribution,
    get_category_breakdown,
    get_candidate_profile,
)
from ui.components.theme import apply_theme

settings = get_settings()

st.set_page_config(page_title="Persona Dashboard", page_icon="🏠", layout="wide")
apply_theme()

# ─── Plotly Theme Constants ──────────────────────────────────────────────────

# Anthropic-aligned palette: warm, muted, professional
COLORS = {
    "primary": "#D97757",       # warm terracotta
    "secondary": "#6B9B8A",     # sage green
    "tertiary": "#7B91AA",      # steel blue
    "quaternary": "#C4956A",    # caramel
    "quinary": "#9B8BB4",       # muted purple
    "success": "#6B9B8A",
    "danger": "#C45B4A",
    "warning": "#D4A84B",
    "neutral": "#8C857E",
    "bg": "#FAF9F7",
    "card": "#FFFFFF",
    "border": "#E5E1DB",
    "text": "#1A1A1A",
    "muted": "#6B6560",
}

SEQUENCE = [
    COLORS["primary"], COLORS["secondary"], COLORS["tertiary"],
    COLORS["quaternary"], COLORS["quinary"], COLORS["neutral"],
]

PLOTLY_LAYOUT = dict(
    font=dict(family="Space Grotesk, sans-serif", color=COLORS["text"], size=13),
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    margin=dict(l=16, r=16, t=48, b=16),
    title_font=dict(size=15, color=COLORS["text"]),
    xaxis=dict(gridcolor="#E5E1DB", zerolinecolor="#E5E1DB"),
    yaxis=dict(gridcolor="#E5E1DB", zerolinecolor="#E5E1DB"),
)

COMPLETENESS_SCALE = [
    [0, COLORS["danger"]],
    [0.5, COLORS["warning"]],
    [0.75, COLORS["secondary"]],
    [1, "#4A8B7A"],
]


def _styled(fig, height=380, **overrides):
    """Apply consistent Anthropic styling to a Plotly figure."""
    layout = {**PLOTLY_LAYOUT, "height": height, **overrides}
    fig.update_layout(**layout)
    return fig


# ─── Initialize DB ───────────────────────────────────────────────────────────

if "db_initialized" not in st.session_state:
    init_db()
    st.session_state.db_initialized = True

# ─── Helpers ─────────────────────────────────────────────────────────────────


@st.cache_data(ttl=300)
def _derive_candidate_categories():
    """Derive candidate categories from their most frequent skill category."""
    with get_session() as session:
        rows = (
            session.query(
                CandidateSkill.candidate_id,
                DimSkill.category,
                func.count(CandidateSkill.id).label("cnt"),
            )
            .join(DimSkill, DimSkill.id == CandidateSkill.skill_id)
            .filter(DimSkill.category != "")
            .group_by(CandidateSkill.candidate_id, DimSkill.category)
            .all()
        )
        best = {}
        for cid, cat, cnt in rows:
            if cid not in best or cnt > best[cid][1]:
                best[cid] = (cat, cnt)
        return {cid: cat for cid, (cat, _) in best.items()}


def _needs_derived_categories():
    """Check if the DimCandidate.category column is mostly empty."""
    with get_session() as session:
        total = session.query(DimCandidate).count()
        filled = (
            session.query(DimCandidate)
            .filter(DimCandidate.category != "", DimCandidate.category.isnot(None))
            .count()
        )
        return total > 0 and filled < total * 0.1


# ─── Data Loading Helpers ────────────────────────────────────────────────────


def _load_stats():
    with get_session() as session:
        return get_pipeline_stats(session)


def _load_match_scores():
    with get_session() as session:
        rows = (
            session.query(FactApplication.match_score)
            .filter(FactApplication.match_score.isnot(None))
            .all()
        )
        return [r[0] for r in rows]


def _load_silver_quality():
    with get_session() as session:
        return (
            session.query(
                SilverResume.quality_score,
                SilverResume.quality_flags_json,
                SilverResume.candidate_name,
                SilverResume.candidate_email,
                SilverResume.candidate_phone,
            )
            .all()
        )


def _load_ranked_candidates(top_k: int = 50):
    use_derived = _needs_derived_categories()
    derived_cats = _derive_candidate_categories() if use_derived else {}

    with get_session() as session:
        scored_rows = (
            session.query(
                DimCandidate.id, DimCandidate.name, DimCandidate.category,
                DimCandidate.email,
                func.max(FactApplication.match_score).label("best_score"),
            )
            .join(FactApplication, FactApplication.candidate_id == DimCandidate.id)
            .filter(FactApplication.match_score.isnot(None))
            .group_by(DimCandidate.id)
            .order_by(func.max(FactApplication.match_score).desc())
            .limit(top_k)
            .all()
        )
        if scored_rows:
            df = pd.DataFrame(scored_rows, columns=["ID", "Name", "Category", "Email", "Score"])
            if use_derived:
                df["Category"] = df["ID"].map(lambda x: derived_cats.get(x, "Other"))
            return df, "match"

        fallback_rows = (
            session.query(
                DimCandidate.id, DimCandidate.name, DimCandidate.category,
                DimCandidate.email, SilverResume.quality_score,
            )
            .join(SilverResume, SilverResume.id == DimCandidate.silver_id)
            .order_by(SilverResume.quality_score.desc())
            .limit(top_k)
            .all()
        )
        if fallback_rows:
            df = pd.DataFrame(fallback_rows, columns=["ID", "Name", "Category", "Email", "Score"])
            if use_derived:
                df["Category"] = df["ID"].map(lambda x: derived_cats.get(x, "Other"))
            return df, "quality"

        return pd.DataFrame(), "none"


def _load_candidate_skills(candidate_id: int):
    with get_session() as session:
        rows = (
            session.query(DimSkill.name, DimSkill.category, CandidateSkill.confidence)
            .join(CandidateSkill, DimSkill.id == CandidateSkill.skill_id)
            .filter(CandidateSkill.candidate_id == candidate_id)
            .all()
        )
        return pd.DataFrame(rows, columns=["Skill", "Category", "Confidence"])


def _load_source_efficiency():
    with get_session() as session:
        rows = (
            session.query(
                FactApplication.file_type,
                func.count(FactApplication.id).label("count"),
                func.avg(FactApplication.match_score).label("avg_score"),
            )
            .filter(FactApplication.file_type != "")
            .group_by(FactApplication.file_type)
            .all()
        )
        df = pd.DataFrame(rows, columns=["Source Type", "Count", "Avg Match Score"])
        df["Avg Match Score"] = df["Avg Match Score"].fillna(0)
        return df


def _load_category_pipeline():
    use_derived = _needs_derived_categories()
    if use_derived:
        derived_cats = _derive_candidate_categories()
        if not derived_cats:
            return pd.DataFrame()
        cat_counts = {}
        for cat in derived_cats.values():
            cat_counts[cat] = cat_counts.get(cat, 0) + 1
        return pd.DataFrame(
            sorted(cat_counts.items(), key=lambda x: x[1], reverse=True),
            columns=["Category", "Candidates"],
        )

    with get_session() as session:
        rows = (
            session.query(
                DimCandidate.category,
                func.count(DimCandidate.id).label("candidates"),
            )
            .filter(DimCandidate.category != "")
            .group_by(DimCandidate.category)
            .order_by(func.count(DimCandidate.id).desc())
            .all()
        )
        return pd.DataFrame(rows, columns=["Category", "Candidates"])


def _count_pii_secured():
    with get_session() as session:
        total = session.query(SilverResume).count()
        secured = (
            session.query(SilverResume)
            .filter(
                SilverResume.candidate_name != "",
                SilverResume.candidate_email != "",
                SilverResume.candidate_phone != "",
            )
            .count()
        )
        return secured, total


def _load_pipeline_dropoff():
    with get_session() as session:
        bronze = session.query(BronzeResume).count()
        silver = session.query(SilverResume).count()
        gold = session.query(DimCandidate).count()
        b_to_s_loss = bronze - silver
        s_to_g_loss = silver - gold
        b_to_s_pct = (b_to_s_loss / bronze * 100) if bronze > 0 else 0
        s_to_g_pct = (s_to_g_loss / silver * 100) if silver > 0 else 0
        total_pct = ((bronze - gold) / bronze * 100) if bronze > 0 else 0
        return {
            "bronze": bronze, "silver": silver, "gold": gold,
            "b_to_s_loss": b_to_s_loss, "s_to_g_loss": s_to_g_loss,
            "b_to_s_pct": b_to_s_pct, "s_to_g_pct": s_to_g_pct,
            "total_pct": total_pct,
        }


def _load_dedup_stats():
    with get_session() as session:
        rows = session.query(SilverResume.quality_flags_json).all()
        total = len(rows)
        duplicates = sum(
            1 for (fj,) in rows
            if "duplicate" in (json.loads(fj) if fj else [])
        )
        return duplicates, total


def _load_field_completeness():
    with get_session() as session:
        rows = session.query(SilverResume.quality_flags_json).all()
        total = len(rows)
        if total == 0:
            return {}
        flag_fields = {
            "Name": "missing_name", "Email": "missing_email",
            "Phone": "missing_phone", "Education": "no_education",
            "Experience": "no_experience", "Skills": "no_skills",
        }
        missing_counts = {label: 0 for label in flag_fields}
        for (flags_json,) in rows:
            flags = json.loads(flags_json) if flags_json else []
            for label, flag_name in flag_fields.items():
                if flag_name in flags:
                    missing_counts[label] += 1
        return {
            label: round((1 - missing_counts[label] / total) * 100, 1)
            for label in flag_fields
        }


def _load_skills_per_candidate():
    with get_session() as session:
        rows = (
            session.query(
                CandidateSkill.candidate_id,
                func.count(CandidateSkill.id).label("skill_count"),
            )
            .group_by(CandidateSkill.candidate_id)
            .all()
        )
        return [r[1] for r in rows]


def _load_pipeline_throughput():
    with get_session() as session:
        rows = (
            session.query(
                func.date(BronzeResume.received_at).label("day"),
                func.count(BronzeResume.id).label("count"),
            )
            .group_by(func.date(BronzeResume.received_at))
            .order_by(func.date(BronzeResume.received_at))
            .all()
        )
        return pd.DataFrame(rows, columns=["Date", "Resumes Ingested"])


def _load_quality_by_category():
    use_derived = _needs_derived_categories()
    with get_session() as session:
        if use_derived:
            derived_cats = _derive_candidate_categories()
            if not derived_cats:
                return pd.DataFrame()
            rows = (
                session.query(DimCandidate.id, SilverResume.quality_score)
                .join(SilverResume, SilverResume.id == DimCandidate.silver_id)
                .all()
            )
            cat_scores = {}
            for cid, score in rows:
                cat = derived_cats.get(cid, "Other")
                cat_scores.setdefault(cat, []).append(score)
            result = [
                (cat, sum(s) / len(s), len(s))
                for cat, s in sorted(cat_scores.items(), key=lambda x: sum(x[1]) / len(x[1]), reverse=True)
            ]
            return pd.DataFrame(result, columns=["Category", "Avg Quality Score", "Count"])

        rows = (
            session.query(
                DimCandidate.category,
                func.avg(SilverResume.quality_score).label("avg_quality"),
                func.count(DimCandidate.id).label("count"),
            )
            .join(SilverResume, SilverResume.id == DimCandidate.silver_id)
            .filter(DimCandidate.category != "")
            .group_by(DimCandidate.category)
            .order_by(func.avg(SilverResume.quality_score).desc())
            .all()
        )
        return pd.DataFrame(rows, columns=["Category", "Avg Quality Score", "Count"])


# ─── Sidebar: Live Metrics ───────────────────────────────────────────────────

stats = _load_stats()
match_scores = _load_match_scores()
pii_secured, pii_total = _count_pii_secured()

avg_match = sum(match_scores) / len(match_scores) if match_scores else 0.0
pii_pct = (pii_secured / pii_total * 100) if pii_total > 0 else 100.0

if not match_scores:
    silver_rows_sidebar = _load_silver_quality()
    quality_scores_sidebar = [r[0] for r in silver_rows_sidebar if r[0] is not None]
    avg_quality = (
        sum(quality_scores_sidebar) / len(quality_scores_sidebar)
        if quality_scores_sidebar else None
    )
else:
    avg_quality = None

with st.sidebar:
    st.markdown("# System Status")
    st.metric(
        "Processed Resumes",
        value=stats.get("gold_candidates", 0),
        delta=f"{stats.get('bronze_unprocessed', 0)} queued",
        help="Total candidates promoted to the Gold layer (star schema). Delta shows unprocessed Bronze records still queued for ETL.",
    )
    if match_scores:
        st.metric(
            "Match Score",
            value=f"{avg_match * 100:.1f}%",
            delta=f"{len(match_scores)} scored",
            help="Mean cosine similarity (SBERT) across all candidates scored against job descriptions. Higher = better overall talent-job fit.",
        )
    elif avg_quality is not None:
        st.metric(
            "Quality Score",
            value=f"{avg_quality:.2f}",
            delta="No ML scores yet",
            help="Mean data quality score from the Silver layer (0-1). Penalized for missing fields, short text, or absent skills. ML match scores appear after running the Matching page.",
        )
    else:
        st.metric(
            "Match Score",
            value="N/A",
            help="No match or quality scores available yet.",
        )
    st.metric(
        "PII Coverage",
        value=f"{pii_pct:.0f}%",
        delta=f"{pii_secured}/{pii_total} secured",
        help="Percentage of Silver layer records where name, email, and phone are all populated (either real or synthetic via Faker). 100% means no missing contact fields.",
    )
    st.divider()
    st.markdown(
        "<p style='font-size:0.65rem; color:#6B6560; letter-spacing:0.05em; text-transform:uppercase; margin:0;'>"
        "Pipeline Layers</p>",
        unsafe_allow_html=True,
    )
    sb1, sb2, sb3 = st.columns(3)
    sb1.metric("Bronze", stats.get("bronze_total", 0))
    sb2.metric("Silver", stats.get("silver_total", 0))
    sb3.metric("Gold", stats.get("gold_candidates", 0))
    st.divider()

# ─── Main Title ──────────────────────────────────────────────────────────────

st.markdown(
    "<h1 style='margin-bottom:0;font-size:1.8rem'>Persona Dashboard</h1>"
    "<p style='color:#8C857E; font-size:0.85rem; margin-top:0.25rem; margin-bottom:1.5rem;"
    " font-family:Space Grotesk,sans-serif; letter-spacing:0.01em'>"
    "Multi-perspective analytics across Admin, Recruiter, and Hiring Manager views"
    "</p>",
    unsafe_allow_html=True,
)

# ─── Persona Tabs ────────────────────────────────────────────────────────────

tab_admin, tab_recruiter, tab_manager = st.tabs([
    "Admin / Data Engineer",
    "Recruiter",
    "Hiring Manager",
])

# ═════════════════════════════════════════════════════════════════════════════
# TAB 1: Admin / Data Engineer
# ═════════════════════════════════════════════════════════════════════════════

with tab_admin:
    st.markdown("#### Data Quality & Pipeline Review")
    st.caption("End-to-end data profiling, quality scoring, deduplication, and field completeness analysis.")

    silver_rows = _load_silver_quality()
    if silver_rows:
        quality_scores = [r[0] for r in silver_rows if r[0] is not None]

        col1, col2, col3, col4 = st.columns(4)
        col1.metric(
            "Records Assessed", len(silver_rows),
            help="Total number of resumes that passed through the Silver layer (parsing, skill extraction, quality scoring).",
        )
        col2.metric(
            "Avg Quality Score",
            f"{sum(quality_scores) / len(quality_scores):.2f}" if quality_scores else "N/A",
            help="Mean quality score (0-1) across all Silver records. Score is penalty-based: deductions for missing name (-0.15), no skills (-0.20), short text (-0.30), etc.",
        )
        col3.metric(
            "Min Quality Score", f"{min(quality_scores):.2f}" if quality_scores else "N/A",
            help="Lowest quality score in the dataset. Low values indicate resumes with significant data gaps (empty text, missing fields).",
        )
        col4.metric(
            "Max Quality Score", f"{max(quality_scores):.2f}" if quality_scores else "N/A",
            help="Highest quality score in the dataset. A score of 1.0 means no quality flags were triggered.",
        )

        if quality_scores:
            fig_quality = px.histogram(
                x=quality_scores, nbins=20,
                title="Quality Score Distribution",
                labels={"x": "Quality Score", "y": "Count"},
                color_discrete_sequence=[COLORS["secondary"]],
            )
            st.plotly_chart(_styled(fig_quality, 340), use_container_width=True)

        # Flag frequency
        st.markdown("##### Quality Flag Frequency")
        flag_counts = {}
        for row in silver_rows:
            for f in (json.loads(row[1]) if row[1] else []):
                flag_counts[f] = flag_counts.get(f, 0) + 1

        if flag_counts:
            flag_df = pd.DataFrame(
                sorted(flag_counts.items(), key=lambda x: x[1], reverse=True),
                columns=["Flag", "Count"],
            )
            fig_flags = px.bar(
                flag_df, x="Flag", y="Count",
                title="Quality Flags by Frequency",
                color="Count",
                color_continuous_scale=[[0, COLORS["warning"]], [1, COLORS["danger"]]],
            )
            st.plotly_chart(_styled(fig_flags, 340), use_container_width=True)
        else:
            st.success("No quality flags detected across all records.")
    else:
        st.info("No Silver layer data. Run the ETL pipeline to generate quality assessments.")

    st.divider()

    # ── EDA ───────────────────────────────────────────────────────────────
    st.markdown("##### Exploratory Data Analysis")

    with get_session() as session:
        skill_df = get_skill_distribution(session, top_n=30)
        cat_df = get_category_breakdown(session)

    col_left, col_right = st.columns(2)
    with col_left:
        if not skill_df.empty:
            fig_skill = px.bar(
                skill_df.head(15), x="Count", y="Skill",
                color="Category", orientation="h",
                title="Top 15 Skills",
                color_discrete_sequence=SEQUENCE,
            )
            st.plotly_chart(
                _styled(fig_skill, 440, yaxis=dict(autorange="reversed")),
                use_container_width=True,
            )
        else:
            st.info("No skill data available.")

    with col_right:
        if not cat_df.empty:
            filtered = cat_df[cat_df["Category"].str.strip() != ""]
            if not filtered.empty:
                fig_cat = px.pie(
                    filtered, values="Count", names="Category",
                    title="Candidate Category Distribution",
                    color_discrete_sequence=SEQUENCE,
                )
                st.plotly_chart(_styled(fig_cat, 440), use_container_width=True)
            else:
                # Use derived categories for pie chart
                pipeline_cat = _load_category_pipeline()
                if not pipeline_cat.empty:
                    fig_cat = px.pie(
                        pipeline_cat, values="Candidates", names="Category",
                        title="Candidate Category Distribution (derived from skills)",
                        color_discrete_sequence=SEQUENCE,
                    )
                    st.plotly_chart(_styled(fig_cat, 440), use_container_width=True)
                else:
                    st.info("No category data available.")
        else:
            st.info("No category data available.")

    st.divider()

    # ── PII Synthesis Log ─────────────────────────────────────────────────
    st.markdown("##### PII Synthesis Log")

    if silver_rows:
        pii_records = []
        for row in silver_rows:
            name, email, phone = row[2], row[3], row[4]
            flags = json.loads(row[1]) if row[1] else []
            missing = []
            if not name: missing.append("name")
            if not email: missing.append("email")
            if not phone: missing.append("phone")
            pii_status = f"Missing: {', '.join(missing)}" if missing else "Complete"
            pii_records.append({
                "Name": name or "(empty)", "Email": email or "(empty)",
                "Phone": phone or "(empty)", "PII Status": pii_status,
                "Quality Flags": ", ".join(flags) if flags else "None",
            })
        pii_df = pd.DataFrame(pii_records)
        complete_count = len(pii_df[pii_df["PII Status"] == "Complete"])

        col1, col2 = st.columns(2)
        col1.metric(
            "PII Complete", f"{complete_count}/{len(pii_df)}",
            help="Number of Silver records where all three contact fields (name, email, phone) are populated. Missing fields are optionally filled by the PIISynthesizer using Faker.",
        )
        col2.metric(
            "Fill Rate",
            f"{complete_count / len(pii_df) * 100:.1f}%" if pii_df.shape[0] > 0 else "N/A",
            help="Percentage of records with complete PII. A low fill rate suggests many resumes lack structured contact information and rely on synthetic fill.",
        )
        st.dataframe(pii_df, use_container_width=True, height=300)
    else:
        st.info("No PII synthesis data available.")

    st.divider()

    # ── Pipeline Drop-off ─────────────────────────────────────────────────
    st.markdown("##### Pipeline Drop-off Analysis")

    dropoff = _load_pipeline_dropoff()
    if dropoff["bronze"] > 0:
        col1, col2, col3 = st.columns(3)
        col1.metric(
            "Bronze to Silver Loss", f"{dropoff['b_to_s_loss']} records",
            delta=f"-{dropoff['b_to_s_pct']:.1f}%", delta_color="inverse",
            help="Records lost during Silver processing: text normalization, parsing, quality scoring, and SHA-256 deduplication. Common causes: empty text, duplicate content.",
        )
        col2.metric(
            "Silver to Gold Loss", f"{dropoff['s_to_g_loss']} records",
            delta=f"-{dropoff['s_to_g_pct']:.1f}%", delta_color="inverse",
            help="Records lost during Gold promotion to star schema. Caused by name+email deduplication in the Gold layer (merges duplicate candidates).",
        )
        col3.metric(
            "Overall Retention", f"{100 - dropoff['total_pct']:.1f}%",
            delta=f"{dropoff['gold']}/{dropoff['bronze']} retained",
            help="End-to-end retention: what percentage of raw Bronze ingestions survive all the way to the Gold analytical layer. Higher = cleaner source data.",
        )

        fig_dropoff = go.Figure(go.Waterfall(
            x=["Bronze (Ingested)", "Lost: Bronze-Silver", "Lost: Silver-Gold", "Gold (Final)"],
            y=[dropoff["bronze"], -dropoff["b_to_s_loss"], -dropoff["s_to_g_loss"], dropoff["gold"]],
            measure=["absolute", "relative", "relative", "total"],
            connector=dict(line=dict(color=COLORS["border"], dash="dot")),
            decreasing=dict(marker=dict(color=COLORS["danger"])),
            totals=dict(marker=dict(color=COLORS["secondary"])),
            increasing=dict(marker=dict(color=COLORS["primary"])),
            text=[dropoff["bronze"], -dropoff["b_to_s_loss"], -dropoff["s_to_g_loss"], dropoff["gold"]],
            textposition="outside",
        ))
        st.plotly_chart(
            _styled(fig_dropoff, 400, title="Pipeline Drop-off Waterfall", yaxis_title="Record Count"),
            use_container_width=True,
        )
    else:
        st.info("No pipeline data available.")

    st.divider()

    # ── Dedup Rate ────────────────────────────────────────────────────────
    st.markdown("##### Deduplication Rate")

    dup_count, dup_total = _load_dedup_stats()
    if dup_total > 0:
        dup_rate = dup_count / dup_total * 100
        unique_count = dup_total - dup_count

        col1, col2, col3 = st.columns(3)
        col1.metric(
            "Duplicates Detected", dup_count,
            help="Number of Silver records flagged as 'duplicate' via SHA-256 content hashing. These records were rejected to prevent inflated candidate counts.",
        )
        col2.metric(
            "Dedup Rate", f"{dup_rate:.1f}%",
            help="Percentage of all Silver records that were duplicates. A high rate indicates noisy or redundant data sources.",
        )
        col3.metric(
            "Unique Records", unique_count,
            help="Records that passed deduplication and contain unique resume content.",
        )

        fig_dedup = px.pie(
            values=[unique_count, dup_count],
            names=["Unique", "Duplicate"],
            title="Record Uniqueness",
            color_discrete_sequence=[COLORS["secondary"], COLORS["danger"]],
        )
        st.plotly_chart(_styled(fig_dedup, 300), use_container_width=True)
    else:
        st.info("No deduplication data available.")

    st.divider()

    # ── Field Completeness Heatmap ────────────────────────────────────────
    st.markdown("##### Field Completeness")

    completeness = _load_field_completeness()
    if completeness:
        fields = list(completeness.keys())
        values = list(completeness.values())

        fig_heat = go.Figure(go.Heatmap(
            z=[values], x=fields, y=["Fill Rate (%)"],
            text=[[f"{v}%" for v in values]],
            texttemplate="%{text}",
            textfont=dict(size=14, family="Space Mono"),
            colorscale=COMPLETENESS_SCALE,
            zmin=0, zmax=100, showscale=True,
            colorbar=dict(title="%"),
        ))
        st.plotly_chart(
            _styled(fig_heat, 180, title="Field Completeness Across All Resumes"),
            use_container_width=True,
        )
    else:
        st.info("No field completeness data available.")

    st.divider()

    # ── Skills per Candidate ──────────────────────────────────────────────
    st.markdown("##### Skills per Candidate Distribution")

    skill_counts = _load_skills_per_candidate()
    if skill_counts:
        col1, col2, col3, col4 = st.columns(4)
        col1.metric(
            "Avg Skills / Candidate", f"{pystats.mean(skill_counts):.1f}",
            help="Mean number of distinct skills extracted per candidate using taxonomy-based matching (exact + fuzzy with rapidfuzz at 85% threshold). This is a leading indicator for ML match score reliability.",
        )
        col2.metric(
            "Median", f"{pystats.median(skill_counts):.0f}",
            help="Median skill count. Compare with the mean to detect skew — a median much lower than mean indicates a few candidates with very high skill counts pulling up the average.",
        )
        col3.metric(
            "Min", min(skill_counts),
            help="Lowest skill count for any candidate. Candidates with 0-2 skills may have poorly parsed resumes or very short text.",
        )
        col4.metric(
            "Max", max(skill_counts),
            help="Highest skill count for any candidate. Extremely high values may indicate false positives from fuzzy matching.",
        )

        fig_skills_dist = px.histogram(
            x=skill_counts,
            nbins=max(10, max(skill_counts) - min(skill_counts)),
            title="Distribution of Skill Counts per Candidate",
            labels={"x": "Number of Skills", "y": "Candidates"},
            color_discrete_sequence=[COLORS["secondary"]],
        )
        st.plotly_chart(_styled(fig_skills_dist, 340), use_container_width=True)
    else:
        st.info("No skill data available.")

    st.divider()

    # ── Pipeline Throughput ───────────────────────────────────────────────
    st.markdown("##### Pipeline Throughput Over Time")

    throughput_df = _load_pipeline_throughput()
    if not throughput_df.empty:
        throughput_df["Date"] = pd.to_datetime(throughput_df["Date"])
        throughput_df["Cumulative"] = throughput_df["Resumes Ingested"].cumsum()

        fig_throughput = go.Figure()
        fig_throughput.add_trace(go.Bar(
            x=throughput_df["Date"], y=throughput_df["Resumes Ingested"],
            name="Daily Ingested", marker_color=COLORS["primary"],
        ))
        fig_throughput.add_trace(go.Scatter(
            x=throughput_df["Date"], y=throughput_df["Cumulative"],
            name="Cumulative Total",
            line=dict(color=COLORS["tertiary"], width=2),
            yaxis="y2",
        ))
        st.plotly_chart(
            _styled(
                fig_throughput, 400, title="Resume Ingestion Rate",
                yaxis=dict(title="Daily Count", gridcolor="#E5E1DB"),
                yaxis2=dict(title="Cumulative", overlaying="y", side="right"),
                legend=dict(x=0.01, y=0.99),
                margin=dict(l=16, r=56, t=48, b=16),
            ),
            use_container_width=True,
        )
    else:
        st.info("No ingestion timestamps available.")

# ═════════════════════════════════════════════════════════════════════════════
# TAB 2: Recruiter
# ═════════════════════════════════════════════════════════════════════════════

with tab_recruiter:
    st.markdown("#### Candidate Ranking & Skill Analysis")
    st.caption("Ranked talent pool with skill gap radar charts and competency breakdowns.")

    ranked_df, score_type = _load_ranked_candidates(top_k=50)

    if score_type == "match":
        st.markdown("##### Candidates Ranked by Match Score (ML)")
        score_label = "Match Score (%)"
        ranked_df["Score"] = ranked_df["Score"].apply(lambda x: round(x * 100, 1))
    elif score_type == "quality":
        st.markdown("##### Candidates Ranked by Quality Score")
        st.caption(
            "No ML match scores yet -- showing candidates ranked by data quality score. "
            "Use the **Matching** page to compute ML match scores against a job description."
        )
        score_label = "Quality Score"
        ranked_df["Score"] = ranked_df["Score"].apply(lambda x: round(x, 2))
    else:
        score_label = ""

    if not ranked_df.empty:
        ranked_df = ranked_df.rename(columns={"Score": score_label})

        st.dataframe(ranked_df, use_container_width=True, height=400)

        st.divider()

        # ── Skill Gap Radar Chart ────────────────────────────────────────
        st.markdown("##### Skill Gap Radar Chart")

        selected_id = st.selectbox(
            "Select a candidate to view skill profile",
            options=ranked_df["ID"].tolist(),
            format_func=lambda x: f"{ranked_df[ranked_df['ID'] == x]['Name'].values[0]} (ID: {x})",
        )

        if selected_id:
            skills_df = _load_candidate_skills(selected_id)
            if not skills_df.empty:
                cat_agg = (
                    skills_df.groupby("Category")
                    .agg(avg_confidence=("Confidence", "mean"), skill_count=("Skill", "count"))
                    .reset_index()
                )

                fig_radar = go.Figure()
                fig_radar.add_trace(go.Scatterpolar(
                    r=cat_agg["avg_confidence"].tolist(),
                    theta=cat_agg["Category"].tolist(),
                    fill="toself", name="Avg Confidence",
                    line=dict(color=COLORS["primary"]),
                    fillcolor="rgba(217,119,87,0.15)",
                ))
                fig_radar.add_trace(go.Scatterpolar(
                    r=[1.0] * len(cat_agg),
                    theta=cat_agg["Category"].tolist(),
                    fill="toself", name="Target (100%)",
                    line=dict(color=COLORS["border"], dash="dash"),
                    fillcolor="rgba(229,225,219,0.1)",
                    opacity=0.5,
                ))
                cand_name = ranked_df[ranked_df["ID"] == selected_id]["Name"].values[0]
                st.plotly_chart(
                    _styled(
                        fig_radar, 500,
                        title=f"Skill Gap Radar - {cand_name}",
                        polar=dict(
                            radialaxis=dict(visible=True, range=[0, 1.05], gridcolor="#E5E1DB"),
                            bgcolor="rgba(0,0,0,0)",
                        ),
                        margin=dict(l=48, r=48, t=64, b=48),
                    ),
                    use_container_width=True,
                )

                with st.expander("Detailed Skills"):
                    st.dataframe(skills_df, use_container_width=True)
            else:
                st.info("No skills on record for this candidate.")
    else:
        st.info("No candidates in the warehouse. Run the ETL pipeline first.")

# ═════════════════════════════════════════════════════════════════════════════
# TAB 3: Hiring Manager
# ═════════════════════════════════════════════════════════════════════════════

with tab_manager:
    st.markdown("#### Talent Pipeline Analytics")
    st.caption("Strategic KPIs for pipeline health, conversion efficiency, and source analysis.")

    # ── KPI Row ───────────────────────────────────────────────────────────
    st.markdown("##### Key Performance Indicators")

    pipeline_df = _load_category_pipeline()
    source_df = _load_source_efficiency()

    total_candidates = stats.get("gold_candidates", 0)
    total_apps = stats.get("gold_applications", 0)
    pipeline_depth = len(pipeline_df) if not pipeline_df.empty else 0
    conversion_rate = (
        (stats.get("gold_candidates", 0) / stats.get("bronze_total", 1)) * 100
        if stats.get("bronze_total", 0) > 0 else 0
    )

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(
        "Talent Pipeline Health", f"{total_candidates} candidates",
        help="Total unique candidates in the Gold star schema, ready for matching and analysis. This is the final cleaned, deduplicated talent pool.",
    )
    col2.metric(
        "Active Categories", pipeline_depth,
        help="Number of distinct skill categories represented in the pipeline (derived from each candidate's dominant skill category). Higher diversity = broader talent pool.",
    )
    col3.metric(
        "Pipeline Conversion", f"{conversion_rate:.1f}%",
        help="Gold candidates / Bronze ingestions. Measures end-to-end efficiency of data processing. Low conversion indicates high data loss from quality issues or deduplication.",
    )
    col4.metric(
        "Total Applications", total_apps,
        help="Total FactApplication records in the warehouse. Each represents one candidate-to-source-file linkage tracked through the pipeline.",
    )

    st.divider()

    # ── Quality by Category ───────────────────────────────────────────────
    st.markdown("##### Quality by Category")

    quality_cat_df = _load_quality_by_category()
    if not quality_cat_df.empty:
        quality_cat_df["Avg Quality Score"] = quality_cat_df["Avg Quality Score"].apply(
            lambda x: round(x, 3)
        )

        col_chart, col_tbl = st.columns([2, 1])
        with col_chart:
            fig_qc = px.bar(
                quality_cat_df, x="Category", y="Avg Quality Score",
                color="Avg Quality Score", text="Avg Quality Score",
                title="Average Data Quality Score by Category",
                color_continuous_scale=[
                    [0, COLORS["danger"]], [0.5, COLORS["warning"]], [1, COLORS["secondary"]],
                ],
            )
            fig_qc.update_traces(texttemplate="%{text:.2f}", textposition="outside")
            st.plotly_chart(
                _styled(fig_qc, 400, xaxis_tickangle=-45, yaxis=dict(range=[0, 1.05], gridcolor="#E5E1DB")),
                use_container_width=True,
            )
        with col_tbl:
            st.dataframe(quality_cat_df, use_container_width=True, height=350)
    else:
        st.info("No quality-by-category data available.")

    st.divider()

    # ── Talent Pipeline Health ────────────────────────────────────────────
    st.markdown("##### Talent Pipeline Health")

    col_left, col_right = st.columns(2)

    with col_left:
        if not pipeline_df.empty:
            fig_pipeline = px.bar(
                pipeline_df, x="Category", y="Candidates",
                title="Candidates per Category",
                color="Candidates",
                color_continuous_scale=[
                    [0, COLORS["quaternary"]], [1, COLORS["primary"]],
                ],
            )
            st.plotly_chart(
                _styled(fig_pipeline, 400, xaxis_tickangle=-45),
                use_container_width=True,
            )
        else:
            st.info("No candidate data available.")

    with col_right:
        from ui.components.charts import pipeline_stats_chart
        fig_funnel = pipeline_stats_chart(stats)
        st.plotly_chart(_styled(fig_funnel, 400), use_container_width=True)

    st.divider()

    # ── Source Efficiency ─────────────────────────────────────────────────
    st.markdown("##### Source Efficiency")

    if not source_df.empty:
        source_df["Avg Match Score"] = source_df["Avg Match Score"].apply(
            lambda x: round(x * 100, 1) if x is not None else 0
        )

        col_tbl, col_chart = st.columns([1, 2])
        with col_tbl:
            st.dataframe(source_df, use_container_width=True)
        with col_chart:
            fig_source = px.bar(
                source_df, x="Source Type", y="Count",
                color="Avg Match Score",
                color_continuous_scale=[[0, COLORS["neutral"]], [1, COLORS["primary"]]],
                title="Applications by Source Type", text="Count",
            )
            st.plotly_chart(_styled(fig_source, 350), use_container_width=True)
    else:
        st.info("No application data to analyze source efficiency.")

    st.divider()

    # ── Match Score Distribution ──────────────────────────────────────────
    st.markdown("##### Match Score Distribution")

    if match_scores:
        fig_dist = px.histogram(
            x=[s * 100 for s in match_scores], nbins=25,
            title="Distribution of ML Match Scores",
            labels={"x": "Match Score (%)", "y": "Candidate Count"},
            color_discrete_sequence=[COLORS["tertiary"]],
        )
        st.plotly_chart(_styled(fig_dist, 350), use_container_width=True)
    else:
        st.info("No match scores available. Run job matching to generate scores.")

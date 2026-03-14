import plotly.express as px
import plotly.graph_objects as go
import pandas as pd

from ui.components.theme import CHART_COLORS, PLOTLY_LAYOUT


def skill_distribution_chart(df: pd.DataFrame) -> go.Figure:
    """Create a horizontal bar chart for skill distribution."""
    if df.empty:
        return go.Figure().update_layout(title="No skill data available")

    fig = px.bar(
        df.head(20),
        x="Count",
        y="Skill",
        color="Category",
        orientation="h",
        title="Top Skills by Candidate Count",
        color_discrete_sequence=CHART_COLORS,
    )
    fig.update_layout(
        **PLOTLY_LAYOUT,
        yaxis=dict(autorange="reversed"),
        height=500,
    )
    return fig


def category_breakdown_chart(df: pd.DataFrame) -> go.Figure:
    """Create a pie chart for candidate category distribution."""
    if df.empty:
        return go.Figure().update_layout(title="No category data available")

    # Filter out empty categories
    df_filtered = df[df["Category"].str.strip() != ""]
    if df_filtered.empty:
        df_filtered = df

    fig = px.pie(
        df_filtered,
        values="Count",
        names="Category",
        title="Candidates by Category",
        color_discrete_sequence=CHART_COLORS,
    )
    fig.update_layout(**PLOTLY_LAYOUT, height=400)
    return fig


def match_score_chart(results: list) -> go.Figure:
    """Create a bar chart for candidate match scores."""
    if not results:
        return go.Figure().update_layout(title="No match results")

    df = pd.DataFrame(results)
    fig = px.bar(
        df,
        x="name",
        y="score",
        color="score",
        color_continuous_scale=[[0, "#F3ECE2"], [1, "#D97757"]],
        title="Candidate Match Scores",
        labels={"name": "Candidate", "score": "Similarity Score"},
    )
    fig.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_tickangle=-45,
        height=400,
    )
    return fig


def pipeline_stats_chart(stats: dict) -> go.Figure:
    """Create a funnel chart for pipeline statistics."""
    stages = ["Bronze (Raw)", "Silver (Processed)", "Gold (Candidates)"]
    values = [
        stats.get("bronze_total", 0),
        stats.get("silver_total", 0),
        stats.get("gold_candidates", 0),
    ]

    fig = go.Figure(go.Funnel(
        y=stages,
        x=values,
        textposition="inside",
        textinfo="value+percent initial",
        marker=dict(color=["#D97757", "#5B8C7A", "#6B8FA3"]),
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        title="Pipeline Data Flow",
        height=300,
    )
    return fig


# ─── Dashboard Charts ─────────────────────────────────────────────────────────


def quality_score_histogram(df: pd.DataFrame) -> go.Figure:
    """Histogram of resume quality scores from the silver layer."""
    if df.empty:
        return go.Figure().update_layout(title="No quality score data")
    fig = px.histogram(
        df, x="Quality Score", nbins=20,
        title="Quality Score Distribution",
        color_discrete_sequence=["#5B8C7A"],
    )
    fig.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Quality Score",
        yaxis_title="Number of Resumes",
        height=350,
    )
    return fig


def quality_flags_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart of quality flag frequencies."""
    if df.empty:
        return go.Figure().update_layout(title="No quality flags data")
    fig = px.bar(
        df, x="Count", y="Flag", orientation="h",
        title="Data Quality Issues",
        color="Count",
        color_continuous_scale=[[0, "#F0D4C8"], [1, "#C45B5B"]],
    )
    fig.update_layout(
        **PLOTLY_LAYOUT,
        yaxis=dict(autorange="reversed"),
        height=400,
    )
    return fig


def skill_gap_radar_chart(
    candidate_skills: dict, job_skills: dict, categories: list
) -> go.Figure:
    """Radar chart comparing candidate skills vs job requirements by category."""
    if not categories:
        return go.Figure().update_layout(title="No skill data for comparison")

    candidate_values = [candidate_skills.get(c, 0) for c in categories]
    job_values = [job_skills.get(c, 0) for c in categories]

    fig = go.Figure()
    fig.add_trace(go.Scatterpolar(
        r=candidate_values + [candidate_values[0]],
        theta=categories + [categories[0]],
        fill="toself",
        name="Candidate",
        line=dict(color="#5B8C7A"),
        opacity=0.6,
    ))
    fig.add_trace(go.Scatterpolar(
        r=job_values + [job_values[0]],
        theta=categories + [categories[0]],
        fill="toself",
        name="Job Requirements",
        line=dict(color="#D97757"),
        opacity=0.6,
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        polar=dict(radialaxis=dict(visible=True, range=[0, max(
            max(candidate_values, default=0),
            max(job_values, default=0),
        ) + 1])),
        title="Skill Gap Analysis",
        showlegend=True,
        height=450,
        margin=dict(l=40, r=40, t=60, b=40),
    )
    return fig


def source_breakdown_chart(df: pd.DataFrame) -> go.Figure:
    """Pie chart showing application ingestion by file type."""
    if df.empty:
        return go.Figure().update_layout(title="No source data")
    fig = px.pie(
        df, values="Count", names="File Type",
        title="Applications by Source Type",
        color_discrete_sequence=CHART_COLORS,
    )
    fig.update_layout(**PLOTLY_LAYOUT, height=400)
    return fig


def pii_completion_chart(stats: dict) -> go.Figure:
    """Stacked bar chart showing PII field fill rates."""
    if not stats or stats.get("total", 0) == 0:
        return go.Figure().update_layout(title="No PII data")
    total = stats["total"]
    fields = ["Name", "Email", "Phone"]
    filled = [stats["has_name"], stats["has_email"], stats["has_phone"]]
    missing = [total - f for f in filled]

    fig = go.Figure(data=[
        go.Bar(name="Filled", x=fields, y=filled, marker_color="#5B8C7A"),
        go.Bar(name="Missing", x=fields, y=missing, marker_color="#C45B5B"),
    ])
    fig.update_layout(
        **PLOTLY_LAYOUT,
        barmode="stack",
        title="PII Field Completion",
        xaxis_title="Field",
        yaxis_title="Resume Count",
        height=350,
    )
    return fig


# ─── Enhanced Data Analysis Charts ───────────────────────────────────────────


def quality_tier_chart(tier_counts: dict) -> go.Figure:
    """Bar chart of High / Medium / Low quality score tiers."""
    tiers = ["High (≥0.8)", "Medium (0.5–0.8)", "Low (<0.5)"]
    values = [tier_counts["high"], tier_counts["medium"], tier_counts["low"]]
    colors = ["#5B8C7A", "#C4956A", "#C45B5B"]

    fig = go.Figure(go.Bar(
        x=tiers, y=values,
        marker_color=colors,
        text=values, textposition="auto",
    ))
    fig.update_layout(
        **PLOTLY_LAYOUT,
        title="Quality Score Tiers",
        yaxis_title="Number of Resumes",
        height=350,
    )
    return fig


def section_completeness_chart(stats: dict) -> go.Figure:
    """Stacked bar chart showing resume section fill rates."""
    if not stats or stats.get("total", 0) == 0:
        return go.Figure().update_layout(title="No section data")
    total = stats["total"]
    fields = ["Education", "Experience", "Skills"]
    filled = [stats["has_education"], stats["has_experience"], stats["has_skills"]]
    missing = [total - f for f in filled]

    fig = go.Figure(data=[
        go.Bar(name="Present", x=fields, y=filled, marker_color="#5B8C7A"),
        go.Bar(name="Missing", x=fields, y=missing, marker_color="#C45B5B"),
    ])
    fig.update_layout(
        **PLOTLY_LAYOUT,
        barmode="stack",
        title="Resume Section Completeness",
        yaxis_title="Resume Count",
        height=350,
    )
    return fig


def skill_confidence_histogram(df: pd.DataFrame) -> go.Figure:
    """Histogram of skill extraction confidence scores."""
    if df.empty:
        return go.Figure().update_layout(title="No confidence data")
    fig = px.histogram(
        df, x="Confidence", nbins=20,
        title="Skill Extraction Confidence",
        color_discrete_sequence=["#D97757"],
    )
    fig.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Confidence Score",
        yaxis_title="Number of Skills",
        height=350,
    )
    return fig


def skills_heatmap_chart(df: pd.DataFrame) -> go.Figure:
    """Horizontal bar chart showing talent pool strength per skill category."""
    if df.empty:
        return go.Figure().update_layout(title="No skill category data")
    fig = px.bar(
        df, x="Candidates", y="Category", orientation="h",
        color="Skills",
        color_continuous_scale=[[0, "#F3ECE2"], [1, "#5B8C7A"]],
        title="Talent Pool Strength by Skill Category",
    )
    fig.update_layout(
        **PLOTLY_LAYOUT,
        yaxis=dict(autorange="reversed"),
        height=max(300, len(df) * 35),
    )
    return fig


def ingestion_timeline_chart(df: pd.DataFrame) -> go.Figure:
    """Line chart showing resume ingestion volume over time."""
    if df.empty:
        return go.Figure().update_layout(title="No ingestion timeline data")
    fig = px.line(
        df, x="Date", y="Count",
        title="Resume Ingestion Over Time",
        markers=True,
        color_discrete_sequence=["#D97757"],
    )
    fig.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Date",
        yaxis_title="Resumes Ingested",
        height=350,
    )
    return fig


def resume_length_histogram(df: pd.DataFrame) -> go.Figure:
    """Histogram of resume text lengths from silver layer."""
    if df.empty:
        return go.Figure().update_layout(title="No text length data")
    fig = px.histogram(
        df, x="Text Length", nbins=30,
        title="Resume Text Length Distribution",
        color_discrete_sequence=["#6B8FA3"],
    )
    fig.update_layout(
        **PLOTLY_LAYOUT,
        xaxis_title="Character Count",
        yaxis_title="Number of Resumes",
        height=350,
    )
    return fig

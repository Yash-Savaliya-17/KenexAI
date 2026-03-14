import plotly.express as px
import plotly.graph_objects as go
import pandas as pd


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
    )
    fig.update_layout(
        yaxis=dict(autorange="reversed"),
        height=500,
        margin=dict(l=10, r=10, t=40, b=10),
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
    )
    fig.update_layout(height=400, margin=dict(l=10, r=10, t=40, b=10))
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
        color_continuous_scale="Viridis",
        title="Candidate Match Scores",
        labels={"name": "Candidate", "score": "Similarity Score"},
    )
    fig.update_layout(
        xaxis_tickangle=-45,
        height=400,
        margin=dict(l=10, r=10, t=40, b=10),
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
        marker=dict(color=["#FF6B6B", "#4ECDC4", "#45B7D1"]),
    ))
    fig.update_layout(
        title="Pipeline Data Flow",
        height=300,
        margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig

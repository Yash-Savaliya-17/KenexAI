import json
import statistics

import pandas as pd
from sqlalchemy import func, case
from sqlalchemy.orm import Session

from warehouse.models import (
    BronzeResume, SilverResume, DimCandidate, DimSkill,
    CandidateSkill, FactApplication, DimJobDescription,
)


def get_pipeline_stats(session: Session) -> dict:
    """Get record counts at each pipeline layer."""
    return {
        "bronze_total": session.query(BronzeResume).count(),
        "bronze_unprocessed": session.query(BronzeResume).filter(BronzeResume.processed == False).count(),
        "silver_total": session.query(SilverResume).count(),
        "silver_unpromoted": session.query(SilverResume).filter(SilverResume.promoted == False).count(),
        "gold_candidates": session.query(DimCandidate).count(),
        "gold_skills": session.query(DimSkill).count(),
        "gold_applications": session.query(FactApplication).count(),
    }


def get_skill_distribution(session: Session, top_n: int = 30) -> pd.DataFrame:
    """Top skills by candidate count."""
    results = (
        session.query(
            DimSkill.name,
            DimSkill.category,
            func.count(CandidateSkill.id).label("count"),
        )
        .join(CandidateSkill, DimSkill.id == CandidateSkill.skill_id)
        .group_by(DimSkill.name, DimSkill.category)
        .order_by(func.count(CandidateSkill.id).desc())
        .limit(top_n)
        .all()
    )
    return pd.DataFrame(results, columns=["Skill", "Category", "Count"])


def get_category_breakdown(session: Session) -> pd.DataFrame:
    """Distribution of candidates by category."""
    results = (
        session.query(
            DimCandidate.category,
            func.count(DimCandidate.id).label("count"),
        )
        .group_by(DimCandidate.category)
        .order_by(func.count(DimCandidate.id).desc())
        .all()
    )
    return pd.DataFrame(results, columns=["Category", "Count"])


def get_candidates_by_skill(session: Session, skill_name: str) -> list:
    """Get all candidates who have a given skill."""
    normalized = skill_name.lower().strip()
    skill = session.query(DimSkill).filter(DimSkill.normalized_name == normalized).first()
    if not skill:
        return []

    links = (
        session.query(CandidateSkill)
        .filter(CandidateSkill.skill_id == skill.id)
        .all()
    )
    candidate_ids = [link.candidate_id for link in links]
    candidates = (
        session.query(DimCandidate)
        .filter(DimCandidate.id.in_(candidate_ids))
        .all()
    )
    return candidates


def get_candidate_profile(session: Session, candidate_id: int) -> dict:
    """Get full candidate profile with skills."""
    candidate = session.query(DimCandidate).filter(DimCandidate.id == candidate_id).first()
    if not candidate:
        return {}

    skill_links = (
        session.query(CandidateSkill, DimSkill)
        .join(DimSkill, CandidateSkill.skill_id == DimSkill.id)
        .filter(CandidateSkill.candidate_id == candidate_id)
        .all()
    )
    skills = [
        {"skill": s.name, "category": s.category, "confidence": cs.confidence}
        for cs, s in skill_links
    ]

    return {
        "id": candidate.id,
        "name": candidate.name,
        "email": candidate.email,
        "phone": candidate.phone,
        "category": candidate.category,
        "summary": candidate.summary,
        "education": json.loads(candidate.education_json) if candidate.education_json else [],
        "experience": json.loads(candidate.experience_json) if candidate.experience_json else [],
        "skills": skills,
        "resume_text": candidate.resume_text,
    }


def get_all_candidates(session: Session, limit: int = 100, offset: int = 0) -> pd.DataFrame:
    """Get candidates as a DataFrame for display."""
    candidates = (
        session.query(DimCandidate)
        .order_by(DimCandidate.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    records = []
    for c in candidates:
        skill_links = (
            session.query(DimSkill.name)
            .join(CandidateSkill, DimSkill.id == CandidateSkill.skill_id)
            .filter(CandidateSkill.candidate_id == c.id)
            .all()
        )
        skill_names = [s[0] for s in skill_links]
        records.append({
            "ID": c.id,
            "Name": c.name,
            "Email": c.email,
            "Category": c.category,
            "Skills": ", ".join(skill_names[:10]),
            "Skill Count": len(skill_names),
        })
    return pd.DataFrame(records)


def get_candidates_dataframe(session: Session) -> pd.DataFrame:
    """Load all Gold layer candidates as a DataFrame with ID and Resume columns.

    This provides cleaned data suitable for the RAG chatbot and vector ingestion,
    replacing the raw CSV data source.
    """
    candidates = session.query(DimCandidate).all()
    if not candidates:
        return pd.DataFrame(columns=["ID", "Resume", "Category"])
    records = []
    for c in candidates:
        records.append({
            "ID": str(c.id),
            "Resume": c.resume_text or "",
            "Category": c.category or "",
        })
    return pd.DataFrame(records)


def search_candidates(session: Session, query: str, limit: int = 50) -> pd.DataFrame:
    """Search candidates by name or skill."""
    query_lower = f"%{query.lower()}%"
    candidates = (
        session.query(DimCandidate)
        .filter(
            func.lower(DimCandidate.name).like(query_lower)
            | func.lower(DimCandidate.resume_text).like(query_lower)
        )
        .limit(limit)
        .all()
    )
    records = []
    for c in candidates:
        records.append({
            "ID": c.id,
            "Name": c.name,
            "Category": c.category,
            "Email": c.email,
        })
    return pd.DataFrame(records)


# ─── Dashboard Queries ────────────────────────────────────────────────────────


def get_avg_match_score(session: Session) -> float:
    """Average match score across all scored applications."""
    result = session.query(func.avg(FactApplication.match_score)).filter(
        FactApplication.match_score.isnot(None)
    ).scalar()
    return round(float(result), 4) if result else 0.0


def get_pii_completion_stats(session: Session) -> dict:
    """PII field fill rates across all silver resumes."""
    total = session.query(SilverResume).count()
    if total == 0:
        return {"total": 0, "has_name": 0, "has_email": 0, "has_phone": 0,
                "all_secured_pct": 0.0}
    has_name = session.query(SilverResume).filter(
        SilverResume.candidate_name != ""
    ).count()
    has_email = session.query(SilverResume).filter(
        SilverResume.candidate_email != ""
    ).count()
    has_phone = session.query(SilverResume).filter(
        SilverResume.candidate_phone != ""
    ).count()
    all_secured = session.query(SilverResume).filter(
        SilverResume.candidate_name != "",
        SilverResume.candidate_email != "",
        SilverResume.candidate_phone != "",
    ).count()
    return {
        "total": total,
        "has_name": has_name,
        "has_email": has_email,
        "has_phone": has_phone,
        "all_secured_pct": round(all_secured / total * 100, 1),
    }


def get_quality_score_distribution(session: Session) -> pd.DataFrame:
    """All quality scores from silver layer for histogram display."""
    results = session.query(SilverResume.quality_score).all()
    return pd.DataFrame([r[0] for r in results], columns=["Quality Score"])


def get_quality_flags_breakdown(session: Session) -> pd.DataFrame:
    """Aggregate quality flags across all silver resumes."""
    resumes = session.query(SilverResume.quality_flags_json).all()
    flag_counts = {}
    for (flags_json,) in resumes:
        flags = json.loads(flags_json) if flags_json else []
        for flag in flags:
            flag_counts[flag] = flag_counts.get(flag, 0) + 1
    df = pd.DataFrame(list(flag_counts.items()), columns=["Flag", "Count"])
    return df.sort_values("Count", ascending=False).reset_index(drop=True)


def get_resume_text_stats(session: Session) -> dict:
    """Basic EDA statistics from silver layer text."""
    result = session.query(
        func.count(SilverResume.id),
        func.avg(func.length(SilverResume.cleaned_text)),
        func.min(func.length(SilverResume.cleaned_text)),
        func.max(func.length(SilverResume.cleaned_text)),
    ).first()
    return {
        "count": result[0] or 0,
        "avg_length": round(float(result[1]), 0) if result[1] else 0,
        "min_length": result[2] or 0,
        "max_length": result[3] or 0,
    }


def get_source_breakdown(session: Session) -> pd.DataFrame:
    """Application counts grouped by file type."""
    results = (
        session.query(
            FactApplication.file_type,
            func.count(FactApplication.id).label("count"),
        )
        .group_by(FactApplication.file_type)
        .order_by(func.count(FactApplication.id).desc())
        .all()
    )
    return pd.DataFrame(results, columns=["File Type", "Count"])


def get_candidate_skill_categories(session: Session, candidate_id: int) -> dict:
    """Skill count by category for a single candidate (radar chart data)."""
    results = (
        session.query(DimSkill.category, func.count(CandidateSkill.id))
        .join(CandidateSkill, DimSkill.id == CandidateSkill.skill_id)
        .filter(CandidateSkill.candidate_id == candidate_id)
        .group_by(DimSkill.category)
        .all()
    )
    return {category: count for category, count in results}


# ─── Enhanced Data Analysis Queries ──────────────────────────────────────────


def get_quality_tier_counts(session: Session) -> dict:
    """Bucket quality scores into High/Medium/Low tiers."""
    results = session.query(
        func.sum(case((SilverResume.quality_score >= 0.8, 1), else_=0)).label("high"),
        func.sum(case((
            (SilverResume.quality_score >= 0.5) & (SilverResume.quality_score < 0.8), 1
        ), else_=0)).label("medium"),
        func.sum(case((SilverResume.quality_score < 0.5, 1), else_=0)).label("low"),
        func.count(SilverResume.id).label("total"),
        func.avg(SilverResume.quality_score).label("avg_score"),
    ).first()
    return {
        "high": int(results[0] or 0),
        "medium": int(results[1] or 0),
        "low": int(results[2] or 0),
        "total": int(results[3] or 0),
        "avg_score": round(float(results[4]), 4) if results[4] else 0.0,
    }


def get_section_completeness(session: Session) -> dict:
    """Compute education/experience/skills fill rates from quality flags."""
    resumes = session.query(SilverResume.quality_flags_json).all()
    total = len(resumes)
    if total == 0:
        return {"total": 0, "has_education": 0, "has_experience": 0, "has_skills": 0,
                "education_pct": 0.0, "experience_pct": 0.0, "skills_pct": 0.0}

    missing_edu = missing_exp = missing_skills = 0
    for (flags_json,) in resumes:
        flags = json.loads(flags_json) if flags_json else []
        if "no_education" in flags:
            missing_edu += 1
        if "no_experience" in flags:
            missing_exp += 1
        if "no_skills" in flags:
            missing_skills += 1

    has_edu = total - missing_edu
    has_exp = total - missing_exp
    has_skills = total - missing_skills
    return {
        "total": total,
        "has_education": has_edu,
        "has_experience": has_exp,
        "has_skills": has_skills,
        "education_pct": round(has_edu / total * 100, 1),
        "experience_pct": round(has_exp / total * 100, 1),
        "skills_pct": round(has_skills / total * 100, 1),
    }


def get_skill_richness_stats(session: Session) -> dict:
    """Compute per-resume skill count statistics from silver layer."""
    resumes = session.query(SilverResume.skills_json).all()
    if not resumes:
        return {"avg_skills": 0.0, "min_skills": 0, "max_skills": 0,
                "median_skills": 0.0, "total_resumes": 0}
    counts = [len(json.loads(sj) if sj else []) for (sj,) in resumes]
    return {
        "avg_skills": round(statistics.mean(counts), 1),
        "min_skills": min(counts),
        "max_skills": max(counts),
        "median_skills": round(statistics.median(counts), 1),
        "total_resumes": len(counts),
    }


def get_skill_confidence_distribution(session: Session) -> pd.DataFrame:
    """All skill confidence values from gold layer for histogram."""
    results = session.query(CandidateSkill.confidence).all()
    return pd.DataFrame([r[0] for r in results], columns=["Confidence"])


def get_skills_per_category_counts(session: Session) -> pd.DataFrame:
    """Candidate count and skill link count per taxonomy category."""
    results = (
        session.query(
            DimSkill.category,
            func.count(func.distinct(CandidateSkill.candidate_id)).label("candidates"),
            func.count(CandidateSkill.id).label("skills"),
        )
        .join(CandidateSkill, DimSkill.id == CandidateSkill.skill_id)
        .group_by(DimSkill.category)
        .order_by(func.count(CandidateSkill.id).desc())
        .all()
    )
    return pd.DataFrame(results, columns=["Category", "Candidates", "Skills"])


def get_processing_latency(session: Session) -> dict:
    """Compute Silver processing latency relative to Bronze ingestion time."""
    pairs = (
        session.query(BronzeResume.received_at, SilverResume.processed_at)
        .join(SilverResume, BronzeResume.id == SilverResume.bronze_id)
        .filter(BronzeResume.received_at.isnot(None), SilverResume.processed_at.isnot(None))
        .all()
    )
    if not pairs:
        return {"avg_seconds": 0.0, "min_seconds": 0.0, "max_seconds": 0.0, "count": 0}
    deltas = [(p.processed_at - p.received_at).total_seconds() for p in pairs]
    return {
        "avg_seconds": round(statistics.mean(deltas), 2),
        "min_seconds": round(min(deltas), 2),
        "max_seconds": round(max(deltas), 2),
        "count": len(deltas),
    }


def get_ingestion_timeline(session: Session) -> pd.DataFrame:
    """Bronze ingestion counts grouped by date."""
    results = (
        session.query(
            func.date(BronzeResume.received_at).label("date"),
            func.count(BronzeResume.id).label("count"),
        )
        .filter(BronzeResume.received_at.isnot(None))
        .group_by(func.date(BronzeResume.received_at))
        .order_by(func.date(BronzeResume.received_at))
        .all()
    )
    return pd.DataFrame(results, columns=["Date", "Count"])


def get_data_freshness(session: Session) -> dict:
    """Most recent timestamps from bronze and silver layers."""
    last_ingested = session.query(func.max(BronzeResume.received_at)).scalar()
    last_processed = session.query(func.max(SilverResume.processed_at)).scalar()
    return {
        "last_ingested": last_ingested,
        "last_processed": last_processed,
    }


def get_resume_length_distribution(session: Session) -> pd.DataFrame:
    """All resume text lengths from silver layer for histogram."""
    results = session.query(func.length(SilverResume.cleaned_text)).all()
    return pd.DataFrame([r[0] for r in results if r[0]], columns=["Text Length"])

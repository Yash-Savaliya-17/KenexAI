import json

import pandas as pd
from sqlalchemy import func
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

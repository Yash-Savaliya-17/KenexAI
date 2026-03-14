"""Analytical queries for the Gold layer (used by dashboards)."""

from sqlalchemy import func, desc

from layer2_warehouse.database import get_session
from layer2_warehouse.models import (
    Candidate, Skill, CandidateSkill, Education, CandidateEducation,
    Application, JobDescription,
)


def get_candidate_count() -> int:
    session = get_session()
    try:
        return session.query(Candidate).count()
    finally:
        session.close()


def get_candidates_by_source() -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(Candidate.source, func.count(Candidate.candidate_id))
            .group_by(Candidate.source)
            .all()
        )
        return [{"source": r[0], "count": r[1]} for r in rows]
    finally:
        session.close()


def get_skill_distribution(limit: int = 20) -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(Skill.skill_name, func.count(CandidateSkill.candidate_id))
            .join(CandidateSkill, Skill.skill_id == CandidateSkill.skill_id)
            .group_by(Skill.skill_name)
            .order_by(desc(func.count(CandidateSkill.candidate_id)))
            .limit(limit)
            .all()
        )
        return [{"skill": r[0], "count": r[1]} for r in rows]
    finally:
        session.close()


def get_education_distribution() -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(Education.degree, func.count(CandidateEducation.candidate_id))
            .join(CandidateEducation, Education.education_id == CandidateEducation.education_id)
            .group_by(Education.degree)
            .order_by(desc(func.count(CandidateEducation.candidate_id)))
            .limit(10)
            .all()
        )
        return [{"degree": r[0], "count": r[1]} for r in rows]
    finally:
        session.close()


def get_recent_matches(limit: int = 20) -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(
                Application.application_id,
                Candidate.full_name,
                JobDescription.title,
                Application.match_score,
                Application.rag_rank,
                Application.match_method,
                Application.matched_at,
            )
            .join(Candidate, Application.candidate_id == Candidate.candidate_id)
            .join(JobDescription, Application.jd_id == JobDescription.jd_id)
            .order_by(desc(Application.matched_at))
            .limit(limit)
            .all()
        )
        return [
            {
                "id": r[0], "candidate": r[1], "job_title": r[2],
                "score": r[3], "rank": r[4], "method": r[5], "matched_at": r[6],
            }
            for r in rows
        ]
    finally:
        session.close()


def get_candidates_with_skill(skill_name: str) -> list[dict]:
    session = get_session()
    try:
        rows = (
            session.query(Candidate.candidate_id, Candidate.full_name, Candidate.email, Candidate.source)
            .join(CandidateSkill, Candidate.candidate_id == CandidateSkill.candidate_id)
            .join(Skill, CandidateSkill.skill_id == Skill.skill_id)
            .filter(Skill.skill_name.ilike(f"%{skill_name}%"))
            .all()
        )
        return [{"id": r[0], "name": r[1], "email": r[2], "source": r[3]} for r in rows]
    finally:
        session.close()


def get_candidate_detail(candidate_id: int) -> dict | None:
    session = get_session()
    try:
        c = session.query(Candidate).filter(Candidate.candidate_id == candidate_id).first()
        if not c:
            return None
        skills = [s.skill_name for s in c.skills]
        return {
            "candidate_id": c.candidate_id,
            "name": c.full_name,
            "email": c.email,
            "phone": c.phone,
            "location": c.location,
            "summary": c.summary,
            "source": c.source,
            "skills": skills,
        }
    finally:
        session.close()


def get_pipeline_stats() -> dict:
    """Return counts for bronze (file-based), silver (implicit), and gold layers."""
    session = get_session()
    try:
        return {
            "candidates": session.query(Candidate).count(),
            "skills": session.query(Skill).count(),
            "education": session.query(Education).count(),
            "experience": session.query(func.count()).select_from(Application).scalar() or 0,
            "job_descriptions": session.query(JobDescription).count(),
        }
    finally:
        session.close()

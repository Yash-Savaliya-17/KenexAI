from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Text, Float, Boolean, DateTime, ForeignKey
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


# ─── Medallion Staging Tables ────────────────────────────────────────────────

class BronzeResume(Base):
    __tablename__ = "bronze_resumes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_file = Column(String(500), default="")
    raw_text = Column(Text, nullable=False)
    file_type = Column(String(10), default="csv")
    received_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    processed = Column(Boolean, default=False, index=True)

    silver = relationship("SilverResume", back_populates="bronze", uselist=False)


class SilverResume(Base):
    __tablename__ = "silver_resumes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    bronze_id = Column(Integer, ForeignKey("bronze_resumes.id"), unique=True, index=True)
    cleaned_text = Column(Text, nullable=False)
    candidate_name = Column(String(200), default="")
    candidate_email = Column(String(200), default="")
    candidate_phone = Column(String(50), default="")
    candidate_summary = Column(Text, default="")
    skills_json = Column(Text, default="[]")
    education_json = Column(Text, default="[]")
    experience_json = Column(Text, default="[]")
    category = Column(String(100), default="")
    quality_score = Column(Float, default=1.0)
    quality_flags_json = Column(Text, default="[]")
    content_hash = Column(String(64), default="", unique=True, index=True)
    processed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    promoted = Column(Boolean, default=False, index=True)

    bronze = relationship("BronzeResume", back_populates="silver")


# ─── Gold Layer: Star Schema ─────────────────────────────────────────────────

class DimCandidate(Base):
    __tablename__ = "dim_candidates"

    id = Column(Integer, primary_key=True, autoincrement=True)
    silver_id = Column(Integer, unique=True, index=True)
    original_id = Column(String(50), default="")
    name = Column(String(200), default="")
    email = Column(String(200), default="")
    phone = Column(String(50), default="")
    category = Column(String(100), default="")
    summary = Column(Text, default="")
    education_json = Column(Text, default="[]")
    experience_json = Column(Text, default="[]")
    resume_text = Column(Text, default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    skills = relationship("CandidateSkill", back_populates="candidate", cascade="all, delete-orphan")
    applications = relationship("FactApplication", back_populates="candidate")


class DimSkill(Base):
    __tablename__ = "dim_skills"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, index=True)
    category = Column(String(100), default="")
    normalized_name = Column(String(100), index=True)

    candidates = relationship("CandidateSkill", back_populates="skill")


class CandidateSkill(Base):
    __tablename__ = "candidate_skills"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("dim_candidates.id"), index=True)
    skill_id = Column(Integer, ForeignKey("dim_skills.id"), index=True)
    confidence = Column(Float, default=1.0)

    candidate = relationship("DimCandidate", back_populates="skills")
    skill = relationship("DimSkill", back_populates="candidates")


class DimJobDescription(Base):
    __tablename__ = "dim_job_descriptions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(200), default="")
    description = Column(Text, default="")
    source = Column(String(100), default="")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    applications = relationship("FactApplication", back_populates="job_description")


class FactApplication(Base):
    __tablename__ = "fact_applications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("dim_candidates.id"), nullable=False, index=True)
    source_file = Column(String(500), default="")
    file_type = Column(String(10), default="")
    ingested_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    match_score = Column(Float, nullable=True)
    job_description_id = Column(Integer, ForeignKey("dim_job_descriptions.id"), nullable=True)
    status = Column(String(50), default="new")

    candidate = relationship("DimCandidate", back_populates="applications")
    job_description = relationship("DimJobDescription", back_populates="applications")

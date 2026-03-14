from datetime import datetime

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, DateTime, Text,
    ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


# ── Dimension Tables ──

class Candidate(Base):
    __tablename__ = "dim_candidates"

    candidate_id = Column(Integer, primary_key=True, autoincrement=True)
    original_id = Column(String, nullable=False)
    full_name = Column(String)
    email = Column(String)
    phone = Column(String)
    location = Column(String)
    summary = Column(Text)
    source = Column(String, nullable=False)  # 'synthetic_csv', 'pdf_upload', etc.
    ingested_at = Column(DateTime, default=datetime.utcnow)
    is_anonymized = Column(Boolean, default=False)

    skills = relationship("Skill", secondary="bridge_candidate_skills", back_populates="candidates")
    education = relationship("Education", secondary="bridge_candidate_education", back_populates="candidates")
    experience = relationship("Experience", secondary="bridge_candidate_experience", back_populates="candidates")
    applications = relationship("Application", back_populates="candidate")


class Skill(Base):
    __tablename__ = "dim_skills"

    skill_id = Column(Integer, primary_key=True, autoincrement=True)
    skill_name = Column(String, nullable=False, unique=True)
    category = Column(String)  # 'programming', 'framework', 'soft_skill', 'tool', etc.

    candidates = relationship("Candidate", secondary="bridge_candidate_skills", back_populates="skills")


class Education(Base):
    __tablename__ = "dim_education"

    education_id = Column(Integer, primary_key=True, autoincrement=True)
    degree = Column(String)
    field_of_study = Column(String)
    institution = Column(String)

    candidates = relationship("Candidate", secondary="bridge_candidate_education", back_populates="education")


class Experience(Base):
    __tablename__ = "dim_experience"

    experience_id = Column(Integer, primary_key=True, autoincrement=True)
    job_title = Column(String)
    company = Column(String)
    duration_months = Column(Integer)
    description = Column(Text)

    candidates = relationship("Candidate", secondary="bridge_candidate_experience", back_populates="experience")


class JobDescription(Base):
    __tablename__ = "dim_job_descriptions"

    jd_id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    applications = relationship("Application", back_populates="job_description")


# ── Bridge Tables ──

class CandidateSkill(Base):
    __tablename__ = "bridge_candidate_skills"

    candidate_id = Column(Integer, ForeignKey("dim_candidates.candidate_id"), primary_key=True)
    skill_id = Column(Integer, ForeignKey("dim_skills.skill_id"), primary_key=True)


class CandidateEducation(Base):
    __tablename__ = "bridge_candidate_education"

    candidate_id = Column(Integer, ForeignKey("dim_candidates.candidate_id"), primary_key=True)
    education_id = Column(Integer, ForeignKey("dim_education.education_id"), primary_key=True)


class CandidateExperience(Base):
    __tablename__ = "bridge_candidate_experience"

    candidate_id = Column(Integer, ForeignKey("dim_candidates.candidate_id"), primary_key=True)
    experience_id = Column(Integer, ForeignKey("dim_experience.experience_id"), primary_key=True)


# ── Fact Table ──

class Application(Base):
    __tablename__ = "fact_applications"

    application_id = Column(Integer, primary_key=True, autoincrement=True)
    candidate_id = Column(Integer, ForeignKey("dim_candidates.candidate_id"), nullable=False)
    jd_id = Column(Integer, ForeignKey("dim_job_descriptions.jd_id"), nullable=False)
    match_score = Column(Float)
    rag_rank = Column(Integer)
    match_method = Column(String)  # 'ml_cosine', 'rag_fusion', 'rag_generic', 'hybrid'
    matched_at = Column(DateTime, default=datetime.utcnow)

    candidate = relationship("Candidate", back_populates="applications")
    job_description = relationship("JobDescription", back_populates="applications")

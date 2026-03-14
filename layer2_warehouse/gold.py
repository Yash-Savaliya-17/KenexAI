"""Gold layer: loads structured Silver data into the star schema."""

from layer2_warehouse.database import get_session
from layer2_warehouse.models import (
    Candidate, Skill, Education, Experience,
    CandidateSkill, CandidateEducation, CandidateExperience,
    JobDescription, Application,
)


class GoldLoader:
    """Loads parsed resume data into the Gold star schema."""

    def load_candidate(self, silver_record: dict) -> int:
        """Insert a candidate with skills, education, and experience. Returns candidate_id."""
        session = get_session()
        try:
            candidate = Candidate(
                original_id=silver_record.get("resume_id", ""),
                full_name=silver_record.get("full_name", "Unknown"),
                email=silver_record.get("email"),
                phone=silver_record.get("phone"),
                location=silver_record.get("location"),
                summary=silver_record.get("summary", ""),
                source=silver_record.get("source", "unknown"),
                is_anonymized=silver_record.get("is_anonymized", False),
            )
            session.add(candidate)
            session.flush()  # Get the candidate_id

            # Skills
            for skill_name in silver_record.get("skills", []):
                skill_name = skill_name.strip()
                if not skill_name:
                    continue
                skill = session.query(Skill).filter(Skill.skill_name == skill_name).first()
                if not skill:
                    skill = Skill(skill_name=skill_name)
                    session.add(skill)
                    session.flush()
                link = CandidateSkill(candidate_id=candidate.candidate_id, skill_id=skill.skill_id)
                session.merge(link)

            # Education
            for edu in silver_record.get("education", []):
                education = Education(
                    degree=edu.get("degree", ""),
                    field_of_study=edu.get("field_of_study", ""),
                    institution=edu.get("institution", ""),
                )
                session.add(education)
                session.flush()
                link = CandidateEducation(candidate_id=candidate.candidate_id, education_id=education.education_id)
                session.merge(link)

            # Experience
            for exp in silver_record.get("experience", []):
                experience = Experience(
                    job_title=exp.get("job_title", ""),
                    company=exp.get("company", ""),
                    description=exp.get("description", ""),
                )
                session.add(experience)
                session.flush()
                link = CandidateExperience(candidate_id=candidate.candidate_id, experience_id=experience.experience_id)
                session.merge(link)

            session.commit()
            return candidate.candidate_id
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def load_batch(self, silver_records: list[dict]) -> int:
        """Load multiple Silver records into Gold. Returns count loaded."""
        count = 0
        for record in silver_records:
            self.load_candidate(record)
            count += 1
        return count

    def load_match_result(
        self, candidate_id: int, jd_id: int, score: float,
        rank: int, method: str
    ):
        """Record a matching result in the fact table."""
        session = get_session()
        try:
            app = Application(
                candidate_id=candidate_id,
                jd_id=jd_id,
                match_score=score,
                rag_rank=rank,
                match_method=method,
            )
            session.add(app)
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def load_job_description(self, title: str, description: str) -> int:
        """Insert a job description and return its jd_id."""
        session = get_session()
        try:
            jd = JobDescription(title=title, description=description)
            session.add(jd)
            session.commit()
            return jd.jd_id
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()
